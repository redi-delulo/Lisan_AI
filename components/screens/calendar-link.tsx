"use client"

/** "Add lessons to your calendar": a private link that Google, Apple or Outlook calendars read. */
import { useEffect, useState } from "react"
import { CalendarPlus, Copy, Loader2 } from "lucide-react"

import { Card } from "@/components/shell"
import { useT } from "@/components/i18n-provider"
import { ApiError, api, CalendarFeed, NewCalendarFeed } from "@/lib/api"

function errorText(e: unknown) {
  return e instanceof ApiError ? e.message : "Something went wrong. Please try again."
}

export function CalendarLink() {
  const t = useT()
  const [feed, setFeed] = useState<CalendarFeed | null>(null)
  const [made, setMade] = useState<NewCalendarFeed | null>(null)
  const [busy, setBusy] = useState(false)
  const [copied, setCopied] = useState(false)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => { api.calendarFeed().then(setFeed).catch(() => setFeed({ active: false, created_at: null, last_used_at: null })) }, [])
  async function make() {
    if (feed?.active && !window.confirm(t("Make a new link? The old link stops working, so calendars that use it stop showing your lessons."))) return
    setBusy(true)
    setError(null)
    try { const f = await api.newCalendarFeed(); setMade(f); setFeed(f) } catch (e) { setError(errorText(e)) }
    setBusy(false)
  }
  async function stop() {
    if (!window.confirm(t("Turn off the calendar link? Calendars that use it stop showing your lessons."))) return
    setError(null)
    try { await api.stopCalendarFeed(); setMade(null); setFeed({ active: false, created_at: null, last_used_at: null }) } catch (e) { setError(errorText(e)) }
  }
  async function copy() {
    if (!made) return
    try { await navigator.clipboard.writeText(made.url); setCopied(true); window.setTimeout(() => setCopied(false), 2500) } catch { /* the link is shown to copy by hand */ }
  }
  if (!feed) return null
  return (
    <Card className="space-y-3">
      <h2 className="flex items-center gap-2 text-lg font-black text-[var(--navy)]"><CalendarPlus className="h-5 w-5 text-[var(--orange)]" /> {t("Add lessons to your calendar")}</h2>
      <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("Your confirmed lessons appear in Google, Apple or Outlook calendar and update by themselves every few hours. Anyone with the link can see your lesson times, so keep it private.")}</p>
      {made && (
        <div className="space-y-2 rounded-lg bg-[var(--soft-blue)] p-3">
          <div className="flex flex-wrap gap-2">
            <a href={made.google_url} target="_blank" rel="noopener noreferrer" className="btn-primary inline-flex min-h-0 items-center px-3 py-1.5 text-sm">{t("Add to Google Calendar")}</a>
            <a href={made.webcal_url} className="btn-secondary inline-flex min-h-0 items-center px-3 py-1.5 text-sm">{t("Add to Apple or phone calendar")}</a>
            <button type="button" onClick={() => void copy()} className="btn-secondary inline-flex min-h-0 items-center gap-1 px-3 py-1.5 text-sm"><Copy className="h-4 w-4" /> {t(copied ? "Copied" : "Copy link (Outlook and others)")}</button>
          </div>
          <input readOnly value={made.url} aria-label={t("Your calendar link")} onFocus={(e) => e.currentTarget.select()} className="h-9 w-full rounded-lg border border-[var(--border)] bg-white px-2 font-mono text-xs" />
          <p className="text-xs font-semibold text-[var(--text-secondary)]">{t("This link is shown only now. You can make a new one at any time.")}</p>
        </div>
      )}
      <div className="flex flex-wrap items-center gap-2">
        <button type="button" disabled={busy} onClick={() => void make()} className="btn-secondary inline-flex min-h-0 items-center gap-1 px-3 py-1.5 text-sm">
          {busy && <Loader2 className="h-4 w-4 animate-spin" />} {t(feed.active ? "Make a new link" : "Get my calendar link")}
        </button>
        {feed.active && <button type="button" onClick={() => void stop()} className="btn-secondary min-h-0 px-3 py-1.5 text-sm text-[var(--error)]">{t("Turn off the link")}</button>}
        {feed.active && !made && <span className="text-xs font-semibold text-[var(--text-secondary)]">{feed.last_used_at ? t("A calendar last read it on {date}.", { date: new Date(feed.last_used_at).toLocaleDateString() }) : t("The link is on. No calendar has read it yet.")}</span>}
      </div>
      {error && <p className="text-sm font-bold text-[var(--error)]" role="alert">{t(error)}</p>}
    </Card>
  )
}
