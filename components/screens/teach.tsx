"use client"

/** Teach on Lisan: tutor application, private documents, weekly availability, status. */
import Link from "next/link"
import { FormEvent, useEffect, useState } from "react"
import { CalendarDays, FileCheck2, FileUp, Plus, Send, Trash2 } from "lucide-react"

import { useAuth } from "@/components/auth-provider"
import { useT } from "@/components/i18n-provider"
import { Card, EmptyState, ErrorState, LoadingState, SuccessState } from "@/components/shell"
import { MyReviews } from "@/components/screens/tutor-reviews"
import { PackagePanel, PromotionPanel, TimeOffPanel, VideoPanel } from "@/components/screens/tutor-tools"
import { MonthlyReportsPanel } from "@/components/screens/monthly-reports"
import { GroupsPanel } from "@/components/screens/tutor-groups"
import { ExtraTimesPanel } from "@/components/screens/lesson-extras"
import { CalendarLink } from "@/components/screens/calendar-link"
import { LANG_NAMES } from "@/components/screens/tutors"
import { api, ApiError, MyTutor, Slot, TutorDocument } from "@/lib/api"
import { cn } from "@/lib/utils"

function errorText(e: unknown) {
  return e instanceof ApiError ? e.message : "Something went wrong. Please try again."
}

const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
const DOC_KINDS: Array<[TutorDocument["kind"], string, string]> = [
  ["id_document", "Identity document", "National ID, Kebele ID or passport. Required."],
  ["qualification", "Qualification", "Degree, diploma or teaching certificate. Recommended."],
  ["background_check", "Police clearance / background check", "Required to teach students under 18."],
]
const STATUS_TEXT: Record<MyTutor["status"], [string, string]> = {
  draft: ["Draft — not sent yet", "bg-[var(--soft-blue)] text-[var(--navy)]"],
  submitted: ["Being checked by our team", "bg-[var(--warning-bg)] text-[var(--orange-text)]"],
  approved: ["Live — students can find you", "bg-[var(--success-bg)] text-[var(--green-dark)]"],
  rejected: ["Needs changes", "bg-red-50 text-[var(--error)]"],
  suspended: ["Suspended", "bg-red-50 text-[var(--error)]"],
}
const toHHMM = (m: number) => `${String(Math.floor(m / 60) % 24).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`
const fromHHMM = (s: string, end = false) => { const [h, m] = s.split(":").map(Number); const v = h * 60 + m; return end && v === 0 ? 1440 : v }

export function TeachScreen() {
  const { user } = useAuth()
  const t = useT()
  const [me, setMe] = useState<MyTutor | null | undefined>(undefined)
  const [error, setError] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  useEffect(() => { api.myTutor().then(setMe).catch((e) => setError(errorText(e))) }, [])

  if (!user) return <LoadingState />
  if (!user.permissions.includes("tutor:apply") && !user.permissions.includes("tutor:teach")) {
    return <EmptyState title={t("Teaching is for adults")} text={t("Tutors must be 18 or older and have a verified email address.")} />
  }
  if (me === undefined) return error ? <ErrorState message={error} /> : <LoadingState />

  async function submit() {
    setError(null)
    setMsg(null)
    try { setMe(await api.submitTutor()); setMsg(t("Sent! We will check your documents and email you.")) } catch (e) { setError(errorText(e)) }
  }

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-black text-[var(--navy)]">{t("Teach on Lisan")}</h1>
          <p className="mt-1 font-semibold text-[var(--text-secondary)]">{t("Every tutor is checked by a person before students can see them.")}</p>
        </div>
        {me && <span className={cn("rounded-full px-3 py-1.5 text-sm font-black", STATUS_TEXT[me.status][1])}>{t(STATUS_TEXT[me.status][0])}</span>}
      </header>
      {me?.review_comment && (me.status === "rejected" || me.status === "suspended") && <ErrorState message={`${t("From our team:")} ${me.review_comment}`} />}
      {me?.status === "approved" && <Card className="flex flex-wrap items-center justify-between gap-2 p-4"><span className="font-bold text-[var(--navy)]">{me.minors_cleared ? t("You can teach students of all ages.") : t("You can teach adults (18+).")}</span><span className="flex flex-wrap gap-2"><Link href="/earnings" className="btn-secondary inline-flex min-h-0 items-center px-4 py-2">{t("Earnings")}</Link><Link href="/bookings" className="btn-primary inline-flex min-h-0 items-center gap-2 px-4 py-2"><CalendarDays className="h-5 w-5" /> {t("Lesson requests")}</Link></span></Card>}
      {me?.status === "approved" && <MyReviews />}
      {me?.status === "approved" && <GroupsPanel me={me} />}
      {me?.status === "approved" && <ExtraTimesPanel />}
      {me?.status === "approved" && <TimeOffPanel />}
      {me?.status === "approved" && <PackagePanel me={me} onSaved={setMe} />}
      {me?.status === "approved" && <PromotionPanel me={me} onSaved={setMe} />}
      {me?.status === "approved" && <MonthlyReportsPanel />}
      {me && <VideoPanel me={me} onChanged={setMe} />}
      {me?.status === "approved" && <CalendarLink />}
      {error && <ErrorState message={error} />}
      {msg && <SuccessState message={msg} />}
      <ProfileForm me={me} onSaved={(m, text) => { setMe(m); setMsg(text); setError(null) }} onError={setError} />
      {me && <Documents me={me} onUploaded={(d) => setMe({ ...me, documents: [...me.documents, d] })} onError={setError} />}
      {me && <Availability me={me} onSaved={(m) => { setMe(m); setMsg(t("Availability saved.")) }} onError={setError} />}
      {me && (me.status === "draft" || me.status === "rejected") && (
        <Card className="space-y-2">
          <p className="font-semibold text-[var(--text-secondary)]">{t("When your profile, identity document and weekly times are ready, send your application.")}</p>
          <button type="button" onClick={() => void submit()} className="btn-primary inline-flex items-center gap-2 px-6"><Send className="h-5 w-5" /> {t("Send for checking")}</button>
        </Card>
      )}
    </div>
  )
}

function ProfileForm({ me, onSaved, onError }: { me: MyTutor | null; onSaved: (m: MyTutor, msg: string) => void; onError: (e: string) => void }) {
  const t = useT()
  const [langs, setLangs] = useState<string[]>(me?.languages ?? ["en"])
  const [grades, setGrades] = useState<number[]>(me?.grades ?? [])
  const [busy, setBusy] = useState(false)
  const zones = Array.from(new Set(["Africa/Addis_Ababa", "UTC", ...(typeof Intl.supportedValuesOf === "function" ? Intl.supportedValuesOf("timeZone") : []), ...(me ? [me.time_zone] : [])]))
  const field = "mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-3 text-sm font-semibold"

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const f = new FormData(event.currentTarget)
    if (me?.status === "approved" && !window.confirm(t("Changing a live profile hides it until our team checks it again. Continue?"))) return
    setBusy(true)
    try {
      const m = await api.saveMyTutor({
        headline: String(f.get("headline")), bio: String(f.get("bio")), subjects: String(f.get("subjects")).split(",").map((s) => s.trim()).filter(Boolean),
        languages: langs, grades, hourly_rate: Number(f.get("rate")), time_zone: String(f.get("tz")), date_of_birth: String(f.get("dob")), wants_to_teach_minors: f.get("minors") === "on",
        years_experience: Number(f.get("years") || 0),
      })
      onSaved(m, t("Profile saved."))
    } catch (e) {
      onError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card>
      <form method="post" onSubmit={save} className="grid gap-3 sm:grid-cols-2">
        <h2 className="text-lg font-black text-[var(--navy)] sm:col-span-2">{t("1. Your public profile")}</h2>
        <label className="text-sm font-bold text-[var(--navy)] sm:col-span-2">{t("Headline")}<input name="headline" required minLength={10} maxLength={200} defaultValue={me?.headline} placeholder={t("e.g. Patient Grade 7–12 maths tutor")} className={field} /></label>
        <label className="text-sm font-bold text-[var(--navy)] sm:col-span-2">{t("About you and how you teach (at least 50 characters)")}<textarea name="bio" required minLength={50} maxLength={4000} rows={5} dir="auto" defaultValue={me?.bio} className="mt-1 w-full rounded-lg border border-[var(--border)] p-2 text-sm" /></label>
        <label className="text-sm font-bold text-[var(--navy)] sm:col-span-2">{t("Subjects (separate with commas)")}<input name="subjects" required defaultValue={me?.subjects.join(", ")} placeholder={t("Mathematics, Physics, English conversation")} className={field} /></label>
        <fieldset className="sm:col-span-2">
          <legend className="text-sm font-bold text-[var(--navy)]">{t("Languages you teach in")}</legend>
          <div className="mt-1 flex flex-wrap gap-2">{Object.entries(LANG_NAMES).map(([k, v]) => <button key={k} type="button" aria-pressed={langs.includes(k)} onClick={() => setLangs(langs.includes(k) ? langs.filter((x) => x !== k) : [...langs, k])} className={cn("rounded-full border px-3 py-1 text-sm font-bold", langs.includes(k) ? "border-[var(--orange-text)] bg-[var(--orange-text)] text-white" : "border-[var(--border)] bg-white text-[var(--navy)]")}>{t(v)}</button>)}</div>
        </fieldset>
        <fieldset className="sm:col-span-2">
          <legend className="text-sm font-bold text-[var(--navy)]">{t("School grades (leave empty if you teach adults or languages)")}</legend>
          <div className="mt-1 flex flex-wrap gap-1.5">{Array.from({ length: 12 }, (_, i) => i + 1).map((g) => <button key={g} type="button" aria-pressed={grades.includes(g)} onClick={() => setGrades(grades.includes(g) ? grades.filter((x) => x !== g) : [...grades, g])} className={cn("h-9 w-9 rounded-lg border text-sm font-bold", grades.includes(g) ? "border-[var(--orange-text)] bg-[var(--orange-text)] text-white" : "border-[var(--border)] bg-white text-[var(--navy)]")}>{g}</button>)}</div>
        </fieldset>
        <label className="text-sm font-bold text-[var(--navy)]">{t("Price per hour (Birr)")}<input name="rate" type="number" required min={0} max={100000} defaultValue={me?.hourly_rate ?? 300} className={field} /></label>
        <label className="text-sm font-bold text-[var(--navy)]">{t("Your time zone")}<select name="tz" defaultValue={me?.time_zone ?? "Africa/Addis_Ababa"} className={field}>{zones.map((z) => <option key={z}>{z}</option>)}</select></label>
        <label className="text-sm font-bold text-[var(--navy)]">{t("Date of birth (private)")}<input name="dob" type="date" required defaultValue={me?.date_of_birth ?? ""} className={field} /></label>
        <label className="text-sm font-bold text-[var(--navy)]">{t("Years of teaching experience")}<input name="years" type="number" min={0} max={60} defaultValue={me?.years_experience ?? 0} className={field} /><span className="mt-1 block text-xs font-semibold text-[var(--text-secondary)]">{t("Students see this as what you say, not as something we checked.")}</span></label>
        <label className="flex items-center gap-2 self-end text-sm font-bold text-[var(--navy)]"><input type="checkbox" name="minors" defaultChecked={me?.wants_to_teach_minors} className="h-5 w-5 accent-[var(--orange)]" /> {t("I want to teach students under 18")}</label>
        <div className="sm:col-span-2"><button type="submit" disabled={busy || langs.length === 0} className="btn-primary min-h-0 px-5 py-2.5">{me ? t("Save profile") : t("Start my application")}</button></div>
      </form>
    </Card>
  )
}

function Documents({ me, onUploaded, onError }: { me: MyTutor; onUploaded: (d: TutorDocument) => void; onError: (e: string) => void }) {
  const t = useT()
  const [busy, setBusy] = useState<string | null>(null)
  const [title, setTitle] = useState("")
  async function upload(kind: TutorDocument["kind"], file?: File) {
    if (!file) return
    if (kind === "qualification" && title.trim().length < 3) { onError(t("First write what the qualification is.")); return }
    setBusy(kind)
    try { onUploaded(await api.uploadTutorDocument(kind, file, kind === "qualification" ? title.trim() : "")); if (kind === "qualification") setTitle("") } catch (e) { onError(errorText(e)) } finally { setBusy(null) }
  }
  return (
    <Card className="space-y-3">
      <h2 className="text-lg font-black text-[var(--navy)]">{t("2. Documents (private)")}</h2>
      <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("PDF, JPG or PNG, up to 10 MB. Only you and our verification team can see these. Students never see them.")}</p>
      {DOC_KINDS.map(([kind, label, hint]) => {
        const docs = me.documents.filter((d) => d.kind === kind)
        return (
          <div key={kind} className="rounded-xl border border-[var(--border)] p-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div><p className="font-bold text-[var(--navy)]">{t(label)}</p><p className="text-xs font-semibold text-[var(--text-secondary)]">{t(hint)}</p></div>
              <label className="btn-secondary inline-flex min-h-0 cursor-pointer items-center gap-2 px-3 py-1.5 text-sm">
                <FileUp className="h-4 w-4" /> {busy === kind ? t("Uploading…") : t("Upload")}
                <input type="file" accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png" className="sr-only" aria-label={t("Upload {what}", { what: t(label) })} onChange={(e) => void upload(kind, e.target.files?.[0])} />
              </label>
            </div>
            {kind === "qualification" && (
              <label className="mt-2 block text-xs font-bold text-[var(--navy)]">{t("What is it? (shown on your badge once our team accepts it)")}
                <input name="qualification_title" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={120} dir="auto" placeholder={t("e.g. BEd Mathematics, Addis Ababa University")} className="mt-1 h-9 w-full rounded-lg border border-[var(--border)] px-2 text-sm font-semibold" />
              </label>
            )}
            {docs.map((d) => <p key={d.id} className="mt-2 flex items-center gap-2 text-sm font-semibold text-[var(--navy)]"><FileCheck2 className="h-4 w-4 text-[var(--green)]" /> {d.title ? `${d.title} · ` : ""}{d.file_name} <span className="text-xs text-[var(--text-secondary)]">· {t(d.status)}</span></p>)}
          </div>
        )
      })}
    </Card>
  )
}

function Availability({ me, onSaved, onError }: { me: MyTutor; onSaved: (m: MyTutor) => void; onError: (e: string) => void }) {
  const t = useT()
  const [slots, setSlots] = useState<Slot[]>(me.availability)
  const add = (weekday: number) => setSlots([...slots, { weekday, start_minute: 17 * 60, end_minute: 19 * 60 }])
  const update = (i: number, s: Partial<Slot>) => setSlots(slots.map((x, j) => (j === i ? { ...x, ...s } : x)))
  async function save() {
    try { onSaved(await api.setAvailability(slots)) } catch (e) { onError(errorText(e)) }
  }
  return (
    <Card className="space-y-3">
      <h2 className="text-lg font-black text-[var(--navy)]">{t("3. When you can teach every week")}</h2>
      <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("In your time zone ({tz}). Students see these times converted to theirs and can request lessons at least 2 hours ahead.", { tz: me.time_zone })}</p>
      {DAYS.map((d, wd) => (
        <div key={d} className="flex flex-wrap items-center gap-2 border-t border-[var(--border)] pt-2">
          <span className="w-24 text-sm font-black text-[var(--navy)]">{t(d)}</span>
          {slots.map((s, i) => s.weekday === wd && (
            <span key={i} className="inline-flex items-center gap-1 rounded-lg bg-[var(--soft-blue)] px-2 py-1">
              <input type="time" step={900} value={toHHMM(s.start_minute)} onChange={(e) => update(i, { start_minute: fromHHMM(e.target.value) })} aria-label={t("{day} start", { day: t(d) })} className="rounded border border-[var(--border)] px-1 text-sm" />
              –
              <input type="time" step={900} value={toHHMM(s.end_minute)} onChange={(e) => update(i, { end_minute: fromHHMM(e.target.value, true) })} aria-label={t("{day} end", { day: t(d) })} className="rounded border border-[var(--border)] px-1 text-sm" />
              <button type="button" aria-label={t("Remove")} onClick={() => setSlots(slots.filter((_, j) => j !== i))}><Trash2 className="h-4 w-4 text-[var(--error)]" /></button>
            </span>
          ))}
          <button type="button" onClick={() => add(wd)} className="inline-flex items-center gap-1 text-sm font-bold text-[var(--orange-text)]" aria-label={t("Add time on {day}", { day: t(d) })}><Plus className="h-4 w-4" /> {t("Add")}</button>
        </div>
      ))}
      <button type="button" onClick={() => void save()} className="btn-primary min-h-0 px-5 py-2.5">{t("Save times")}</button>
    </Card>
  )
}
