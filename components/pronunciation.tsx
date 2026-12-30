"use client"

/** Siltigna pronunciation: a play button for learners and a recorder for reviewers. */
import { useEffect, useRef, useState } from "react"
import { Loader2, Mic, Square, Trash2, Upload, Volume2 } from "lucide-react"

import { useT } from "@/components/i18n-provider"
import { api, ApiError, ReviewEntry } from "@/lib/api"
import { cn } from "@/lib/utils"

export function PlayPronunciation({ entryId, label, className }: { entryId: string; label?: string; className?: string }) {
  const t = useT()
  const [state, setState] = useState<"idle" | "loading" | "playing" | "error">("idle")
  const audio = useRef<HTMLAudioElement | null>(null)
  useEffect(() => () => audio.current?.pause(), [])
  function play(e: React.MouseEvent) {
    e.stopPropagation() // word cards flip on click
    audio.current?.pause()
    const a = new Audio(api.siltignaAudioUrl(entryId))
    audio.current = a
    setState("loading")
    a.onplaying = () => setState("playing")
    a.onended = () => setState("idle")
    a.onerror = () => setState("error")
    a.play().catch(() => setState("error"))
  }
  const name = state === "error" ? t("Could not play the recording.") : t("Listen to {word}", { word: label ?? "" })
  return (
    <button type="button" onClick={play} aria-label={name} title={name} data-testid="play-pronunciation"
      className={cn("inline-grid h-10 w-10 shrink-0 place-items-center rounded-full border border-[var(--border)] bg-white text-[var(--green-dark)] hover:bg-[#F0FAF2]", state === "error" && "text-[var(--error)]", className)}>
      {state === "loading" ? <Loader2 className="h-5 w-5 animate-spin" aria-hidden /> : <Volume2 className={cn("h-5 w-5", state === "playing" && "animate-pulse")} aria-hidden />}
    </button>
  )
}

const MAX_MS = 10_000

/** Reviewers record (up to 10 seconds) or upload a recording. The server converts every format to MP3. */
export function RecordPronunciation({ entry, onSaved }: { entry: ReviewEntry; onSaved: (e: ReviewEntry) => void }) {
  const t = useT()
  const [recording, setRecording] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const rec = useRef<MediaRecorder | null>(null)
  const timer = useRef<number | null>(null)
  const canRecord = typeof window !== "undefined" && typeof window.MediaRecorder !== "undefined" && !!navigator.mediaDevices?.getUserMedia

  async function upload(blob: Blob, name: string) {
    setBusy(true)
    setError(null)
    try {
      onSaved(await api.recordSiltignaAudio(entry.id, blob, name))
    } catch (e) {
      setError(e instanceof ApiError ? e.message : t("Could not save the recording. Please try again."))
    } finally {
      setBusy(false)
    }
  }

  async function start() {
    setError(null)
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const r = new MediaRecorder(stream)
      const chunks: BlobPart[] = []
      r.ondataavailable = (e) => e.data.size && chunks.push(e.data)
      r.onstop = () => {
        stream.getTracks().forEach((tr) => tr.stop())
        if (timer.current) window.clearTimeout(timer.current)
        setRecording(false)
        const type = r.mimeType || "audio/webm"
        void upload(new Blob(chunks, { type }), type.includes("mp4") ? "rec.m4a" : type.includes("ogg") ? "rec.ogg" : "rec.webm")
      }
      rec.current = r
      r.start()
      setRecording(true)
      timer.current = window.setTimeout(() => r.state === "recording" && r.stop(), MAX_MS)
    } catch {
      setError(t("Please allow the microphone to record."))
    }
  }

  async function remove() {
    setBusy(true)
    setError(null)
    try {
      onSaved(await api.removeSiltignaAudio(entry.id))
    } catch (e) {
      setError(e instanceof ApiError ? e.message : t("Something went wrong. Please try again."))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="flex flex-wrap items-center gap-2 rounded-lg bg-[#F3F7FC] p-2" aria-label={t("Pronunciation")} role="group">
      <span className="text-xs font-black text-[var(--navy)]">{t("Pronunciation")}</span>
      {entry.has_audio && <PlayPronunciation entryId={entry.id} label={entry.siltigna_text} className="h-9 w-9" />}
      {canRecord && (recording ? (
        <button type="button" onClick={() => rec.current?.stop()} className="btn-primary inline-flex min-h-0 items-center gap-1 px-3 py-1.5 text-sm"><Square className="h-4 w-4" /> {t("Stop")}</button>
      ) : (
        <button type="button" disabled={busy} onClick={() => void start()} className="btn-secondary inline-flex min-h-0 items-center gap-1 px-3 py-1.5 text-sm">
          {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Mic className="h-4 w-4" />} {entry.has_audio ? t("Record again") : t("Record")}
        </button>
      ))}
      <label className={cn("btn-secondary inline-flex min-h-0 cursor-pointer items-center gap-1 px-3 py-1.5 text-sm", busy && "opacity-60")}>
        <Upload className="h-4 w-4" aria-hidden /> {t("Upload")}
        <input type="file" accept="audio/*" className="sr-only" disabled={busy} data-testid="audio-file"
          onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) void upload(f, f.name) }} />
      </label>
      {entry.has_audio && (
        <button type="button" disabled={busy} onClick={() => void remove()} className="inline-flex items-center gap-1 px-2 py-1.5 text-sm font-bold text-[var(--error)]"><Trash2 className="h-4 w-4" /> {t("Remove")}</button>
      )}
      {recording && <span className="text-xs font-bold text-[var(--error)]" role="status">{t("Recording… (up to 10 seconds)")}</span>}
      {error && <span className="w-full text-xs font-bold text-[var(--error)]" role="alert">{error}</span>}
    </div>
  )
}
