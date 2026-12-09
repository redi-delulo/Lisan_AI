import 'package:flutter/foundation.dart';

import 'api.dart';

/// Signed-in user and API access for the whole app.
class Session extends ChangeNotifier {
  Session(this.api);
  final Api api;
  Map<String, dynamic>? user;
  bool loading = true;

  Future<void> start() async {
    await api.loadToken();
    try {
      user = await api.me();
    } catch (_) {
      user = null;
    }
    loading = false;
    notifyListeners();
  }

  Future<void> login(String login, String password) async {
    user = await api.login(login, password);
    notifyListeners();
  }

  Future<void> signup(Map<String, dynamic> body) async {
    user = await api.signup(body);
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
