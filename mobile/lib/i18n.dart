import 'package:flutter/foundation.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';

import 'i18n_data.dart';

/// App interface language: English, Amharic or Arabic (right to left).
///
/// The English text is the key. Translations come from the website's dictionaries
/// (one source for both), exported into i18n_data.dart by `node scripts/export-i18n-dart.mjs`.
/// A missing translation shows the English text.
class Lang extends ChangeNotifier {
  Lang._();
  static final instance = Lang._();
  static const supported = ['en', 'am', 'ar'];
  static const names = {'en': 'English', 'am': 'አማርኛ', 'ar': 'العربية'};
  static const _key = 'lisan_lang';

  String code = 'en';

  /// True once the person picked a language on this phone; until then the app follows the
  /// "I speak" language of their account.
  bool chosen = false;

  bool get rtl => code == 'ar';

  Future<void> load({FlutterSecureStorage storage = const FlutterSecureStorage()}) async {
    try {
      final v = await storage.read(key: _key);
      if (v != null && supported.contains(v)) {
        code = v;
        chosen = true;
      }
    } catch (_) {
      // No stored choice: stay in English.
    }
  }

  Future<void> choose(String next, {FlutterSecureStorage storage = const FlutterSecureStorage()}) async {
    if (!supported.contains(next)) return;
    code = next;
    chosen = true;
    notifyListeners();
    try {
      await storage.write(key: _key, value: next);
    } catch (_) {}
  }

  /// Use the account's language when nothing was chosen on this phone.
  void follow(String? preferred) {
    if (chosen || preferred == null || !supported.contains(preferred) || preferred == code) return;
    code = preferred;
    notifyListeners();
  }

  @visibleForTesting
  void reset() {
    code = 'en';
    chosen = false;
  }
}

/// Translate an English text. `{name}` parts are filled from [vars].
String tr(String en, [Map<String, Object?> vars = const {}]) {
  final code = Lang.instance.code;
  var out = code == 'en' ? en : (i18nData[code]?[en] ?? en);
  vars.forEach((k, v) => out = out.replaceAll('{$k}', '$v'));
  return out;
}
