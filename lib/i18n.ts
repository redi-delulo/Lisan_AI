/**
 * Interface translations. English text is the key; a missing translation falls back to English, so a screen
 * that is not translated yet still works. Amharic and Arabic were written for Lisan and must be checked by
 * native speakers before launch (see docs/TRANSLATIONS.md). Arabic pages are laid out right-to-left.
 *
 * This file is small on purpose: the dictionaries live in lib/i18n-dicts.ts. The server sends a page only the
 * dictionary for its language (English needs none), so phones do not download all three.
 */
export type Locale = "en" | "am" | "ar"
export const LOCALES: Array<[Locale, string]> = [["en", "English"], ["am", "አማርኛ"], ["ar", "العربية"]]
export const LOCALE_COOKIE = "lisan_lang"
export const isLocale = (v: unknown): v is Locale => v === "en" || v === "am" || v === "ar"
export const dirOf = (l: Locale) => (l === "ar" ? "rtl" : "ltr")

export type Dict = Record<string, string>

/** Look up an English text in a dictionary and fill in {name} parts. */
export function translateWith(dict: Dict, text: string, vars?: Record<string, string | number>): string {
  let out = dict[text] ?? text
  if (vars) for (const [k, v] of Object.entries(vars)) out = out.split(`{${k}}`).join(String(v))
  return out
}
