"use client"

/** Interface language (English, Amharic, Arabic). Chosen with the language switcher, remembered in a cookie;
 * without a choice, a signed-in user's "I speak" language is used. Arabic switches the page to right-to-left. */
import { createContext, ReactNode, use, useCallback, useContext, useEffect, useState } from "react"

import { useAuth } from "@/components/auth-provider"
import { Dict, dirOf, isLocale, Locale, LOCALE_COOKIE, translateWith } from "@/lib/i18n"
import { DICT_FILES } from "@/lib/i18n-files"

/** The dictionary for a language. In the browser it is a file the browser keeps (public/i18n, made by
 * scripts/export-i18n-web.mjs), so later visits don't download it again; on the server it is read directly. */
const loading = new Map<Locale, Promise<Dict>>()
function loadDict(l: Locale): Promise<Dict> {
  let p = loading.get(l)
  if (!p) {
    p = typeof window === "undefined"
      ? import("@/lib/i18n-dicts").then((m) => m.dictFor(l))
      : fetch(DICT_FILES[l]).then((r) => { if (!r.ok) throw new Error(`dictionary ${r.status}`); return r.json() as Promise<Dict> })
    p.catch(() => loading.delete(l)) // a failed download is tried again next time
    loading.set(l, p)
  }
  return p
}

type Ctx = { locale: Locale; setLocale: (l: Locale) => void; t: (text: string, vars?: Record<string, string | number>) => string }
const I18nContext = createContext<Ctx>({ locale: "en", setLocale: () => {}, t: (s, v) => translateWith({}, s, v) })

function apply(l: Locale) {
  document.documentElement.lang = l
  document.documentElement.dir = dirOf(l)
}

/** The page starts in `initial`; its dictionary loads with the page (preloaded by app/layout.tsx). */
export function I18nProvider({ initial, chosen, children }: { initial: Locale; chosen: boolean; children: ReactNode }) {
  const { user } = useAuth()
  // English needs no dictionary. For Amharic and Arabic the page waits for it before it becomes interactive,
  // keeping the server's translated page on screen meanwhile (no flash of English).
  const initialDict = initial === "en" ? {} : use(loadDict(initial))
  const [{ locale, dict }, setState] = useState<{ locale: Locale; dict: Dict }>({ locale: initial, dict: initialDict })
  const [explicit, setExplicit] = useState(chosen)

  const switchTo = useCallback((l: Locale) => {
    void (l === "en" ? Promise.resolve({}) : loadDict(l)).then((d) => {
      setState({ locale: l, dict: d })
      apply(l)
    }).catch(() => {})
  }, [])

  const setLocale = useCallback((l: Locale) => {
    document.cookie = `${LOCALE_COOKIE}=${l}; path=/; max-age=31536000; samesite=lax`
    setExplicit(true)
    switchTo(l)
  }, [switchTo])

  // No choice made yet: follow the language the person said they speak.
  useEffect(() => {
    const pref = user?.profile.preferred_language
    if (!explicit && isLocale(pref) && pref !== locale) switchTo(pref)
  }, [user, explicit, locale, switchTo])

  const t = useCallback((text: string, vars?: Record<string, string | number>) => translateWith(dict, text, vars), [dict])
  return <I18nContext.Provider value={{ locale, setLocale, t }}>{children}</I18nContext.Provider>
}

export const useI18n = () => useContext(I18nContext)
export const useT = () => useContext(I18nContext).t
