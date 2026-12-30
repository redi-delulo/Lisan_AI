"use client"

/**
 * Data saver: fewer and smaller downloads for slow or costly internet.
 *
 * - On: the profile says so, or it was never chosen and the browser asks to save data (Save-Data / Lite mode).
 * - What it changes: video lessons start with the camera off and show others' cameras in low quality (shared screens
 *   stay sharp); videos don't start downloading until you press play.
 * - Usage counter: what this browser downloaded from Lisan this month (pages, data, pictures), from the browser's own
 *   resource timing. Live lessons are not counted. Kept in this browser only.
 */
import { useEffect, useState } from "react"

import { useAuth } from "@/components/auth-provider"

type NavConn = Navigator & { connection?: { saveData?: boolean } }

export function browserWantsSaving(): boolean {
  try { return typeof navigator !== "undefined" && (navigator as NavConn).connection?.saveData === true } catch { return false }
}

export function useDataSaver(): boolean {
  const { user } = useAuth()
  const chosen = user?.profile.data_saver
  const [hint, setHint] = useState(false)
  useEffect(() => { setHint(browserWantsSaving()) }, [])
  return chosen ?? hint
}

function monthKey(d = new Date()) {
  return `lisan_data_${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`
}

function add(bytes: number) {
  if (!bytes) return
  try {
    const k = monthKey()
    localStorage.setItem(k, String((Number(localStorage.getItem(k)) || 0) + bytes))
  } catch { /* storage off: no counter */ }
}

let started = false

/** Start counting this page's downloads (once per page load). */
export function startUsageCounter() {
  if (started || typeof window === "undefined" || typeof PerformanceObserver === "undefined") return
  started = true
  try {
    const obs = new PerformanceObserver((list) => {
      let sum = 0
      for (const e of list.getEntries()) sum += (e as PerformanceResourceTiming).transferSize || 0
      add(sum)
    })
    obs.observe({ type: "resource", buffered: true })
    obs.observe({ type: "navigation", buffered: true })
  } catch { /* not supported */ }
}

export function usageThisMonth(): number {
  try { return Number(localStorage.getItem(monthKey())) || 0 } catch { return 0 }
}

export function formatBytes(n: number, locale?: string): string {
  const mb = n / (1024 * 1024)
  const f = new Intl.NumberFormat(locale, { maximumFractionDigits: mb < 10 ? 1 : 0 })
  return mb < 1 ? `${f.format(n / 1024)} KB` : `${f.format(mb)} MB`
}
