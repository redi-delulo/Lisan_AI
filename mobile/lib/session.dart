import 'package:flutter/foundation.dart';

import 'api.dart';
import 'i18n.dart';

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
      user = await api.me();
    } catch (_) {
      user = null;
    }
    loading = false;
    _followLanguage();
    notifyListeners();
  }

  Future<void> login(String login, String password) async {
    user = await api.login(login, password);
    _followLanguage();
    notifyListeners();
  }

  Future<void> signup(Map<String, dynamic> body) async {
    user = await api.signup(body);
    _followLanguage();
    notifyListeners();
  }

  Future<void> refresh() async {
    user = await api.me();
    notifyListeners();
  }

  Future<void> logout() async {
    await api.logout();
    user = null;
    notifyListeners();
  }

  bool can(String permission) => ((user?['permissions'] as List?) ?? const []).contains(permission);
  String get name => (user?['profile']?['full_name'] as String?) ?? '';
  String get firstName => name.split(' ').first;
}
