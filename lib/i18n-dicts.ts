/** All interface dictionaries. Import this only on the server, or lazily on the client when the language changes. */
import { Dict, Locale, translateWith } from "./i18n"
import { am, ar } from "./i18n-stage1"
import { am2, ar2 } from "./i18n-stage2"
import { am3, ar3 } from "./i18n-stage3"
import { am4, ar4 } from "./i18n-stage4"
import { am5, ar5 } from "./i18n-stage5"
import { am6, ar6 } from "./i18n-stage6"
import { am7, ar7 } from "./i18n-stage7"
import { am8, ar8 } from "./i18n-stage8"
import { am9, ar9 } from "./i18n-stage9"
import { am10, ar10 } from "./i18n-stage10"
import { am11, ar11 } from "./i18n-stage11"

const DICTS: Record<Locale, Dict> = { en: {}, am: { ...am, ...am2, ...am3, ...am4, ...am5, ...am6, ...am7, ...am8, ...am9, ...am10, ...am11 }, ar: { ...ar, ...ar2, ...ar3, ...ar4, ...ar5, ...ar6, ...ar7, ...ar8, ...ar9, ...ar10, ...ar11 } }

export const dictFor = (l: Locale): Dict => DICTS[l]

export function translate(locale: Locale, text: string, vars?: Record<string, string | number>): string {
  return translateWith(DICTS[locale], text, vars)
}

/** For tests and the coverage report: which English keys a locale is missing. */
export function missingKeys(locale: Locale): string[] {
  return [...new Set([...Object.keys(DICTS.am), ...Object.keys(DICTS.ar)])].filter((k) => !(k in DICTS[locale]))
}
