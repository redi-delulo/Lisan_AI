"use client"

/**
 * Speak instead of typing. Uses the browser's own speech recognition (Web Speech API).
 * The words appear in the text box so the learner can check and fix them before sending;
 * nothing is sent to the tutor automatically. Lisan never receives or stores the audio,
 * but the browser's speech service may (Google in Chrome, Apple in Safari), so the first
 * use shows a short notice. Browsers without speech recognition get a disabled button that says why.
 */
import { useEffect, useRef, useState } from "react"
import { Mic, MicOff, Square } from "lucide-react"

import { cn } from "@/lib/utils"
import { useT } from "@/components/i18n-provider"

const RECOGNITION_LANG: Record<string, string> = { en: "en-US", ar: "ar-SA", am: "am-ET" }
const NOTICE_KEY = "lisan.mic.notice"

/* Minimal typing for the Web Speech API, which TypeScript's DOM library does not include. */
type Recognition = {
  lang: string
  interimResults: boolean
  continuous: boolean
  maxAlternatives: number
  start: () => void
  stop: () => void
  abort: () => void
  onresult: ((e: { resultIndex: number; results: ArrayLike<ArrayLike<{ transcript: string }> & { isFinal: boolean }> }) => void) | null
  onerror: ((e: { error: string }) => void) | null
  onend: (() => void) | null
}

function recognitionClass(): (new () => Recognition) | null {
  if (typeof window === "undefined") return null
  const w = window as unknown as { SpeechRecognition?: new () => Recognition; webkitSpeechRecognition?: new () => Recognition }
  return w.SpeechRecognition ?? w.webkitSpeechRecognition ?? null
}

const ERRORS: Record<string, string> = {
  "not-allowed": "Microphone permission was blocked. Allow the microphone for this site in your browser settings.",
  "service-not-allowed": "Microphone permission was blocked. Allow the microphone for this site in your browser settings.",
  "no-speech": "We did not hear anything. Tap the microphone and speak again.",
  "audio-capture": "No microphone was found on this device.",
  network: "Speech-to-text needs an internet connection.",
  "language-not-supported": "This browser cannot turn speech into text for this language yet. Please type instead.",
}

function seenNotice(): boolean {
  try { return window.localStorage.getItem(NOTICE_KEY) === "1" } catch { return false }
}
function rememberNotice() {
  try { window.localStorage.setItem(NOTICE_KEY, "1") } catch { /* storage may be unavailable; the notice shows again next visit */ }
}

/**
 * @param lang      the language the learner is speaking (en, ar, am; sil has no recognizer)
 * @param onText    called with the text heard so far (base text + spoken words)
 * @param getBase   current text in the box, so speech is added after what was typed
 */
export function MicButton({ lang, onText, getBase, onError, className }: {
  lang: string
  onText: (text: string) => void
  getBase: () => string
  onError: (message: string | null) => void
  className?: string
}) {
  const t = useT()
  const [supported, setSupported] = useState<boolean | null>(null)
  const [listening, setListening] = useState(false)
  const [notice, setNotice] = useState(false)
  const rec = useRef<Recognition | null>(null)

  useEffect(() => { setSupported(recognitionClass() !== null) }, [])
  useEffect(() => () => rec.current?.abort(), [])

  const recognitionLang = RECOGNITION_LANG[lang]

  if (supported === null) return <span className={cn("h-11 w-11 shrink-0", className)} />
  if (!supported || !recognitionLang) {
    const why = !supported ? t("This browser cannot turn speech into text. Try Chrome, Edge or Safari, or type instead.") : t("Speaking is not available for this language yet. Please type.")
    return (
      <button type="button" disabled title={why} aria-label={`${t("Speak (unavailable)")}: ${why}`} className={cn("grid h-11 w-11 shrink-0 place-items-center rounded-xl text-[var(--text-muted)] disabled:cursor-not-allowed", className)}>
        <MicOff className="h-5 w-5" />
      </button>
    )
  }

  function start() {
    const Klass = recognitionClass()
    if (!Klass) return
    onError(null)
    const r = new Klass()
    r.lang = recognitionLang
    r.interimResults = true
    r.continuous = false
    r.maxAlternatives = 1
    const base = getBase().trimEnd()
    r.onresult = (e) => {
      let spoken = ""
      for (let i = 0; i < e.results.length; i++) spoken += e.results[i][0].transcript
      onText(base ? `${base} ${spoken.trim()}` : spoken.trim())
    }
    r.onerror = (e) => {
      if (e.error !== "aborted") onError(t(ERRORS[e.error] ?? "Speech-to-text stopped. Please try again or type instead."))
    }
    r.onend = () => setListening(false)
    rec.current = r
    try {
      r.start()
      setListening(true)
    } catch {
      onError(t("Speech-to-text could not start. Please try again."))
    }
  }

  function toggle() {
    if (listening) {
      rec.current?.stop()
      return
    }
    if (!seenNotice()) {
      setNotice(true)
      return
    }
    start()
  }

  return (
    <div className="relative shrink-0">
      <button
        type="button"
        onClick={toggle}
        aria-pressed={listening}
        aria-label={listening ? t("Stop listening") : t("Speak instead of typing")}
        title={listening ? t("Stop listening") : t("Speak instead of typing")}
        className={cn("grid h-11 w-11 place-items-center rounded-xl", listening ? "animate-pulse bg-[var(--orange-text)] text-white" : "text-[var(--navy)] hover:bg-[var(--soft-blue)]", className)}
      >
        {listening ? <Square className="h-4 w-4 fill-current" /> : <Mic className="h-5 w-5" />}
      </button>
      {notice && (
        <div role="dialog" aria-label={t("About speaking")} className="absolute bottom-14 start-0 z-40 w-72 rounded-2xl border border-[var(--border)] bg-white p-4 text-sm shadow-[0_8px_28px_rgba(8,43,95,0.18)]">
          <p className="font-black text-[var(--navy)]">{t("Speak instead of typing")}</p>
          <p className="mt-1 font-semibold text-[var(--text-secondary)]">
            {t("Your browser turns your voice into text (Chrome uses Google, Safari uses Apple). Lisan never receives your voice, only the words. The words appear in the box so you can check them before you send.")}
          </p>
          <div className="mt-3 flex gap-2">
            <button type="button" className="btn-primary flex-1 py-2" onClick={() => { rememberNotice(); setNotice(false); start() }}>{t("Start speaking")}</button>
            <button type="button" className="btn-secondary py-2" onClick={() => setNotice(false)}>{t("Not now")}</button>
          </div>
        </div>
      )}
    </div>
  )
}
