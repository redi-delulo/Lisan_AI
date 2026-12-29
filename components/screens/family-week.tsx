"use client"

// Parents: each child's last 7 days next to the week before, streak, class homework and what is waiting.
// The same summary as "This week" in the app (mobile/lib/screens/family_week.dart). Data: GET /family/weekly.
import { useCallback, useEffect, useState } from "react"
import { ArrowDown, ArrowUp, CheckCircle2, Circle, Flame } from "lucide-react"

import { DailyBars } from "@/components/charts"
import { useI18n, useT } from "@/components/i18n-provider"
import { Card, ErrorState } from "@/components/shell"
import { HOW } from "@/components/screens/bookings"
import { api, ApiError, FamilyWeekChild } from "@/lib/api"
import { cn } from "@/lib/utils"

export function FamilyWeek({ reload, onOpenChild }: { reload: number; onOpenChild: (id: string) => void }) {
  const t = useT()
  const [kids, setKids] = useState<FamilyWeekChild[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const load = useCallback(() => {
    setError(null)
    api.familyWeek().then((r) => setKids(r.children)).catch((e) => setError(e instanceof ApiError ? e.message : t("Something went wrong. Please try again.")))
  }, [t])
  useEffect(() => { load() }, [load, reload])

  if (error) return <ErrorState message={error} onRetry={load} />
  if (!kids || kids.length === 0) return null
  return (
    <section aria-labelledby="family-week" className="space-y-3">
      <h2 id="family-week" className="text-xl font-black text-[var(--navy)]">{t("This week")}</h2>
      <div className="grid gap-4 lg:grid-cols-2">
        {kids.map((k) => <ChildWeek key={k.id} k={k} onOpen={() => onOpenChild(k.id)} />)}
      </div>
    </section>
  )
}

function ChildWeek({ k, onOpen }: { k: FamilyWeekChild; onOpen: () => void }) {
  const t = useT()
  const { locale } = useI18n()
  const due = (iso: string) => new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeStyle: "short" }).format(new Date(iso))
  const now = k.this_week
  const before = k.last_week
  const points = k.activity.map((d) => ({ date: d.date, value: d.ai_messages + d.practice_sets + d.exams }))
  return (
    <Card className="space-y-4">
      <div className="flex items-center justify-between gap-3">
        <h3 className="truncate text-lg font-black text-[var(--navy)]">{k.name}</h3>
        {k.streak > 0 && (
          <span className="inline-flex items-center gap-1 font-black text-[var(--navy)]">
            <Flame className="h-5 w-5 text-[#c2410c]" aria-hidden />
            <span aria-hidden>{k.streak}</span>
            <span className="sr-only">{t("{n}-day streak", { n: k.streak })}</span>
          </span>
        )}
      </div>
      <DailyBars title={t("Things done each day")} points={points} total={t("Active on {n} of 7 days", { n: now.days_active })} />
      <dl className="grid grid-cols-2 gap-2">
        <Stat label={t("Days active")} now={now.days_active} before={before.days_active} />
        <Stat label={t("AI tutor messages")} now={now.ai_messages} before={before.ai_messages} />
        <Stat label={t("Practice sets")} now={now.practice_sets} before={before.practice_sets} />
        <Stat label={t("Quizzes finished")} now={now.exams_finished} before={before.exams_finished} />
      </dl>
      {(now.exam_average_percent !== null || k.needs_practice) && (
        <div className="space-y-1 text-sm font-bold">
          {now.exam_average_percent !== null && <p className="text-[var(--navy)]">{t("Average quiz score: {n}%", { n: now.exam_average_percent })}</p>}
          {k.needs_practice && <p className="text-[#c2410c]">{t("Needs practice: {subject}", { subject: t(k.needs_practice) })}</p>}
        </div>
      )}
      {k.homework.length > 0 && (
        <div>
          <h4 className="text-sm font-black text-[var(--navy)]">{t("Homework")}</h4>
          <ul className="mt-1 divide-y divide-[var(--border)]">
            {k.homework.map((h, i) => (
              <li key={i} className="flex items-center gap-2 py-2 text-sm">
                {h.status === "done"
                  ? <CheckCircle2 className="h-4 w-4 shrink-0 text-[var(--green-dark)]" aria-label={t("Done")} />
                  : <Circle className="h-4 w-4 shrink-0 text-[var(--text-secondary)]" aria-hidden />}
                <span className="min-w-0 flex-1 truncate font-semibold text-[var(--navy)]">{h.title} · {h.class_name}</span>
                <span className="shrink-0 text-xs font-bold text-[var(--text-secondary)]">
                  {h.status === "done"
                    ? [h.best_percent !== null ? `${h.best_percent}%` : t("Done"), h.late ? t("late") : null].filter(Boolean).join(" · ")
                    : h.due_at ? t("Due {date}", { date: due(h.due_at) }) : t("Not yet")}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
      {k.tutor_lessons.length > 0 && (
        <div>
          <h4 className="text-sm font-black text-[var(--navy)]">{t("Tutor lessons")}</h4>
          <ul className="mt-1 divide-y divide-[var(--border)]">
            {k.tutor_lessons.map((l) => (
              <li key={l.id} className="space-y-1 py-2 text-sm">
                <p className="font-bold text-[var(--navy)]">{l.subject}{l.tutor_name && ` · ${l.tutor_name}`} <span className="text-xs text-[var(--text-secondary)]">· {due(l.start_at)}</span></p>
                {l.report ? (
                  <div className="space-y-0.5 text-[var(--navy)]">
                    <p dir="auto"><span className="font-bold">{t("Covered")}:</span> {l.report.covered}</p>
                    {l.report.homework && <p dir="auto"><span className="font-bold">{t("Homework")}:</span> {l.report.homework}</p>}
                    {l.report.how_it_went && <span className={cn("inline-block rounded-full px-2 py-0.5 text-xs font-black", HOW[l.report.how_it_went][1])}>{t(HOW[l.report.how_it_went][0])}</span>}
                  </div>
                ) : <p className="text-xs font-semibold text-[var(--text-secondary)]">{l.status === "completed" ? t("No lesson report yet.") : t("Not marked as completed yet.")}</p>}
                {l.rating !== null && <p className="text-xs font-bold text-[var(--navy)]">{t("Your rating:")} {"★".repeat(l.rating)}</p>}
                {l.can_rate && <p className="text-xs font-bold text-[var(--orange-text)]">{t("You can rate this lesson in Manage → Tutor lessons.")}</p>}
              </li>
            ))}
          </ul>
        </div>
      )}
      {(k.tutor_homework ?? []).length > 0 && (
        <div data-testid="week-tutor-homework">
          <h4 className="text-sm font-black text-[var(--navy)]">{t("Homework from tutors")}</h4>
          <ul className="mt-1 divide-y divide-[var(--border)]">
            {(k.tutor_homework ?? []).map((h) => (
              <li key={h.id} className="flex flex-wrap justify-between gap-2 py-2 text-sm">
                <span className="font-bold text-[var(--navy)]" dir="auto">{h.title} <span className="text-xs text-[var(--text-secondary)]">· {h.subject} · {due(h.due_at)}</span></span>
                <span className={cn("text-xs font-black", h.marked ? "text-[var(--green-dark)]" : h.handed_in ? "text-[var(--navy)]" : h.overdue ? "text-[var(--error)]" : "text-[var(--text-secondary)]")}>
                  {h.marked ? (h.score !== null ? t("Marked: {n} out of 100", { n: h.score }) : t("Marked")) : h.handed_in ? (h.late ? t("Handed in late") : t("Handed in")) : h.overdue ? t("Not handed in, and the due date has passed.") : t("Not handed in yet.")}
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
      {k.waiting.lesson_approvals > 0 && (
        <p className="text-sm font-black text-[#c2410c]">{t("{n} tutor lesson(s) waiting for your approval", { n: k.waiting.lesson_approvals })}</p>
      )}
      <button type="button" onClick={onOpen} className="btn-secondary w-full">{t("Manage")}</button>
    </Card>
  )
}

function Stat({ label, now, before }: { label: string; now: number; before: number }) {
  const t = useT()
  const diff = now - before
  const change = diff === 0 ? t("same as last week") : diff > 0 ? t("{n} more than last week", { n: diff }) : t("{n} fewer than last week", { n: -diff })
  return (
    <div className="rounded-xl bg-[var(--soft-blue)] p-3">
      <dt className="text-xs font-semibold text-[var(--text-secondary)]">{label}</dt>
      <dd className="flex items-center gap-1.5">
        <span className="text-2xl font-black text-[var(--navy)]">{now}</span>
        {diff !== 0 && (
          <span aria-hidden className={`inline-flex items-center text-sm font-black ${diff > 0 ? "text-[var(--green-dark)]" : "text-[var(--text-secondary)]"}`}>
            {diff > 0 ? <ArrowUp className="h-4 w-4" /> : <ArrowDown className="h-4 w-4" />}{Math.abs(diff)}
          </span>
        )}
        <span className="sr-only">{change}</span>
      </dd>
    </div>
  )
}
