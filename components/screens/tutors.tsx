"use client"

/** Find Tutors: browse verified tutors (?tutor=<id> opens a profile with open times and the booking form). */
import Link from "next/link"
import { useRouter, useSearchParams } from "next/navigation"
import { FormEvent, useEffect, useMemo, useState } from "react"
import { ArrowLeft, BadgeCheck, CalendarDays, GraduationCap, Languages, Loader2, ShieldCheck, Star } from "lucide-react"

import { useAuth } from "@/components/auth-provider"
import { ReportButton } from "@/components/report-button"
import { Avatar, Card, EmptyState, ErrorState, LoadingState } from "@/components/shell"
import { api, ApiError, TutorCard, TutorDetail, TutorSort } from "@/lib/api"
import { cn } from "@/lib/utils"
import { useT } from "@/components/i18n-provider"

export const LANG_NAMES: Record<string, string> = { en: "English", am: "Amharic", ar: "Arabic", om: "Afaan Oromo", ti: "Tigrinya", so: "Somali", sil: "Siltigna" }

function errorText(e: unknown) {
  return e instanceof ApiError ? e.message : "Something went wrong. Please try again."
}

export function money(amount: number, currency: string) {
  return `${amount.toLocaleString()} ${currency === "ETB" ? "Birr" : currency}`
}

export function TutorsScreen() {
  const params = useSearchParams()
  const id = params?.get("tutor")
  return id ? <TutorProfileView id={id} /> : <TutorList />
}

function Stars({ rating, reviews }: { rating: number | null; reviews: number }) {
  const tr = useT()
  if (rating === null) return <span className="text-xs font-bold text-[var(--text-muted)]">{tr("New tutor · no reviews yet")}</span>
  return <span className="inline-flex items-center gap-1 text-sm font-black text-[var(--navy)]"><Star className="h-4 w-4 fill-[var(--orange)] text-[var(--orange)]" /> {rating.toFixed(1)} <span className="text-xs font-bold text-[var(--text-secondary)]">({reviews})</span></span>
}

function TutorList() {
  const tr = useT()
  const { user } = useAuth()
  const [subject, setSubject] = useState("")
  const [language, setLanguage] = useState("")
  const [grade, setGrade] = useState(0)
  const [maxRate, setMaxRate] = useState(0)
  const [minRating, setMinRating] = useState(0)
  const [freeWeek, setFreeWeek] = useState(false)
  const [sort, setSort] = useState<TutorSort>("recommended")
  const [list, setList] = useState<TutorCard[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    setList(null)
    const t = window.setTimeout(() => {
      api.tutors({ subject: subject.trim() || undefined, language: language || undefined, grade: grade || undefined, max_rate: maxRate || undefined,
        min_rating: minRating || undefined, free_week: freeWeek, sort }).then(setList).catch((e) => setError(errorText(e)))
    }, 250)
    return () => window.clearTimeout(t)
  }, [subject, language, grade, maxRate, minRating, freeWeek, sort])

  const canTeach = user && (user.permissions.includes("tutor:apply") || user.permissions.includes("tutor:teach"))
  return (
    <div className="space-y-5">
      <header className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-3xl font-black text-[var(--navy)]">{tr("Find Tutors")}</h1>
          <p className="mt-1 font-semibold text-[var(--text-secondary)]">{tr("1-on-1 lessons with teachers whose identity we checked.")}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {user && <Link href="/bookings" className="btn-secondary inline-flex min-h-0 items-center gap-2 px-4 py-2"><CalendarDays className="h-5 w-5" /> {tr("My lessons")}</Link>}
          {canTeach && <Link href="/teach" className="btn-secondary inline-flex min-h-0 items-center gap-2 px-4 py-2"><GraduationCap className="h-5 w-5" /> {tr("Teach on Lisan")}</Link>}
        </div>
      </header>
      <Card className="grid gap-3 p-4 sm:grid-cols-3">
        <label className="text-sm font-bold text-[var(--navy)]">{tr("Subject")}<input value={subject} onChange={(e) => setSubject(e.target.value)} placeholder={tr("e.g. Mathematics, English")} className="mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-3 text-sm font-semibold" /></label>
        <label className="text-sm font-bold text-[var(--navy)]">{tr("Teaches in")}
          <select value={language} onChange={(e) => setLanguage(e.target.value)} className="mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-2 text-sm font-semibold"><option value="">{tr("Any language")}</option>{Object.entries(LANG_NAMES).map(([k, v]) => <option key={k} value={k}>{tr(v)}</option>)}</select>
        </label>
        <label className="text-sm font-bold text-[var(--navy)]">{tr("Grade")}
          <select value={grade} onChange={(e) => setGrade(Number(e.target.value))} className="mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-2 text-sm font-semibold"><option value={0}>{tr("Any grade")}</option>{Array.from({ length: 12 }, (_, i) => i + 1).map((g) => <option key={g} value={g}>{tr("Grade {n}", { n: g })}</option>)}</select>
        </label>
        <label className="text-sm font-bold text-[var(--navy)]">{tr("Price per hour")}
          <select value={maxRate} onChange={(e) => setMaxRate(Number(e.target.value))} className="mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-2 text-sm font-semibold">
            <option value={0}>{tr("Any price")}</option>{[200, 300, 500, 800].map((n) => <option key={n} value={n}>{tr("Up to {amount}", { amount: money(n, "ETB") })}</option>)}
          </select>
        </label>
        <label className="text-sm font-bold text-[var(--navy)]">{tr("Rating")}
          <select value={minRating} onChange={(e) => setMinRating(Number(e.target.value))} className="mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-2 text-sm font-semibold">
            <option value={0}>{tr("Any rating")}</option><option value={4}>{tr("4 stars or more")}</option><option value={4.5}>{tr("4.5 stars or more")}</option>
          </select>
        </label>
        <label className="text-sm font-bold text-[var(--navy)]">{tr("Sort by")}
          <select value={sort} onChange={(e) => setSort(e.target.value as TutorSort)} className="mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-2 text-sm font-semibold">
            <option value="recommended">{tr("Recommended")}</option><option value="rating">{tr("Best rated")}</option><option value="price_low">{tr("Lowest price")}</option><option value="price_high">{tr("Highest price")}</option>
          </select>
        </label>
        <label className="flex items-center gap-2 text-sm font-bold text-[var(--navy)] sm:col-span-3">
          <input type="checkbox" checked={freeWeek} onChange={(e) => setFreeWeek(e.target.checked)} className="h-5 w-5 accent-[var(--orange)]" /> {tr("Only tutors with free times in the next 7 days")}
        </label>
      </Card>
      {error && <ErrorState message={error} />}
      {!list ? <LoadingState /> : list.length === 0 ? (
        <Card><EmptyState title={tr("No tutors match yet")} text={tr("We only list tutors after checking their identity. Lessons for children also need a background check and parent approval.")} action={<Link href="/ai-tutor" className="btn-primary inline-flex items-center px-6">{tr("Practise with the AI tutor")}</Link>} /></Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {list.map((t) => (
            <Link key={t.id} href={`/tutors?tutor=${t.id}`} className="block">
              <Card className="h-full space-y-3 transition hover:border-[var(--orange)]">
                <div className="flex items-start gap-3">
                  <Avatar name={t.name} />
                  <div className="min-w-0 flex-1">
                    <p className="flex items-center gap-1 font-black text-[var(--navy)]">{t.name} <BadgeCheck className="h-4 w-4 text-[var(--green)]" aria-label={tr("Identity checked")} /></p>
                    <p className="text-sm font-semibold text-[var(--text-secondary)]" dir="auto">{t.headline}</p>
                  </div>
                  <p className="shrink-0 text-right font-black text-[var(--navy)]">{money(t.hourly_rate, t.currency)}<span className="block text-xs font-bold text-[var(--text-secondary)]">{tr("per hour")}</span></p>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {t.subjects.map((s) => <span key={s} className="rounded-full bg-[var(--soft-blue)] px-2.5 py-1 text-xs font-bold text-[var(--navy)]">{s}</span>)}
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-bold text-[var(--text-secondary)]">
                  <span className="inline-flex items-center gap-1"><Languages className="h-4 w-4" /> {t.languages.map((l) => tr(LANG_NAMES[l] ?? l)).join(", ")}</span>
                  <Stars rating={t.rating} reviews={t.reviews} />
                </div>
                {t.next_open && <p className="text-xs font-black text-[var(--green-dark)]">{tr("Next free time: {when}", { when: `${dayKey(t.next_open)}, ${timeLabel(t.next_open)}` })}</p>}
              </Card>
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}

/** The first open time on the same weekday and at the same clock time (in this device's time zone) as `like`. */
export function sameSlot(times: string[], like: string): string | null {
  const ref = new Date(like)
  return times.find((ts) => { const d = new Date(ts); return d.getDay() === ref.getDay() && d.getHours() === ref.getHours() && d.getMinutes() === ref.getMinutes() && d.getTime() > Date.now() }) ?? null
}

function dayKey(iso: string) {
  return new Date(iso).toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" })
}
function timeLabel(iso: string) {
  return new Date(iso).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" })
}

function TutorProfileView({ id }: { id: string }) {
  const tr = useT()
  const router = useRouter()
  const { user } = useAuth()
  const [t, setT] = useState<TutorDetail | null>(null)
  const [error, setError] = useState<string | null>(null)
  // "Book again" from Lessons: ?duration=60&subject=…&like=<the earlier lesson's start> presets the form.
  const params = useSearchParams()
  const again = params?.get("like") ?? null
  const presetSubject = params?.get("subject") ?? undefined
  const [duration, setDuration] = useState(() => { const d = Number(params?.get("duration")); return [30, 60, 90, 120].includes(d) ? d : 60 })
  const [weeks, setWeeks] = useState(1)
  const [againNote, setAgainNote] = useState<"found" | "none" | null>(null)
  const [times, setTimes] = useState<string[] | null>(null)
  const [day, setDay] = useState<string | null>(null)
  const [start, setStart] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => { api.tutor(id).then(setT).catch((e) => setError(errorText(e))) }, [id])
  useEffect(() => {
    setTimes(null)
    setStart(null)
    api.tutorOpenTimes(id, duration).then((ts) => {
      setTimes(ts)
      const same = again ? sameSlot(ts, again) : null
      if (again) setAgainNote(same ? "found" : "none")
      setDay(same ? dayKey(same) : ts[0] ? dayKey(ts[0]) : null)
      if (same) setStart(same)
    }).catch((e) => setError(errorText(e)))
  }, [id, duration, again])
  const byDay = useMemo(() => {
    const m = new Map<string, string[]>()
    for (const ts of times ?? []) m.set(dayKey(ts), [...(m.get(dayKey(ts)) ?? []), ts])
    return m
  }, [times])

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!start || !t) return
    const f = new FormData(event.currentTarget)
    setBusy(true)
    setError(null)
    try {
      const b = await api.createBooking({ tutor_id: t.id, start_at: start, duration_minutes: duration, subject: String(f.get("subject")), note: String(f.get("note") || ""), weeks })
      router.push(`/bookings?created=${b.status}`)
    } catch (e) {
      setError(errorText(e))
      setBusy(false)
      api.tutorOpenTimes(id, duration).then(setTimes).catch(() => undefined)
    }
  }

  if (error && !t) return <ErrorState message={error} />
  if (!t) return <LoadingState />
  const canBook = user?.permissions.includes("bookings:create")
  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <button type="button" onClick={() => router.push("/tutors")} className="inline-flex items-center gap-2 font-bold text-[var(--navy)]"><ArrowLeft className="h-5 w-5" /> {tr("All tutors")}</button>
      <Card className="space-y-3">
        <div className="flex flex-wrap items-start gap-4">
          <Avatar name={t.name} size="lg" />
          <div className="min-w-0 flex-1 basis-48">
            <h1 className="flex items-center gap-2 text-2xl font-black text-[var(--navy)]">{t.name} <BadgeCheck className="h-6 w-6 text-[var(--green)]" /></h1>
            <p className="font-semibold text-[var(--text-secondary)]" dir="auto">{t.headline}</p>
            <div className="mt-2 flex flex-wrap gap-3 text-sm"><Stars rating={t.rating} reviews={t.reviews} /><span className="font-bold text-[var(--text-secondary)]">{tr("{n} lessons completed", { n: t.lessons_completed })}</span></div>
          </div>
          <p className="w-full text-2xl font-black text-[var(--navy)] sm:w-auto sm:text-right">{money(t.hourly_rate, t.currency)}<span className="ml-1 text-xs font-bold text-[var(--text-secondary)] sm:ml-0 sm:block">{tr("per hour")}</span></p>
        </div>
        <p className="whitespace-pre-wrap font-medium leading-7 text-[var(--navy)]" dir="auto">{t.bio}</p>
        <div className="flex flex-wrap gap-1.5 text-xs font-bold">
          {t.subjects.map((s) => <span key={s} className="rounded-full bg-[var(--soft-blue)] px-2.5 py-1 text-[var(--navy)]">{s}</span>)}
          {t.grades.length > 0 && <span className="rounded-full bg-[var(--soft-blue)] px-2.5 py-1 text-[var(--navy)]">{tr("Grades {list}", { list: t.grades.join(", ") })}</span>}
          <span className="rounded-full bg-[var(--soft-blue)] px-2.5 py-1 text-[var(--navy)]">{t.languages.map((l) => tr(LANG_NAMES[l] ?? l)).join(", ")}</span>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="flex items-center gap-2 text-sm font-bold text-[var(--green-dark)]"><ShieldCheck className="h-5 w-5" /> {tr("Identity checked by Lisan")}{t.teaches_minors && ` · ${tr("background check done for students under 18")}`}</p>
          {user && <ReportButton targetType="tutor" targetId={t.id} label={tr("Report this tutor")} />}
        </div>
      </Card>

      <Card className="space-y-4">
        <h2 className="text-xl font-black text-[var(--navy)]">{tr("Request a lesson")}</h2>
        {!user ? (
          <p className="font-semibold text-[var(--text-secondary)]"><Link href={`/signin?next=${encodeURIComponent(`/tutors?tutor=${t.id}`)}`} className="font-black text-[var(--orange-text)] underline">{tr("Sign in")}</Link> {tr("to request a lesson.")}</p>
        ) : !canBook ? (
          <p className="font-semibold text-[var(--text-secondary)]">{tr("This account can't book lessons.")}</p>
        ) : (
          <form method="post" onSubmit={submit} className="space-y-4">
            {error && <ErrorState message={error} />}
            {againNote && <p role="status" className="rounded-lg bg-[var(--soft-blue)] p-3 text-sm font-semibold text-[var(--navy)]">{againNote === "found" ? tr("Booking again: same length and subject. We picked the same day and time, the next time it is free.") : tr("Booking again: same length and subject. That day and time isn't free in the next two weeks, so please choose another time.")}</p>}
            <div className="flex flex-wrap gap-2" role="radiogroup" aria-label={tr("Lesson length")}>
              {[30, 60, 90, 120].map((d) => <button key={d} type="button" role="radio" aria-checked={duration === d} onClick={() => setDuration(d)} className={cn("rounded-xl px-4 py-2 text-sm font-bold", duration === d ? "bg-[var(--navy)] text-white" : "border border-[var(--border)] bg-white text-[var(--navy)]")}>{tr("{n} min", { n: d })} · {money(Math.round((t.hourly_rate * d) / 60), t.currency)}</button>)}
            </div>
            {!times ? <LoadingState label={tr("Finding open times…")} /> : times.length === 0 ? (
              <p className="font-semibold text-[var(--text-secondary)]">{tr("No open times in the next two weeks. Please check again later.")}</p>
            ) : (
              <>
                <div className="flex gap-2 overflow-x-auto pb-1">
                  {[...byDay.keys()].map((d) => <button key={d} type="button" onClick={() => { setDay(d); setStart(null) }} className={cn("shrink-0 rounded-lg border px-3 py-2 text-sm font-bold", d === day ? "border-[var(--orange-text)] bg-[var(--orange-text)] text-white" : "border-[var(--border)] bg-white text-[var(--navy)]")}>{d}</button>)}
                </div>
                <div className="flex flex-wrap gap-2" role="radiogroup" aria-label={tr("Start time")}>
                  {(day ? byDay.get(day) ?? [] : []).map((ts) => <button key={ts} type="button" role="radio" aria-checked={start === ts} onClick={() => setStart(ts)} className={cn("rounded-lg border-2 px-3 py-1.5 text-sm font-bold", start === ts ? "border-[var(--orange)] bg-[var(--warning-bg)] text-[var(--navy)]" : "border-[var(--border)] bg-white text-[var(--navy)]")}>{timeLabel(ts)}</button>)}
                </div>
                <p className="text-xs font-semibold text-[var(--text-muted)]">{tr("Times are shown in your device's time zone.")}</p>
              </>
            )}
            <label className="block text-sm font-bold text-[var(--navy)]">{tr("How often")}
              <select value={weeks} onChange={(e) => setWeeks(Number(e.target.value))} className="mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-2 font-semibold">
                <option value={1}>{tr("Just this lesson")}</option>
                {[2, 3, 4, 5, 6, 7, 8].map((n) => <option key={n} value={n}>{tr("Every week for {n} weeks", { n })}</option>)}
              </select>
            </label>
            {weeks > 1 && <p className="text-sm font-semibold text-[var(--text-secondary)]">{tr("Same day and time each week. The tutor answers all the lessons at once. You pay for each lesson on its own, and you can cancel any one of them.")}</p>}
            <label className="block text-sm font-bold text-[var(--navy)]">{tr("Subject")}<select name="subject" defaultValue={presetSubject && t.subjects.includes(presetSubject) ? presetSubject : undefined} className="mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-2 font-semibold">{t.subjects.map((s) => <option key={s}>{s}</option>)}</select></label>
            <label className="block text-sm font-bold text-[var(--navy)]">{tr("What do you want help with? (optional)")}<textarea name="note" maxLength={1000} rows={3} dir="auto" placeholder={tr("e.g. Grade 8 fractions, preparing for a test")} className="mt-1 w-full rounded-lg border border-[var(--border)] p-2 text-sm" /></label>
            <p className="rounded-lg bg-[var(--soft-blue)] p-3 text-sm font-semibold text-[var(--navy)]">{tr("You pay only after the tutor accepts (securely with Chapa: Telebirr, bank or card). Cancel at least 24 hours before for a full refund. For your safety, don't share phone numbers or pay outside Lisan. Lessons for students under 18 need a parent's approval and the parent pays.")}</p>
            <button type="submit" disabled={!start || busy} className="btn-primary inline-flex items-center gap-2 px-6">{busy && <Loader2 className="h-4 w-4 animate-spin" />} {start ? (weeks > 1 ? tr("Send request for {n} weeks from {when}", { n: weeks, when: `${dayKey(start)}, ${timeLabel(start)}` }) : tr("Send request for {when}", { when: `${dayKey(start)}, ${timeLabel(start)}` })) : tr("Send request")}</button>
          </form>
        )}
      </Card>

      {t.recent_reviews.length > 0 && (
        <Card className="space-y-3">
          <h2 className="text-xl font-black text-[var(--navy)]">{tr("Reviews from completed lessons")}</h2>
          {t.recent_reviews.map((r, i) => (
            <div key={r.id ?? i} className="border-t border-[var(--border)] pt-3 first:border-0 first:pt-0">
              <p className="flex items-center gap-2 text-sm font-black text-[var(--navy)]">{"★".repeat(r.rating)}<span className="text-[var(--border)]">{"★".repeat(5 - r.rating)}</span> {r.by_parent ? tr("A parent") : r.student || tr("A student")} · {new Date(r.created_at).toLocaleDateString()}</p>
              {r.comment && <p className="text-sm font-medium text-[var(--navy)]" dir="auto">{r.comment}</p>}
              {r.reply && <p className="mt-1 border-s-4 border-[var(--soft-blue)] ps-3 text-sm text-[var(--navy)]" dir="auto"><span className="font-black">{tr("Answer from {name}:", { name: t.name })}</span> {r.reply}</p>}
              {user && <ReportButton targetType="review" targetId={r.id} />}
            </div>
          ))}
        </Card>
      )}
    </div>
  )
}
