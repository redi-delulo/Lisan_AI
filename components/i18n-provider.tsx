"use client"

/** Interface language (English, Amharic, Arabic). Chosen with the language switcher, remembered in a cookie;
 * without a choice, a signed-in user's "I speak" language is used. Arabic switches the page to right-to-left. */
import { createContext, ReactNode, useCallback, useContext, useEffect, useState } from "react"

import { useAuth } from "@/components/auth-provider"
import { Dict, dirOf, isLocale, Locale, LOCALE_COOKIE, translateWith } from "@/lib/i18n"

type Ctx = { locale: Locale; setLocale: (l: Locale) => void; t: (text: string, vars?: Record<string, string | number>) => string }
const I18nContext = createContext<Ctx>({ locale: "en", setLocale: () => {}, t: (s, v) => translateWith({}, s, v) })

function apply(l: Locale) {
  document.documentElement.lang = l
  document.documentElement.dir = dirOf(l)
}

/** `dict` is the dictionary for `initial`, sent by the server. Other languages load only when someone switches. */
export function I18nProvider({ initial, dict: initialDict, chosen, children }: { initial: Locale; dict: Dict; chosen: boolean; children: ReactNode }) {
  const { user } = useAuth()
  const [{ locale, dict }, setState] = useState<{ locale: Locale; dict: Dict }>({ locale: initial, dict: initialDict })
  const [explicit, setExplicit] = useState(chosen)

  const switchTo = useCallback((l: Locale) => {
    void import("@/lib/i18n-dicts").then((m) => {
      setState({ locale: l, dict: m.dictFor(l) })
      apply(l)
    })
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
