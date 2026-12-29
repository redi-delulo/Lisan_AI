"use client"

/** A study plan towards an exam: choose subjects, time a day and study days; each day's practice tasks come from real results. */
import { FormEvent, useCallback, useEffect, useState } from "react"
import { useRouter } from "next/navigation"
import { CalendarCheck2, CheckCircle2, Circle, Loader2, Target } from "lucide-react"

import { Card, EmptyState, ErrorState, LoadingState, SuccessState } from "@/components/shell"
import { useI18n } from "@/components/i18n-provider"
import { ApiError, api, PlanOption, PlanTask, StudyPlanView } from "@/lib/api"
import { cn } from "@/lib/utils"

function errorText(e: unknown) {
  return e instanceof ApiError ? e.message : "Something went wrong. Please try again."
}

const field = "mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-3 text-sm font-semibold"

function PlanForm({ view, onSaved, onCancel }: { view: StudyPlanView; onSaved: (v: StudyPlanView) => void; onCancel?: () => void }) {
  const { t } = useI18n()
  const [opts, setOpts] = useState<PlanOption[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const p = view.plan
  const [days, setDays] = useState<string>(p?.days ?? "01234")
  const [remind, setRemind] = useState(view.reminder.on)
  const DAYS = [t("Mon"), t("Tue"), t("Wed"), t("Thu"), t("Fri"), t("Sat"), t("Sun")]
  useEffect(() => { api.studyPlanOptions().then(setOpts).catch((e) => setError(errorText(e))) }, [])
  if (!opts) return error ? <ErrorState message={error} /> : <LoadingState />
  if (opts.length === 0) return <Card><EmptyState title={t("No practice questions yet")} text={t("A study plan needs checked practice questions. Teachers are adding them; please come back soon.")} /></Card>
  const soon = new Date(Date.now() + 30 * 86400000).toISOString().slice(0, 10)
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const f = new FormData(e.currentTarget)
    const ids = f.getAll("subject").map(String)
    if (ids.length === 0) { setError(t("Choose at least one subject.")); return }
    if (!days) { setError(t("Choose at least one day.")); return }
    setBusy(true)
    setError(null)
    try {
      onSaved(await api.saveStudyPlan({ exam_name: String(f.get("exam")), exam_date: String(f.get("date")), grade_subject_ids: ids, minutes_per_day: Number(f.get("minutes")),
        days, reminder_hour: remind ? Number(f.get("hour")) : null }))
    } catch (x) { setError(errorText(x)) }
    setBusy(false)
  }
  return (
    <Card>
      <form method="post" onSubmit={submit} className="grid gap-3 sm:grid-cols-2" data-testid="plan-form">
        <label className="text-sm font-bold text-[var(--navy)]">{t("Exam")}<input name="exam" required minLength={2} maxLength={80} dir="auto" defaultValue={p?.exam_name} placeholder={t("e.g. Grade 8 national exam")} className={field} /></label>
        <label className="text-sm font-bold text-[var(--navy)]">{t("Exam date")}<input name="date" type="date" required defaultValue={p?.exam_date ?? soon} min={new Date(Date.now() + 86400000).toISOString().slice(0, 10)} className={field} /></label>
        <fieldset className="sm:col-span-2">
          <legend className="text-sm font-bold text-[var(--navy)]">{t("Subjects (up to 6)")}</legend>
          <div className="mt-1 grid gap-1 sm:grid-cols-2">
            {opts.map((o) => (
              <label key={o.grade_subject_id} className="flex items-center gap-2 rounded-lg border border-[var(--border)] px-3 py-2 text-sm font-semibold text-[var(--navy)]">
                <input type="checkbox" name="subject" value={o.grade_subject_id} defaultChecked={p?.grade_subject_ids.includes(o.grade_subject_id) ?? opts.length === 1} />
                {t("Grade {n}", { n: o.grade })} · {t(o.subject)}
                <span className="ms-auto text-xs text-[var(--text-secondary)]">{t("{n} chapters", { n: o.chapters })}{o.mock_exams > 0 && ` · ${t("{n} mock exams", { n: o.mock_exams })}`}</span>
              </label>
            ))}
          </div>
        </fieldset>
        <label className="text-sm font-bold text-[var(--navy)]">{t("Time a day")}
          <select name="minutes" defaultValue={p?.minutes_per_day ?? 30} className={field}>{[15, 30, 45, 60, 90, 120].map((n) => <option key={n} value={n}>{t("{n} minutes", { n })}</option>)}</select>
        </label>
        <fieldset>
          <legend className="text-sm font-bold text-[var(--navy)]">{t("Study days")}</legend>
          <div className="mt-1 flex flex-wrap gap-1">
            {DAYS.map((d, i) => {
              const on = days.includes(String(i))
              return <button key={d} type="button" aria-pressed={on} onClick={() => setDays(on ? days.replace(String(i), "") : [...days, String(i)].sort().join(""))}
                className={cn("rounded-lg px-3 py-2 text-sm font-bold", on ? "bg-[var(--navy)] text-white" : "border border-[var(--border)] bg-white text-[var(--navy)]")}>{d}</button>
            })}
          </div>
        </fieldset>
        <div className="flex flex-wrap items-end gap-2 sm:col-span-2">
          <label className="flex items-center gap-2 text-sm font-bold text-[var(--navy)]"><input type="checkbox" checked={remind} onChange={(e) => setRemind(e.target.checked)} /> {t("Remind me each study day at")}</label>
          <select name="hour" defaultValue={view.reminder.hour} disabled={!remind} aria-label={t("Reminder time")} className="h-10 rounded-lg border border-[var(--border)] px-2 text-sm font-semibold">
            {Array.from({ length: 24 }, (_, h) => <option key={h} value={h}>{new Date(2026, 0, 1, h).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" })}</option>)}
          </select>
        </div>
        {error && <p className="text-sm font-bold text-[var(--error)] sm:col-span-2" role="alert">{t(error)}</p>}
        <div className="flex gap-2 sm:col-span-2">
          <button type="submit" disabled={busy} className="btn-primary inline-flex min-h-0 items-center gap-1 px-5 py-2">{busy && <Loader2 className="h-4 w-4 animate-spin" />} {t("Save my plan")}</button>
          {onCancel && <button type="button" onClick={onCancel} className="btn-secondary min-h-0 px-5 py-2">{t("Cancel")}</button>}
        </div>
      </form>
    </Card>
  )
}

function TaskRow({ task, start }: { task: PlanTask; start: (t: PlanTask) => void }) {
  const { t } = useI18n()
  const REASON: Record<string, string> = { new: t("Not practised yet"), weak: t("Needs more practice"), review: t("Time to review"), mock: t("Mock exam") }
  return (
    <li className="flex flex-wrap items-center gap-3 border-t border-[var(--border)] py-3 first:border-0" data-testid="plan-task">
      {task.done ? <CheckCircle2 className="h-6 w-6 shrink-0 text-[var(--green-dark)]" aria-label={t("Done")} /> : <Circle className="h-6 w-6 shrink-0 text-[var(--border)]" aria-hidden />}
      <div className="min-w-0 flex-1">
        <p className="font-black text-[var(--navy)]" dir="auto">{task.kind === "mock" ? task.title : t("Practice: {chapter}", { chapter: task.title })}</p>
        <p className="text-xs font-semibold text-[var(--text-secondary)]">
          {t("Grade {n}", { n: task.grade })} · {t(task.subject)}
          {task.done ? task.percent != null && ` · ${t("{n}%", { n: task.percent })}` : task.reason && ` · ${REASON[task.reason]}`}
          {!task.done && task.last_percent != null && ` · ${t("last time {n}%", { n: task.last_percent })}`}
        </p>
      </div>
      {!task.done && <button type="button" onClick={() => start(task)} className="btn-primary min-h-0 px-4 py-1.5 text-sm">{t("Start")}</button>}
    </li>
  )
}

export function StudyPlanScreen() {
  const { locale, t } = useI18n()
  const router = useRouter()
  const [v, setV] = useState<StudyPlanView | null>(null)
  const [editing, setEditing] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const load = useCallback(() => { api.studyPlan().then(setV).catch((e) => setError(errorText(e))) }, [])
  useEffect(load, [load])
  if (!v) return error ? <ErrorState message={error} /> : <LoadingState />

  async function start(task: PlanTask) {
    setError(null)
    try { const a = task.kind === "mock" ? await api.examStart(task.id) : await api.chapterPractice(task.id); router.push(`/exams?attempt=${a.id}`) } catch (e) { setError(errorText(e)) }
  }
  async function remove() {
    if (!window.confirm(t("Delete your study plan? Your practice results stay."))) return
    try { await api.removeStudyPlan(); setMsg(t("Study plan deleted.")); load() } catch (e) { setError(errorText(e)) }
  }
  const plan = v.plan
  const dayName = (iso: string) => new Date(iso + "T12:00:00").toLocaleDateString(locale, { weekday: "short" })
  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <header>
        <h1 className="flex items-center gap-2 text-3xl font-black text-[var(--navy)]"><Target className="h-8 w-8 text-[var(--orange)]" /> {t("Study plan")}</h1>
        <p className="mt-1 font-semibold text-[var(--text-secondary)]">{t("Tell us your exam date and how much time you have. Each day we choose practice from your real results: weak chapters first, then new ones, then reviews.")}</p>
      </header>
      {error && <ErrorState message={error} />}
      {msg && <SuccessState message={msg} />}
      {(!plan || editing) ? <PlanForm view={v} onSaved={(x) => { setV(x); setEditing(false); setMsg(t("Study plan saved.")) }} onCancel={plan ? () => setEditing(false) : undefined} /> : (
        <>
          <Card className="flex flex-wrap items-center justify-between gap-3" data-testid="plan-summary">
            <div>
              <p className="text-lg font-black text-[var(--navy)]" dir="auto">{plan.exam_name}</p>
              <p className="text-sm font-semibold text-[var(--text-secondary)]">
                {(v.days_left ?? 0) >= 0 ? t("{n} days to go · {date}", { n: v.days_left ?? 0, date: new Date(plan.exam_date + "T00:00:00").toLocaleDateString(locale, { dateStyle: "long" }) }) : t("The exam date has passed. Set a new one to keep going.")}
              </p>
              <p className="text-xs font-semibold text-[var(--text-secondary)]">{t("{n} practice sets a day", { n: plan.tasks_per_day })} · {plan.subjects.map((s) => `${t(s.subject)} ${s.grade}`).join(", ")} · {t("{n} of {m} chapters practised", { n: v.practised_chapters ?? 0, m: v.chapters ?? 0 })}</p>
            </div>
            <div className="flex gap-2">
              <button type="button" onClick={() => setEditing(true)} className="btn-secondary min-h-0 px-4 py-1.5 text-sm">{t("Change")}</button>
              <button type="button" onClick={() => void remove()} className="btn-secondary min-h-0 px-4 py-1.5 text-sm text-[var(--error)]">{t("Delete")}</button>
            </div>
          </Card>
          <Card>
            <h2 className="flex items-center gap-2 text-lg font-black text-[var(--navy)]"><CalendarCheck2 className="h-5 w-5" /> {t("Today")}</h2>
            {v.no_material ? <p className="mt-2 text-sm font-semibold text-[var(--text-secondary)]">{t("There are no practice questions for these subjects yet.")}</p>
              : !v.study_day && !(v.tasks ?? []).length ? <p className="mt-2 text-sm font-semibold text-[var(--text-secondary)]">{t("Today is a rest day in your plan. You can still practise in Ethio School.")}</p>
              : <ul className="mt-1">{(v.tasks ?? []).map((x) => <TaskRow key={`${x.kind}-${x.id}`} task={x} start={(task) => void start(task)} />)}</ul>}
            {v.study_day && (v.pending ?? 0) === 0 && (v.tasks ?? []).length > 0 && <p className="mt-2 text-sm font-black text-[var(--green-dark)]">{t("All done for today. Well done!")}</p>}
          </Card>
          <Card>
            <h2 className="text-lg font-black text-[var(--navy)]">{t("This week")}</h2>
            <ol className="mt-2 grid grid-cols-7 gap-1" aria-label={t("This week")}>
              {(v.week ?? []).map((d) => {
                const today = d.date === v.today
                const full = d.planned > 0 && d.done >= d.planned
                return (
                  <li key={d.date} className={cn("rounded-lg border p-2 text-center", today ? "border-[var(--orange)]" : "border-[var(--border)]", full && "bg-[var(--success-bg)]")}
                    aria-label={`${dayName(d.date)}: ${d.study_day ? t("{done} of {planned} done", { done: d.done, planned: d.planned }) : t("rest day")}`}>
                    <p className="text-xs font-black text-[var(--navy)]">{dayName(d.date)}</p>
                    <p className="text-sm font-black text-[var(--navy)]">{d.study_day ? `${d.done}/${d.planned}` : "—"}</p>
                  </li>
                )
              })}
            </ol>
            <p className="mt-2 text-xs font-semibold text-[var(--text-secondary)]">{v.reminder.on ? t("Daily reminder on at {time}. You can change it on your Profile.", { time: new Date(2026, 0, 1, v.reminder.hour).toLocaleTimeString(locale, { hour: "numeric", minute: "2-digit" }) }) : t("Turn on the daily reminder when you change the plan, or on your Profile.")}</p>
          </Card>
        </>
      )}
    </div>
  )
}
