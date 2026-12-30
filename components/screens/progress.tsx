"use client"

/** Learner progress report (7 or 30 days). Also shown to parents in Family. */
import { useEffect, useState } from "react"
import { TrendingUp } from "lucide-react"

import { AchievementsView } from "@/components/achievements"
import { WeeklyGoalCard } from "@/components/screens/goals"
import { Card, EmptyState, ErrorState, LoadingState } from "@/components/shell"
import { api, ApiError, LearnerReport } from "@/lib/api"
import { cn } from "@/lib/utils"
import { useI18n, useT } from "@/components/i18n-provider"

export function ProgressScreen() {
  const t = useT()
  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <header>
        <h1 className="flex items-center gap-2 text-3xl font-black text-[var(--navy)]"><TrendingUp className="h-8 w-8 text-[var(--orange)]" /> {t("My progress")}</h1>
        <p className="mt-1 font-semibold text-[var(--text-secondary)]">{t("Counted from what you actually did — nothing is estimated.")}</p>
      </header>
      <WeeklyGoalCard />
      <AchievementsView load={() => api.myAchievements()} />
      <ReportView load={(d) => api.myReport(d)} />
    </div>
  )
}

export function ReportView({ load }: { load: (days: 7 | 30) => Promise<LearnerReport> }) {
  const t = useT()
  const { locale } = useI18n()
  const [days, setDays] = useState<7 | 30>(7)
  const [r, setR] = useState<LearnerReport | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => { setR(null); load(days).then(setR).catch((e) => setError(e instanceof ApiError ? e.message : "Could not load the report.")) }, [days]) // eslint-disable-line react-hooks/exhaustive-deps

  if (error) return <ErrorState message={error} />
  const max = r ? Math.max(1, ...r.activity.map((a) => a.ai_messages + a.practice_sets + a.exams)) : 1
  return (
    <div className="space-y-4">
      <div className="flex gap-2" role="tablist">
        {([7, 30] as const).map((d) => <button key={d} type="button" role="tab" aria-selected={days === d} onClick={() => setDays(d)} className={cn("rounded-xl px-4 py-2 text-sm font-bold", days === d ? "bg-[var(--navy)] text-white" : "border border-[var(--border)] bg-white text-[var(--navy)]")}>{t("Last {n} days", { n: d })}</button>)}
      </div>
      {!r ? <LoadingState /> : (
        <>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            {[[t("Active days"), `${r.days_active} / ${r.days}`], [t("AI tutor messages"), r.ai_messages], [t("Practice sets"), r.practice_sets], [t("Quizzes finished"), r.exams_finished]].map(([l, v]) => (
              <Card key={String(l)} className="p-4 text-center"><p className="text-2xl font-black text-[var(--navy)]">{v}</p><p className="text-xs font-bold text-[var(--text-secondary)]">{l}</p></Card>
            ))}
          </div>
          <Card className="space-y-2">
            <h2 className="font-black text-[var(--navy)]">{t("Daily activity")}</h2>
            <div className="flex h-32 items-end gap-[2px]" role="img" aria-label={t("Activity over the last {n} days", { n: r.days })}>
              {r.activity.map((a) => {
                const total = a.ai_messages + a.practice_sets + a.exams
                return (
                  <div key={a.date} className="flex h-full flex-1 flex-col justify-end" title={`${new Date(a.date).toLocaleDateString(locale)}: ${t("{ai} AI, {p} practice, {q} quizzes", { ai: a.ai_messages, p: a.practice_sets, q: a.exams })}`}>
                    <div className={cn("w-full rounded-t", total ? "bg-[var(--orange)]" : "bg-[var(--soft-blue)]")} style={{ height: `${total ? Math.max(6, (100 * total) / max) : 3}%` }} />
                  </div>
                )
              })}
            </div>
            <div className="flex justify-between text-[10px] font-bold text-[var(--text-muted)]"><span>{new Date(r.period_start).toLocaleDateString(locale)}</span><span>{new Date(r.period_end).toLocaleDateString(locale)}</span></div>
          </Card>
          <Card className="space-y-2">
            <h2 className="font-black text-[var(--navy)]">{t("Quiz and exam results")}</h2>
            {r.subjects.length === 0 ? <EmptyState title={t("No quizzes in this period")} text="Finished quizzes and chapter practice show up here." /> : r.subjects.map((s) => (
              <div key={`${s.grade}-${s.subject}`}>
                <div className="flex justify-between text-sm font-bold text-[var(--navy)]"><span>{t("Grade {n}", { n: s.grade })} · {t(s.subject)}</span><span>{s.average_percent}% · {t("{n} finished", { n: s.attempts })}</span></div>
                <div className="mt-1 h-2.5 rounded-full bg-[var(--soft-blue)]"><div className={cn("h-full rounded-full", s.average_percent >= 60 ? "bg-[var(--green)]" : "bg-[var(--orange)]")} style={{ width: `${s.average_percent}%` }} /></div>
              </div>
            ))}
            {r.strongest && <p className="text-sm font-semibold text-[var(--green-dark)]">{t("Strongest:")} {t(r.strongest)}</p>}
            {r.needs_practice && <p className="text-sm font-semibold text-[var(--orange-text)]">{t("Could use more practice:")} {t(r.needs_practice)}</p>}
          </Card>
          <Card className="grid gap-2 p-4 text-sm font-semibold text-[var(--navy)] sm:grid-cols-2">
            <p>{t("Practice answers checked:")} {r.practice_checked ? t("{n} of {total} correct", { n: r.practice_correct, total: r.practice_checked }) : t("none yet")}</p>
            <p>{t("Tutor lessons completed:")} {r.lessons_completed}</p>
          </Card>
        </>
      )}
    </div>
  )
}
