"use client"

/** The website without internet (public/sw.js does the keeping; this is the page side):
 * - registers the offline helper (production builds), and tells it who is signed in, so one person's saved
 *   pages are never shown to another; signing out removes them;
 * - the offline banner;
 * - "Save for offline" for textbook chapters, and the list of saved chapters;
 * - days studied offline wait here and are sent when the internet is back, so they count for the streak
 *   (same as the app). */
import { useCallback, useEffect, useState } from "react"
import { CloudOff } from "lucide-react"

import { useAuth } from "@/components/auth-provider"
import { useT } from "@/components/i18n-provider"
import { api } from "@/lib/api"

const SAVED_KEY = (uid: string) => `lisan_saved_chapters_${uid}`
const DAYS_KEY = (uid: string) => `lisan_offline_days_${uid}`
const SAVED_COPY_EVENT = "lisan:saved-copy"
const enabled = () => process.env.NODE_ENV === "production" && process.env.NEXT_PUBLIC_OFFLINE !== "off" && typeof navigator !== "undefined" && "serviceWorker" in navigator

export type SavedChapter = { id: string; title: string; textbook: string; number: number; saved_at: string }

function read<T>(key: string, fallback: T): T {
  try { const v = localStorage.getItem(key); return v ? (JSON.parse(v) as T) : fallback } catch { return fallback }
}
function write(key: string, value: unknown) {
  try { localStorage.setItem(key, JSON.stringify(value)) } catch { /* storage full or blocked: offline saving just does not happen */ }
}
function forgetAll() {
  try { for (const k of Object.keys(localStorage)) if (k.startsWith("lisan_saved_chapters_") || k.startsWith("lisan_offline_days_")) localStorage.removeItem(k) } catch { /* ignore */ }
}

async function tell(message: unknown): Promise<void> {
  if (!enabled()) return
  const reg = await navigator.serviceWorker.ready
  reg.active?.postMessage(message)
}

/** Mounted once (app/layout.tsx). */
export function OfflineSetup() {
  const { user, loading } = useAuth()
  useEffect(() => {
    if (!enabled()) {
      // Turned off (NEXT_PUBLIC_OFFLINE=off): remove a helper an earlier version may have installed.
      if (typeof navigator !== "undefined" && "serviceWorker" in navigator) void navigator.serviceWorker.getRegistrations().then((rs) => rs.forEach((r) => void r.unregister()))
      return
    }
    void navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(() => { /* the site works without it */ })
  }, [])
  // Who is signed in. null after sign-out: the helper deletes the saved pages, and saved lists go too.
  useEffect(() => {
    if (loading) return
    const id = user?.id ?? null
    if (id === null) forgetAll()
    void tell({ type: "owner", id }).catch(() => {})
  }, [user?.id, loading])
  // Days studied offline: remember today while offline, send when back online.
  useEffect(() => {
    if (!user) return
    const uid = user.id
    const today = () => new Date().toLocaleDateString("en-CA") // YYYY-MM-DD, the person's own day
    const note = () => { if (!navigator.onLine) { const days = read<string[]>(DAYS_KEY(uid), []); if (!days.includes(today())) write(DAYS_KEY(uid), [...days, today()].slice(-31)) } }
    let sending = false
    const send = () => {
      const days = read<string[]>(DAYS_KEY(uid), [])
      if (sending || !days.length || !navigator.onLine) return
      sending = true
      api.offlineDays(days)
        .then(() => write(DAYS_KEY(uid), read<string[]>(DAYS_KEY(uid), []).filter((d) => !days.includes(d))))
        .catch(() => { /* try again next time */ })
        .finally(() => { sending = false })
    }
    note()
    send()
    window.addEventListener("offline", note)
    window.addEventListener(SAVED_COPY_EVENT, note)
    window.addEventListener("online", send)
    return () => { window.removeEventListener("offline", note); window.removeEventListener(SAVED_COPY_EVENT, note); window.removeEventListener("online", send) }
  }, [user])
  return null
}

/** Shown at the top of every page while offline or while saved copies are being shown. */
export function OfflineBanner() {
  const t = useT()
  const [offline, setOffline] = useState(false)
  const [savedCopy, setSavedCopy] = useState(false)
  useEffect(() => {
    setOffline(!navigator.onLine)
    const off = () => setOffline(true)
    const on = () => { setOffline(false); setSavedCopy(false) }
    const saved = () => setSavedCopy(true)
    window.addEventListener("offline", off)
    window.addEventListener("online", on)
    window.addEventListener(SAVED_COPY_EVENT, saved)
    return () => { window.removeEventListener("offline", off); window.removeEventListener("online", on); window.removeEventListener(SAVED_COPY_EVENT, saved) }
  }, [])
  if (!offline && !savedCopy) return null
  return (
    <div role="status" className="flex items-center justify-center gap-2 bg-[var(--navy)] px-4 py-2 text-center text-sm font-bold text-white">
      <CloudOff className="h-4 w-4 shrink-0" aria-hidden />
      {savedCopy ? t("You are offline. Showing what was saved on this device.") : t("You are offline. Pages you opened before still work.")}
    </div>
  )
}

export const markSavedCopy = () => window.dispatchEvent(new Event(SAVED_COPY_EVENT))

export function useSavedChapters() {
  const { user } = useAuth()
  const [list, setList] = useState<SavedChapter[]>([])
  const reload = useCallback(() => setList(user ? read<SavedChapter[]>(SAVED_KEY(user.id), []) : []), [user])
  useEffect(() => { reload() }, [reload])

  /** Save a chapter (all its text pages, lessons and its page) for offline. Resolves true when everything was saved. */
  const save = useCallback(async (ch: { id: string; title: string; textbook_title: string; number: number; total_passages: number }) => {
    if (!user || !enabled()) return false
    const urls = [`/school?chapter=${ch.id}`]
    for (let o = 0; o < Math.max(ch.total_passages, 1); o += 10) urls.push(`/api/v1/school/chapters/${encodeURIComponent(ch.id)}?offset=${o}&limit=10`)
    const reg = await navigator.serviceWorker.ready
    const ok = await new Promise<boolean>((resolve) => {
      const channel = new MessageChannel()
      const timer = setTimeout(() => resolve(false), 60000)
      channel.port1.onmessage = (e) => { clearTimeout(timer); resolve(Boolean(e.data?.ok)) }
      reg.active?.postMessage({ type: "pin", urls, reply: channel.port2 }, [channel.port2])
    })
    if (ok) {
      const next = [{ id: ch.id, title: ch.title, textbook: ch.textbook_title, number: ch.number, saved_at: new Date().toISOString() }, ...read<SavedChapter[]>(SAVED_KEY(user.id), []).filter((c) => c.id !== ch.id)]
      write(SAVED_KEY(user.id), next)
      setList(next)
    }
    return ok
  }, [user])

  const remove = useCallback(async (id: string, totalPassages = 200) => {
    if (!user) return
    const urls = [`/school?chapter=${id}`]
    for (let o = 0; o < Math.max(totalPassages, 1); o += 10) urls.push(`/api/v1/school/chapters/${encodeURIComponent(id)}?offset=${o}&limit=10`)
    await tell({ type: "unpin", urls }).catch(() => {})
    const next = read<SavedChapter[]>(SAVED_KEY(user.id), []).filter((c) => c.id !== id)
    write(SAVED_KEY(user.id), next)
    setList(next)
  }, [user])

  return { list, save, remove, available: enabled() }
}
