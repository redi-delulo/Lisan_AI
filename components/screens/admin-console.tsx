"use client"

/** Admin overview (reports:read) and moderation queue (moderation:manage). */
import Link from "next/link"
import { useCallback, useEffect, useState } from "react"

import { useT } from "@/components/i18n-provider"
import { Card, EmptyState, ErrorState, LoadingState, SuccessState } from "@/components/shell"
import { api, ApiError, ModReport, Overview } from "@/lib/api"
import { cn } from "@/lib/utils"
import { DailyBars, ReviewProgress } from "@/components/charts"

function errorText(e: unknown) {
  if (e instanceof ApiError) return e.mfaSetupRequired ? "Turn on 2-step verification on your Profile page to do this." : e.message
  return "Something went wrong."
}

function Stat({ label, value, href, warn }: { label: string; value: string | number; href?: string; warn?: boolean }) {
  const t = useT()
  const inner = <Card className={cn("h-full p-4", warn && "border-[var(--orange)]")}><p className={cn("text-2xl font-black", warn ? "text-[var(--orange-text)]" : "text-[var(--navy)]")}>{value}</p><p className="text-xs font-bold text-[var(--text-secondary)]">{t(label)}</p></Card>
  return href ? <Link href={href} className="block">{inner}</Link> : inner
}

const REVIEW_LABELS: Record<string, string> = {
  siltigna_entries: "Siltigna words and proverbs", siltigna_suggestions: "Siltigna suggestions and answers", questions: "Exam questions",
  chapters: "Textbook chapters", lessons: "Lessons",
}
/** Listed so the labels are translated. */
export const REVIEW_TEXTS = (t: (s: string) => string) => [t("Siltigna words and proverbs"), t("Siltigna suggestions and answers"), t("Exam questions"), t("Textbook chapters"), t("Lessons")]

export function OverviewPanel() {
  const t = useT()
  const birr = (c: number) => t("{n} Birr", { n: (c / 100).toLocaleString(undefined, { maximumFractionDigits: 0 }) })
  const [days, setDays] = useState<7 | 30 | 90>(30)
  const [o, setO] = useState<Overview | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => { setO(null); api.adminOverview(days).then(setO).catch((e) => setError(errorText(e))) }, [days])
  if (error) return <ErrorState message={error} />
  return (
    <div className="space-y-4">
      <div className="flex gap-2">
        {([7, 30, 90] as const).map((d) => <button key={d} type="button" onClick={() => setDays(d)} className={cn("rounded-xl px-4 py-2 text-sm font-bold", days === d ? "bg-[var(--navy)] text-white" : "border border-[var(--border)] bg-white text-[var(--navy)]")}>{t("{n} days", { n: d })}</button>)}
      </div>
      {!o ? <LoadingState /> : (
        <>
          <h3 className="font-black text-[var(--navy)]">{t("Needs attention")}</h3>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Stat label="Open safety reports" value={o.open_reports} warn={o.open_reports > 0} />
            <Stat label="Tutor applications waiting" value={o.tutor_applications_waiting} href="/tutor-verification" warn={o.tutor_applications_waiting > 0} />
            {o.money && <Stat label="Payouts to send" value={o.money.payouts_waiting} href="/finance" warn={o.money.payouts_waiting > 0} />}
            {o.money && <Stat label="Refunds to send" value={o.money.refunds_waiting} href="/finance" warn={o.money.refunds_waiting > 0} />}
          </div>
          <h3 className="font-black text-[var(--navy)]">{t("People")}</h3>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Stat label="All accounts" value={o.users_total} />
            <Stat label={t("New in {n} days", { n: o.days })} value={o.new_users} />
            <Stat label={t("Active learners ({n} days)", { n: o.days })} value={o.active_learners} />
            <Stat label="Students · parents · tutors" value={`${o.users_by_role.student ?? 0} · ${o.users_by_role.parent ?? 0} · ${o.users_by_role.teacher ?? 0}`} />
          </div>
          <h3 className="font-black text-[var(--navy)]">{t("Trends ({n} days)", { n: o.days })}</h3>
          <div className="grid gap-3 md:grid-cols-2">
            <DailyBars title={t("New accounts per day")} points={o.new_users_by_day} total={o.new_users.toLocaleString()} />
            <DailyBars title={t("Active learners per day")} points={o.active_learners_by_day} total={o.active_learners.toLocaleString()} />
            <DailyBars title={t("AI tutor messages per day")} points={o.ai_messages_by_day} total={o.ai_messages.toLocaleString()} />
            <DailyBars title={t("AI cost per day (estimate, USD)")} points={o.ai_cost_by_day} format={(v) => `$${v.toFixed(2)}`} total={`$${o.ai_cost_usd.toFixed(2)}`} />
            {o.money && o.payments_by_day && <DailyBars title={t("Payments received per day")} points={o.payments_by_day} format={birr} total={birr(o.money.received_cents)} />}
          </div>
          <ReviewProgress rows={o.review_progress.map((r) => ({ ...r, label: REVIEW_LABELS[r.key] ?? r.key }))} />
          <h3 className="font-black text-[var(--navy)]">{t("Learning ({n} days)", { n: o.days })}</h3>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Stat label="AI tutor messages" value={o.ai_messages.toLocaleString()} />
            <Stat label="Practice sets" value={o.practice_sets.toLocaleString()} />
            <Stat label="Quizzes finished" value={o.exams_finished} />
            <Stat label="Average quiz score" value={o.exam_average_percent === null ? "—" : `${o.exam_average_percent}%`} />
            <Stat label="AI cost (estimate, USD)" value={`$${o.ai_cost_usd.toFixed(2)}`} />
            <Stat label="Published textbooks" value={o.textbooks_published} />
            <Stat label="Approved questions" value={o.questions_approved} />
            <Stat label="Published exams" value={o.exams_published} />
            <Stat label="Open classes" value={o.classes_active} />
            <Stat label={t("Homework set ({n} days)", { n: o.days })} value={o.homework_set} />
          </div>
          <h3 className="font-black text-[var(--navy)]">{t("Tutors")}</h3>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <Stat label="Live tutors" value={o.tutors_live} />
            <Stat label={t("Lesson requests ({n} days)", { n: o.days })} value={o.bookings_requested} />
            <Stat label={t("Lessons completed ({n} days)", { n: o.days })} value={o.lessons_completed} />
            <Stat label="Average rating" value={o.average_tutor_rating === null ? "—" : `${o.average_tutor_rating} ★`} />
          </div>
          {o.money && (
            <>
              <h3 className="font-black text-[var(--navy)]">{t("Money ({n} days)", { n: o.days })}</h3>
              <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
                <Stat label="Received" value={birr(o.money.received_cents)} href="/finance" />
                <Stat label="Lisan share of lessons (25%)" value={birr(o.money.lesson_fees_cents)} />
                <Stat label="Memberships" value={birr(o.money.membership_cents)} />
                <Stat label="Active paid plans" value={Object.entries(o.money.active_subscriptions).map(([k, v]) => `${t(k)} ${v}`).join(" · ") || "0"} />
              </div>
            </>
          )}
        </>
      )}
    </div>
  )
}

const REASON: Record<string, string> = { unsafe: "Unsafe", inappropriate: "Inappropriate", contact_outside: "Contact/pay outside Lisan", harassment: "Harassment", wrong_information: "Wrong information", spam: "Spam", other: "Other" }

export function ModerationPanel() {
  const t = useT()
  const [status, setStatus] = useState<"open" | "resolved" | "dismissed">("open")
  const [list, setList] = useState<ModReport[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const load = useCallback(() => { setList(null); api.moderationReports(status).then(setList).catch((e) => setError(errorText(e))) }, [status])
  useEffect(load, [load])

  async function decide(r: ModReport, decision: "resolved" | "dismissed", hide = false) {
    const note = window.prompt(decision === "dismissed" ? t("Why is no action needed?") : hide ? t("Note (the review will be hidden)") : t("What did you do?"))
    if (!note || note.trim().length < 3) return
    setError(null)
    try { await api.resolveReport(r.id, { decision, note: note.trim(), hide_review: hide }); setMsg(t("Saved.")); load() } catch (e) { setError(errorText(e)) }
  }

  return (
    <div className="space-y-3">
      <div className="flex gap-2">
        {(["open", "resolved", "dismissed"] as const).map((s) => <button key={s} type="button" onClick={() => setStatus(s)} className={cn("rounded-xl px-4 py-2 text-sm font-bold capitalize", status === s ? "bg-[var(--navy)] text-white" : "border border-[var(--border)] bg-white text-[var(--navy)]")}>{t(s)}</button>)}
      </div>
      {error && <ErrorState message={error} />}
      {msg && <SuccessState message={msg} />}
      {!list ? <LoadingState /> : list.length === 0 ? <Card><EmptyState title={t("Nothing here")} text={status === "open" ? t("No open reports. 🎉") : t("No reports with this status.")} /></Card> : list.map((r) => (
        <Card key={r.id} className={cn("space-y-2 p-4", r.reporter_is_minor && "border-[var(--orange)]")}>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="font-black text-[var(--navy)]">{t(REASON[r.reason] ?? r.reason)} · {r.target_type === "ai_message" ? t("AI answer") : t(r.target_type)}</p>
            <span className="text-xs font-bold text-[var(--text-secondary)]">{new Date(r.created_at).toLocaleString()} · {t("by {name}", { name: r.reporter })}{r.reporter_is_minor && <span className="ms-1 rounded-full bg-[var(--warning-bg)] px-2 py-0.5 text-[var(--orange-text)]">{t("under 18")}</span>}</span>
          </div>
          <p className="rounded-lg bg-[var(--soft-blue)] p-2 text-sm text-[var(--navy)]" dir="auto">{r.target_summary}</p>
          {r.details && <p className="text-sm font-semibold text-[var(--navy)]" dir="auto">“{r.details}”</p>}
          {r.resolution_note && <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("Result: {note}", { note: r.resolution_note })}</p>}
          {status === "open" && (
            <div className="flex flex-wrap gap-2">
              {r.target_type === "review" && !r.review_hidden && <button type="button" onClick={() => void decide(r, "resolved", true)} className="btn-primary min-h-0 px-3 py-1.5 text-sm">{t("Hide review")}</button>}
              {r.tutor_id && <Link href="/tutor-verification" className="btn-secondary min-h-0 px-3 py-1.5 text-sm">{t("Open tutor verification (suspend)")}</Link>}
              <button type="button" onClick={() => void decide(r, "resolved")} className="btn-secondary min-h-0 px-3 py-1.5 text-sm">{t("Mark handled")}</button>
              <button type="button" onClick={() => void decide(r, "dismissed")} className="btn-secondary min-h-0 px-3 py-1.5 text-sm">{t("No action needed")}</button>
            </div>
          )}
        </Card>
      ))}
    </div>
  )
}
