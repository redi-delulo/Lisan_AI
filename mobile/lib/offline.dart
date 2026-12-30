import 'dart:convert';
import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:path_provider/path_provider.dart';

/// Learning content saved on the phone, so lessons, word cards and reports still open without internet.
///
/// - Every successful answer for a learning page (see [cacheable]) is kept as a saved copy. When the
///   phone is offline, the app shows the saved copy instead of an error.
/// - Chapters the learner taps "Save for offline" on are pinned: they are kept even when the store is
///   tidied. Other saved copies are kept up to [maxUnpinned] (the oldest go first).
/// - Days studied offline wait in an outbox and are sent when the phone is back online, so they count
///   for the learning streak.
/// - Everything is removed when someone signs out, or when another person signs in on this phone.
///
/// Files live in the app's private documents folder. On the web build (used only for testing) the
/// store keeps things in memory.
class OfflineStore extends ChangeNotifier {
  OfflineStore._();
  static OfflineStore instance = OfflineStore._();

  /// Where files go. Tests set a temporary folder.
  @visibleForTesting
  static Future<Directory?> Function() folder = () async => kIsWeb ? null : getApplicationDocumentsDirectory();

  static const maxUnpinned = 150;

  /// The app could not reach the server on its last try (shows the offline banner).
  final ValueNotifier<bool> offline = ValueNotifier(false);

  final Map<String, Map<String, dynamic>> _memory = {};
  Map<String, dynamic> _index = {'owner': null, 'entries': <String, dynamic>{}, 'outbox': <String, dynamic>{'days': <String>[]}};
  bool _loaded = false;

  /// Pages whose answers are learning content worth keeping (never payments, tutors' private data or admin).
  static bool cacheable(String path) {
    final p = path.split('?').first;
    return p == '/auth/me' ||
        p == '/school/grades' ||
        RegExp(r'^/school/grades/\d+/subjects$').hasMatch(p) ||
        RegExp(r'^/school/textbooks/[\w-]+$').hasMatch(p) ||
        RegExp(r'^/school/chapters/[\w-]+$').hasMatch(p) ||
        p == '/siltigna/guide' ||
        p == '/siltigna/flashcards' ||
        p == '/siltigna/proverbs' ||
        p == '/siltigna/status' ||
        p == '/reports/me' ||
        p == '/achievements/me' ||
        p == '/membership/me' ||
        p == '/competitions';
  }

  Future<File?> _file(String name) async {
    final dir = await folder();
    if (dir == null) return null;
    final d = Directory('${dir.path}/lisan_offline');
    if (!d.existsSync()) d.createSync(recursive: true);
    return File('${d.path}/$name');
  }

  static String _name(String key) => '${base64Url.encode(utf8.encode(key)).replaceAll('=', '')}.json';

  Future<void> _load() async {
    if (_loaded) return;
    _loaded = true;
    try {
      final f = await _file('index.json');
      if (f != null && f.existsSync()) _index = (jsonDecode(f.readAsStringSync()) as Map).cast<String, dynamic>();
    } catch (_) {
      // A damaged index starts empty; the saved files are simply refreshed when online.
    }
    _index['entries'] ??= <String, dynamic>{};
    _index['outbox'] ??= <String, dynamic>{'days': <String>[]};
  }

  Future<void> _saveIndex() async {
    try {
      final f = await _file('index.json');
      f?.writeAsStringSync(jsonEncode(_index));
    } catch (_) {}
  }

  Map<String, dynamic> get _entries => (_index['entries'] as Map).cast<String, dynamic>();

  /// The person whose copies these are. A different person signing in clears everything first.
  Future<void> setOwner(String? userId) async {
    await _load();
    if (userId != null && _index['owner'] != null && _index['owner'] != userId) await clear();
    _index['owner'] = userId;
    await _saveIndex();
  }

  Future<void> put(String key, dynamic data, {String? title}) async {
    await _load();
    final now = DateTime.now().toUtc().toIso8601String();
    final old = _entries[key] as Map?;
    _entries[key] = {'saved_at': now, 'pinned': old?['pinned'] == true, 'title': title ?? old?['title']};
    final payload = {'data': data};
    try {
      final f = await _file(_name(key));
      if (f == null) {
        _memory[key] = payload;
      } else {
        f.writeAsStringSync(jsonEncode(payload));
      }
    } catch (_) {}
    await _tidy();
    await _saveIndex();
    notifyListeners();
  }

  /// The saved copy and when it was saved, or null.
  Future<({dynamic data, DateTime savedAt})?> get(String key) async {
    await _load();
    final e = _entries[key] as Map?;
    if (e == null) return null;
    try {
      final f = await _file(_name(key));
      final payload = f == null ? _memory[key] : (f.existsSync() ? jsonDecode(f.readAsStringSync()) as Map : null);
      if (payload == null) return null;
      return (data: payload['data'], savedAt: DateTime.parse(e['saved_at'] as String).toLocal());
    } catch (_) {
      return null;
    }
  }

  Future<bool> isPinned(String key) async {
    await _load();
    return (_entries[key] as Map?)?['pinned'] == true;
  }

  Future<void> setPinned(String key, bool pinned, {String? title}) async {
    await _load();
    final e = (_entries[key] as Map?)?.cast<String, dynamic>();
    if (e == null) return;
    e['pinned'] = pinned;
    if (title != null) e['title'] = title;
    _entries[key] = e;
    await _saveIndex();
    notifyListeners();
  }

  /// Forget one saved item (for example a practice set whose answers were sent).
  Future<void> remove(String key) async {
    await _load();
    _entries.remove(key);
    _memory.remove(key);
    try {
      final f = await _file(_name(key));
      if (f != null && f.existsSync()) f.deleteSync();
    } catch (_) {}
    await _saveIndex();
    notifyListeners();
  }

  /// Pinned items, newest first: (key, title, savedAt).
  Future<List<({String key, String title, DateTime savedAt})>> pinned() async {
    await _load();
    final out = <({String key, String title, DateTime savedAt})>[];
    _entries.forEach((k, v) {
      final m = v as Map;
      if (m['pinned'] == true) out.add((key: k, title: (m['title'] as String?) ?? k, savedAt: DateTime.parse(m['saved_at'] as String).toLocal()));
    });
    out.sort((a, b) => b.savedAt.compareTo(a.savedAt));
    return out;
  }

  Future<void> _tidy() async {
    final unpinned = _entries.entries.where((e) => (e.value as Map)['pinned'] != true && e.key != '/auth/me').toList()
      ..sort((a, b) => ((a.value as Map)['saved_at'] as String).compareTo((b.value as Map)['saved_at'] as String));
    for (final e in unpinned.take((unpinned.length - maxUnpinned).clamp(0, unpinned.length))) {
      _entries.remove(e.key);
      _memory.remove(e.key);
      try {
        final f = await _file(_name(e.key));
        if (f != null && f.existsSync()) f.deleteSync();
      } catch (_) {}
    }
  }

  // --- Outbox: days studied while offline ---

  /// Record that the learner studied today without internet (local date, once per day).
  Future<void> studiedOfflineToday() async {
    await _load();
    final d = DateTime.now();
    final day = '${d.year.toString().padLeft(4, '0')}-${d.month.toString().padLeft(2, '0')}-${d.day.toString().padLeft(2, '0')}';
    final days = ((_index['outbox'] as Map)['days'] as List).cast<String>().toList();
    if (!days.contains(day)) {
      days.add(day);
      if (days.length > 31) days.removeRange(0, days.length - 31); // the server accepts only recent days
      (_index['outbox'] as Map)['days'] = days;
      await _saveIndex();
    }
  }

  Future<List<String>> pendingDays() async {
    await _load();
    return ((_index['outbox'] as Map)['days'] as List).cast<String>().toList();
  }

  Future<void> clearDays(List<String> sent) async {
    await _load();
    final days = ((_index['outbox'] as Map)['days'] as List).cast<String>().where((d) => !sent.contains(d)).toList();
    (_index['outbox'] as Map)['days'] = days;
    await _saveIndex();
  }

  /// Remove every saved copy and the outbox (sign-out, or another person signs in).
  Future<void> clear() async {
    await _load();
    for (final key in _entries.keys.toList()) {
      try {
        final f = await _file(_name(key));
        if (f != null && f.existsSync()) f.deleteSync();
      } catch (_) {}
    }
    _memory.clear();
    _index = {'owner': null, 'entries': <String, dynamic>{}, 'outbox': <String, dynamic>{'days': <String>[]}};
    await _saveIndex();
    offline.value = false;
    notifyListeners();
  }

  @visibleForTesting
  void resetForTest() {
    _loaded = false;
    _memory.clear();
    _index = {'owner': null, 'entries': <String, dynamic>{}, 'outbox': <String, dynamic>{'days': <String>[]}};
    offline.value = false;
  }
}
