"use client"

/** Interface language (English, Amharic, Arabic). Chosen with the language switcher, remembered in a cookie;
 * without a choice, a signed-in user's "I speak" language is used. Arabic switches the page to right-to-left. */
import { createContext, ReactNode, useCallback, useContext, useEffect, useState } from "react"

import { useAuth } from "@/components/auth-provider"
import { dirOf, isLocale, Locale, LOCALE_COOKIE, translate } from "@/lib/i18n"

type Ctx = { locale: Locale; setLocale: (l: Locale) => void; t: (text: string, vars?: Record<string, string | number>) => string }
const I18nContext = createContext<Ctx>({ locale: "en", setLocale: () => {}, t: (s, v) => translate("en", s, v) })

function apply(l: Locale) {
  document.documentElement.lang = l
  document.documentElement.dir = dirOf(l)
}

export function I18nProvider({ initial, chosen, children }: { initial: Locale; chosen: boolean; children: ReactNode }) {
  const { user } = useAuth()
  const [locale, setState] = useState<Locale>(initial)
  const [explicit, setExplicit] = useState(chosen)

  const setLocale = useCallback((l: Locale) => {
    document.cookie = `${LOCALE_COOKIE}=${l}; path=/; max-age=31536000; samesite=lax`
    setExplicit(true)
    setState(l)
    apply(l)
  }, [])

  // No choice made yet: follow the language the person said they speak.
  useEffect(() => {
    const pref = user?.profile.preferred_language
    if (!explicit && isLocale(pref) && pref !== locale) {
      setState(pref)
      apply(pref)
    }
  }, [user, explicit, locale])

  const t = useCallback((text: string, vars?: Record<string, string | number>) => translate(locale, text, vars), [locale])
  return <I18nContext.Provider value={{ locale, setLocale, t }}>{children}</I18nContext.Provider>
}

export const useI18n = () => useContext(I18nContext)
export const useT = () => useContext(I18nContext).t
