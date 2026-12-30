"use client"

/**
 * "Listen" button: reads text aloud with the device's own text-to-speech
 * (Web Speech API). Nothing is sent to a server. If the device has no voice
 * for the language (common for Amharic), the button says so instead.
 */
import { useEffect, useState } from "react"
import { Square, Volume2 } from "lucide-react"

import { cn } from "@/lib/utils"
import { useT } from "@/components/i18n-provider"

const BCP47: Record<string, string> = { en: "en", ar: "ar", am: "am" }

function useVoice(lang: string) {
  const [voice, setVoice] = useState<SpeechSynthesisVoice | null | undefined>(undefined)
  useEffect(() => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) {
      setVoice(null)
      return
    }
    const pick = () => {
      const prefix = BCP47[lang] ?? lang
      const voices = window.speechSynthesis.getVoices()
      if (voices.length === 0) return
      setVoice(voices.find((v) => v.lang.toLowerCase().startsWith(prefix)) ?? null)
    }
    pick()
    window.speechSynthesis.addEventListener("voiceschanged", pick)
    const timer = window.setTimeout(() => setVoice((v) => (v === undefined ? null : v)), 1500)
    return () => {
      window.speechSynthesis.removeEventListener("voiceschanged", pick)
      window.clearTimeout(timer)
    }
  }, [lang])
  return voice
}

export function ListenButton({ text, lang, className, label = "Listen" }: { text: string; lang: string; className?: string; label?: string }) {
  const t = useT()
  const voice = useVoice(lang)
  const [speaking, setSpeaking] = useState(false)

  useEffect(() => () => { if (speaking) window.speechSynthesis.cancel() }, [speaking])

  if (voice === undefined) return null
  if (voice === null) {
    return <span className={cn("text-xs font-semibold text-[var(--text-muted)]", className)} title={t("This device has no voice for this language")}>🔇 {t("No voice on this device")}</span>
  }

  function toggle() {
    const synth = window.speechSynthesis
    if (speaking) {
      synth.cancel()
      setSpeaking(false)
      return
    }
    synth.cancel()
    const u = new SpeechSynthesisUtterance(text)
    u.voice = voice!
    u.lang = voice!.lang
    u.rate = 0.9 // a little slower for learners
    u.onend = u.onerror = () => setSpeaking(false)
    setSpeaking(true)
    synth.speak(u)
  }

  return (
    <button type="button" onClick={toggle} aria-label={speaking ? t("Stop") : `${t(label)} (${t("read aloud")})`} className={cn("inline-flex items-center gap-1 rounded-lg px-2 py-1 text-xs font-bold text-[var(--navy)] hover:bg-[var(--soft-blue)]", className)}>
      {speaking ? <Square className="h-3.5 w-3.5" /> : <Volume2 className="h-4 w-4" />} {speaking ? t("Stop") : t(label)}
    </button>
  )
}
