"use client"

/** My lessons (as a student) and Teaching requests (as a verified tutor). */
import Link from "next/link"
import { useSearchParams } from "next/navigation"
import { FormEvent, useCallback, useEffect, useState } from "react"
import { CalendarDays, CalendarPlus, CheckCircle2, ExternalLink, MessageCircle, Package, Repeat, Users, Video } from "lucide-react"

import { Card, EmptyState, ErrorState, LoadingState, SuccessState } from "@/components/shell"
import { money } from "@/components/screens/tutors"
import { CalendarLink } from "@/components/screens/calendar-link"
import { PayWithCode } from "@/components/screens/discount"
import { LessonFiles } from "@/components/screens/lesson-extras"
import { HomeworkToDo, LessonHomework, LessonTimeTools } from "@/components/screens/homework"
import { DisputeTools } from "@/components/screens/disputes"
import { LessonNote } from "@/components/screens/certificates"
import { MonthlyReportsList } from "@/components/screens/monthly-reports"
import { api, HowItWent, LessonPackage, LessonReport, ApiError, Booking, SeriesResult } from "@/lib/api"
import { cn } from "@/lib/utils"
import { useT } from "@/components/i18n-provider"

function errorText(e: unknown) {
  return e instanceof ApiError ? e.message : "Something went wrong. Please try again."
}

const STATUS: Record<Booking["status"], [string, string]> = {
  pending_guardian: ["Waiting for parent approval", "bg-[var(--warning-bg)] text-[var(--orange-text)]"],
  requested: ["Waiting for the tutor", "bg-[var(--warning-bg)] text-[var(--orange-text)]"],
  accepted: ["Confirmed", "bg-[var(--success-bg)] text-[var(--green-dark)]"],
  declined: ["Declined", "bg-red-50 text-[var(--error)]"],
  cancelled: ["Cancelled", "bg-gray-100 text-gray-600"],
  completed: ["Completed", "bg-[var(--soft-blue)] text-[var(--navy)]"],
  expired: ["Expired (no answer)", "bg-gray-100 text-gray-600"],
}

const PAY: Record<Booking["payment_status"], string> = {
  not_required: "", awaiting_payment: "Payment needed to confirm", paid: "Paid", refund_pending: "Full refund on its way",
  refunded: "Refunded", not_refunded: "Cancelled late — not refunded", returned: "Back in your package",
}

/** Sends the payer to the secure Chapa checkout page, with a discount code if they have one. */
export function PayButton({ b }: { b: Booking }) {
  const t = useT()
  return <PayWithCode amount={b.price_amount} currency={b.currency} purpose="lesson" pay={(code, gift) => api.checkout(b.id, code, gift)}
    note={t("Secure payment with Chapa (Telebirr, bank or card). Pay before the lesson starts. Cancel at least 24 hours before for a full refund.")} />
}

export function when(b: Booking) {
  const s = new Date(b.start_at)
  return `${s.toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" })}, ${s.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" })} · ${b.duration_minutes} min`
}

/** "Join video lesson" for confirmed lessons, and who came to the video room. */
export function VideoJoin({ b }: { b: Booking }) {
  const t = useT()
  const [, tick] = useState(0)
  useEffect(() => { const id = window.setInterval(() => tick((n) => n + 1), 30_000); return () => window.clearInterval(id) }, [])
  const now = Date.now()
  const open = b.calls_available && b.status === "accepted" && now < new Date(b.call_closes_at).getTime()
  const opensAt = new Date(b.call_opens_at)
  const came = b.role === "tutor" ? b.joined.student : b.joined.tutor
  const started = now >= new Date(b.start_at).getTime()
  return (
    <>
      {open && (
        <div className="flex flex-wrap items-center gap-3">
          <Link href={`/lesson?booking=${encodeURIComponent(b.id)}`} className="btn-primary inline-flex min-h-0 items-center gap-2 px-4 py-2 text-sm"><Video className="h-4 w-4" /> {t("Join video lesson")}</Link>
          {now < opensAt.getTime() && <span className="text-xs font-semibold text-[var(--text-secondary)]">{t("Opens at {time}, 10 minutes before the lesson.", { time: opensAt.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" }) })}</span>}
        </div>
      )}
      {(b.status === "accepted" || b.status === "completed") && started && b.calls_available !== undefined && (b.joined.tutor || b.joined.student) && (
        <p className="text-xs font-semibold text-[var(--text-secondary)]">{t(came ? (b.role === "tutor" ? "The student came to the video room." : "The tutor came to the video room.") : (b.role === "tutor" ? "The student has not come to the video room." : "The tutor has not come to the video room."))}</p>
      )}
    </>
  )
}

export const HOW: Record<HowItWent, [string, string]> = {
  needs_practice: ["Needs more practice", "bg-[var(--warning-bg)] text-[var(--orange-text)]"],
  doing_well: ["Doing well", "bg-[var(--soft-blue)] text-[var(--navy)]"],
  excellent: ["Excellent", "bg-[var(--success-bg)] text-[var(--green-dark)]"],
}

/** The tutor's report after a lesson: shown to the tutor, the student and the parent; the tutor writes it. */
export function LessonReportCard({ b }: { b: Booking }) {
  const t = useT()
  const [rep, setRep] = useState<LessonReport | null>(b.report)
  const [open, setOpen] = useState(false)
  const [covered, setCovered] = useState(b.report?.covered ?? "")
  const [homework, setHomework] = useState(b.report?.homework ?? "")
  const [how, setHow] = useState<HowItWent | null>(b.report?.how_it_went ?? null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  if (!rep && !b.can_report) return null
  async function save(e: React.FormEvent) {
    e.preventDefault()
    setBusy(true); setError(null)
    try {
      const out = await api.writeReport(b.id, { covered, homework, how_it_went: how })
      setRep(out.report); setOpen(false)
    } catch (err) { setError(errorText(err)) }
    setBusy(false)
  }
  return (
    <div className="space-y-2 rounded-lg border border-[var(--border)] p-3">
      {rep && !open && (
        <div className="space-y-1 text-sm">
          <p className="flex flex-wrap items-center gap-2 font-black text-[var(--navy)]">
            {t("Lesson report")}
            {rep.how_it_went && <span className={cn("rounded-full px-2 py-0.5 text-xs font-black", HOW[rep.how_it_went][1])}>{t(HOW[rep.how_it_went][0])}</span>}
          </p>
          <p dir="auto"><span className="font-bold">{t("Covered")}:</span> {rep.covered}</p>
          {rep.homework && <p dir="auto"><span className="font-bold">{t("Homework")}:</span> {rep.homework}</p>}
        </div>
      )}
      {b.can_report && !open && (
        <button type="button" onClick={() => setOpen(true)} className="text-sm font-black text-[var(--orange-text)] underline">{t(rep ? "Change the report" : "Write a lesson report")}</button>
      )}
      {open && (
        <form method="post" onSubmit={save} className="space-y-2">
          <p className="text-sm font-black text-[var(--navy)]">{t("Lesson report")}</p>
          <p className="text-xs font-semibold text-[var(--text-secondary)]">{t(b.student_is_minor ? "The student and their parent will see this." : "The student will see this.")}</p>
          <label className="block text-sm font-bold">{t("What did you cover?")}
            <textarea required minLength={3} maxLength={1000} rows={3} value={covered} onChange={(e) => setCovered(e.target.value)} dir="auto" className="mt-1 w-full rounded-lg border border-[var(--border)] p-2 font-normal" />
          </label>
          <label className="block text-sm font-bold">{t("Homework (optional)")}
            <textarea maxLength={1000} rows={2} value={homework} onChange={(e) => setHomework(e.target.value)} dir="auto" className="mt-1 w-full rounded-lg border border-[var(--border)] p-2 font-normal" />
          </label>
          <fieldset className="flex flex-wrap gap-2 text-sm">
            <legend className="mb-1 font-bold">{t("How did it go? (optional)")}</legend>
            {(Object.keys(HOW) as HowItWent[]).map((k) => (
              <button key={k} type="button" aria-pressed={how === k} onClick={() => setHow(how === k ? null : k)}
                className={cn("rounded-full border px-3 py-1 font-bold", how === k ? "border-[var(--navy)] bg-[var(--soft-blue)] text-[var(--navy)]" : "border-[var(--border)] text-[var(--text-secondary)]")}>{t(HOW[k][0])}</button>
            ))}
          </fieldset>
          {error && <p className="text-sm font-bold text-[var(--error)]" role="alert">{t(error)}</p>}
          <div className="flex gap-2">
            <button type="submit" disabled={busy} className="btn-primary min-h-0 px-4 py-2 text-sm">{t("Save report")}</button>
            <button type="button" onClick={() => setOpen(false)} className="btn-secondary min-h-0 px-4 py-2 text-sm">{t("Cancel")}</button>
          </div>
        </form>
      )}
    </div>
  )
}

export function BookingSummary({ b, children }: { b: Booking; children?: React.ReactNode }) {
  const t = useT()
  const [label, cls] = b.status === "accepted" && b.payment_status === "awaiting_payment"
    ? ["Accepted — waiting for payment", "bg-[var(--warning-bg)] text-[var(--orange-text)]"] : STATUS[b.status]
  const other = b.role === "tutor" ? `Student: ${b.student_name}${b.student_is_minor ? " (under 18)" : ""}` : `Tutor: ${b.tutor_name}`
  return (
    <Card className="space-y-2 p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="font-black text-[var(--navy)]">{b.subject} · {when(b)}</p>
          <p className="text-sm font-semibold text-[var(--text-secondary)]">{b.role === "tutor" ? other : <Link href={`/tutors?tutor=${b.tutor_id}`} className="underline">{other}</Link>} · {money(b.price_amount, b.currency)}{PAY[b.payment_status] && ` · ${t(PAY[b.payment_status])}`}</p>
        </div>
        <span className={cn("rounded-full px-2.5 py-1 text-xs font-black", cls)}>{t(label)}</span>
      </div>
      {b.package_id && <p className="inline-flex items-center gap-1.5 text-xs font-black text-[var(--navy)]"><Package className="h-3.5 w-3.5" /> {t("From a lesson package")}</p>}
      {b.promo && <p className="text-xs font-black text-[var(--orange-text)]">{b.promo === "trial" ? t("Trial lesson for new students") : t("First-lesson discount for new students")}</p>}
      {b.group_id && <p className="inline-flex items-center gap-1.5 text-xs font-black text-[var(--navy)]"><Users className="h-3.5 w-3.5" /> {t("Group lesson: {title} · {taken} of {seats} seats taken", { title: b.group_title ?? "", taken: b.group_taken, seats: b.group_seats })}</p>}
      {b.on_time_off && <p className="text-sm font-black text-[var(--orange-text)]">{t("This lesson is on a day you marked as time off. Decline or cancel it if you can't teach.")}</p>}
      {b.series_size > 1 && <p className="inline-flex items-center gap-1.5 text-xs font-black text-[var(--navy)]"><Repeat className="h-3.5 w-3.5" /> {t("Weekly lesson {i} of {n}", { i: b.series_index, n: b.series_size })}</p>}
      {b.note && <p className="rounded-lg bg-[var(--soft-blue)] p-2 text-sm text-[var(--navy)]" dir="auto">“{b.note}”</p>}
      {b.status_reason && <p className="text-sm font-semibold text-[var(--text-secondary)]">{b.status_reason}</p>}
      {b.meeting_url && b.status === "accepted" && (
        <a href={b.meeting_url} target="_blank" rel="noopener noreferrer nofollow" className="inline-flex items-center gap-2 text-sm font-black text-[var(--orange-text)] underline"><Video className="h-4 w-4" /> {t("Join the lesson")} <ExternalLink className="h-3.5 w-3.5" /></a>
      )}
      <VideoJoin b={b} />
      {b.status === "accepted" && ["paid", "not_required"].includes(b.payment_status) && new Date(b.end_at).getTime() > Date.now() && (
        <a href={api.lessonIcsUrl(b.id)} download className="inline-flex items-center gap-1.5 text-sm font-black text-[var(--navy)] underline"><CalendarPlus className="h-4 w-4" /> {t("Add to my calendar")}</a>
      )}
      <LessonReportCard b={b} />
      <LessonFiles initial={b.files ?? []} upload={b.role === "tutor" && !b.group_id && ["accepted", "completed"].includes(b.status) && ["paid", "not_required"].includes(b.payment_status) ? (f) => api.shareLessonFile(b.id, f) : undefined} />
      <LessonHomework b={b} />
      <LessonNote b={b} />
      {b.can_pay && <PayButton b={b} />}
      {b.role === "tutor" && b.status === "accepted" && b.payment_status === "awaiting_payment" && <p className="text-sm font-semibold text-[var(--orange-text)]">{b.student_is_minor ? t("Waiting for the student’s parent to pay. The meeting link is shared after payment.") : t("Waiting for the student to pay. The meeting link is shared after payment.")}</p>}
      {children}
    </Card>
  )
}

function Packages({ reload }: { reload: number }) {
  const t = useT()
  const [list, setList] = useState<LessonPackage[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const load = useCallback(() => { api.packages().then((l) => setList(l.filter((p) => p.status !== "refunded" || p.used > 0))).catch((e) => setError(errorText(e))) }, [])
  useEffect(load, [load, reload])
  async function act(fn: () => Promise<unknown>, done?: string) {
    setError(null)
    setMsg(null)
    try { await fn(); if (done) setMsg(done); load() } catch (e) { setError(errorText(e)) }
  }
  if (!list || list.length === 0) return error ? <ErrorState message={error} /> : null
  const state: Record<LessonPackage["status"], string> = { awaiting_payment: t("Waiting for payment"), active: t("Active"), refund_pending: t("Refund on its way"), refunded: t("Refunded"), cancelled: t("Cancelled") }
  return (
    <Card className="space-y-3">
      <h2 className="flex items-center gap-2 text-lg font-black text-[var(--navy)]"><Package className="h-5 w-5 text-[var(--orange)]" /> {t("Lesson packages")}</h2>
      {error && <ErrorState message={error} />}
      {msg && <SuccessState message={msg} />}
      <ul className="divide-y divide-[var(--border)]">
        {list.map((p) => (
          <li key={p.id} className="flex flex-wrap items-center justify-between gap-2 py-3 text-sm">
            <div>
              <p className="font-black text-[var(--navy)]">{t("{n} × {subject}, {m} min", { n: p.size, subject: p.subject, m: p.duration_minutes })} · <Link href={`/tutors?tutor=${p.tutor_id}`} className="underline">{p.tutor_name}</Link></p>
              <p className="font-semibold text-[var(--text-secondary)]">{p.for_child && `${t("For {name}", { name: p.student_name })} · `}{state[p.status]} · {money(p.price_amount, p.currency)}{p.status === "active" && ` · ${t("{left} of {n} left", { left: p.left, n: p.size })}`}{p.refunded_lessons > 0 && ` · ${t("{n} refunded", { n: p.refunded_lessons })}`}</p>
            </div>
            <div className="flex flex-wrap gap-2">
              {p.mine && p.status === "active" && p.left > 0 && <Link href={`/tutors?tutor=${p.tutor_id}`} className="btn-primary inline-flex min-h-0 items-center px-3 py-1.5 text-sm">{t("Book a lesson")}</Link>}
              {p.can_pay && <PayWithCode amount={p.price_amount} currency={p.currency} purpose="package" pay={(code, gift) => api.packageCheckout(p.id, code, gift)} />}
              {p.can_pay && <button type="button" onClick={() => void act(() => api.cancelPackage(p.id), "Package cancelled.")} className="btn-secondary min-h-0 px-3 py-1.5 text-sm">{t("Cancel")}</button>}
              {p.can_refund && <button type="button" onClick={() => { if (window.confirm(t("Refund the {n} lessons you haven't booked? Lessons already booked stay.", { n: p.left }))) void act(() => api.refundPackage(p.id), "Refund requested. Our finance team sends it back, and you get an email.") }} className="btn-secondary min-h-0 px-3 py-1.5 text-sm">{t("Refund unused lessons")}</button>}
            </div>
          </li>
        ))}
      </ul>
    </Card>
  )
}

export function BookingsScreen() {
  const t = useT()
  const params = useSearchParams()
  const created = params?.get("created")
  const [list, setList] = useState<Booking[] | null>(null)
  const [pkgReload, setPkgReload] = useState(0)
  const [tab, setTab] = useState<"student" | "tutor">("student")
  const [error, setError] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(created === "pending_guardian" ? "Request sent to your parent or guardian for approval." : created === "group" ? "You have a seat in the group lesson. If it isn't free, pay below to keep it." : created ? "Request sent. The tutor will answer soon." : null)

  const load = useCallback(() => { api.bookings().then((bs) => { setList(bs); if (!bs.some((b) => b.role === "student") && bs.some((b) => b.role === "tutor")) setTab("tutor") }).catch((e) => setError(errorText(e))) }, [])
  useEffect(load, [load])
  const paymentId = params?.get("payment")
  const [payMsg, setPayMsg] = useState<{ text: string; ok: boolean } | null>(paymentId ? { text: "Checking your payment…", ok: true } : null)
  useEffect(() => {
    if (!paymentId) return
    let tries = 0
    let stop = false
    const check = async () => {
      try {
        const p = await api.paymentStatus(paymentId)
        if (stop) return
        if (p.status === "paid") { setPayMsg({ text: p.purpose === "package" ? "Payment received. Your package is ready: book its lessons from the tutor's page." : "Payment received. Your lesson is confirmed.", ok: true }); load(); setPkgReload((n) => n + 1); return }
        if (p.status === "failed") { setPayMsg({ text: `The payment did not go through. ${p.failure_reason}`, ok: false }); return }
        if (p.status === "refund_pending") { setPayMsg({ text: "The payment arrived after the lesson was closed, so it will be refunded.", ok: false }); load(); return }
        if (++tries < 6) window.setTimeout(() => void check(), 2500)
        else setPayMsg({ text: "We haven't received confirmation yet. It can take a few minutes — refresh this page later.", ok: false })
      } catch (e) {
        setPayMsg({ text: errorText(e), ok: false })
      }
    }
    void check()
    return () => { stop = true }
  }, [paymentId]) // eslint-disable-line react-hooks/exhaustive-deps

  async function act(fn: () => Promise<unknown>, done: string | ((out: unknown) => string)) {
    setError(null)
    setMsg(null)
    try { const out = await fn(); setMsg(typeof done === "string" ? done : done(out)); load() } catch (e) { setError(errorText(e)) }
  }

  if (!list) return error ? <ErrorState message={error} /> : <LoadingState />
  const isTutor = list.some((b) => b.role === "tutor")
  const shown = list.filter((b) => b.role === tab).sort((a, b) => {
    const open = (x: Booking) => ["pending_guardian", "requested", "accepted"].includes(x.status)
    return open(a) === open(b) ? (open(a) ? a.start_at.localeCompare(b.start_at) : b.start_at.localeCompare(a.start_at)) : open(a) ? -1 : 1
  })

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <header>
        <h1 className="flex items-center gap-2 text-3xl font-black text-[var(--navy)]"><CalendarDays className="h-8 w-8 text-[var(--orange)]" /> {t("Lessons")}</h1>
        <p className="mt-1 font-semibold text-[var(--text-secondary)]">{t("Times are shown in your device's time zone.")}</p>
        <Link href="/messages" className="mt-2 inline-flex items-center gap-1.5 text-sm font-black text-[var(--orange-text)] underline"><MessageCircle className="h-4 w-4" /> {t("Messages with tutors")}</Link>
      </header>
      {isTutor && (
        <div className="flex flex-wrap gap-2" role="tablist">
          {([["student", t("My lessons")], ["tutor", t("Teaching")]] as const).map(([k, l]) => <button key={k} type="button" role="tab" aria-selected={tab === k} onClick={() => setTab(k)} className={cn("rounded-xl px-4 py-2 text-sm font-bold", tab === k ? "bg-[var(--navy)] text-white" : "border border-[var(--border)] bg-white text-[var(--navy)]")}>{l}{k === "tutor" && ` (${list.filter((b) => b.role === "tutor" && b.status === "requested").length} new)`}</button>)}
        </div>
      )}
      {error && <ErrorState message={error} />}
      {msg && <SuccessState message={msg} />}
      {payMsg && (payMsg.ok ? <SuccessState message={payMsg.text} /> : <ErrorState message={payMsg.text} />)}
      {tab === "student" && <HomeworkToDo />}
      {tab === "student" && <MonthlyReportsList />}
      {tab === "student" && <Packages reload={pkgReload} />}
      {shown.length === 0 && <Card><EmptyState title={tab === "tutor" ? "No requests yet" : "No lessons yet"} text={tab === "tutor" ? "Requests from students appear here." : "Find a verified tutor and request a lesson."} action={tab === "student" ? <Link href="/tutors" className="btn-primary inline-flex items-center px-6">{t("Find Tutors")}</Link> : undefined} /></Card>}
      {shown.map((b) => (
        <BookingSummary key={b.id} b={b}>
          {tab === "student" ? <StudentActions b={b} act={act} /> : <TutorActions b={b} act={act} />}
        </BookingSummary>
      ))}
      <CalendarLink />
    </div>
  )
}

type Act = (fn: () => Promise<unknown>, done: string | ((out: unknown) => string)) => Promise<void>
const seriesMsg = (out: unknown) => (out as SeriesResult).message

function StudentActions({ b, act }: { b: Booking; act: Act }) {
  const t = useT()
  const future = new Date(b.start_at).getTime() > Date.now()
  return (
    <div className="space-y-2">
      <LessonTimeTools b={b} act={act} />
      <DisputeTools b={b} />
      {["pending_guardian", "requested", "accepted"].includes(b.status) && future && (
        <button type="button" onClick={() => { const r = window.prompt(t("Cancel this lesson? You can add a short reason (optional).")); if (r !== null) void act(() => api.cancelBooking(b.id, r), "Lesson cancelled.") }} className="btn-secondary min-h-0 px-3 py-1.5 text-sm text-[var(--error)]">{t("Cancel")}</button>
      )}
      {b.status === "completed" && (
        <Link href={`/tutors?tutor=${b.tutor_id}&duration=${b.duration_minutes}&subject=${encodeURIComponent(b.subject)}&like=${encodeURIComponent(b.start_at)}`}
          className="btn-secondary inline-flex min-h-0 items-center gap-1 px-3 py-1.5 text-sm"><Repeat className="h-4 w-4" /> {t("Book again")}</Link>
      )}
      {b.can_review && <ReviewForm b={b} act={act} />}
      {b.my_review && <p className="text-sm font-bold text-[var(--navy)]">{t("Your rating:")} {"★".repeat(b.my_review.rating)} {b.my_review.comment}</p>}
      {b.status === "completed" && b.student_is_minor && !b.my_review && <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("Your parent or guardian can rate this lesson.")}</p>}
    </div>
  )
}

export function ReviewForm({ b, act, send }: { b: Booking; act: Act; send?: (rating: number, comment: string) => Promise<unknown> }) {
  const t = useT()
  const [rating, setRating] = useState(0)
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const comment = String(new FormData(event.currentTarget).get("comment") || "")
    void act(() => (send ? send(rating, comment) : api.reviewTutor(b.id, rating, comment)), "Thank you for your review.")
  }
  return (
    <form method="post" onSubmit={submit} className="space-y-2 rounded-lg border border-[var(--border)] p-3">
      <p className="text-sm font-black text-[var(--navy)]">{t("How was the lesson?")}</p>
      <div className="flex gap-1" role="radiogroup" aria-label={t("Rating")}>
        {[1, 2, 3, 4, 5].map((n) => <button key={n} type="button" role="radio" aria-checked={rating === n} aria-label={t("{n} stars", { n })} onClick={() => setRating(n)} className={cn("text-2xl", n <= rating ? "text-[var(--orange)]" : "text-[var(--border)]")}>★</button>)}
      </div>
      <textarea name="comment" maxLength={1000} rows={2} dir="auto" placeholder={b.role === "guardian" ? t("What went well? (optional, shown as “A parent”)") : t("What went well? (optional, shown with your first name)")} className="w-full rounded-lg border border-[var(--border)] p-2 text-sm" />
      <button type="submit" disabled={!rating} className="btn-primary min-h-0 px-4 py-1.5 text-sm">{t("Send review")}</button>
    </form>
  )
}

function TutorActions({ b, act }: { b: Booking; act: Act }) {
  const t = useT()
  const [link, setLink] = useState(b.meeting_url ?? "")
  const ended = new Date(b.end_at).getTime() <= Date.now()
  return (
    <div className="flex flex-wrap items-center gap-2">
      {b.status === "requested" && b.series_waiting > 1 && (
        <>
          <button type="button" onClick={() => void act(() => api.acceptSeries(b.id), seriesMsg)} className="btn-primary inline-flex min-h-0 items-center gap-1 px-4 py-1.5 text-sm"><CheckCircle2 className="h-4 w-4" /> {t("Accept all {n} weekly lessons", { n: b.series_waiting })}</button>
          <button type="button" onClick={() => { const r = window.prompt(t("Reason for declining (shown to the student)")); if (r !== null) void act(() => api.declineSeries(b.id, r), seriesMsg) }} className="btn-secondary min-h-0 px-4 py-1.5 text-sm">{t("Decline all")}</button>
          <span className="w-full text-xs font-semibold text-[var(--text-secondary)]">{t("Or answer just this lesson:")}</span>
        </>
      )}
      {b.status === "requested" && (
        <>
          <button type="button" onClick={() => void act(() => api.acceptBooking(b.id), "Accepted. Add a meeting link so the student can join.")} className="btn-primary inline-flex min-h-0 items-center gap-1 px-4 py-1.5 text-sm"><CheckCircle2 className="h-4 w-4" /> {t("Accept")}</button>
          <button type="button" onClick={() => { const r = window.prompt(t("Reason for declining (shown to the student)")); if (r !== null) void act(() => api.declineBooking(b.id, r), "Declined.") }} className="btn-secondary min-h-0 px-4 py-1.5 text-sm">{t("Decline")}</button>
        </>
      )}
      {b.status === "accepted" && !ended && (
        <form method="post" onSubmit={(e) => { e.preventDefault(); void act(() => api.setMeeting(b.id, link.trim()), "Meeting link saved.") }} className="flex w-full flex-wrap gap-2">
          <input value={link} onChange={(e) => setLink(e.target.value)} type="url" placeholder={t("https://meet.jit.si/… or Google Meet / Zoom link")} aria-label={t("Meeting link")} className="h-9 min-w-0 flex-1 rounded-lg border border-[var(--border)] px-2 text-sm" />
          <button type="submit" className="btn-secondary min-h-0 px-3 py-1.5 text-sm">{t("Save link")}</button>
          <button type="button" onClick={() => { const r = window.prompt("Cancel this confirmed lesson? Tell the student why."); if (r) void act(() => api.declineBooking(b.id, r), "Lesson cancelled.") }} className="btn-secondary min-h-0 px-3 py-1.5 text-sm text-[var(--error)]">{t("Cancel lesson")}</button>
        </form>
      )}
      {b.status === "accepted" && ended && <button type="button" onClick={() => void act(() => api.completeBooking(b.id), "Marked as completed.")} className="btn-primary min-h-0 px-4 py-1.5 text-sm">{t("Mark as completed")}</button>}
      <div className="w-full"><LessonTimeTools b={b} act={act} /></div>
      <div className="w-full"><DisputeTools b={b} act={act} /></div>
    </div>
  )
}
