"use client"

/** Placement test: a short test that suggests which grade to start a subject at. Answers are marked on the server. */
import Link from "next/link"
import { useEffect, useState } from "react"
import { Compass } from "lucide-react"

import { useT } from "@/components/i18n-provider"
import { Card, EmptyState, ErrorState, LoadingState } from "@/components/shell"
import { QuestionCard } from "@/components/screens/exams"
import { ApiError, ExamResponse, PlacementTest, api } from "@/lib/api"

export function PlacementScreen() {
  const t = useT()
  const [subjects, setSubjects] = useState<Awaited<ReturnType<typeof api.placementSubjects>> | null>(null)
  const [results, setResults] = useState<Awaited<ReturnType<typeof api.myPlacements>>>([])
  const [subject, setSubject] = useState("")
  const [grade, setGrade] = useState(6)
  const [test, setTest] = useState<PlacementTest | null>(null)
  const [answer, setAnswer] = useState<ExamResponse | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.placementSubjects().then((s) => { setSubjects(s); if (s[0]) setSubject(s[0].id) }).catch((e) => setError(e instanceof ApiError ? e.message : t("Could not load subjects.")))
    api.myPlacements().then(setResults).catch(() => {})
  }, [t])

  async function run(f: () => Promise<PlacementTest>) {
    setBusy(true); setError(null)
    try { const r = await f(); setTest(r); setAnswer(null); if (r.status === "done") api.myPlacements().then(setResults).catch(() => {}) } catch (e) { setError(e instanceof ApiError ? e.message : t("Something went wrong. Please try again.")) } finally { setBusy(false) }
  }

  return (
    <div className="mx-auto max-w-2xl space-y-5">
      <header>
        <h1 className="flex items-center gap-2 text-3xl font-black text-[var(--navy)]"><Compass className="h-8 w-8 text-[var(--orange)]" /> {t("Placement test")}</h1>
        <p className="mt-1 font-semibold text-[var(--text-secondary)]">{t("Answer up to 12 checked questions. We suggest which grade to start at. It is not an exam and nobody else sees it.")}</p>
      </header>
      {error && <ErrorState message={error} />}
      {!test && (
        !subjects ? <LoadingState /> : subjects.length === 0 ? (
          <Card><EmptyState title="No placement tests yet" text="Placement tests appear when teachers have checked enough questions for a subject." /></Card>
        ) : (
          <Card className="space-y-4">
            <label className="block text-sm font-bold text-[var(--navy)]">{t("Subject")}
              <select value={subject} onChange={(e) => setSubject(e.target.value)} data-testid="placement-subject" className="mt-1 h-11 w-full rounded-xl border border-[var(--border)] bg-white px-3">
                {subjects.map((s) => <option key={s.id} value={s.id}>{t(s.name)}</option>)}
              </select>
            </label>
            <label className="block text-sm font-bold text-[var(--navy)]">{t("The grade you are in now")}
              <select value={grade} onChange={(e) => setGrade(Number(e.target.value))} data-testid="placement-grade" className="mt-1 h-11 w-full rounded-xl border border-[var(--border)] bg-white px-3">
                {Array.from({ length: 12 }, (_, i) => i + 1).map((g) => <option key={g} value={g}>{t("Grade {n}", { n: g })}</option>)}
              </select>
            </label>
            <button type="button" disabled={busy || !subject} onClick={() => void run(() => api.startPlacement(subject, grade))} className="btn-primary px-6 disabled:opacity-60">{t("Start the test")}</button>
          </Card>
        )
      )}
      {test && test.status === "in_progress" && test.question && (
        <div className="space-y-3">
          <p className="text-sm font-bold text-[var(--text-secondary)]">{t("{subject} · question {n} of up to {max}", { subject: t(test.subject), n: test.answered + 1, max: test.max_questions })}</p>
          <QuestionCard key={test.question.id} n={test.answered + 1} q={{ ...test.question, points: 1, response: null }} closed={false} value={answer ?? undefined} onAnswer={setAnswer} />
          <button type="button" data-testid="placement-next" disabled={busy || !answer} onClick={() => void run(() => api.placementAnswer(test.id, { ...answer!, question_id: test.question!.id }))} className="btn-primary px-6 disabled:opacity-60">{t("Next")}</button>
        </div>
      )}
      {test && test.status === "done" && (
        <Card className="space-y-3" data-testid="placement-result">
          <h2 className="text-xl font-black text-[var(--navy)]">{t("Start {subject} at Grade {n}", { subject: t(test.subject), n: test.result_grade ?? 1 })}</h2>
          <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("This is a suggestion from a short test. Your teacher knows you best.")}</p>
          <div className="flex flex-wrap gap-2">
            <Link href={`/school?grade=${test.result_grade ?? 1}`} className="btn-primary inline-flex items-center px-6">{t("Open Grade {n}", { n: test.result_grade ?? 1 })}</Link>
            <button type="button" onClick={() => setTest(null)} className="btn-secondary px-6">{t("Try another subject")}</button>
          </div>
        </Card>
      )}
      {!test && results.length > 0 && (
        <Card className="space-y-2">
          <h2 className="font-black text-[var(--navy)]">{t("My suggestions")}</h2>
          <ul className="space-y-1 text-sm font-semibold text-[var(--navy)]">
            {results.map((r) => <li key={r.id}>{t("{subject}: start at Grade {n}", { subject: t(r.subject), n: r.result_grade })}</li>)}
          </ul>
        </Card>
      )}
    </div>
  )
}
