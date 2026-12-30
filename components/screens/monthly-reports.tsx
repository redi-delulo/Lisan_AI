"use client"

/** Monthly tutor reports: tutors write one per student each month; students and parents read them. */
import { FormEvent, useEffect, useState } from "react"
import { FileText } from "lucide-react"

import { useI18n, useT } from "@/components/i18n-provider"
import { Card, ErrorState, LoadingState, SuccessState } from "@/components/shell"
import { api, ApiError, MonthlyReport, StudentMonth } from "@/lib/api"

function errorText(e: unknown) {
  return e instanceof ApiError ? e.message : "Something went wrong. Please try again."
}

function ym(d: Date) {
  return `${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, "0")}`
}

function monthLabel(month: string, locale: string) {
  return new Intl.DateTimeFormat(locale, { month: "long", year: "numeric", timeZone: "UTC" }).format(new Date(`${month}-01T00:00:00Z`))
}

/** For tutors, on the Teach page. */
export function MonthlyReportsPanel() {
  const t = useT()
  const { locale } = useI18n()
  const now = new Date()
  const last = ym(new Date(Date.UTC(now.getUTCFullYear(), now.getUTCMonth() - 1, 1)))
  const months = [last, ym(now)]
  const [month, setMonth] = useState(last)
  const [rows, setRows] = useState<StudentMonth[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => { setRows(null); api.tutorMonthlyStudents(month).then(setRows).catch((e) => setError(errorText(e))) }, [month])
  return (
    <Card className="space-y-3" data-testid="monthly-reports">
      <h2 className="flex items-center gap-2 text-xl font-black text-[var(--navy)]"><FileText className="h-5 w-5 text-[var(--orange)]" /> {t("Monthly reports")}</h2>
      <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("Each month, write a short note for each student you taught: what went well and what to work on next. The student reads it, or for a child, the parent.")}</p>
      <label className="block text-sm font-bold text-[var(--navy)]">{t("Month")}
        <select name="month" value={month} onChange={(e) => setMonth(e.target.value)} className="mt-1 h-10 rounded-lg border border-[var(--border)] px-3 text-sm font-semibold">
          {months.map((m) => <option key={m} value={m}>{monthLabel(m, locale)}</option>)}
        </select>
      </label>
      {error && <ErrorState message={error} />}
      {!rows ? <LoadingState /> : rows.length === 0 ? <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("No finished lessons that month, so there is nothing to write.")}</p> : (
        rows.map((r) => <ReportForm key={`${month}-${r.student_id}`} month={month} row={r} />)
      )}
    </Card>
  )
}

function ReportForm({ month, row }: { month: string; row: StudentMonth }) {
  const t = useT()
  const [progress, setProgress] = useState(row.report?.progress ?? "")
  const [next, setNext] = useState(row.report?.next_steps ?? "")
  const [saved, setSaved] = useState(!!row.report)
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  async function save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    setMsg(null)
    try {
      await api.writeMonthlyReport({ student_id: row.student_id, month, progress, next_steps: next })
      setMsg(saved ? t("Report updated.") : t("Report sent."))
      setSaved(true)
    } catch (err) { setError(errorText(err)) } finally { setBusy(false) }
  }
  const box = "mt-1 w-full rounded-lg border border-[var(--border)] p-2 text-sm"
  return (
    <form method="post" onSubmit={save} className="space-y-2 rounded-xl border border-[var(--border)] p-3">
      <p className="font-black text-[var(--navy)]">{row.student_name} <span className="text-sm font-semibold text-[var(--text-secondary)]">· {t(row.lessons === 1 ? "1 lesson" : "{n} lessons", { n: row.lessons })}</span>{saved && <span className="ms-2 text-xs font-black text-[var(--green-dark)]">{t("Sent")}</span>}</p>
      <label className="block text-sm font-bold text-[var(--navy)]">{t("Progress this month")}
        <textarea name="progress" value={progress} onChange={(e) => setProgress(e.target.value)} required minLength={20} maxLength={2000} rows={3} dir="auto" className={box} />
      </label>
      <label className="block text-sm font-bold text-[var(--navy)]">{t("What to work on next (optional)")}
        <textarea name="next_steps" value={next} onChange={(e) => setNext(e.target.value)} maxLength={1000} rows={2} dir="auto" className={box} />
      </label>
      {error && <ErrorState message={error} />}
      {msg && <SuccessState message={msg} />}
      <button type="submit" disabled={busy} className="btn-primary min-h-0 px-4 py-2 text-sm">{saved ? t("Update report") : t("Send report")}</button>
    </form>
  )
}

/** For students (Lessons) and parents (Family → child). Shows nothing when there are no reports. */
export function MonthlyReportsList({ childId }: { childId?: string }) {
  const t = useT()
  const { locale } = useI18n()
  const [list, setList] = useState<MonthlyReport[] | null>(null)
  useEffect(() => { (childId ? api.childMonthlyReports(childId) : api.myMonthlyReports()).then(setList).catch(() => setList([])) }, [childId])
  if (!list || list.length === 0) return null
  return (
    <Card className="space-y-3" data-testid="my-monthly-reports">
      <h2 className="flex items-center gap-2 text-lg font-black text-[var(--navy)]"><FileText className="h-5 w-5 text-[var(--orange)]" /> {t("Monthly reports from tutors")}</h2>
      {list.map((r) => (
        <article key={r.id} className="rounded-xl border border-[var(--border)] p-3">
          <p className="font-black text-[var(--navy)]">{monthLabel(r.month, locale)} · {r.tutor_name}</p>
          <p className="text-xs font-semibold text-[var(--text-secondary)]">{t(r.lessons === 1 ? "1 lesson" : "{n} lessons", { n: r.lessons })}</p>
          <p className="mt-2 whitespace-pre-wrap text-sm text-[var(--navy)]" dir="auto">{r.progress}</p>
          {r.next_steps && <p className="mt-2 whitespace-pre-wrap text-sm text-[var(--navy)]" dir="auto"><span className="font-black">{t("Next:")} </span>{r.next_steps}</p>}
        </article>
      ))}
    </Card>
  )
}
