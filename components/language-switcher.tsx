"use client"

import { Globe } from "lucide-react"

import { useI18n } from "@/components/i18n-provider"
import { isLocale, LOCALES } from "@/lib/i18n"
import { cn } from "@/lib/utils"

/** Small select that changes the interface language. */
export function LanguageSwitcher({ light = false, compact = false, className }: { light?: boolean; compact?: boolean; className?: string }) {
  const { locale, setLocale, t } = useI18n()
  if (compact) {
    // Phones: a globe button; the real (invisible) select on top keeps the native picker and screen-reader support.
    return (
      <label className={cn("relative grid h-11 w-11 place-items-center rounded-full", light ? "text-white hover:bg-white/10" : "text-[var(--navy)]", className)} title={t("Language")}>
        <Globe aria-hidden className="h-6 w-6" />
        <span className="sr-only">{t("Language")}</span>
        <select value={locale} onChange={(e) => { if (isLocale(e.target.value)) setLocale(e.target.value) }} className="absolute inset-0 h-full w-full cursor-pointer opacity-0">
          {LOCALES.map(([k, label]) => <option key={k} value={k} lang={k}>{label}</option>)}
        </select>
      </label>
    )
  }
  return (
    <label className={cn("relative inline-flex items-center", className)}>
      <span className="sr-only">{t("Language")}</span>
      <Globe aria-hidden className={cn("pointer-events-none absolute start-2 h-4 w-4", light ? "text-white/80" : "text-[var(--navy)]")} />
      <select
        value={locale}
        onChange={(e) => { if (isLocale(e.target.value)) setLocale(e.target.value) }}
        className={cn("h-9 appearance-none rounded-full border ps-7 pe-3 text-sm font-bold", light ? "border-white/30 bg-transparent text-white [&>option]:text-[var(--navy)]" : "border-[var(--border)] bg-white text-[var(--navy)]")}
      >
        {LOCALES.map(([k, label]) => <option key={k} value={k} lang={k}>{label}</option>)}
      </select>
    </label>
  )
}
