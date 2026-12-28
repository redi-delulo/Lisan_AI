"use client"

/** Teachers: who in this class needs help and why, this week's study, and each homework's results
 * (GET /classes/{id}/report; backend/app/reports/classroom.py). */
import { useEffect, useState } from "react"
import { AlertTriangle, CheckCircle2, Download } from "lucide-react"

import { useI18n, useT } from "@/components/i18n-provider"
import { ErrorState, LoadingState } from "@/components/shell"
import { api, ApiError, ClassReport } from "@/lib/api"

const REASONS: Record<string, string> = {
  missing: "Missed homework",
  low: "Low homework scores",
  inactive: "Not studied this week",
}

export function ClassReportView({ classId, reload }: { classId: string; reload: number }) {
  const t = useT()
  const { locale } = useI18n()
  const [r, setR] = useState<ClassReport | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    setError(null)
    api.classReport(classId).then(setR).catch((e) => setError(e instanceof ApiError ? e.message : t("Something went wrong. Please try again.")))
  }, [classId, reload, t])
  if (error) return <ErrorState message={error} />
  if (!r) return <LoadingState />
  if (r.summary.students === 0) return null
  const day = (iso: string) => new Intl.DateTimeFormat(locale, { dateStyle: "medium" }).format(new Date(`${iso}T12:00:00`))
  const help = r.students.filter((s) => s.needs_help.length > 0)
  const tiles: Array<[string, string]> = [
    [t("Students"), String(r.summary.students)],
    [t("Studied this week"), r.summary.sharing_week ? `${r.summary.active_this_week}/${r.summary.sharing_week}` : "—"],
    [t("Homework done"), r.summary.completion_percent === null ? "—" : `${r.summary.completion_percent}%`],
    [t("Average score"), r.summary.average_percent === null ? "—" : `${r.summary.average_percent}%`],
  ]
  return (
    <section aria-labelledby={`report-${classId}`} className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <h4 id={`report-${classId}`} className="me-auto font-black text-[var(--navy)]">{t("This week")}</h4>
        <a href={`/api/v1/classes/${encodeURIComponent(classId)}/report.csv`} download className="btn-secondary inline-flex min-h-0 items-center gap-1 px-3 py-2 text-sm">
          <Download className="h-4 w-4" aria-hidden /> {t("Download spreadsheet")}
        </a>
      </div>
      <dl className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        {tiles.map(([label, value]) => (
          <div key={label} className="rounded-xl bg-[var(--soft-blue)] p-3">
            <dt className="text-xs font-semibold text-[var(--text-secondary)]">{label}</dt>
            <dd className="text-2xl font-black text-[var(--navy)]">{value}</dd>
          </div>
        ))}
      </dl>
      {r.summary.sharing_week < r.summary.students && (
        <p className="text-xs font-semibold text-[var(--text-secondary)]">{t("{n} students joined before they were asked to share their week, so you see only their homework.", { n: r.summary.students - r.summary.sharing_week })}</p>
      )}
      <div>
        <h5 className="mb-2 flex items-center gap-2 text-sm font-black text-[var(--navy)]">
          {help.length ? <AlertTriangle className="h-4 w-4 text-[#b45309]" aria-hidden /> : <CheckCircle2 className="h-4 w-4 text-[var(--green-dark)]" aria-hidden />}
          {help.length ? t("Needs help: {n}", { n: help.length }) : t("Everyone is on track this week.")}
        </h5>
        {help.length > 0 && (
          <ul className="divide-y divide-[var(--border)] rounded-xl border border-[var(--border)]">
            {help.map((s) => (
              <li key={s.student_id} className="flex flex-wrap items-center gap-x-3 gap-y-1 p-3 text-sm">
                <span className="min-w-0 flex-1 font-bold text-[var(--navy)]">{s.name}</span>
                <span className="flex flex-wrap gap-1">
                  {s.needs_help.map((k) => <span key={k} className="rounded-full bg-[var(--warning-bg)] px-2 py-0.5 text-xs font-bold text-[var(--orange-text)]">{t(REASONS[k] ?? k)}</span>)}
                </span>
                <span className="w-full text-xs font-semibold text-[var(--text-secondary)]">
                  {[
                    s.homework_missing ? t("{n} homework missed", { n: s.homework_missing }) : null,
                    s.homework_average_percent !== null ? t("Homework average {n}%", { n: s.homework_average_percent }) : null,
                    !s.shares_week ? t("Week not shared") : t("Studied {n} of 7 days", { n: s.days_active_7 ?? 0 }),
                    !s.shares_week ? null : s.last_active ? t("Last studied {date}", { date: day(s.last_active) }) : t("No study in the last 60 days"),
                  ].filter(Boolean).join(" · ")}
                </span>
              </li>
            ))}
          </ul>
        )}
      </div>
      {r.homework.length > 0 && (
        <div className="relative overflow-x-auto" tabIndex={0} role="region" aria-label={t("Homework results")}>
          <table className="w-full min-w-[28rem] text-sm">
            <caption className="mb-1 text-start text-sm font-black text-[var(--navy)]">{t("Homework results")}</caption>
            <thead><tr className="border-b border-[var(--border)] text-xs font-black uppercase text-[var(--text-secondary)]">
              <th scope="col" className="py-2 pe-3 text-start">{t("Homework")}</th><th scope="col" className="px-2 py-2 text-start">{t("Done")}</th>
              <th scope="col" className="px-2 py-2 text-start">{t("Missed")}</th><th scope="col" className="px-2 py-2 text-start">{t("Late")}</th>
              <th scope="col" className="px-2 py-2 text-start">{t("Average score")}</th>
            </tr></thead>
            <tbody>
              {r.homework.map((h) => (
                <tr key={h.id} className="border-b border-[var(--border)] font-semibold text-[var(--navy)]">
                  <th scope="row" className="py-2 pe-3 text-start font-bold">{h.title}</th>
                  <td className="px-2 py-2">{h.done}/{r.summary.students}</td><td className="px-2 py-2">{h.missing}</td><td className="px-2 py-2">{h.late}</td>
                  <td className="px-2 py-2">{h.average_percent === null ? "—" : `${h.average_percent}%`}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
