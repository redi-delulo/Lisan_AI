"use client"

/** Teach page: time off, lesson packages and the intro video. */
import { FormEvent, useCallback, useEffect, useRef, useState } from "react"
import { CalendarOff, Film, Gift, Package, Trash2, Upload } from "lucide-react"

import { useT } from "@/components/i18n-provider"
import { Card, ErrorState, LoadingState, SuccessState } from "@/components/shell"
import { money } from "@/components/screens/tutors"
import { api, ApiError, MyTutor, TimeOff } from "@/lib/api"

function errorText(e: unknown) {
  return e instanceof ApiError ? e.message : "Something went wrong. Please try again."
}

function day(iso: string) {
  return new Date(`${iso}T12:00:00`).toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short", year: "numeric" })
}

export function TimeOffPanel() {
  const t = useT()
  const [list, setList] = useState<TimeOff[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const load = useCallback(() => { api.timeOff().then(setList).catch((e) => setError(errorText(e))) }, [])
  useEffect(load, [load])
  async function add(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const f = new FormData(e.currentTarget)
    const form = e.currentTarget
    setError(null)
    setMsg(null)
    try {
      const o = await api.addTimeOff({ first_day: String(f.get("first")), last_day: String(f.get("last") || f.get("first")), note: String(f.get("note") || "") })
      form.reset()
      setMsg(o.waiting_requests || o.confirmed_lessons
        ? t("Time off saved. {w} waiting requests and {c} confirmed lessons fall on these days: answer or cancel them in Lessons.", { w: o.waiting_requests, c: o.confirmed_lessons })
        : t("Time off saved. Nobody can book these days."))
      load()
    } catch (err) { setError(errorText(err)) }
  }
  async function remove(id: string) {
    setError(null)
    try { await api.removeTimeOff(id); load() } catch (err) { setError(errorText(err)) }
  }
  return (
    <Card className="space-y-3">
      <h2 className="flex items-center gap-2 text-xl font-black text-[var(--navy)]"><CalendarOff className="h-5 w-5 text-[var(--orange)]" /> {t("Time off")}</h2>
      <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("Days you can't teach, like holidays or exams. Students can't book them. Days are in your time zone.")}</p>
      {error && <ErrorState message={error} />}
      {msg && <SuccessState message={msg} />}
      {!list ? <LoadingState /> : list.length > 0 && (
        <ul className="divide-y divide-[var(--border)]">
          {list.map((o) => (
            <li key={o.id} className="flex flex-wrap items-center justify-between gap-2 py-2 text-sm">
              <span className="font-bold text-[var(--navy)]">{o.first_day === o.last_day ? day(o.first_day) : `${day(o.first_day)} – ${day(o.last_day)}`}{o.note && <span className="font-semibold text-[var(--text-secondary)]"> · {o.note}</span>}</span>
              <span className="flex items-center gap-2">
                {(o.waiting_requests > 0 || o.confirmed_lessons > 0) && <span className="text-xs font-black text-[var(--orange-text)]">{t("{w} waiting, {c} confirmed on these days", { w: o.waiting_requests, c: o.confirmed_lessons })}</span>}
                <button type="button" onClick={() => void remove(o.id)} aria-label={t("Remove time off")} className="btn-secondary inline-flex min-h-0 items-center px-2 py-1"><Trash2 className="h-4 w-4" /></button>
              </span>
            </li>
          ))}
        </ul>
      )}
      <form method="post" onSubmit={add} className="grid gap-2 sm:grid-cols-4 sm:items-end">
        <label className="text-sm font-bold text-[var(--navy)]">{t("First day")}<input type="date" name="first" required className="mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-2 text-sm" /></label>
        <label className="text-sm font-bold text-[var(--navy)]">{t("Last day")}<input type="date" name="last" className="mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-2 text-sm" /></label>
        <label className="text-sm font-bold text-[var(--navy)]">{t("Note (only you see it)")}<input name="note" maxLength={200} className="mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-2 text-sm" /></label>
        <button type="submit" className="btn-primary min-h-0 px-4 py-2">{t("Add time off")}</button>
      </form>
    </Card>
  )
}

export function PackagePanel({ me, onSaved }: { me: MyTutor; onSaved: (m: MyTutor) => void }) {
  const t = useT()
  const [error, setError] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  async function save(discount: number) {
    setError(null)
    setMsg(null)
    try { await api.setPackageDiscount(discount); onSaved({ ...me, package_discount: discount }); setMsg(discount ? t("Packages are on.") : t("Packages are off.")) } catch (e) { setError(errorText(e)) }
  }
  const hour = me.hourly_rate
  const price = (n: number) => money(Math.round((hour * n * (100 - me.package_discount)) / 100), me.currency)
  return (
    <Card className="space-y-3">
      <h2 className="flex items-center gap-2 text-xl font-black text-[var(--navy)]"><Package className="h-5 w-5 text-[var(--orange)]" /> {t("Lesson packages")}</h2>
      <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("Students can buy 5 or 10 lessons with you at once, at a discount you choose. You earn each lesson's share when you teach it. Unused lessons can be refunded to the student.")}</p>
      {error && <ErrorState message={error} />}
      {msg && <SuccessState message={msg} />}
      <label className="block text-sm font-bold text-[var(--navy)]">{t("Package discount")}
        <select value={me.package_discount} onChange={(e) => void save(Number(e.target.value))} className="mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-2 text-sm font-semibold sm:w-60">
          <option value={0}>{t("No packages")}</option>
          {[5, 10, 15, 20, 25, 30].map((d) => <option key={d} value={d}>{t("{n}% off", { n: d })}</option>)}
        </select>
      </label>
      {me.package_discount > 0 && <p className="text-sm font-semibold text-[var(--navy)]">{t("For 60-minute lessons: 5 lessons {five}, 10 lessons {ten}.", { five: price(5), ten: price(10) })}</p>}
    </Card>
  )
}

export function PromotionPanel({ me, onSaved }: { me: MyTutor; onSaved: (m: MyTutor) => void }) {
  const t = useT()
  const [kind, setKind] = useState<MyTutor["promo_kind"]>(me.promo_kind)
  const [percent, setPercent] = useState(me.promo_percent || 20)
  const [trial, setTrial] = useState(me.trial_price)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const half = Math.round(me.hourly_rate / 2)
  async function save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    setMsg(null)
    try {
      const r = await api.setPromotion(kind, kind === "first_discount" ? percent : 0, kind === "trial" ? trial : 0)
      onSaved({ ...me, promo_kind: r.promo_kind as MyTutor["promo_kind"], promo_percent: r.promo_percent, trial_price: r.trial_price })
      setMsg(r.promo_kind === "none" ? t("No promotion now.") : t("Your promotion is on."))
    } catch (err) { setError(errorText(err)) } finally { setBusy(false) }
  }
  return (
    <Card className="space-y-3" data-testid="promotion">
      <h2 className="flex items-center gap-2 text-xl font-black text-[var(--navy)]"><Gift className="h-5 w-5 text-[var(--orange)]" /> {t("Promotion for new students")}</h2>
      <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("Help new students try you. It is only for a student's first lesson with you, not for packages or group lessons. You pay for it: your share is worked out from the lower price.")}</p>
      {error && <ErrorState message={error} />}
      {msg && <SuccessState message={msg} />}
      <form method="post" onSubmit={save} className="space-y-2">
        <fieldset className="space-y-1.5">
          <legend className="sr-only">{t("Promotion for new students")}</legend>
          <label className="flex items-center gap-2 text-sm font-bold text-[var(--navy)]"><input type="radio" name="promo" checked={kind === "none"} onChange={() => setKind("none")} className="accent-[var(--orange)]" /> {t("No promotion")}</label>
          <label className="flex flex-wrap items-center gap-2 text-sm font-bold text-[var(--navy)]"><input type="radio" name="promo" checked={kind === "first_discount"} onChange={() => setKind("first_discount")} className="accent-[var(--orange)]" /> {t("A discount on the first lesson")}
            {kind === "first_discount" && <select name="percent" value={percent} onChange={(e) => setPercent(Number(e.target.value))} aria-label={t("Discount")} className="h-9 rounded-lg border border-[var(--border)] px-2 text-sm font-semibold">{[10, 15, 20, 25, 30, 35, 40, 45, 50].map((n) => <option key={n} value={n}>{t("{n}% off", { n })}</option>)}</select>}
          </label>
          <label className="flex flex-wrap items-center gap-2 text-sm font-bold text-[var(--navy)]"><input type="radio" name="promo" checked={kind === "trial"} onChange={() => setKind("trial")} className="accent-[var(--orange)]" /> {t("A 30-minute trial lesson")}
            {kind === "trial" && <input name="trial_price" type="number" min={0} max={Math.max(0, half - 1)} value={trial} onChange={(e) => setTrial(Number(e.target.value))} aria-label={t("Trial price (Birr, 0 = free)")} className="h-9 w-28 rounded-lg border border-[var(--border)] px-2 text-sm font-semibold" />}
          </label>
          {kind === "trial" && <p className="text-xs font-semibold text-[var(--text-secondary)]">{t("Trial price (Birr, 0 = free). Your normal 30-minute price is {price}.", { price: money(half, me.currency) })}</p>}
        </fieldset>
        <button type="submit" disabled={busy} className="btn-primary min-h-0 px-4 py-2 text-sm">{t("Save promotion")}</button>
      </form>
    </Card>
  )
}

export function VideoPanel({ me, onChanged }: { me: MyTutor; onChanged: (m: MyTutor) => void }) {
  const t = useT()
  const input = useRef<HTMLInputElement>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [stamp, setStamp] = useState(0)
  async function upload(file: File) {
    if (file.size > 50 * 1024 * 1024) { setError(t("The file is larger than {n} MB.", { n: 50 })); return }
    setBusy(true)
    setError(null)
    try { await api.uploadVideo(file); onChanged({ ...me, video_status: "pending", video_note: "" }); setStamp(Date.now()) } catch (e) { setError(errorText(e)) }
    setBusy(false)
  }
  async function remove() {
    setError(null)
    try { await api.deleteVideo(); onChanged({ ...me, video_status: "none", video_note: "" }) } catch (e) { setError(errorText(e)) }
  }
  const label = { none: "", pending: t("Waiting for our team to check it"), approved: t("Live on your page"), rejected: t("Not approved") }[me.video_status]
  return (
    <Card className="space-y-3">
      <h2 className="flex items-center gap-2 text-xl font-black text-[var(--navy)]"><Film className="h-5 w-5 text-[var(--orange)]" /> {t("Intro video")}</h2>
      <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("A short video (up to 2 minutes, MP4 or WebM, 50 MB at most) where you say hello and how you teach. Our team checks it before students see it. Don't show contact details.")}</p>
      {error && <ErrorState message={error} />}
      {me.video_status !== "none" && (
        <div className="space-y-2">
          <p className="text-sm font-black text-[var(--navy)]">{label}</p>
          {me.video_status === "rejected" && me.video_note && <ErrorState message={`${t("From our team:")} ${me.video_note}`} />}
          <video key={stamp} controls preload="metadata" className="w-full max-w-md rounded-lg bg-black" src={api.myVideoUrl()}><track kind="captions" /></video>
        </div>
      )}
      <input ref={input} type="file" accept="video/mp4,video/webm" className="hidden" aria-label={t("Choose a video")} onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) void upload(f) }} />
      <div className="flex flex-wrap gap-2">
        <button type="button" disabled={busy} onClick={() => input.current?.click()} className="btn-primary inline-flex min-h-0 items-center gap-2 px-4 py-2"><Upload className="h-4 w-4" /> {busy ? t("Uploading…") : me.video_status === "none" ? t("Upload a video") : t("Upload a new video")}</button>
        {me.video_status !== "none" && <button type="button" onClick={() => void remove()} className="btn-secondary inline-flex min-h-0 items-center gap-2 px-4 py-2"><Trash2 className="h-4 w-4" /> {t("Remove video")}</button>}
      </div>
    </Card>
  )
}
