"use client"

/** Find Tutors: browse verified tutors (?tutor=<id> opens a profile with open times and the booking form). */
import Link from "next/link"
import { useRouter, useSearchParams } from "next/navigation"
import { FormEvent, useEffect, useMemo, useState } from "react"
import { ArrowLeft, BadgeCheck, CalendarDays, Film, GraduationCap, Heart, Languages, Loader2, Package, ShieldCheck, Star, Users } from "lucide-react"

import { useAuth } from "@/components/auth-provider"
import { ReportButton } from "@/components/report-button"
import { Avatar, Card, EmptyState, ErrorState, LoadingState } from "@/components/shell"
import { api, ApiError, Child, LessonPackage, TutorBadge, TutorCard, TutorDetail, TutorPromo, TutorSort } from "@/lib/api"
import { cn } from "@/lib/utils"
import { useDataSaver } from "@/lib/data-saver"
import { useT } from "@/components/i18n-provider"
import { DiscountField } from "@/components/screens/discount"
import { AskTutor, GroupList, TutorGroups } from "@/components/screens/groups"

export const LANG_NAMES: Record<string, string> = { en: "English", am: "Amharic", ar: "Arabic", om: "Afaan Oromo", ti: "Tigrinya", so: "Somali", sil: "Siltigna" }

function errorText(e: unknown) {
  return e instanceof ApiError ? e.message : "Something went wrong. Please try again."
}

const BADGE_TEXT: Record<TutorBadge["key"], string> = {
  id_checked: "ID checked",
  background_checked: "Background checked",
  qualification: "Qualification checked",
  lessons_taught: "Experienced on Lisan",
}

/** Only what our team checked, or what Lisan's own records show. Years of experience are the tutor's own words. */
export function Badges({ badges, years, full = false }: { badges: TutorBadge[]; years: number; full?: boolean }) {
  const tr = useT()
  const shown = full ? badges : badges.filter((b) => b.key !== "id_checked")
  if (shown.length === 0 && !(full && years > 0)) return null
  return (
    <div className="flex flex-wrap gap-1.5" data-testid="badges" aria-label={tr("Checked by Lisan")}>
      {shown.map((b, i) => (
        <span key={`${b.key}${i}`} className="inline-flex items-center gap-1 rounded-full bg-[var(--success-bg)] px-2.5 py-1 text-xs font-black text-[var(--green-dark)]">
          {b.key === "qualification" ? <GraduationCap className="h-3.5 w-3.5" /> : <ShieldCheck className="h-3.5 w-3.5" />}
          {b.key === "lessons_taught" ? tr("{n} lessons on Lisan", { n: b.detail }) : tr(BADGE_TEXT[b.key])}
          {b.key === "qualification" && b.detail && full && <span dir="auto" className="font-semibold">· {b.detail}</span>}
        </span>
      ))}
      {full && years > 0 && <span className="rounded-full bg-[var(--soft-blue)] px-2.5 py-1 text-xs font-bold text-[var(--navy)]">{tr(years === 1 ? "Says: 1 year of teaching" : "Says: {n} years of teaching", { n: years })}</span>}
    </div>
  )
}

export function PromoChip({ promo, currency }: { promo: TutorPromo | null; currency: string }) {
  const tr = useT()
  if (!promo) return null
  const text = promo.kind === "first_discount" ? tr("New students: {n}% off the first lesson", { n: promo.percent })
    : promo.price === 0 ? tr("New students: free 30-minute trial") : tr("New students: 30-minute trial for {price}", { price: money(promo.price, currency) })
  return <span className="inline-flex items-center gap-1 rounded-full bg-[var(--warning-bg)] px-2.5 py-1 text-xs font-black text-[var(--orange-text)]">{text}</span>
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
  const params = useSearchParams()
  const [view, setView] = useState<"all" | "saved" | "groups">(params?.get("view") === "groups" ? "groups" : "all")
  const saved = view === "saved"
  const [list, setList] = useState<TutorCard[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    setList(null)
    const t = window.setTimeout(() => {
      const q = saved ? api.favouriteTutors() : api.tutors({ subject: subject.trim() || undefined, language: language || undefined, grade: grade || undefined,
        max_rate: maxRate || undefined, min_rating: minRating || undefined, free_week: freeWeek, sort })
      q.then(setList).catch((e) => setError(errorText(e)))
    }, 250)
    return () => window.clearTimeout(t)
  }, [subject, language, grade, maxRate, minRating, freeWeek, sort, saved])
  // (the Group lessons tab loads its own list)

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
      <div className="flex flex-wrap gap-2" role="tablist" aria-label={tr("Find Tutors")}>
        {([["all", tr("All tutors")], ...(user ? [["saved", tr("Saved tutors")]] : []), ["groups", tr("Group lessons")]] as const).map(([k, l]) => (
          <button key={k} type="button" role="tab" aria-selected={view === k} onClick={() => setView(k as typeof view)} className={cn("inline-flex items-center gap-1 rounded-xl px-4 py-2 text-sm font-bold", view === k ? "bg-[var(--navy)] text-white" : "border border-[var(--border)] bg-white text-[var(--navy)]")}>{k === "saved" && <Heart className="h-4 w-4" />}{k === "groups" && <Users className="h-4 w-4" />} {l}</button>
        ))}
      </div>
      {view === "groups" ? <GroupList /> : <>
      {!saved && <Card className="grid gap-3 p-4 sm:grid-cols-3">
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
      </Card>}
      {error && <ErrorState message={error} />}
      {!list ? <LoadingState /> : list.length === 0 && saved ? (
        <Card><EmptyState title={tr("No saved tutors yet")} text={tr("Open a tutor and press Save. We tell you when they add new free times.")} /></Card>
      ) : list.length === 0 ? (
        <Card><EmptyState title={tr("No tutors match yet")} text={tr("We only list tutors after checking their identity. Lessons for children also need a background check and parent approval.")} action={<Link href="/ai-tutor" className="btn-primary inline-flex items-center px-6">{tr("Practise with the AI tutor")}</Link>} /></Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {list.map((t) => (
            <Link key={t.id} href={`/tutors?tutor=${t.id}`} className="block">
              <Card className="h-full space-y-3 transition hover:border-[var(--orange)]">
                <div className="flex items-start gap-3">
                  <Avatar name={t.name} />
                  <div className="min-w-0 flex-1">
                    <p className="flex items-center gap-1 font-black text-[var(--navy)]">{t.name} <BadgeCheck className="h-4 w-4 text-[var(--green)]" aria-label={tr("Identity checked")} />{t.favourite && <Heart className="h-4 w-4 fill-[var(--orange)] text-[var(--orange)]" aria-label={tr("Saved")} />}</p>
                    <p className="text-sm font-semibold text-[var(--text-secondary)]" dir="auto">{t.headline}</p>
                  </div>
                  <p className="shrink-0 text-right font-black text-[var(--navy)]">{money(t.hourly_rate, t.currency)}<span className="block text-xs font-bold text-[var(--text-secondary)]">{tr("per hour")}</span></p>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {t.subjects.map((s) => <span key={s} className="rounded-full bg-[var(--soft-blue)] px-2.5 py-1 text-xs font-bold text-[var(--navy)]">{s}</span>)}
                  {t.package_discount > 0 && <span className="inline-flex items-center gap-1 rounded-full bg-[var(--warning-bg)] px-2.5 py-1 text-xs font-black text-[var(--orange-text)]"><Package className="h-3.5 w-3.5" /> {tr("Packages: {n}% off", { n: t.package_discount })}</span>}
                  {t.has_video && <span className="inline-flex items-center gap-1 rounded-full bg-[var(--soft-blue)] px-2.5 py-1 text-xs font-bold text-[var(--navy)]"><Film className="h-3.5 w-3.5" /> {tr("Intro video")}</span>}
                  <PromoChip promo={t.promo} currency={t.currency} />
                </div>
                <Badges badges={t.badges} years={t.years_experience} />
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
      </>}
    </div>
  )
}

function PackageBuy({ t, onBought }: { t: TutorDetail; onBought: (p: LessonPackage) => void }) {
  const tr = useT()
  const { user } = useAuth()
  const [size, setSize] = useState(5)
  const [duration, setDuration] = useState(60)
  const [subject, setSubject] = useState(t.subjects[0] ?? "")
  const [forWho, setForWho] = useState("")
  const [kids, setKids] = useState<Child[]>([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [code, setCode] = useState<{ code: string; percent: number } | null>(null)
  const parent = user?.permissions.includes("family:manage")
  useEffect(() => { if (parent && t.teaches_minors) api.children().then(setKids).catch(() => undefined) }, [parent, t.teaches_minors])
  const each = Math.round((t.hourly_rate * duration) / 60)
  const total = Math.round((each * size * (100 - t.package_discount)) / 100)
  async function buy() {
    setBusy(true)
    setError(null)
    try {
      const p = await api.buyPackage({ tutor_id: t.id, size, duration_minutes: duration, subject, child_id: forWho || undefined })
      onBought(p)
      const pay = await api.packageCheckout(p.id, code?.code)
      if (pay.checkout_url) window.location.assign(pay.checkout_url)
    } catch (e) { setError(errorText(e)); setBusy(false) }
  }
  const sel = "mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-2 text-sm font-semibold"
  return (
    <Card className="space-y-3">
      <h2 className="flex items-center gap-2 text-xl font-black text-[var(--navy)]"><Package className="h-5 w-5 text-[var(--orange)]" /> {tr("Lesson packages: {n}% off", { n: t.package_discount })}</h2>
      <p className="text-sm font-semibold text-[var(--text-secondary)]">{tr("Pay once for 5 or 10 lessons, then book them one by one with no more payments. A lesson cancelled at least 24 hours before goes back into the package. You can get unused lessons refunded at any time.")}</p>
      {error && <ErrorState message={error} />}
      <div className="grid gap-3 sm:grid-cols-4">
        <label className="text-sm font-bold text-[var(--navy)]">{tr("Lessons")}<select value={size} onChange={(e) => setSize(Number(e.target.value))} className={sel}><option value={5}>5</option><option value={10}>10</option></select></label>
        <label className="text-sm font-bold text-[var(--navy)]">{tr("Lesson length")}<select value={duration} onChange={(e) => setDuration(Number(e.target.value))} className={sel}>{[30, 60, 90, 120].map((d) => <option key={d} value={d}>{tr("{n} min", { n: d })}</option>)}</select></label>
        <label className="text-sm font-bold text-[var(--navy)]">{tr("Subject")}<select value={subject} onChange={(e) => setSubject(e.target.value)} className={sel}>{t.subjects.map((s) => <option key={s}>{s}</option>)}</select></label>
        {kids.length > 0 && <label className="text-sm font-bold text-[var(--navy)]">{tr("For")}<select value={forWho} onChange={(e) => setForWho(e.target.value)} className={sel}><option value="">{tr("Me")}</option>{kids.map((k) => <option key={k.id} value={k.id}>{k.full_name}</option>)}</select></label>}
      </div>
      <p className="font-black text-[var(--navy)]">{tr("{total} instead of {full}", { total: money(total, t.currency), full: money(each * size, t.currency) })}</p>
      <div className="flex flex-wrap items-center gap-3">
        <button type="button" disabled={busy} onClick={() => void buy()} className="btn-primary inline-flex items-center gap-2 px-6">{busy && <Loader2 className="h-4 w-4 animate-spin" />} {tr("Buy and pay with Chapa")}</button>
        <DiscountField purpose="package" onChange={setCode} />
      </div>
    </Card>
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
  const saver = useDataSaver()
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
  const [pkgs, setPkgs] = useState<LessonPackage[]>([])
  const [pkgId, setPkgId] = useState<string | null>(null)
  const [fave, setFave] = useState(false)
  const pkg = pkgs.find((p) => p.id === pkgId) ?? null
  useEffect(() => { if (user) api.packages(id).then((l) => setPkgs(l.filter((p) => p.mine && p.status === "active" && p.left > 0))).catch(() => undefined) }, [id, user])
  useEffect(() => { if (t) setFave(t.favourite) }, [t])
  async function toggleFave() {
    try { await (fave ? api.unsaveTutor(id) : api.saveTutor(id)); setFave(!fave) } catch (e) { setError(errorText(e)) }
  }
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
      const b = await api.createBooking({ tutor_id: t.id, start_at: start, duration_minutes: duration, subject: pkg ? pkg.subject : String(f.get("subject")), note: String(f.get("note") || ""), weeks, package_id: pkg?.id })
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
            <h1 className="flex flex-wrap items-center gap-2 text-2xl font-black text-[var(--navy)]">{t.name} <BadgeCheck className="h-6 w-6 text-[var(--green)]" />
              {user && <button type="button" onClick={() => void toggleFave()} aria-pressed={fave} className="btn-secondary inline-flex min-h-0 items-center gap-1 px-3 py-1 text-sm"><Heart className={cn("h-4 w-4", fave && "fill-[var(--orange)] text-[var(--orange)]")} /> {fave ? tr("Saved") : tr("Save")}</button>}
            </h1>
            <p className="font-semibold text-[var(--text-secondary)]" dir="auto">{t.headline}</p>
            <div className="mt-2 flex flex-wrap gap-3 text-sm"><Stars rating={t.rating} reviews={t.reviews} /><span className="font-bold text-[var(--text-secondary)]">{tr("{n} lessons completed", { n: t.lessons_completed })}</span></div>
            <div className="mt-2 space-y-1.5"><Badges badges={t.badges} years={t.years_experience} full /><PromoChip promo={t.promo} currency={t.currency} /></div>
            <div className="mt-2"><AskTutor tutorId={t.id} name={t.name} teachesMinors={t.teaches_minors} /></div>
          </div>
          <p className="w-full text-2xl font-black text-[var(--navy)] sm:w-auto sm:text-right">{money(t.hourly_rate, t.currency)}<span className="ml-1 text-xs font-bold text-[var(--text-secondary)] sm:ml-0 sm:block">{tr("per hour")}</span></p>
        </div>
        {t.has_video && <video controls preload={saver ? "none" : "metadata"} className="w-full max-w-xl rounded-xl bg-black" src={api.tutorVideoUrl(t.id)} aria-label={tr("Intro video from {name}", { name: t.name })}><track kind="captions" /></video>}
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

      <TutorGroups tutorId={t.id} />

      {t.package_discount > 0 && user && canBook && <PackageBuy t={t} onBought={(p) => setPkgs((l) => (p.mine ? [p, ...l] : l))} />}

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
            {pkgs.length > 0 && (
              <label className="block text-sm font-bold text-[var(--navy)]">{tr("How to pay")}
                <select value={pkgId ?? ""} onChange={(e) => { const p = pkgs.find((x) => x.id === e.target.value) ?? null; setPkgId(p?.id ?? null); if (p) { setDuration(p.duration_minutes); setWeeks((w) => Math.min(w, p.left)) } }} className="mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-2 font-semibold">
                  <option value="">{tr("Pay for this lesson")}</option>
                  {pkgs.map((p) => <option key={p.id} value={p.id}>{tr("From my package: {subject}, {n} min ({left} left)", { subject: p.subject, n: p.duration_minutes, left: p.left })}</option>)}
                </select>
              </label>
            )}
            <div className="flex flex-wrap gap-2" role="radiogroup" aria-label={tr("Lesson length")}>
              {(pkg ? [pkg.duration_minutes] : [30, 60, 90, 120]).map((d) => <button key={d} type="button" role="radio" aria-checked={duration === d} onClick={() => setDuration(d)} className={cn("rounded-xl px-4 py-2 text-sm font-bold", duration === d ? "bg-[var(--navy)] text-white" : "border border-[var(--border)] bg-white text-[var(--navy)]")}>{tr("{n} min", { n: d })} · {money(Math.round((t.hourly_rate * d) / 60), t.currency)}</button>)}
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
                {[2, 3, 4, 5, 6, 7, 8].filter((n) => !pkg || n <= pkg.left).map((n) => <option key={n} value={n}>{tr("Every week for {n} weeks", { n })}</option>)}
              </select>
            </label>
            {weeks > 1 && <p className="text-sm font-semibold text-[var(--text-secondary)]">{tr("Same day and time each week. The tutor answers all the lessons at once. You pay for each lesson on its own, and you can cancel any one of them.")}</p>}
            <label className="block text-sm font-bold text-[var(--navy)]">{tr("Subject")}<select name="subject" disabled={Boolean(pkg)} defaultValue={presetSubject && t.subjects.includes(presetSubject) ? presetSubject : undefined} className="mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-2 font-semibold">{(pkg ? [pkg.subject] : t.subjects).map((s) => <option key={s}>{s}</option>)}</select></label>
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
