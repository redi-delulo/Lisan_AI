"use client"

/** Profile card: choose the Amharic/Siltigna font, the Arabic font, the text size, high contrast, easy reading and less motion, with a live preview. */
import { useEffect, useState } from "react"
import { Type } from "lucide-react"

import { useAuth } from "@/components/auth-provider"
import { useT } from "@/components/i18n-provider"
import { Card, ErrorState, SuccessState } from "@/components/shell"
import { api, ApiError } from "@/lib/api"
import { applyReadingPrefs, ARABIC_FONTS, loadAllReadingFonts, ETHIOPIC_FONTS, ReadingPrefs, TEXT_SIZES } from "@/lib/reading-prefs"
import { cn } from "@/lib/utils"

const ETHIOPIC_SAMPLE = "ሰላም! ዛሬ አዲስ ቃል እንማራለን። ሀ ሁ ሂ ሃ ሄ ህ ሆ"
const ARABIC_SAMPLE = "مرحبًا! أنا أتعلم اللغة العربية كل يوم."

export function ReadingPrefsCard() {
  const { user, setUser } = useAuth()
  const t = useT()
  useEffect(() => { loadAllReadingFonts() }, []) // each choice shows a preview in its own font
  const [prefs, setPrefs] = useState<ReadingPrefs>({
    ethiopic_font: user?.profile.ethiopic_font ?? "sans",
    arabic_font: user?.profile.arabic_font ?? "sans",
    text_size: user?.profile.text_size ?? "normal",
    high_contrast: !!user?.profile.high_contrast,
    easy_reading: !!user?.profile.easy_reading,
    reduce_motion: !!user?.profile.reduce_motion,
  })
  const [msg, setMsg] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  if (!user) return null

  async function choose(next: Partial<ReadingPrefs>) {
    const updated = { ...prefs, ...next }
    setPrefs(updated)
    applyReadingPrefs(updated) // preview immediately
    setMsg(null)
    setError(null)
    try {
      setUser(await api.updateProfile(next))
      setMsg("Saved. Your choice applies on all your devices.")
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not save. Your choice still applies on this device.")
    }
  }

  const option = (on: boolean) => cn("w-full rounded-xl border p-3 text-start", on ? "border-[var(--orange)] bg-[var(--warning-bg)]" : "border-[var(--border)] bg-white")

  return (
    <Card className="space-y-4">
      <h2 className="flex items-center gap-2 text-lg font-black text-[var(--navy)]"><Type className="h-5 w-5 text-[var(--orange)]" /> {t("Reading: fonts, text size and contrast")}</h2>
      {msg && <SuccessState message={msg} />}
      {error && <ErrorState message={error} />}

      <fieldset className="space-y-2">
        <legend className="mb-1 text-sm font-black text-[var(--navy)]">{t("Amharic and Siltigna font")}</legend>
        <div className="grid gap-2 sm:grid-cols-2">
          {ETHIOPIC_FONTS.map((f) => (
            <button key={f.value} type="button" aria-pressed={prefs.ethiopic_font === f.value} onClick={() => void choose({ ethiopic_font: f.value })} className={option(prefs.ethiopic_font === f.value)}>
              <span className="block text-sm font-bold text-[var(--navy)]">{f.label}</span>
              <span className="block text-xs font-semibold text-[var(--text-secondary)]">{t(f.note)}</span>
              <span lang="am" data-font-preview={f.value} className="mt-1 block text-lg text-[var(--navy)]" style={{ fontFamily: previewFamily(f.value) }}>ሰላም፣ እንኳን ደህና መጡ</span>
            </button>
          ))}
        </div>
      </fieldset>

      <fieldset className="space-y-2">
        <legend className="mb-1 text-sm font-black text-[var(--navy)]">{t("Arabic font")}</legend>
        <div className="grid gap-2 sm:grid-cols-2">
          {ARABIC_FONTS.map((f) => (
            <button key={f.value} type="button" aria-pressed={prefs.arabic_font === f.value} onClick={() => void choose({ arabic_font: f.value })} className={option(prefs.arabic_font === f.value)}>
              <span className="block text-sm font-bold text-[var(--navy)]">{f.label}</span>
              <span className="block text-xs font-semibold text-[var(--text-secondary)]">{t(f.note)}</span>
              <span lang="ar" dir="rtl" className="mt-1 block text-xl text-[var(--navy)]" style={{ fontFamily: f.value === "naskh" ? '"Noto Naskh Arabic Variable", serif' : '"Noto Sans Arabic Variable", sans-serif' }}>بسم الله، مرحبًا</span>
            </button>
          ))}
        </div>
      </fieldset>

      <fieldset>
        <legend className="mb-1 text-sm font-black text-[var(--navy)]">{t("Text size")}</legend>
        <div className="flex flex-wrap gap-2">
          {TEXT_SIZES.map((z) => (
            <button key={z.value} type="button" aria-pressed={prefs.text_size === z.value} onClick={() => void choose({ text_size: z.value })} className={cn("rounded-xl border px-4 py-2 font-bold", prefs.text_size === z.value ? "border-[var(--orange-text)] bg-[var(--orange-text)] text-white" : "border-[var(--border)] bg-white text-[var(--navy)]")}>{t(z.label)}</button>
          ))}
        </div>
      </fieldset>

      <fieldset className="space-y-2">
        <legend className="mb-1 text-sm font-black text-[var(--navy)]">{t("Easier to see and read")}</legend>
        {([
          ["high_contrast", "High contrast", "Darker text and borders, and clear outlines around the item you are on."],
          ["easy_reading", "Easy reading", "More space between lines, words and letters."],
          ["reduce_motion", "Less motion", "Stops moving effects and animations."],
        ] as const).map(([key, label, note]) => (
          <label key={key} className="flex cursor-pointer items-start gap-3 rounded-xl border border-[var(--border)] bg-white p-3">
            <input type="checkbox" data-testid={`pref-${key}`} className="mt-1 h-5 w-5 accent-[var(--orange-text)]" checked={prefs[key]} onChange={(e) => void choose({ [key]: e.target.checked })} />
            <span>
              <span className="block text-sm font-bold text-[var(--navy)]">{t(label)}</span>
              <span className="block text-xs font-semibold text-[var(--text-secondary)]">{t(note)}</span>
            </span>
          </label>
        ))}
      </fieldset>

      <div className="space-y-2 rounded-xl bg-[var(--soft-blue)] p-4">
        <p className="text-xs font-black uppercase text-[var(--text-secondary)]">{t("Preview")}</p>
        <p lang="am" className="font-ethiopic text-lg font-normal text-[var(--navy)]">{ETHIOPIC_SAMPLE}</p>
        <p lang="am" className="font-ethiopic text-lg font-bold text-[var(--navy)]">ደማቅ ጽሑፍ — ስልጥኛ</p>
        <p lang="ar" dir="rtl" className="font-arabic text-xl text-[var(--navy)]">{ARABIC_SAMPLE}</p>
        <p className="text-base text-[var(--navy)]">{t("English text stays in Inter.")}</p>
      </div>
    </Card>
  )
}

function previewFamily(v: string): string {
  switch (v) {
    case "serif": return '"Noto Serif Ethiopic Variable", serif'
    case "abyssinica": return '"Abyssinica SIL", serif'
    case "menbere": return '"Menbere", sans-serif'
    default: return '"Noto Sans Ethiopic Variable", sans-serif'
  }
}
