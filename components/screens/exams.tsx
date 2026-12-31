"use client"

/**
 * Exam preparation for students: published quizzes and mock exams, timed attempts with
 * auto-save, results with explanations, and real progress. ?attempt=<id> opens an attempt.
 */
import Link from "next/link"
import { useRouter, useSearchParams } from "next/navigation"
import { useCallback, useEffect, useMemo, useRef, useState } from "react"
import { ArrowLeft, CheckCircle2, ClipboardCheck, Clock, Loader2, Trophy, XCircle, Target } from "lucide-react"

import { useAuth } from "@/components/auth-provider"
import { useI18n, useT } from "@/components/i18n-provider"
import { Card, EmptyState, ErrorState, LoadingState } from "@/components/shell"
import { api, ApiError, AttemptQuestion, AttemptSummary, AttemptView, ExamCard, ExamProgress, ExamResponse } from "@/lib/api"
import { cn } from "@/lib/utils"

function errorText(e: unknown) {
  return e instanceof ApiError ? e.message : "Something went wrong. Please try again."
}

export function ExamsScreen() {
  const params = useSearchParams()
  const { user } = useAuth()
  const attempt = params?.get("attempt")
  if (!user) return <LoadingState />
  if (!user.permissions.includes("exams:take")) {
    return <EmptyState title="Exams are for learners" text="Sign in with a student account to take quizzes and mock exams." />
  }
  return attempt ? <AttemptRunner id={attempt} /> : <ExamHome />
}

function ExamHome() {
  const t = useT()
  const router = useRouter()
  const [tab, setTab] = useState<"exams" | "results">("exams")
  const [grade, setGrade] = useState<number | 0>(0)
  const [cards, setCards] = useState<ExamCard[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [starting, setStarting] = useState<string | null>(null)

  useEffect(() => {
    setCards(null)
    api.examList(grade || undefined).then(setCards).catch((e) => setError(errorText(e)))
  }, [grade])

  async function start(c: ExamCard) {
    if (c.in_progress_attempt_id) return router.push(`/exams?attempt=${c.in_progress_attempt_id}`)
    if (c.time_limit_minutes && !window.confirm(t("This exam has a {n}-minute timer. It starts now and keeps running even if you leave. Start?", { n: c.time_limit_minutes }))) return
    setStarting(c.id)
    try {
      const a = await api.examStart(c.id)
      router.push(`/exams?attempt=${a.id}`)
    } catch (e) {
      setError(errorText(e))
      setStarting(null)
    }
  }

  return (
    <div className="space-y-5">
      <header>
        <h1 className="flex items-center gap-2 text-3xl font-black text-[var(--navy)]"><ClipboardCheck className="h-8 w-8 text-[var(--orange)]" /> {t("Exam practice")}</h1>
        <p className="mt-1 font-semibold text-[var(--text-secondary)]">{t("Quizzes and mock exams written and checked by teachers. Chapter practice is inside each textbook chapter.")}</p>
        <Link href="/study-plan" className="mt-2 inline-flex items-center gap-1.5 text-sm font-black text-[var(--orange-text)] underline"><Target className="h-4 w-4" /> {t("My study plan")}</Link>
      </header>
      <div className="flex flex-wrap gap-2" role="tablist">
        {([["exams", t("Exams")], ["results", t("My results")]] as const).map(([k, l]) => (
          <button key={k} type="button" role="tab" aria-selected={tab === k} onClick={() => setTab(k)} className={cn("rounded-xl px-4 py-2 text-sm font-bold", tab === k ? "bg-[var(--navy)] text-white" : "border border-[var(--border)] bg-white text-[var(--navy)]")}>{l}</button>
        ))}
      </div>
      {error && <ErrorState message={error} />}
      {tab === "results" ? <Results /> : (
        <>
          <label className="flex items-center gap-2 text-sm font-bold text-[var(--navy)]">
            {t("Grade")}
            <select value={grade} onChange={(e) => setGrade(Number(e.target.value))} className="h-10 rounded-lg border border-[var(--border)] bg-white px-2 font-semibold">
              <option value={0}>{t("All grades")}</option>
              {Array.from({ length: 12 }, (_, i) => i + 1).map((g) => <option key={g} value={g}>{t("Grade {n}", { n: g })}</option>)}
            </select>
          </label>
          {!cards ? <LoadingState /> : cards.length === 0 ? (
            <Card><EmptyState title="No exams yet" text="Teachers publish exams only after every question is checked by a reviewer. Meanwhile, try chapter practice in Ethio School." action={<Link href="/school" className="btn-primary inline-flex items-center px-6">{t("Open Ethio School")}</Link>} /></Card>
          ) : (
            <div className="grid gap-3 md:grid-cols-2">
              {cards.map((c) => (
                <Card key={c.id} className="flex flex-col gap-3">
                  <div>
                    <p className="text-xs font-bold text-[var(--orange-text)]">{t("Grade {n}", { n: c.grade })} · {t(c.subject)} · {c.kind === "mock_exam" ? t("Mock exam") : t("Quiz")}</p>
                    <h2 className="text-lg font-black text-[var(--navy)]">{c.title}</h2>
                    {c.instructions && <p className="mt-1 text-sm font-medium text-[var(--text-secondary)]" dir="auto">{c.instructions}</p>}
                  </div>
                  <div className="flex flex-wrap gap-2 text-xs font-bold text-[var(--navy)]">
                    <span className="rounded-full bg-[var(--soft-blue)] px-2.5 py-1">{t("{q} questions · {p} points", { q: c.questions, p: c.max_score })}</span>
                    <span className="inline-flex items-center gap-1 rounded-full bg-[var(--soft-blue)] px-2.5 py-1"><Clock className="h-3.5 w-3.5" /> {c.time_limit_minutes ? t("{n} min", { n: c.time_limit_minutes }) : t("No time limit")}</span>
                    <span className="rounded-full bg-[var(--soft-blue)] px-2.5 py-1">{t("Pass: {n}%", { n: c.pass_percent })}</span>
                    {c.best_percent !== null && <span className="rounded-full bg-[var(--success-bg)] px-2.5 py-1 text-[var(--green-dark)]">{t("Best: {n}%", { n: c.best_percent })}</span>}
                  </div>
                  <button type="button" disabled={starting === c.id} onClick={() => void start(c)} className="btn-primary mt-auto inline-flex items-center justify-center gap-2">
                    {starting === c.id && <Loader2 className="h-4 w-4 animate-spin" />}
                    {c.in_progress_attempt_id ? t("Continue") : c.attempts ? t("Try again") : t("Start")}
                  </button>
                </Card>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  )
}

function Results() {
  const [progress, setProgress] = useState<ExamProgress | null>(null)
  const [attempts, setAttempts] = useState<AttemptSummary[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    api.examProgress().then(setProgress).catch((e) => setError(errorText(e)))
    api.myAttempts().then(setAttempts).catch((e) => setError(errorText(e)))
  }, [])
  if (error) return <ErrorState message={error} />
  if (!progress || !attempts) return <LoadingState />
  return <ProgressView progress={progress} attempts={attempts} own />
}

export function ProgressView({ progress, attempts, own = false }: { progress: ExamProgress; attempts: AttemptSummary[]; own?: boolean }) {
  const t = useT()
  const { locale } = useI18n()
  if (attempts.length === 0) return <Card><EmptyState title="No results yet" text={own ? "Finish a quiz or chapter practice and your results appear here." : "No quizzes or practice finished yet."} /></Card>
  const accuracy = progress.questions_answered ? Math.round((100 * progress.correct) / progress.questions_answered) : null
  return (
    <div className="space-y-4">
      <div className="grid grid-cols-3 gap-3">
        {[[t("Finished"), progress.attempts], [t("Answered"), progress.questions_answered], [t("Correct"), accuracy === null ? "—" : `${accuracy}%`]].map(([l, v]) => (
          <Card key={String(l)} className="p-4 text-center"><p className="text-2xl font-black text-[var(--navy)]">{v}</p><p className="text-xs font-bold text-[var(--text-secondary)]">{l}</p></Card>
        ))}
      </div>
      {progress.subjects.map((s) => (
        <Card key={`${s.grade}-${s.subject}`} className="space-y-2 p-4">
          <div className="flex items-center justify-between gap-2">
            <h3 className="font-black text-[var(--navy)]">{t("Grade {n}", { n: s.grade })} · {t(s.subject)}</h3>
            <span className="text-sm font-bold text-[var(--text-secondary)]">{t("{n} finished", { n: s.attempts })}</span>
          </div>
          <div className="h-2.5 overflow-hidden rounded-full bg-[var(--soft-blue)]" role="img" aria-label={t("Average {n}%", { n: s.average_percent ?? 0 })}>
            <div className="h-full rounded-full bg-[var(--green)]" style={{ width: `${s.average_percent ?? 0}%` }} />
          </div>
          <p className="text-xs font-semibold text-[var(--text-secondary)]">{t("Average {avg}% · last {last}% · {c}/{a} answers correct", { avg: s.average_percent ?? "—", last: s.last_percent ?? "—", c: s.correct, a: s.answered })}</p>
        </Card>
      ))}
      <Card className="divide-y divide-[var(--border)] p-0">
        {attempts.map((a) => {
          const row = (
            <div className="flex items-center justify-between gap-3 p-4">
              <div className="min-w-0">
                <p className="truncate font-bold text-[var(--navy)]">{a.title}</p>
                <p className="text-xs font-semibold text-[var(--text-secondary)]">{t("Grade {n}", { n: a.grade })} · {t(a.subject)} · {new Date(a.started_at).toLocaleDateString(locale)}</p>
              </div>
              <span className={cn("shrink-0 rounded-full px-2.5 py-1 text-xs font-black", a.status === "in_progress" ? "bg-[var(--warning-bg)] text-[var(--orange-text)]" : "bg-[var(--soft-blue)] text-[var(--navy)]")}>
                {a.status === "in_progress" ? t("Not finished") : `${a.score}/${a.max_score} · ${a.percent}%`}{a.status === "expired" && ` (${t("time up")})`}
              </span>
            </div>
          )
          return own ? <Link key={a.id} href={`/exams?attempt=${a.id}`} className="block hover:bg-[var(--soft-blue)]">{row}</Link> : <div key={a.id}>{row}</div>
        })}
      </Card>
    </div>
  )
}

// --- Attempt --------------------------------------------------------------------------------
function useCountdown(att: AttemptView | null, onZero: () => void) {
  const [left, setLeft] = useState<number | null>(null)
  const zeroRef = useRef(onZero)
  zeroRef.current = onZero
  useEffect(() => {
    if (!att?.due_at || att.status !== "in_progress") return setLeft(null)
    const offset = Date.parse(att.server_now) - Date.now() // trust the server clock, not the phone's
    const due = Date.parse(att.due_at)
    let fired = false
    const tick = () => {
      const ms = due - (Date.now() + offset)
      setLeft(Math.max(0, Math.floor(ms / 1000)))
      if (ms <= 0 && !fired) { fired = true; zeroRef.current() }
    }
    tick()
    const t = window.setInterval(tick, 1000)
    return () => window.clearInterval(t)
  }, [att?.due_at, att?.server_now, att?.status])
  return left
}

function AttemptRunner({ id }: { id: string }) {
  const t = useT()
  const router = useRouter()
  const [att, setAtt] = useState<AttemptView | null>(null)
  const [answers, setAnswers] = useState<Record<string, ExamResponse>>({})
  const [saving, setSaving] = useState<Record<string, "saving" | "saved" | "error">>({})
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)

  const load = useCallback(() => {
    api.attempt(id).then((a) => {
      setAtt(a)
      setAnswers(Object.fromEntries(a.questions.filter((q) => q.response).map((q) => [q.id, q.response as ExamResponse])))
    }).catch((e) => setError(errorText(e)))
  }, [id])
  useEffect(load, [load])

  const submit = useCallback(async () => {
    setSubmitting(true)
    try { setAtt(await api.submitAttempt(id)); window.scrollTo({ top: 0 }) } catch (e) { setError(errorText(e)) } finally { setSubmitting(false) }
  }, [id])
  const left = useCountdown(att, () => void submit())

  async function answer(q: AttemptQuestion, r: ExamResponse) {
    setAnswers((a) => ({ ...a, [q.id]: r }))
    setSaving((s) => ({ ...s, [q.id]: "saving" }))
    try {
      await api.saveAnswer(id, q.id, r)
      setSaving((s) => ({ ...s, [q.id]: "saved" }))
    } catch (e) {
      setSaving((s) => ({ ...s, [q.id]: "error" }))
      if (e instanceof ApiError && e.status === 409) load() // time is up → show result
      else setError(errorText(e))
    }
  }

  const unanswered = useMemo(() => (att ? att.questions.filter((q) => !answers[q.id]).length : 0), [att, answers])
  if (error && !att) return <ErrorState message={error} />
  if (!att) return <LoadingState />
  const closed = att.status !== "in_progress"

  return (
    <div className="mx-auto max-w-3xl space-y-5 pb-24">
      <button type="button" onClick={() => router.push("/exams")} className="inline-flex items-center gap-2 font-bold text-[var(--navy)]"><ArrowLeft className="h-5 w-5 rtl:rotate-180" /> {t("Exam practice")}</button>
      <header className="flex flex-wrap items-start justify-between gap-3">
        <h1 className="text-2xl font-black text-[var(--navy)]" dir="auto">{att.title}</h1>
        {left !== null && !closed && (
          <span role="timer" aria-live="off" className={cn("inline-flex items-center gap-1 rounded-xl px-3 py-2 font-black tabular-nums", left < 60 ? "bg-red-50 text-[var(--error)]" : "bg-[var(--soft-blue)] text-[var(--navy)]")}>
            <Clock className="h-5 w-5" /> {Math.floor(left / 60)}:{String(left % 60).padStart(2, "0")}
          </span>
        )}
      </header>
      {error && <ErrorState message={error} />}
      {closed && <ResultBanner att={att} />}
      {att.questions.map((q, i) => <QuestionCard key={q.id} n={i + 1} q={q} closed={closed} value={answers[q.id]} state={saving[q.id]} onAnswer={(r) => void answer(q, r)} />)}
      {!closed && (
        <div className="fixed inset-x-0 bottom-16 z-20 border-t border-[var(--border)] bg-white/95 p-3 backdrop-blur md:bottom-0">
          <div className="mx-auto flex max-w-3xl items-center justify-between gap-3">
            <span className="text-sm font-bold text-[var(--text-secondary)]">{t("{n}/{total} answered · saved automatically", { n: att.questions.length - unanswered, total: att.questions.length })}</span>
            <button type="button" disabled={submitting} onClick={() => { if (!unanswered || window.confirm(t("{n} question(s) have no answer. Submit anyway?", { n: unanswered }))) void submit() }} className="btn-primary inline-flex min-h-0 items-center gap-2 px-5 py-2.5">
              {submitting && <Loader2 className="h-4 w-4 animate-spin" />} {t("Submit")}
            </button>
          </div>
        </div>
      )}
    </div>
  )
}

function ResultBanner({ att }: { att: AttemptView }) {
  const t = useT()
  return (
    <Card className={cn("flex items-center gap-4", att.passed === false ? "border-[var(--orange)]" : "border-[var(--green)]")}>
      <Trophy className={cn("h-10 w-10 shrink-0", att.passed === false ? "text-[var(--orange)]" : "text-[var(--green)]")} />
      <div>
        <p className="text-3xl font-black text-[var(--navy)]">{att.score}/{att.max_score} <span className="text-xl">({att.percent}%)</span></p>
        <p className="font-semibold text-[var(--text-secondary)]">
          {att.status === "expired" ? `${t("Time ran out — your saved answers were marked.")} ` : ""}
          {att.passed === true ? t("You passed. Well done!") : att.passed === false ? t("Not passed yet. Read the explanations below and try again.") : t("Read the explanations below to learn from each question.")}
        </p>
      </div>
    </Card>
  )
}

export function QuestionCard({ n, q, closed, value, state, onAnswer }: { n: number; q: AttemptQuestion; closed: boolean; value?: ExamResponse; state?: string; onAnswer: (r: ExamResponse) => void }) {
  const t = useT()
  const [text, setText] = useState(value?.text ?? "")
  const marked = closed && q.is_correct !== undefined  // competitions hide marks until they end
  const choice = (selected: boolean) => cn("w-full rounded-xl border-2 p-3 text-start font-semibold transition", selected ? "border-[var(--orange)] bg-[var(--warning-bg)] text-[var(--navy)]" : "border-[var(--border)] bg-white text-[var(--navy)]", !closed && "hover:border-[var(--orange)]/60")
  return (
    <Card className={cn("space-y-3", marked && (q.is_correct ? "border-[var(--green)]" : "border-[var(--error)]/50"))}>
      <div className="flex items-start justify-between gap-2">
        <p className="font-black text-[var(--navy)]" dir="auto"><span className="me-1 text-[var(--orange-text)]">{n}.</span> {q.stem}</p>
        <span className="shrink-0 text-xs font-bold text-[var(--text-secondary)]">{marked ? `${q.points_awarded}/${q.points}` : t(q.points === 1 ? "{n} pt" : "{n} pts", { n: q.points })}</span>
      </div>
      {q.kind === "single_choice" && (
        <div className="space-y-2" role="radiogroup" aria-label={t("Question {n}", { n })}>
          {q.options.map((o, i) => (
            <button key={i} type="button" role="radio" aria-checked={value?.index === i} disabled={closed} onClick={() => onAnswer({ index: i })} className={choice(value?.index === i)} dir="auto">
              <span className="me-2 font-black text-[var(--orange-text)]">{String.fromCharCode(65 + i)}</span>{o}
            </button>
          ))}
        </div>
      )}
      {q.kind === "true_false" && (
        <div className="grid grid-cols-2 gap-2" role="radiogroup" aria-label={t("Question {n}", { n })}>
          {([[true, "True"], [false, "False"]] as const).map(([v, l]) => (
            <button key={l} type="button" role="radio" aria-checked={value?.value === v} disabled={closed} onClick={() => onAnswer({ value: v })} className={choice(value?.value === v)}>{t(l)}</button>
          ))}
        </div>
      )}
      {q.kind === "short_answer" && (
        <input value={text} disabled={closed} onChange={(e) => setText(e.target.value)} onBlur={() => { if (text.trim() && text.trim() !== value?.text) onAnswer({ text: text.trim() }) }}
               maxLength={300} dir="auto" aria-label={t("Answer to question {n}", { n })} placeholder={t("Type your answer")} className="h-11 w-full rounded-xl border border-[var(--border)] px-3 font-semibold disabled:bg-[var(--soft-blue)]" />
      )}
      {!closed && state && <p className={cn("text-xs font-bold", state === "error" ? "text-[var(--error)]" : "text-[var(--text-muted)]")}>{state === "saving" ? t("Saving…") : state === "saved" ? t("Saved") : t("Not saved — try again")}</p>}
      {closed && !marked && <p className="text-xs font-bold text-[var(--text-muted)]">{t("Marks for each question appear when the competition ends.")}</p>}
      {marked && (
        <div className={cn("space-y-1 rounded-xl p-3 text-sm", q.is_correct ? "bg-[var(--success-bg)]" : "bg-red-50")}>
          <p className="flex items-center gap-1 font-black text-[var(--navy)]">
            {q.is_correct ? <CheckCircle2 className="h-4 w-4 text-[var(--green)]" /> : <XCircle className="h-4 w-4 text-[var(--error)]" />}
            {q.is_correct ? t("Correct") : q.response ? t("Not correct") : t("No answer")}
            {q.correct_answer !== undefined && !q.is_correct && <span className="font-semibold" dir="auto">— {t("correct answer:")} {q.correct_answer}</span>}
          </p>
          {q.explanation && <p className="font-medium text-[var(--navy)]" dir="auto">{q.explanation}</p>}
          {q.source_page && <p className="text-xs font-bold text-[var(--text-secondary)]">{t("See the textbook, page {n}.", { n: q.source_page })}</p>}
          {q.kind === "short_answer" && !q.is_correct && q.response && <p className="text-xs text-[var(--text-secondary)]">{t("Short answers are marked by matching the accepted answers. Ask your teacher if you think yours is also right.")}</p>}
        </div>
      )}
    </Card>
  )
}
