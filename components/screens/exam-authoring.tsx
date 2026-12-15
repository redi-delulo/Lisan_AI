"use client"

/** Content workspace tabs for exam preparation: question bank and exams (assessments). */
import { FormEvent, useCallback, useEffect, useMemo, useState } from "react"
import { CheckCircle2, Plus, Send, Sparkles } from "lucide-react"

import { useAuth } from "@/components/auth-provider"
import { useT } from "@/components/i18n-provider"
import { Card, EmptyState, ErrorState, LoadingState, SuccessState } from "@/components/shell"
import { api, ApiError, AssessmentInfo, AssessmentInput, ChapterInfo, CurriculumTree, QuestionInfo, QuestionInput, QuestionKind } from "@/lib/api"
import { cn } from "@/lib/utils"

function errorText(e: unknown) {
  if (e instanceof ApiError) return e.mfaSetupRequired ? "Turn on 2-step verification on your Profile page to do this." : e.message
  return "Something went wrong."
}

const PILL: Record<string, string> = {
  draft: "bg-[var(--soft-blue)] text-[var(--navy)]", in_review: "bg-[var(--warning-bg)] text-[var(--orange-text)]", approved: "bg-[var(--success-bg)] text-[var(--green-dark)]",
  needs_changes: "bg-red-50 text-[var(--error)]", retired: "bg-gray-100 text-gray-600", published: "bg-[var(--success-bg)] text-[var(--green-dark)]", archived: "bg-gray-100 text-gray-600",
}
function Pill({ v }: { v: string }) {
  const t = useT()
  return <span className={cn("rounded-full px-2.5 py-1 text-xs font-bold", PILL[v] ?? "bg-[var(--soft-blue)]")}>{t(v.replace(/_/g, " "))}</span>
}
const KIND_LABEL: Record<QuestionKind, string> = { single_choice: "Multiple choice", true_false: "True / false", short_answer: "Short answer" }
const field = "mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-3 text-sm font-semibold"

function useGradeSubjects() {
  const [tree, setTree] = useState<CurriculumTree | null>(null)
  useEffect(() => { api.curriculum().then(setTree).catch(() => undefined) }, [])
  return useMemo(() => tree?.curricula.flatMap((c) => c.grades.flatMap((g) => g.subjects.map((s) => ({ id: s.grade_subject_id, label: `${g.name} — ${s.subject.name}` })))) ?? null, [tree])
}

/** Approved chapters of this grade-subject's textbooks (latest reviewed or published version). */
function useChapters(gsId: string) {
  const [chapters, setChapters] = useState<Array<ChapterInfo & { book: string }>>([])
  useEffect(() => {
    setChapters([])
    if (!gsId) return
    let alive = true
    api.textbooks().then(async (books) => {
      const out: Array<ChapterInfo & { book: string }> = []
      for (const b of books.filter((x) => x.grade_subject_id === gsId)) {
        const v = b.versions.find((x) => x.status === "published") ?? b.versions.find((x) => x.status === "ready_for_review")
        if (!v) continue
        const d = await api.versionDetail(v.id)
        out.push(...d.chapters.filter((c) => c.review_status === "approved").map((c) => ({ ...c, book: b.title })))
      }
      if (alive) setChapters(out)
    }).catch(() => undefined)
    return () => { alive = false }
  }, [gsId])
  return chapters
}

// --- Questions --------------------------------------------------------------------------------
export function QuestionsPanel() {
  const t = useT()
  const { can, user } = useAuth()
  const gss = useGradeSubjects()
  const [gs, setGs] = useState("")
  const [status, setStatus] = useState("")
  const [list, setList] = useState<QuestionInfo[] | null>(null)
  const [editing, setEditing] = useState<QuestionInfo | "new" | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)

  const load = useCallback(() => {
    setList(null)
    api.questions({ grade_subject_id: gs || undefined, review_status: status || undefined }).then(setList).catch((e) => setError(errorText(e)))
  }, [gs, status])
  useEffect(load, [load])

  async function act(fn: () => Promise<unknown>, done: string) {
    setError(null)
    setMsg(null)
    try { await fn(); setMsg(done); load() } catch (e) { setError(errorText(e)) }
  }

  if (editing) return <QuestionForm initial={editing === "new" ? null : editing} gss={gss ?? []} defaultGs={gs} onDone={(m) => { setEditing(null); setMsg(m); load() }} onCancel={() => setEditing(null)} />

  return (
    <div className="space-y-4">
      <Card className="text-sm font-semibold text-[var(--text-secondary)]">
        {t("Questions reach students only after another person approves them. AI drafts (from a chapter's “Draft questions with AI” button) start as drafts and must be checked against the book.")}
      </Card>
      <div className="flex flex-wrap items-end gap-2">
        <label className="text-sm font-bold text-[var(--navy)]">{t("Grade and subject")}
          <select value={gs} onChange={(e) => setGs(e.target.value)} className={cn(field, "w-auto")}><option value="">{t("All")}</option>{gss?.map((g) => <option key={g.id} value={g.id}>{g.label}</option>)}</select>
        </label>
        <label className="text-sm font-bold text-[var(--navy)]">{t("Status")}
          <select value={status} onChange={(e) => setStatus(e.target.value)} className={cn(field, "w-auto")}>
            <option value="">{t("All")}</option>{["draft", "in_review", "needs_changes", "approved", "retired"].map((s) => <option key={s} value={s}>{s.replace("_", " ")}</option>)}
          </select>
        </label>
        {can("content:create") && <button type="button" onClick={() => setEditing("new")} className="btn-primary inline-flex min-h-0 items-center gap-2 px-4 py-2.5"><Plus className="h-5 w-5" /> {t("New question")}</button>}
      </div>
      {error && <ErrorState message={error} />}
      {msg && <SuccessState message={msg} />}
      {!list ? <LoadingState /> : list.length === 0 ? <Card><EmptyState title={t("No questions here")} text={gss?.length === 0 ? t("An administrator must first add subjects to grades.") : t("Write a question or draft some from an approved chapter.")} /></Card> : list.map((q) => {
        const mine = q.created_by === user?.id
        return (
          <Card key={q.id} className="space-y-2 p-4">
            <div className="flex flex-wrap items-center gap-2 text-xs font-bold">
              <Pill v={q.review_status} />
              <span className="text-[var(--text-secondary)]">{q.grade_subject}{q.chapter_title && ` · ${t("Ch. {title}", { title: q.chapter_title })}`} · {t(KIND_LABEL[q.kind])} · {t(q.difficulty)}</span>
              {q.origin === "ai_draft" && <span className="inline-flex items-center gap-1 rounded-full bg-[var(--soft-blue)] px-2 py-0.5 text-[var(--navy)]"><Sparkles className="h-3 w-3" /> AI draft{q.source_page ? ` · page ${q.source_page}` : ""}</span>}
              {q.locked && <span className="text-[var(--text-muted)]">{t("· used by students (locked)")}</span>}
            </div>
            <p className="font-bold text-[var(--navy)]" dir="auto">{q.stem}</p>
            {q.kind === "single_choice" && <ol className="space-y-0.5 text-sm">{q.options.map((o, i) => <li key={i} className={cn("font-semibold", i === q.answer.index ? "text-[var(--green-dark)]" : "text-[var(--navy)]")} dir="auto">{String.fromCharCode(65 + i)}. {o} {i === q.answer.index && "✓"}</li>)}</ol>}
            {q.kind === "true_false" && <p className="text-sm font-semibold text-[var(--green-dark)]">Answer: {q.answer.value ? t("True") : t("False")}</p>}
            {q.kind === "short_answer" && <p className="text-sm font-semibold text-[var(--green-dark)]" dir="auto">Accepted: {q.answer.accepted?.join(" · ")}</p>}
            {q.explanation && <p className="text-sm text-[var(--text-secondary)]" dir="auto">Explanation: {q.explanation}</p>}
            {q.review_comment && <p className="text-xs font-bold text-[var(--orange-text)]">{q.review_comment}</p>}
            <div className="flex flex-wrap gap-2">
              {!q.locked && q.review_status !== "retired" && (mine || can("content:review")) && can("content:create") && <button type="button" onClick={() => setEditing(q)} className="btn-secondary min-h-0 px-3 py-1 text-xs">{t("Edit")}</button>}
              {(q.review_status === "draft" || q.review_status === "needs_changes") && (mine || can("content:review")) && can("content:create") && <button type="button" onClick={() => void act(() => api.submitQuestion(q.id), t("Sent for review."))} className="btn-secondary min-h-0 px-3 py-1 text-xs">{t("Submit for review")}</button>}
              {q.review_status === "in_review" && can("content:review") && !mine && (
                <>
                  <button type="button" onClick={() => void act(() => api.reviewQuestion(q.id, "approve"), t("Approved."))} className="btn-primary min-h-0 px-3 py-1 text-xs">{t("Approve")}</button>
                  <button type="button" onClick={() => { const c = window.prompt(t("What needs to change?")); if (c) void act(() => api.reviewQuestion(q.id, "needs_changes", c), t("Sent back to the author.")) }} className="btn-secondary min-h-0 px-3 py-1 text-xs">{t("Needs changes")}</button>
                </>
              )}
              {q.review_status === "in_review" && mine && <span className="text-xs font-semibold text-[var(--text-muted)]">{t("Waiting for another reviewer")}</span>}
              {q.review_status !== "retired" && can("content:review") && <button type="button" onClick={() => { if (window.confirm(t("Retire this question? It stays in past results but can't be used again."))) void act(() => api.retireQuestion(q.id), t("Retired.")) }} className="btn-secondary min-h-0 px-3 py-1 text-xs text-[var(--error)]">{t("Retire")}</button>}
            </div>
          </Card>
        )
      })}
    </div>
  )
}

function QuestionForm({ initial, gss, defaultGs, onDone, onCancel }: { initial: QuestionInfo | null; gss: Array<{ id: string; label: string }>; defaultGs: string; onDone: (msg: string) => void; onCancel: () => void }) {
  const t = useT()
  const [gs, setGs] = useState(initial?.grade_subject_id ?? (defaultGs || gss[0]?.id || ""))
  const [kind, setKind] = useState<QuestionKind>(initial?.kind ?? "single_choice")
  const [options, setOptions] = useState<string[]>(initial?.kind === "single_choice" ? [...initial.options, "", "", "", ""].slice(0, Math.max(4, initial.options.length)) : ["", "", "", ""])
  const [correct, setCorrect] = useState<number>(initial?.answer.index ?? 0)
  const [truth, setTruth] = useState<boolean>(initial?.answer.value ?? true)
  const [error, setError] = useState<string | null>(null)
  const chapters = useChapters(gs)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const f = new FormData(event.currentTarget)
    const filled = options.map((o, i) => ({ o: o.trim(), i })).filter((x) => x.o)
    const body: QuestionInput = {
      grade_subject_id: gs, chapter_id: String(f.get("chapter") || "") || null, kind, language: String(f.get("language")), stem: String(f.get("stem")),
      options: kind === "single_choice" ? filled.map((x) => x.o) : [],
      answer: kind === "single_choice" ? { index: filled.findIndex((x) => x.i === correct) } : kind === "true_false" ? { value: truth } : { accepted: String(f.get("accepted")).split(/\n|;/).map((s) => s.trim()).filter(Boolean) },
      explanation: String(f.get("explanation") || ""), difficulty: String(f.get("difficulty")) as QuestionInput["difficulty"],
    }
    if (kind === "single_choice" && body.answer.index === -1) return setError(t("Mark which option is correct (it can't be empty)."))
    setError(null)
    try {
      if (initial) await api.editQuestion(initial.id, body)
      else await api.createQuestion(body)
      onDone(initial ? t("Saved. Send it for review again when ready.") : t("Question saved as a draft."))
    } catch (e) {
      setError(errorText(e))
    }
  }

  return (
    <Card>
      <form method="post" onSubmit={submit} className="grid gap-3 sm:grid-cols-2">
        <h2 className="text-lg font-black text-[var(--navy)] sm:col-span-2">{initial ? t("Edit question") : t("New question")}</h2>
        {error && <div className="sm:col-span-2"><ErrorState message={error} /></div>}
        <label className="text-sm font-bold text-[var(--navy)]">{t("Grade and subject")}<select value={gs} onChange={(e) => setGs(e.target.value)} required className={field}>{gss.map((g) => <option key={g.id} value={g.id}>{g.label}</option>)}</select></label>
        <label className="text-sm font-bold text-[var(--navy)]">{t("Chapter (for chapter practice)")}
          <select name="chapter" defaultValue={initial?.chapter_id ?? ""} className={field}><option value="">{t("No chapter")}</option>{chapters.map((c) => <option key={c.id} value={c.id}>{c.book} · {c.number}. {c.title}</option>)}</select>
        </label>
        <label className="text-sm font-bold text-[var(--navy)]">{t("Type")}<select value={kind} onChange={(e) => setKind(e.target.value as QuestionKind)} className={field}>{Object.entries(KIND_LABEL).map(([k, l]) => <option key={k} value={k}>{t(l)}</option>)}</select></label>
        <div className="grid grid-cols-2 gap-2">
          <label className="text-sm font-bold text-[var(--navy)]">{t("Language")}<select name="language" defaultValue={initial?.language ?? "en"} className={field}>{[["en", "English"], ["am", "Amharic"], ["ar", "Arabic"], ["om", "Afaan Oromo"], ["ti", "Tigrinya"], ["so", "Somali"], ["sil", "Siltigna"]].map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>
          <label className="text-sm font-bold text-[var(--navy)]">{t("Difficulty")}<select name="difficulty" defaultValue={initial?.difficulty ?? "medium"} className={field}>{["easy", "medium", "hard"].map((d) => <option key={d}>{d}</option>)}</select></label>
        </div>
        <label className="text-sm font-bold text-[var(--navy)] sm:col-span-2">{t("Question")}<textarea name="stem" required minLength={3} maxLength={2000} rows={3} dir="auto" defaultValue={initial?.stem} className="mt-1 w-full rounded-lg border border-[var(--border)] p-2 text-sm" /></label>
        {kind === "single_choice" && (
          <fieldset className="space-y-2 sm:col-span-2">
            <legend className="text-sm font-bold text-[var(--navy)]">{t("Options — choose the correct one")}</legend>
            {options.map((o, i) => (
              <div key={i} className="flex items-center gap-2">
                <input type="radio" name="correct" checked={correct === i} onChange={() => setCorrect(i)} aria-label={`Option ${String.fromCharCode(65 + i)} is correct`} className="h-5 w-5 accent-[var(--green)]" />
                <input value={o} onChange={(e) => setOptions(options.map((x, j) => (j === i ? e.target.value : x)))} maxLength={300} dir="auto" placeholder={`Option ${String.fromCharCode(65 + i)}`} aria-label={`Option ${String.fromCharCode(65 + i)}`} className="h-10 min-w-0 flex-1 rounded-lg border border-[var(--border)] px-3 text-sm" />
              </div>
            ))}
            {options.length < 6 && <button type="button" onClick={() => setOptions([...options, ""])} className="text-sm font-bold text-[var(--navy)] underline">{t("Add option")}</button>}
          </fieldset>
        )}
        {kind === "true_false" && (
          <fieldset className="flex gap-4 sm:col-span-2">
            <legend className="text-sm font-bold text-[var(--navy)]">{t("The statement is")}</legend>
            {[true, false].map((v) => <label key={String(v)} className="flex items-center gap-2 font-semibold"><input type="radio" checked={truth === v} onChange={() => setTruth(v)} className="h-5 w-5 accent-[var(--green)]" /> {v ? t("True") : t("False")}</label>)}
          </fieldset>
        )}
        {kind === "short_answer" && (
          <label className="text-sm font-bold text-[var(--navy)] sm:col-span-2">{t("Accepted answers (one per line). Capital letters, spaces and Amharic letter variants are ignored when marking.")}
            <textarea name="accepted" required rows={3} dir="auto" defaultValue={initial?.answer.accepted?.join("\n")} className="mt-1 w-full rounded-lg border border-[var(--border)] p-2 text-sm" />
          </label>
        )}
        <label className="text-sm font-bold text-[var(--navy)] sm:col-span-2">{t("Explanation shown after the student answers")}<textarea name="explanation" maxLength={2000} rows={2} dir="auto" defaultValue={initial?.explanation} className="mt-1 w-full rounded-lg border border-[var(--border)] p-2 text-sm" /></label>
        <div className="flex gap-2 sm:col-span-2">
          <button type="submit" className="btn-primary min-h-0 px-5 py-2.5">{t("Save draft")}</button>
          <button type="button" onClick={onCancel} className="btn-secondary min-h-0 px-5 py-2.5">{t("Cancel")}</button>
        </div>
      </form>
    </Card>
  )
}

/** Button used on an approved chapter in the textbook review screen. */
export function DraftWithAI({ chapterId, onDone }: { chapterId: string; onDone: (msg: string, error?: boolean) => void }) {
  const t = useT()
  const [busy, setBusy] = useState(false)
  async function run() {
    setBusy(true)
    try {
      const r = await api.draftQuestions(chapterId, { count: 5, kinds: ["single_choice", "true_false"], difficulty: "medium" })
      onDone(r.rejected ? t("{n} draft question(s) created, {r} rejected because they did not match the book. Check them in the Questions tab.", { n: r.created.length, r: r.rejected }) : t("{n} draft question(s) created. Check them in the Questions tab.", { n: r.created.length }))
    } catch (e) {
      onDone(errorText(e), true)
    } finally {
      setBusy(false)
    }
  }
  return <button type="button" disabled={busy} onClick={() => void run()} className="btn-secondary inline-flex min-h-0 items-center gap-1 px-3 py-1.5 text-sm"><Sparkles className="h-4 w-4" /> {busy ? t("Drafting…") : t("Draft questions with AI")}</button>
}

// --- Exams ----------------------------------------------------------------------------------------
export function ExamsPanel() {
  const t = useT()
  const { can } = useAuth()
  const gss = useGradeSubjects()
  const [list, setList] = useState<AssessmentInfo[] | null>(null)
  const [adding, setAdding] = useState(false)
  const [picking, setPicking] = useState<AssessmentInfo | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const load = useCallback(() => { api.assessments().then(setList).catch((e) => setError(errorText(e))) }, [])
  useEffect(load, [load])

  async function act(fn: () => Promise<unknown>, done: string) {
    setError(null)
    setMsg(null)
    try { await fn(); setMsg(done); load() } catch (e) { setError(errorText(e)) }
  }

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const f = new FormData(event.currentTarget)
    const body: AssessmentInput = {
      grade_subject_id: String(f.get("gs")), title: String(f.get("title")), kind: String(f.get("kind")) as AssessmentInput["kind"], instructions: String(f.get("instructions") || ""),
      time_limit_minutes: f.get("time") ? Number(f.get("time")) : null, pass_percent: Number(f.get("pass") || 50), show_answers_after: f.get("show") === "on",
    }
    await act(async () => { const a = await api.createAssessment(body); setAdding(false); setPicking(a) }, t("Exam created. Now choose its questions."))
  }

  if (picking) return <QuestionPicker exam={picking} onDone={(m) => { setPicking(null); setMsg(m); load() }} onCancel={() => setPicking(null)} />
  if (!list) return error ? <ErrorState message={error} /> : <LoadingState />

  return (
    <div className="space-y-4">
      {error && <ErrorState message={error} />}
      {msg && <SuccessState message={msg} />}
      {can("content:create") && (adding ? (
        <Card>
          <form method="post" onSubmit={create} className="grid gap-3 sm:grid-cols-2">
            <h2 className="text-lg font-black text-[var(--navy)] sm:col-span-2">{t("New exam")}</h2>
            <label className="text-sm font-bold text-[var(--navy)]">{t("Grade and subject")}<select name="gs" required className={field}>{gss?.map((g) => <option key={g.id} value={g.id}>{g.label}</option>)}</select></label>
            <label className="text-sm font-bold text-[var(--navy)]">{t("Title")}<input name="title" required minLength={3} maxLength={255} className={field} placeholder={t("e.g. Unit 1 quiz")} /></label>
            <label className="text-sm font-bold text-[var(--navy)]">{t("Type")}<select name="kind" className={field}><option value="quiz">{t("Quiz")}</option><option value="mock_exam">{t("Mock exam")}</option><option value="competition">{t("Competition paper")}</option></select></label>
            <div className="grid grid-cols-2 gap-2">
              <label className="text-sm font-bold text-[var(--navy)]">{t("Time limit (min)")}<input name="time" type="number" min={1} max={300} placeholder={t("None")} className={field} /></label>
              <label className="text-sm font-bold text-[var(--navy)]">{t("Pass mark %")}<input name="pass" type="number" min={0} max={100} defaultValue={50} className={field} /></label>
            </div>
            <label className="text-sm font-bold text-[var(--navy)] sm:col-span-2">{t("Instructions for students")}<textarea name="instructions" maxLength={3000} rows={2} dir="auto" className="mt-1 w-full rounded-lg border border-[var(--border)] p-2 text-sm" /></label>
            <label className="flex items-center gap-2 text-sm font-bold text-[var(--navy)] sm:col-span-2"><input type="checkbox" name="show" defaultChecked className="h-5 w-5 accent-[var(--orange)]" /> {t("Show correct answers and explanations after submitting")}</label>
            <div className="flex gap-2 sm:col-span-2">
              <button type="submit" className="btn-primary min-h-0 px-5 py-2.5">{t("Create")}</button>
              <button type="button" onClick={() => setAdding(false)} className="btn-secondary min-h-0 px-5 py-2.5">{t("Cancel")}</button>
            </div>
          </form>
        </Card>
      ) : <button type="button" onClick={() => setAdding(true)} className="btn-primary inline-flex items-center gap-2 px-5"><Plus className="h-5 w-5" /> {t("New exam")}</button>)}
      {list.length === 0 && <Card><EmptyState title={t("No exams yet")} text="Create an exam, add approved questions, then publish it." /></Card>}
      {list.map((a) => {
        const notReady = a.items.filter((i) => i.review_status !== "approved").length
        return (
          <Card key={a.id} className="space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <p className="text-xs font-bold text-[var(--orange-text)]">{a.grade_subject} · {a.kind === "mock_exam" ? t("Mock exam") : a.kind === "competition" ? t("Competition paper") : t("Quiz")} · {a.time_limit_minutes ? t("{n} min", { n: a.time_limit_minutes }) : t("no time limit")} · {t("pass {n}%", { n: a.pass_percent })}</p>
                <h2 className="text-lg font-black text-[var(--navy)]">{a.title}</h2>
              </div>
              <Pill v={a.status} />
            </div>
            <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("{q} questions · {p} points", { q: a.items.length, p: a.max_score })}{notReady > 0 && <span className="text-[var(--orange-text)]"> · {t("{n} not approved yet", { n: notReady })}</span>}</p>
            <div className="flex flex-wrap gap-2">
              {a.status === "draft" && can("content:create") && <button type="button" onClick={() => setPicking(a)} className="btn-secondary min-h-0 px-4 py-1.5 text-sm">{t("Choose questions")}</button>}
              {a.status === "draft" && can("content:publish") && <button type="button" disabled={a.items.length === 0 || notReady > 0} onClick={() => void act(() => api.publishAssessment(a.id), t("Published. Students can take it now."))} className="btn-primary inline-flex min-h-0 items-center gap-1 px-4 py-1.5 text-sm"><Send className="h-4 w-4" /> {t("Publish")}</button>}
              {a.status === "published" && can("content:publish") && <button type="button" onClick={() => { if (window.confirm(t("Archive this exam? Students won't be able to start it; past results stay."))) void act(() => api.archiveAssessment(a.id), t("Archived.")) }} className="btn-secondary min-h-0 px-4 py-1.5 text-sm">{t("Archive")}</button>}
            </div>
          </Card>
        )
      })}
    </div>
  )
}

function QuestionPicker({ exam, onDone, onCancel }: { exam: AssessmentInfo; onDone: (m: string) => void; onCancel: () => void }) {
  const t = useT()
  const [pool, setPool] = useState<QuestionInfo[] | null>(null)
  const [chosen, setChosen] = useState<Record<string, number>>(Object.fromEntries(exam.items.map((i) => [i.question_id, i.points])))
  const [order, setOrder] = useState<string[]>(exam.items.map((i) => i.question_id))
  const [error, setError] = useState<string | null>(null)
  useEffect(() => { api.questions({ grade_subject_id: exam.grade_subject_id }).then((qs) => setPool(qs.filter((q) => q.review_status !== "retired"))).catch((e) => setError(errorText(e))) }, [exam.grade_subject_id])

  function toggle(id: string) {
    if (id in chosen) {
      const { [id]: _removed, ...rest } = chosen
      setChosen(rest)
      setOrder(order.filter((x) => x !== id))
    } else {
      setChosen({ ...chosen, [id]: 1 })
      setOrder([...order, id])
    }
  }
  async function save() {
    try {
      await api.setAssessmentQuestions(exam.id, order.map((id) => ({ question_id: id, points: chosen[id] })))
      onDone(t("Questions saved."))
    } catch (e) {
      setError(errorText(e))
    }
  }
  if (!pool) return error ? <ErrorState message={error} /> : <LoadingState />
  const total = order.reduce((s, id) => s + (chosen[id] ?? 0), 0)
  return (
    <div className="space-y-4 pb-24">
      <h2 className="text-2xl font-black text-[var(--navy)]">Questions for “{exam.title}”</h2>
      <p className="text-sm font-semibold text-[var(--text-secondary)]">{exam.grade_subject}. You can add drafts now, but every question must be approved before the exam can be published.</p>
      {error && <ErrorState message={error} />}
      {pool.length === 0 && <Card><EmptyState title={t("No questions for this subject")} text="Write questions in the Questions tab first." /></Card>}
      {pool.map((q) => (
        <label key={q.id} className={cn("flex cursor-pointer items-start gap-3 rounded-xl border-2 bg-white p-3", q.id in chosen ? "border-[var(--orange)]" : "border-[var(--border)]")}>
          <input type="checkbox" checked={q.id in chosen} onChange={() => toggle(q.id)} className="mt-1 h-5 w-5 accent-[var(--orange)]" />
          <span className="min-w-0 flex-1">
            <span className="block font-bold text-[var(--navy)]" dir="auto">{q.stem}</span>
            <span className="mt-1 flex flex-wrap items-center gap-2 text-xs font-semibold text-[var(--text-secondary)]"><Pill v={q.review_status} /> {t(KIND_LABEL[q.kind])} · {t(q.difficulty)}{q.chapter_title && ` · ${t("Ch. {title}", { title: q.chapter_title })}`}</span>
          </span>
          {q.id in chosen && (
            <span className="flex items-center gap-1 text-xs font-bold text-[var(--navy)]" onClick={(e) => e.preventDefault()}>
              {t("Points")} <input type="number" min={1} max={20} value={chosen[q.id]} onChange={(e) => setChosen({ ...chosen, [q.id]: Math.max(1, Math.min(20, Number(e.target.value) || 1)) })} aria-label={t("Points")} className="h-8 w-14 rounded-lg border border-[var(--border)] px-2" />
            </span>
          )}
        </label>
      ))}
      <div className="fixed inset-x-0 bottom-16 z-20 border-t border-[var(--border)] bg-white/95 p-3 backdrop-blur md:bottom-0">
        <div className="mx-auto flex max-w-5xl items-center justify-between gap-3">
          <span className="text-sm font-bold text-[var(--navy)]">{order.length} chosen · {total} points</span>
          <div className="flex gap-2">
            <button type="button" onClick={onCancel} className="btn-secondary min-h-0 px-4 py-2">{t("Cancel")}</button>
            <button type="button" onClick={() => void save()} className="btn-primary inline-flex min-h-0 items-center gap-1 px-4 py-2"><CheckCircle2 className="h-4 w-4" /> {t("Save")}</button>
          </div>
        </div>
      </div>
    </div>
  )
}
