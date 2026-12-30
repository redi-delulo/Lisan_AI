// Lisan API client for the mobile app.
//
// - Signs in with {"client": "mobile"}; the server returns an opaque access token.
// - The token is kept only in secure storage (Keychain / Android Keystore), never in plain preferences.
// - Every request sends `Authorization: Bearer <token>`; mobile clients need no CSRF header.
import 'dart:convert';

import 'package:flutter/foundation.dart' show kReleaseMode;
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;

import 'i18n.dart';
import 'offline.dart';

/// Set at build time: flutter build apk --dart-define=API_BASE_URL=https://api.example.com
const String apiBaseUrl = String.fromEnvironment('API_BASE_URL', defaultValue: 'http://localhost:8000');

class ApiError implements Exception {
  ApiError(this.status, this.message);
  final int status;
  final String message;
  @override
  String toString() => message;
}

class Api {
  Api({http.Client? client, FlutterSecureStorage? storage})
      : _client = client ?? http.Client(),
        _storage = storage ?? const FlutterSecureStorage();

  final http.Client _client;
  final FlutterSecureStorage _storage;
  static const _tokenKey = 'lisan_access_token';
  String? _token;

  Future<void> loadToken() async => _token = await _storage.read(key: _tokenKey);
  bool get hasToken => _token != null;

  Future<void> _saveToken(String? token) async {
    _token = token;
    if (token == null) {
      await _storage.delete(key: _tokenKey);
    } else {
      await _storage.write(key: _tokenKey, value: token);
    }
  }

  Uri _uri(String path) => Uri.parse('$apiBaseUrl/api/v1$path');

  /// A store build must talk to the real server over HTTPS. A release built without API_BASE_URL
  /// (or with http://) refuses to send anything, so passwords never travel unencrypted.
  /// (A local test server on this computer is allowed, for testing release builds.)
  static bool get serverSetUp {
    if (!kReleaseMode || apiBaseUrl.startsWith('https://')) return true;
    final host = Uri.tryParse(apiBaseUrl)?.host;
    return host == 'localhost' || host == '127.0.0.1';
  }

  /// What the app downloaded from Lisan since it opened (Data saver shows it). Live lessons are not counted.
  static int downloadedBytes = 0;

  Future<dynamic> request(String method, String path, [Object? body]) async {
    if (!serverSetUp) throw ApiError(0, tr('This version of the app is not set up correctly. Please update it from the app store.'));
    // The server answers messages in this language (app/i18n on the server).
    final headers = <String, String>{'Accept': 'application/json', 'X-Lisan-Lang': Lang.instance.code};
    if (body != null) headers['Content-Type'] = 'application/json';
    if (_token != null) headers['Authorization'] = 'Bearer $_token';
    final req = http.Request(method, _uri(path))..headers.addAll(headers);
    if (body != null) req.body = jsonEncode(body);
    late http.Response res;
    try {
      res = await http.Response.fromStream(await _client.send(req).timeout(const Duration(seconds: 60)));
    } catch (_) {
      OfflineStore.instance.offline.value = true;
      throw ApiError(0, tr('Could not reach Lisan. Check your internet connection and try again.'));
    }
    OfflineStore.instance.offline.value = false;
    downloadedBytes += res.bodyBytes.length;
    final text = utf8.decode(res.bodyBytes);
    final data = text.isEmpty ? null : jsonDecode(text);
    if (res.statusCode >= 400) {
      if (res.statusCode == 401 && _token != null) await _saveToken(null);
      final detail = data is Map && data['detail'] is String ? data['detail'] as String : 'Something went wrong (${res.statusCode}).';
      throw ApiError(res.statusCode, detail);
    }
    return data;
  }

  /// GET. Learning pages are saved on the phone; without internet the saved copy is returned instead.
  Future<dynamic> get(String path) async {
    final keep = OfflineStore.cacheable(path);
    try {
      final data = await request('GET', path);
      if (keep) await OfflineStore.instance.put(path, data);
      return data;
    } on ApiError catch (e) {
      if (e.status == 0 && keep) {
        final saved = await OfflineStore.instance.get(path);
        if (saved != null) return saved.data;
      }
      rethrow;
    }
  }
  Future<dynamic> delete(String path) => request('DELETE', path);

  /// Upload a file as multipart field "file" (POST), e.g. a worksheet for a lesson.
  Future<dynamic> postFile(String path, List<int> bytes, String filename) => putFile(path, bytes, filename, method: 'POST');

  /// Upload a file as multipart field "file" (PUT), e.g. a profile photo.
  Future<dynamic> putFile(String path, List<int> bytes, String filename, {String method = 'PUT'}) =>
      sendForm(method, path, const {}, bytes: bytes, filename: filename);

  /// Send a multipart form: text fields and, if given, one file as field "file" (e.g. a homework answer with a photo).
  Future<dynamic> sendForm(String method, String path, Map<String, String> fields, {List<int>? bytes, String? filename}) async {
    final req = http.MultipartRequest(method, _uri(path))
      ..headers['Accept'] = 'application/json'
      ..headers['X-Lisan-Lang'] = Lang.instance.code
      ..fields.addAll(fields);
    if (bytes != null) req.files.add(http.MultipartFile.fromBytes('file', bytes, filename: filename ?? 'file'));
    if (_token != null) req.headers['Authorization'] = 'Bearer $_token';
    late http.Response res;
    try {
      res = await http.Response.fromStream(await _client.send(req).timeout(const Duration(seconds: 90)));
    } catch (_) {
      throw ApiError(0, tr('Could not reach Lisan. Check your internet connection and try again.'));
    }
    final text = utf8.decode(res.bodyBytes);
    final data = text.isEmpty ? null : jsonDecode(text);
    if (res.statusCode >= 400) {
      throw ApiError(res.statusCode, data is Map && data['detail'] is String ? data['detail'] as String : 'Something went wrong (${res.statusCode}).');
    }
    return data;
  }

  /// Download private bytes (a profile photo). Returns null when there is none or it can't be loaded.
  Future<List<int>?> bytes(String pathWithApiPrefix) async {
    final rel = pathWithApiPrefix.startsWith('/api/v1') ? pathWithApiPrefix.substring(7) : pathWithApiPrefix;
    final req = http.Request('GET', _uri(rel));
    if (_token != null) req.headers['Authorization'] = 'Bearer $_token';
    try {
      final res = await http.Response.fromStream(await _client.send(req).timeout(const Duration(seconds: 30)));
      return res.statusCode == 200 ? res.bodyBytes : null;
    } catch (_) {
      return null;
    }
  }
  Future<dynamic> post(String path, [Object? body]) => request('POST', path, body ?? <String, dynamic>{});
  Future<dynamic> put(String path, Object body) => request('PUT', path, body);
  Future<dynamic> patch(String path, Object body) => request('PATCH', path, body);

  // --- Auth ---
  Future<Map<String, dynamic>> login(String login, String password) async {
    final data = await post('/auth/login', {'login': login, 'password': password, 'client': 'mobile'}) as Map<String, dynamic>;
    await _saveToken(data['access_token'] as String?);
    return data['user'] as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> signup(Map<String, dynamic> body) async {
    await post('/auth/signup', body);
    // Signup starts a web-style session; sign in again to get a mobile token.
    return login(body['email'] as String, body['password'] as String);
  }

  Future<Map<String, dynamic>?> me() async {
    if (_token == null) return null;
    try {
      final data = await get('/auth/me') as Map<String, dynamic>;
      return data['user'] as Map<String, dynamic>;
    } on ApiError catch (e) {
      if (e.status == 401) return null;
      rethrow;
    }
  }

  Future<void> logout() async {
    try {
      await post('/auth/logout');
    } catch (_) {
      // Signing out locally still matters if the network is down.
    }
    await _saveToken(null);
  }
}
