/**
 * Reading preferences (Ethiopic font style, Arabic font style, text size, high contrast, easy reading, less motion).
 * Saved in the profile for signed-in users and in this browser for everyone,
 * then applied as data attributes on <html> that switch CSS font variables.
 */
import type { ArabicFont, EthiopicFont, TextSize } from "@/lib/api"

export interface ReadingPrefs {
  ethiopic_font: EthiopicFont
  arabic_font: ArabicFont
  text_size: TextSize
  high_contrast: boolean
  easy_reading: boolean
  reduce_motion: boolean
}

export const DEFAULT_PREFS: ReadingPrefs = { ethiopic_font: "sans", arabic_font: "sans", text_size: "normal", high_contrast: false, easy_reading: false, reduce_motion: false }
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

/** The optional font styles are not in the page's main styles (smaller first download on slow networks): their
 * font rules load only when someone picks one, or opens Reading settings to compare them. */
const FONT_CSS: Record<string, () => Promise<unknown>> = {
  serif: () => import("@fontsource-variable/noto-serif-ethiopic"),
  abyssinica: () => import("@fontsource/abyssinica-sil"),
  menbere: () => Promise.all([import("@fontsource/menbere/300.css"), import("@fontsource/menbere/400.css"), import("@fontsource/menbere/500.css"), import("@fontsource/menbere/700.css")]),
  naskh: () => import("@fontsource-variable/noto-naskh-arabic"),
}
const loaded = new Set<string>()
export function loadReadingFont(name: string): void {
  if (loaded.has(name) || !FONT_CSS[name]) return
  loaded.add(name)
  FONT_CSS[name]().catch(() => loaded.delete(name))
}
export const loadAllReadingFonts = () => Object.keys(FONT_CSS).forEach(loadReadingFont)

export function applyReadingPrefs(p: Partial<ReadingPrefs>): void {
  if (typeof document === "undefined") return
  const prefs = { ...DEFAULT_PREFS, ...p }
  loadReadingFont(prefs.ethiopic_font)
  loadReadingFont(prefs.arabic_font)
  const root = document.documentElement
  root.dataset.ethiopicFont = prefs.ethiopic_font
  root.dataset.arabicFont = prefs.arabic_font
  root.dataset.textSize = prefs.text_size
  root.dataset.contrast = prefs.high_contrast ? "high" : "normal"
  root.dataset.easyReading = prefs.easy_reading ? "on" : "off"
  root.dataset.reduceMotion = prefs.reduce_motion ? "on" : "off"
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
