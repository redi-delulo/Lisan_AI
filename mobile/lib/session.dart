import 'dart:async';

import 'package:flutter/foundation.dart';

import 'api.dart';
import 'i18n.dart';
import 'offline.dart';
import 'push.dart';
import 'screens/placement_duels.dart';

/// Signed-in user and API access for the whole app.
class Session extends ChangeNotifier {
  Session(this.api);
  final Api api;
  Map<String, dynamic>? user;
  bool loading = true;

  /// Without a language chosen on this phone, the app follows the account's "I speak" language.
  void _followLanguage() => Lang.instance.follow(user?['profile']?['preferred_language'] as String?);

  Future<void> start() async {
    await api.loadToken();
    try {
      user = await api.me(); // without internet this is the saved copy, so the learner stays signed in
    } catch (_) {
      user = null;
    }
    loading = false;
    _followLanguage();
    await _afterSignIn();
    notifyListeners();
    OfflineStore.instance.offline.addListener(_onConnectionChange);
  }

  Future<void> _afterSignIn() async {
    if (user == null) return;
    await OfflineStore.instance.setOwner(user!['id'] as String?);
    await syncOffline();
    final id = user!['id'] as String?;
    if (id != null) unawaited(Push.instance.signedIn(api, id));
  }

  void _onConnectionChange() {
    if (!OfflineStore.instance.offline.value) syncOffline();
  }

  bool _syncing = false;

  /// Send days studied offline, so they count for the streak. Kept for later if the phone is still offline.
  Future<void> syncOffline() async {
    if (_syncing || user == null) return;
    try {
      await sendReadyPracticePacks(api); // practice sets answered offline
    } catch (_) {}
    final days = await OfflineStore.instance.pendingDays();
    if (days.isEmpty) return;
    _syncing = true;
    try {
      await api.post('/activity/offline-days', {'days': days});
      await OfflineStore.instance.clearDays(days);
    } on ApiError catch (e) {
      // Offline, busy or signed out: try again next time. A plain "no" (bad dates) will not change: drop them.
      if (e.status >= 400 && e.status < 500 && e.status != 401 && e.status != 429) await OfflineStore.instance.clearDays(days);
    } catch (_) {
      // Try again next time.
    } finally {
      _syncing = false;
    }
  }

  Future<void> login(String login, String password) async {
    user = await api.login(login, password);
    _followLanguage();
    await _afterSignIn();
    notifyListeners();
  }

  Future<void> signup(Map<String, dynamic> body) async {
    user = await api.signup(body);
    _followLanguage();
    await _afterSignIn();
    notifyListeners();
  }

  Future<void> refresh() async {
    user = await api.me();
    notifyListeners();
  }

  Future<void> logout() async {
    await Push.instance.signingOut();
    await api.logout();
    await OfflineStore.instance.clear(); // saved lessons and reports are private: remove them on sign-out
    user = null;
    notifyListeners();
  }

  bool can(String permission) => ((user?['permissions'] as List?) ?? const []).contains(permission);
  String get name => (user?['profile']?['full_name'] as String?) ?? '';
  /// Data saver (Profile): camera off at the start of lessons, others' cameras in low quality, no video preloading.
  bool get dataSaver => user?['profile']?['data_saver'] == true;
  bool get highContrast => user?['profile']?['high_contrast'] == true;
  bool get easyReading => user?['profile']?['easy_reading'] == true;
  bool get reduceMotion => user?['profile']?['reduce_motion'] == true;
  String get firstName => name.split(' ').first;
}
