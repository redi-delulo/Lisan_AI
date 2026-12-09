/**
 * Reading preferences (Ethiopic font style, Arabic font style, text size).
 * Saved in the profile for signed-in users and in this browser for everyone,
 * then applied as data attributes on <html> that switch CSS font variables.
 */
import type { ArabicFont, EthiopicFont, TextSize } from "@/lib/api"

export interface ReadingPrefs {
  ethiopic_font: EthiopicFont
  arabic_font: ArabicFont
  text_size: TextSize
}

export const DEFAULT_PREFS: ReadingPrefs = { ethiopic_font: "sans", arabic_font: "sans", text_size: "normal" }
const KEY = "lisan-reading-prefs"

export const ETHIOPIC_FONTS: Array<{ value: EthiopicFont; label: string; note: string }> = [
  { value: "sans", label: "Noto Sans Ethiopic", note: "Clear and modern (default)" },
  { value: "serif", label: "Noto Serif Ethiopic", note: "Book style with small strokes" },
  { value: "abyssinica", label: "Abyssinica SIL", note: "Traditional style, like printed books" },
  { value: "menbere", label: "Menbere", note: "Rounded and friendly" },
]

export const ARABIC_FONTS: Array<{ value: ArabicFont; label: string; note: string }> = [
  { value: "sans", label: "Noto Sans Arabic", note: "Clear and modern (default)" },
  { value: "naskh", label: "Noto Naskh Arabic", note: "Traditional naskh, like books and the Qur'an" },
]

export const TEXT_SIZES: Array<{ value: TextSize; label: string }> = [
  { value: "normal", label: "Normal" },
  { value: "large", label: "Large" },
  { value: "xlarge", label: "Extra large" },
]

export function applyReadingPrefs(p: Partial<ReadingPrefs>): void {
  if (typeof document === "undefined") return
  const prefs = { ...DEFAULT_PREFS, ...p }
  const root = document.documentElement
  root.dataset.ethiopicFont = prefs.ethiopic_font
  root.dataset.arabicFont = prefs.arabic_font
  root.dataset.textSize = prefs.text_size
  try {
    window.localStorage.setItem(KEY, JSON.stringify(prefs))
  } catch {
    /* storage may be unavailable (private mode); preferences still apply for this visit */
  }
}

export function loadLocalReadingPrefs(): Partial<ReadingPrefs> {
  try {
    return JSON.parse(window.localStorage.getItem(KEY) || "{}")
  } catch {
    return {}
  }
}
