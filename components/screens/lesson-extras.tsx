"use client"

/** Lesson files (worksheets the tutor shares), extra free times (Teach page) and Invite friends (Profile). */
import { FormEvent, useCallback, useEffect, useRef, useState } from "react"
import { CalendarPlus, Copy, FileText, Gift, Loader2, Paperclip, Trash2, Upload } from "lucide-react"

import { Card, ErrorState, LoadingState, SuccessState } from "@/components/shell"
import { useT } from "@/components/i18n-provider"
import { ApiError, api, ExtraTime, LessonFileInfo, MyReferrals } from "@/lib/api"

function errorText(e: unknown) {
  return e instanceof ApiError ? e.message : "Something went wrong. Please try again."
}

function size(bytes: number) {
  return bytes >= 1024 * 1024 ? `${(bytes / 1024 / 1024).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`
}

// --- Lesson files ---------------------------------------------------------------------------------
/** The files of a lesson. The tutor can add (`upload`) and remove them; students and parents download. */
export function LessonFiles({ initial, upload, compact = false }: { initial: LessonFileInfo[]; upload?: (f: File) => Promise<LessonFileInfo>; compact?: boolean }) {
  const t = useT()
  const [list, setList] = useState(initial)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const input = useRef<HTMLInputElement>(null)
  useEffect(() => setList(initial), [initial])
  if (!upload && list.length === 0) return null
  async function pick(f: File) {
    if (f.size > 10 * 1024 * 1024) { setError(t("The file is larger than {n} MB.", { n: 10 })); return }
    setBusy(true)
    setError(null)
    try { const x = await upload!(f); setList((l) => [...l, x]) } catch (e) { setError(errorText(e)) }
    setBusy(false)
  }
  async function remove(id: string) {
    if (!window.confirm(t("Remove this file? Students can't download it any more."))) return
    setError(null)
    try { await api.removeLessonFile(id); setList((l) => l.filter((x) => x.id !== id)) } catch (e) { setError(errorText(e)) }
  }
  return (
    <div className="space-y-1.5" data-testid="lesson-files">
      {!compact && list.length > 0 && <p className="flex items-center gap-1.5 text-sm font-black text-[var(--navy)]"><Paperclip className="h-4 w-4" /> {t("Lesson files")}</p>}
      <ul className="space-y-1">
        {list.map((f) => (
          <li key={f.id} className="flex flex-wrap items-center gap-2 text-sm">
            <a href={api.lessonFileUrl(f.id)} download className="inline-flex min-w-0 items-center gap-1.5 font-bold text-[var(--navy)] underline">
              <FileText className="h-4 w-4 shrink-0 text-[var(--orange)]" /> <span className="truncate" dir="auto">{f.name}</span>
            </a>
            <span className="text-xs font-semibold text-[var(--text-secondary)]">{size(f.size_bytes)}{f.for_group && ` · ${t("for the whole group")}`}</span>
            {f.can_delete && upload && <button type="button" onClick={() => void remove(f.id)} aria-label={t("Remove {name}", { name: f.name })} className="grid h-7 w-7 place-items-center rounded-full text-[var(--text-secondary)] hover:bg-gray-100"><Trash2 className="h-4 w-4" /></button>}
          </li>
        ))}
      </ul>
      {upload && (
        <>
          <input ref={input} type="file" accept=".pdf,.docx,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png" className="hidden" aria-label={t("Choose a file to share")}
            onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) void pick(f) }} />
          <button type="button" disabled={busy} onClick={() => input.current?.click()} className="inline-flex items-center gap-1.5 text-sm font-black text-[var(--orange-text)] underline">
            {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Upload className="h-4 w-4" />} {t("Share a file (PDF, Word, JPG or PNG, up to 10 MB)")}
          </button>
        </>
      )}
      {error && <p className="text-sm font-bold text-[var(--error)]" role="alert">{t(error)}</p>}
    </div>
  )
}

/** A group lesson's files, loaded for the tutor's group card. */
export function GroupFiles({ groupId }: { groupId: string }) {
  const [list, setList] = useState<LessonFileInfo[] | null>(null)
  useEffect(() => { api.groupFiles(groupId).then(setList).catch(() => setList([])) }, [groupId])
  if (!list) return null
  return <LessonFiles initial={list} upload={(f) => api.shareGroupFile(groupId, f)} />
}

// --- Extra free times -----------------------------------------------------------------------------
function local(iso: string) {
  return new Date(iso).toLocaleString(undefined, { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" })
}

export function ExtraTimesPanel() {
  const t = useT()
  const [list, setList] = useState<ExtraTime[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const load = useCallback(() => { api.extraTimes().then(setList).catch((e) => setError(errorText(e))) }, [])
  useEffect(load, [load])
  async function add(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const f = new FormData(e.currentTarget)
    const day = String(f.get("day") || ""), from = String(f.get("from") || ""), to = String(f.get("to") || "")
    if (!day || !from || !to) return
    setError(null)
    setMsg(null)
    try {
      await api.addExtraTime(new Date(`${day}T${from}`).toISOString(), new Date(`${day}T${to}`).toISOString())
      setMsg(t("Extra free time added. Students can book inside it."))
      load()
    } catch (err) { setError(errorText(err)) }
  }
  async function remove(id: string) {
    setError(null)
    try { await api.removeExtraTime(id); load() } catch (err) { setError(errorText(err)) }
  }
  const input = "mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-2 text-sm"
  return (
    <Card className="space-y-3" data-testid="extra-times">
      <h2 className="flex items-center gap-2 text-lg font-black text-[var(--navy)]"><CalendarPlus className="h-5 w-5 text-[var(--orange)]" /> {t("Extra free times")}</h2>
      <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("Add a one-off free time on a single day, on top of your weekly hours, for example a Saturday morning before exams. Times are in your device's time zone.")}</p>
      {error && <ErrorState message={error} />}
      {msg && <SuccessState message={msg} />}
      <form method="post" onSubmit={add} className="grid gap-2 sm:grid-cols-4">
        <label className="text-sm font-bold text-[var(--navy)]">{t("Day")}<input name="day" type="date" required className={input} /></label>
        <label className="text-sm font-bold text-[var(--navy)]">{t("From")}<input name="from" type="time" step={900} required className={input} /></label>
        <label className="text-sm font-bold text-[var(--navy)]">{t("To")}<input name="to" type="time" step={900} required className={input} /></label>
        <div className="self-end"><button type="submit" className="btn-primary min-h-0 w-full px-4 py-2 text-sm">{t("Add extra time")}</button></div>
      </form>
      {!list ? <LoadingState /> : list.length === 0 ? <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("No extra free times.")}</p> : (
        <ul className="divide-y divide-[var(--border)]">
          {list.map((x) => (
            <li key={x.id} className="flex items-center justify-between gap-2 py-2 text-sm">
              <span className="font-bold text-[var(--navy)]">{local(x.start_at)} – {new Date(x.end_at).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" })}
                {x.booked > 0 && <span className="ms-2 font-semibold text-[var(--text-secondary)]">{t("{n} booked", { n: x.booked })}</span>}</span>
              <button type="button" onClick={() => void remove(x.id)} aria-label={t("Remove extra time")} className="grid h-8 w-8 place-items-center rounded-full text-[var(--text-secondary)] hover:bg-gray-100"><Trash2 className="h-4 w-4" /></button>
            </li>
          ))}
        </ul>
      )}
    </Card>
  )
}

// --- Invite friends -------------------------------------------------------------------------------
export function InviteFriendsCard() {
  const t = useT()
  const [me, setMe] = useState<MyReferrals | null>(null)
  const [copied, setCopied] = useState(false)
  useEffect(() => { api.myReferrals().then(setMe).catch(() => setMe(null)) }, [])
  if (!me) return null
  async function copy() {
    try { await navigator.clipboard.writeText(me!.link); setCopied(true); window.setTimeout(() => setCopied(false), 2500) } catch { /* shown to copy by hand */ }
  }
  async function share() {
    try { await navigator.share({ title: "Lisan AI Tutor", text: t("Learn with me on Lisan AI Tutor."), url: me!.link }) } catch { void copy() }
  }
  const live = me.rewards.filter((r) => !r.used && !r.expired)
  return (
    <Card className="space-y-3" data-testid="invite-friends">
      <h2 className="flex items-center gap-2 text-lg font-black text-[var(--navy)]"><Gift className="h-5 w-5 text-[var(--orange)]" /> {t("Invite friends")}</h2>
      <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("When a friend signs up with your link and has their first paid lesson, you both get {n}% off a lesson.", { n: me.reward_percent })}</p>
      <div className="flex flex-wrap items-center gap-2">
        <input readOnly value={me.link} aria-label={t("Your invite link")} onFocus={(e) => e.currentTarget.select()} className="h-10 min-w-0 flex-1 rounded-lg border border-[var(--border)] bg-[var(--soft-blue)] px-2 font-mono text-xs" />
        <button type="button" onClick={() => void copy()} className="btn-secondary inline-flex min-h-0 items-center gap-1 px-3 py-2 text-sm"><Copy className="h-4 w-4" /> {t(copied ? "Copied" : "Copy link")}</button>
        {typeof navigator !== "undefined" && "share" in navigator && <button type="button" onClick={() => void share()} className="btn-primary min-h-0 px-3 py-2 text-sm">{t("Share")}</button>}
      </div>
      <p className="text-sm font-bold text-[var(--navy)]">{t("Your code: {code}", { code: me.code })} · {t("{n} friends joined", { n: me.invited })} · {t("{n} had their first lesson", { n: me.rewarded })}</p>
      {me.rewards.length > 0 && (
        <div className="space-y-1">
          <p className="text-sm font-black text-[var(--navy)]">{t("Your discount codes")}</p>
          <ul className="space-y-1 text-sm">
            {me.rewards.map((r) => (
              <li key={r.code} className="font-semibold text-[var(--navy)]">
                <span className="font-mono font-black">{r.code}</span> · {t("{n}% off", { n: r.percent })}
                {" · "}{r.used ? t("used") : r.expired ? t("ended") : r.ends_at ? t("until {date}", { date: new Date(r.ends_at).toLocaleDateString() }) : ""}
              </li>
            ))}
          </ul>
          {live.length > 0 && <p className="text-xs font-semibold text-[var(--text-secondary)]">{t("Type the code next to Pay on a lesson or package.")}</p>}
        </div>
      )}
    </Card>
  )
}
