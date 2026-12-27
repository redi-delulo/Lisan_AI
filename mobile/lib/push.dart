// Phone notifications (Firebase Cloud Messaging).
//
// - Off until the person turns them on (Profile → Phone notifications). The choice is kept per account on this phone.
// - Needs a build with the Firebase settings (see docs/PUSH_NOTIFICATIONS.md) and the server set up for Firebase;
//   otherwise the screen says "not available yet" and nothing else changes.
// - The server sends only the notice title and "Open Lisan to see it.", so nothing personal shows on a lock screen.
// - Tapping a push opens Notices. A push that arrives while the app is open updates the bell and shows the title.
import 'dart:async';

import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

import 'api.dart';
import 'i18n.dart';

/// The phone side of push. The Firebase version is used in the app; tests use a fake.
abstract class PushClient {
  /// This build has the Firebase settings and runs on a phone.
  bool get configured;
  String get platform;

  /// Asks the phone for permission (only the first time it shows a question) and returns the push token, or null
  /// when the person did not allow notifications.
  Future<String?> requestToken();
  Future<void> deleteToken();
  Stream<String> get tokenRefresh;

  /// A push was tapped (also the one that opened the app).
  Stream<void> get opened;

  /// A push arrived while the app was open: its title.
  Stream<String> get foreground;
}

class FirebasePushClient implements PushClient {
  // Firebase app settings (not secret; they identify the app). Given at build time with --dart-define.
  static const _apiKey = String.fromEnvironment('FIREBASE_API_KEY');
  static const _projectId = String.fromEnvironment('FIREBASE_PROJECT_ID');
  static const _senderId = String.fromEnvironment('FIREBASE_SENDER_ID');
  static const _appIdAndroid = String.fromEnvironment('FIREBASE_APP_ID_ANDROID');
  static const _appIdIos = String.fromEnvironment('FIREBASE_APP_ID_IOS');

  bool get _ios => defaultTargetPlatform == TargetPlatform.iOS;
  String get _appId => _ios ? _appIdIos : _appIdAndroid;

  @override
  bool get configured =>
      !kIsWeb &&
      (defaultTargetPlatform == TargetPlatform.android || _ios) &&
      _apiKey.isNotEmpty &&
      _projectId.isNotEmpty &&
      _senderId.isNotEmpty &&
      _appId.isNotEmpty;

  @override
  String get platform => _ios ? 'ios' : 'android';

  final _opened = StreamController<void>.broadcast();
  final _foreground = StreamController<String>.broadcast();
  final _refresh = StreamController<String>.broadcast();
  Future<bool>? _ready;

  /// Starts Firebase once. False when it could not start (then push stays unavailable).
  Future<bool> _init() => _ready ??= () async {
    if (!configured) return false;
    try {
      await Firebase.initializeApp(
        options: FirebaseOptions(apiKey: _apiKey, appId: _appId, messagingSenderId: _senderId, projectId: _projectId),
      );
      final m = FirebaseMessaging.instance;
      FirebaseMessaging.onMessageOpenedApp.listen((_) => _opened.add(null));
      FirebaseMessaging.onMessage.listen((msg) => _foreground.add(msg.notification?.title ?? ''));
      // The FCM token API is still the default in firebase_messaging 17; the newer installation-ID API is opt-in.
      // ignore: deprecated_member_use
      m.onTokenRefresh.listen(_refresh.add);
      if (await m.getInitialMessage() != null) _opened.add(null);
      return true;
    } catch (e) {
      debugPrint('Push could not start: $e');
      return false;
    }
  }();

  /// Listen for taps and pushes from the start (a tap may be what opened the app).
  Future<void> start() async {
    if (configured) await _init();
  }

  @override
  Future<String?> requestToken() async {
    if (!await _init()) return null;
    final m = FirebaseMessaging.instance;
    final s = await m.requestPermission(alert: true, badge: true, sound: true);
    if (s.authorizationStatus != AuthorizationStatus.authorized && s.authorizationStatus != AuthorizationStatus.provisional) return null;
    if (_ios && await m.getAPNSToken() == null) {
      // The Apple token can take a moment after permission is given.
      await Future<void>.delayed(const Duration(seconds: 2));
      if (await m.getAPNSToken() == null) return null;
    }
    // ignore: deprecated_member_use
    return m.getToken();
  }

  @override
  Future<void> deleteToken() async {
    // ignore: deprecated_member_use
    if (await _init()) await FirebaseMessaging.instance.deleteToken();
  }

  @override
  Stream<String> get tokenRefresh => _refresh.stream;
  @override
  Stream<void> get opened => _opened.stream;
  @override
  Stream<String> get foreground => _foreground.stream;
}

/// Why turning phone notifications on did not work.
enum PushProblem { unavailable, notAllowed, failed }

/// Phone notifications for the signed-in account on this phone.
class Push extends ChangeNotifier {
  Push._();
  static final instance = Push._();

  PushClient client = FirebasePushClient();
  static const _storage = FlutterSecureStorage();

  Api? _api;
  String? _userId;
  String? _token;
  bool on = false;
  bool? serverAvailable;
  final List<StreamSubscription<dynamic>> _subs = [];

  /// A push was tapped: the app opens Notices.
  final opened = StreamController<void>.broadcast();

  /// A push arrived while the app is open: the bell checks for new notices.
  final arrived = ValueNotifier<int>(0);
  final arrivedTitle = StreamController<String>.broadcast();

  String _key(String userId) => 'lisan_push_$userId';

  bool get configured => client.configured;

  /// After sign-in (and at start): listen for pushes and register again if this account had them on.
  Future<void> signedIn(Api api, String userId) async {
    _api = api;
    _userId = userId;
    for (final s in _subs) {
      unawaited(s.cancel());
    }
    _subs
      ..clear()
      ..add(client.opened.listen((_) => opened.add(null)))
      ..add(client.foreground.listen((t) {
        arrived.value++;
        arrivedTitle.add(t);
      }))
      ..add(client.tokenRefresh.listen((t) => _register(t)));
    Lang.instance.removeListener(_onLanguage);
    Lang.instance.addListener(_onLanguage);
    try {
      on = await _storage.read(key: _key(userId)) == '1';
    } catch (_) {
      on = false;
    }
    notifyListeners();
    if (on && configured) {
      // No question is shown again: the phone remembers the earlier answer.
      final t = await client.requestToken();
      if (t == null) {
        await _setOn(false);
      } else {
        await _register(t);
      }
    }
  }

  void _onLanguage() {
    if (on && _token != null) _register(_token!);
  }

  Future<bool> _register(String token) async {
    _token = token;
    try {
      await _api?.post('/push/devices', {'token': token, 'platform': client.platform, 'lang': Lang.instance.code});
      return true;
    } catch (_) {
      return false;
    }
  }

  Future<void> _setOn(bool v) async {
    on = v;
    if (_userId != null) {
      try {
        await _storage.write(key: _key(_userId!), value: v ? '1' : '0');
      } catch (_) {}
    }
    notifyListeners();
  }

  /// Asks the server whether phone notifications are set up there.
  Future<void> checkServer() async {
    try {
      final r = await _api?.get('/push/status');
      serverAvailable = r?['available'] == true;
    } catch (_) {
      serverAvailable = null; // offline: unknown
    }
    notifyListeners();
  }

  /// Turn phone notifications on for this phone. Returns null when it worked.
  Future<PushProblem?> enable() async {
    if (!configured || serverAvailable == false) return PushProblem.unavailable;
    final t = await client.requestToken();
    if (t == null) return PushProblem.notAllowed;
    if (!await _register(t)) return PushProblem.failed;
    await _setOn(true);
    return null;
  }

  Future<void> disable() async {
    await _unregister();
    await _setOn(false);
  }

  Future<void> _unregister() async {
    final t = _token;
    _token = null;
    if (t != null) {
      try {
        await _api?.post('/push/devices/remove', {'token': t});
      } catch (_) {}
    }
    try {
      if (configured) await client.deleteToken();
    } catch (_) {}
  }

  /// Before signing out: this phone stops getting this account's pushes. The choice stays for the next sign-in.
  Future<void> signingOut() async {
    if (on) await _unregister();
    on = false;
    _userId = null;
    notifyListeners();
  }
}
