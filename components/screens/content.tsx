"use client"

/** Content workspace: curriculum (grades × subjects), textbooks (upload → review chapters → publish), lessons. */
import Link from "next/link"
import { FormEvent, useCallback, useEffect, useState } from "react"
import { CheckCircle2, FileUp, Lock, Plus, Send, X, XCircle } from "lucide-react"

import { useAuth } from "@/components/auth-provider"
import { useT } from "@/components/i18n-provider"
import { DraftWithAI, ExamsPanel, QuestionsPanel } from "@/components/screens/exam-authoring"
import { Card, EmptyState, ErrorState, LoadingState, SuccessState } from "@/components/shell"
import { api, ApiError, ChapterInfo, CurriculumTree, LessonInfo, TextbookInfo } from "@/lib/api"
import { cn } from "@/lib/utils"

function errorText(e: unknown) {
  if (e instanceof ApiError) return e.mfaSetupRequired ? "Turn on 2-step verification on your Profile page to do this." : e.message
  return "Something went wrong."
}

const STATUS: Record<string, string> = {
  processing: "bg-[var(--soft-blue)] text-[var(--navy)]", ready_for_review: "bg-[var(--warning-bg)] text-[var(--orange-text)]",
  published: "bg-[var(--success-bg)] text-[var(--green-dark)]", archived: "bg-gray-100 text-gray-600", failed: "bg-red-50 text-[var(--error)]",
  rejected: "bg-red-50 text-[var(--error)]", proposed: "bg-[var(--warning-bg)] text-[var(--orange-text)]", approved: "bg-[var(--success-bg)] text-[var(--green-dark)]",
  draft: "bg-[var(--soft-blue)] text-[var(--navy)]", in_review: "bg-[var(--warning-bg)] text-[var(--orange-text)]", needs_changes: "bg-red-50 text-[var(--error)]",
  licensed: "bg-[var(--success-bg)] text-[var(--green-dark)]", pending_permission: "bg-[var(--warning-bg)] text-[var(--orange-text)]",
}
export function Pill({ v }: { v: string }) {
  const t = useT()
  return <span className={cn("rounded-full px-2.5 py-1 text-xs font-bold", STATUS[v] ?? "bg-[var(--soft-blue)]")}>{t(v.replace(/_/g, " "))}</span>
}

export function ContentScreen() {
  const t = useT()
  const { can } = useAuth()
  const [tab, setTab] = useState<"textbooks" | "questions" | "exams" | "curriculum">("textbooks")
  const [openVersion, setOpenVersion] = useState<string | null>(null)
  if (!can("content:create") && !can("content:review") && !can("curriculum:manage")) {
    return <EmptyState title={t("For content teams")} text="This page is for teachers, curriculum reviewers and administrators." />
  }
  if (openVersion) return <VersionReview id={openVersion} onBack={() => setOpenVersion(null)} />
  return (
    <div className="space-y-5">
      <h1 className="text-3xl font-black text-[var(--navy)]">{t("School content")}</h1>
      <div className="flex flex-wrap gap-2" role="tablist">
        {([["textbooks", "Textbooks"], ["questions", "Questions"], ["exams", "Exams"], ["curriculum", "Curriculum"]] as const).map(([k, l]) => (
          <button key={k} type="button" role="tab" aria-selected={tab === k} onClick={() => setTab(k)} className={cn("rounded-xl px-4 py-2 text-sm font-bold", tab === k ? "bg-[var(--navy)] text-white" : "border border-[var(--border)] bg-white text-[var(--navy)]")}>{l}</button>
        ))}
      </div>
      {tab === "curriculum" ? <CurriculumPanel /> : tab === "questions" ? <QuestionsPanel /> : tab === "exams" ? <ExamsPanel /> : <TextbooksPanel onOpen={setOpenVersion} />}
    </div>
  )
}

function CurriculumPanel() {
  const t = useT()
  const { can } = useAuth()
  const [tree, setTree] = useState<CurriculumTree | null>(null)
  const [error, setError] = useState<string | null>(null)
  const load = useCallback(() => { api.curriculum().then(setTree).catch((e) => setError(errorText(e))) }, [])
  useEffect(load, [load])
  if (error) return <ErrorState message={error} />
  if (!tree) return <LoadingState />
  const manage = can("curriculum:manage")
  async function act(fn: () => Promise<unknown>) {
    setError(null)
    try { await fn(); load() } catch (e) { setError(errorText(e)) }
  }
  return (
    <div className="space-y-4">
      <Card className="text-sm font-semibold text-[var(--text-secondary)]">
        {t("Add a subject to a grade only after checking the official curriculum for that grade. Nothing is added automatically.")}
      </Card>
      {tree.curricula.map((c) => (
        <div key={c.id} className="space-y-3">
          <h2 className="text-xl font-black text-[var(--navy)]">{c.name}{c.version_label && ` — ${c.version_label}`}</h2>
          <div className="grid gap-3 md:grid-cols-2">
            {c.grades.map((g) => (
              <Card key={g.id} className="space-y-2 p-4">
                <h3 className="font-black text-[var(--navy)]">{t("Grade {n}", { n: g.number })}</h3>
                <div className="flex flex-wrap gap-1.5">
                  {g.subjects.length === 0 && <span className="text-sm font-semibold text-[var(--text-muted)]">{t("No subjects yet")}</span>}
                  {g.subjects.map((s) => (
                    <span key={s.grade_subject_id} className="inline-flex items-center gap-1 rounded-full bg-[var(--soft-blue)] px-2.5 py-1 text-xs font-bold text-[var(--navy)]">
                      {s.subject.name}
                      {manage && <button type="button" aria-label={`Remove ${s.subject.name}`} onClick={() => void act(() => api.unassignSubject(s.grade_subject_id))}><X className="h-3 w-3" /></button>}
                    </span>
                  ))}
                </div>
                {manage && (
                  <select aria-label={t("Add subject to {grade}", { grade: t("Grade {n}", { n: g.number }) })} defaultValue="" onChange={(e) => { const v = e.target.value; e.target.value = ""; if (v) void act(() => api.assignSubject(g.id, v)) }} className="h-9 rounded-lg border border-[var(--border)] px-2 text-sm font-semibold">
                    <option value="">{t("+ Add subject")}</option>
                    {tree.subjects.filter((s) => !g.subjects.some((x) => x.subject.id === s.id)).map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
                  </select>
                )}
              </Card>
            ))}
          </div>
        </div>
      ))}
    </div>
  )
}

function TextbooksPanel({ onOpen }: { onOpen: (versionId: string) => void }) {
  const t = useT()
  const { can } = useAuth()
  const [books, setBooks] = useState<TextbookInfo[] | null>(null)
  const [tree, setTree] = useState<CurriculumTree | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const [adding, setAdding] = useState(false)
  const load = useCallback(() => {
    api.textbooks().then(setBooks).catch((e) => setError(errorText(e)))
    api.curriculum().then(setTree).catch(() => undefined)
  }, [])
  useEffect(load, [load])

  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const f = new FormData(event.currentTarget)
    setError(null)
    try {
      await api.createTextbook({
        grade_subject_id: String(f.get("gs")), title: String(f.get("title")), language: String(f.get("language")),
        source: { title: String(f.get("source_title")), author: String(f.get("author") || ""), publisher: String(f.get("publisher") || ""), year: f.get("year") ? Number(f.get("year")) : null },
        allow_student_download: f.get("download") === "on",
      })
      setAdding(false)
      setMsg(t("Textbook created. Now upload the file."))
      load()
    } catch (e) {
      setError(errorText(e))
    }
  }

  async function upload(book: TextbookInfo, file: File | undefined) {
    if (!file) return
    setError(null)
    setMsg(`Uploading “${file.name}”…`)
    try {
      await api.uploadVersion(book.id, file)
      setMsg(t("Uploaded. We are reading the text and finding chapters — refresh in a moment."))
      window.setTimeout(load, 2500)
    } catch (e) {
      setMsg(null)
      setError(errorText(e))
    }
  }

  if (!books) return error ? <ErrorState message={error} /> : <LoadingState />
  const gradeSubjects = tree?.curricula.flatMap((c) => c.grades.flatMap((g) => g.subjects.map((s) => ({ id: s.grade_subject_id, label: `${g.name} — ${s.subject.name}` })))) ?? []
  const input = "mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-3 text-sm font-semibold"

  return (
    <div className="space-y-4">
      {error && <ErrorState message={error} />}
      {msg && <SuccessState message={msg} />}
      {can("content:create") && (
        adding ? (
          <Card>
            <form method="post" onSubmit={create} className="grid gap-3 sm:grid-cols-2">
              <h2 className="text-lg font-black text-[var(--navy)] sm:col-span-2">{t("New textbook")}</h2>
              {gradeSubjects.length === 0 && <p className="text-sm font-bold text-[var(--orange-text)] sm:col-span-2">{t("An administrator must first add subjects to grades (Curriculum tab).")}</p>}
              <label className="text-sm font-bold text-[var(--navy)]">{t("Grade and subject")}<select name="gs" required className={input}>{gradeSubjects.map((g) => <option key={g.id} value={g.id}>{g.label}</option>)}</select></label>
              <label className="text-sm font-bold text-[var(--navy)]">{t("Title shown to students")}<input name="title" required minLength={2} maxLength={255} className={input} /></label>
              <label className="text-sm font-bold text-[var(--navy)]">{t("Language")}<select name="language" className={input}>{[["en", "English"], ["am", "Amharic"], ["ar", "Arabic"], ["om", "Afaan Oromo"], ["ti", "Tigrinya"], ["so", "Somali"], ["sil", "Siltigna"]].map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></label>
              <label className="text-sm font-bold text-[var(--navy)]">{t("Book title (source)")}<input name="source_title" required minLength={2} className={input} /></label>
              <label className="text-sm font-bold text-[var(--navy)]">{t("Author / publisher")}<input name="author" className={input} placeholder={t("e.g. Ministry of Education")} /></label>
              <label className="text-sm font-bold text-[var(--navy)]">{t("Year")}<input name="year" type="number" min={1900} max={2100} className={input} /></label>
              <label className="flex items-center gap-2 text-sm font-bold text-[var(--navy)] sm:col-span-2"><input type="checkbox" name="download" className="h-5 w-5 accent-[var(--orange)]" /> {t("The licence allows students to download the file")}</label>
              <div className="flex gap-2 sm:col-span-2">
                <button type="submit" className="btn-primary min-h-0 px-5 py-2.5">{t("Create")}</button>
                <button type="button" onClick={() => setAdding(false)} className="btn-secondary min-h-0 px-5 py-2.5">{t("Cancel")}</button>
              </div>
            </form>
          </Card>
        ) : <button type="button" onClick={() => setAdding(true)} className="btn-primary inline-flex items-center gap-2 px-5"><Plus className="h-5 w-5" /> {t("New textbook")}</button>
      )}
      {books.length === 0 && <Card><EmptyState title={t("No textbooks yet")} text="Create a textbook, then upload a PDF, Word (.docx) or text file." /></Card>}
      {books.map((b) => (
        <Card key={b.id} className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <p className="text-xs font-bold text-[var(--orange-text)]">Grade {b.grade} · {b.subject} · {b.language}</p>
              <h2 className="text-lg font-black text-[var(--navy)]">{b.title}</h2>
              <p className="text-sm font-semibold text-[var(--text-secondary)]">Source: {b.source_title}</p>
            </div>
            <Pill v={b.license_status} />
          </div>
          {b.license_status !== "licensed" && (
            <p className="flex items-center gap-2 text-sm font-semibold text-[var(--orange-text)]"><Lock className="h-4 w-4" /> {t("Students can't see this book until the licence is recorded.")} <Link href="/review" className="underline">{t("Review → Sources & licences")}</Link></p>
          )}
          {b.versions.map((v) => (
            <div key={v.id} className="flex flex-wrap items-center gap-3 rounded-xl border border-[var(--border)] p-3 text-sm">
              <span className="font-black text-[var(--navy)]">v{v.version_number}</span>
              <Pill v={v.status} />
              <span className="font-semibold text-[var(--text-secondary)]">{v.file_name}{v.page_count ? ` · ${t("{n} pages", { n: v.page_count })}` : ""} · {t("{n}/{total} chapters approved", { n: v.approved_chapters, total: v.chapters })}{v.scan_status === "not_scanned" ? ` · ${t("not virus-scanned")}` : ""}</span>
              {v.error && <span className="w-full font-bold text-[var(--error)]">{v.error}</span>}
              {["ready_for_review", "published", "archived"].includes(v.status) && <button type="button" onClick={() => onOpen(v.id)} className="btn-secondary ms-auto min-h-0 px-4 py-1.5">{t("Open")}</button>}
            </div>
          ))}
          {can("content:create") && (
            <label className="btn-secondary inline-flex cursor-pointer items-center gap-2 px-4">
              <FileUp className="h-5 w-5" /> {b.versions.length ? t("Upload a new version (PDF, DOCX, TXT)") : t("Upload the file (PDF, DOCX, TXT)")}
              <input type="file" accept=".pdf,.docx,.txt,application/pdf" className="sr-only" onChange={(e) => void upload(b, e.target.files?.[0])} />
            </label>
          )}
        </Card>
      ))}
    </div>
  )
}

function VersionReview({ id, onBack }: { id: string; onBack: () => void }) {
  const t = useT()
  const { can } = useAuth()
  const [data, setData] = useState<Awaited<ReturnType<typeof api.versionDetail>> | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const [lessonsFor, setLessonsFor] = useState<string | null>(null)
  const load = useCallback(() => { api.versionDetail(id).then(setData).catch((e) => setError(errorText(e))) }, [id])
  useEffect(load, [load])
  if (!data) return error ? <ErrorState message={error} /> : <LoadingState />
  const editable = data.version.status === "ready_for_review" && can("content:review")

  async function act(fn: () => Promise<unknown>, done: string) {
    setError(null)
    setMsg(null)
    try { await fn(); setMsg(done); load() } catch (e) { setError(errorText(e)) }
  }

  return (
    <div className="space-y-5">
      <button type="button" onClick={onBack} className="font-bold text-[var(--navy)]">{t("← All textbooks")}</button>
      <header className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-xs font-bold text-[var(--orange-text)]">Grade {data.textbook.grade} · {data.textbook.subject} · version {data.version.version_number}</p>
          <h1 className="text-2xl font-black text-[var(--navy)]">{data.textbook.title}</h1>
        </div>
        <Pill v={data.version.status} />
      </header>
      {error && <ErrorState message={error} />}
      {msg && <SuccessState message={msg} />}
      <Card className="text-sm font-semibold text-[var(--text-secondary)]">
        Chapters were found automatically from headings like “Unit 1” or “ምዕራፍ 1”. Check each title and page range against the book, then approve.
        Only approved chapters are shown to students.
      </Card>
      {data.chapters.map((c) => <ChapterRow key={c.id} c={c} editable={editable} onSave={(body, done) => void act(() => api.updateChapter(c.id, body), done)} onLessons={() => setLessonsFor(lessonsFor === c.id ? null : c.id)} lessonsOpen={lessonsFor === c.id} />)}
      {editable && <AddChapter onAdd={(body) => void act(() => api.addChapter(id, body), t("Chapter added."))} next={(data.chapters.at(-1)?.number ?? 0) + 1} />}
      <div className="flex flex-wrap gap-2">
        {can("content:publish") && data.version.status === "ready_for_review" && (
          <button type="button" onClick={() => void act(() => api.publishVersion(id), t("Published. Students can now see the approved chapters."))} className="btn-primary inline-flex items-center gap-2 px-5"><Send className="h-5 w-5" /> {t("Publish to students")}</button>
        )}
        {can("content:review") && data.version.status === "ready_for_review" && (
          <button type="button" onClick={() => { const c = window.prompt(t("Why are you rejecting this version?")); if (c) void act(() => api.rejectVersion(id, c), t("Version rejected.")) }} className="btn-secondary inline-flex items-center gap-2 px-5 text-[var(--error)]"><XCircle className="h-5 w-5" /> {t("Reject version")}</button>
        )}
      </div>
    </div>
  )
}

function ChapterRow({ c, editable, onSave, onLessons, lessonsOpen }: { c: ChapterInfo; editable: boolean; onSave: (b: Partial<ChapterInfo>, done: string) => void; onLessons: () => void; lessonsOpen: boolean }) {
  const t = useT()
  const [title, setTitle] = useState(c.title)
  const [start, setStart] = useState(c.start_page ?? "")
  const [end, setEnd] = useState(c.end_page ?? "")
  const { can } = useAuth()
  const [note, setNote] = useState<{ m: string; err: boolean } | null>(null)
  const pages = { title, start_page: start === "" ? null : Number(start), end_page: end === "" ? null : Number(end) }
  const field = "h-9 rounded-lg border border-[var(--border)] px-2 text-sm font-semibold disabled:bg-[var(--soft-blue)]"
  return (
    <Card className="space-y-2 p-4">
      <div className="flex flex-wrap items-center gap-2">
        <span className="grid h-9 w-9 place-items-center rounded-lg bg-[var(--navy)] font-black text-white">{c.number}</span>
        <input value={title} onChange={(e) => setTitle(e.target.value)} disabled={!editable} aria-label={t("Chapter title")} className={cn(field, "min-w-0 flex-1")} />
        <label className="text-xs font-bold text-[var(--navy)]">{t("Pages")} <input value={start} onChange={(e) => setStart(e.target.value)} disabled={!editable} inputMode="numeric" aria-label={t("Start page")} className={cn(field, "w-16")} /></label>
        <label className="text-xs font-bold text-[var(--navy)]">to <input value={end} onChange={(e) => setEnd(e.target.value)} disabled={!editable} inputMode="numeric" aria-label={t("End page")} className={cn(field, "w-16")} /></label>
        <Pill v={c.review_status} />
      </div>
      <p className="text-xs font-semibold text-[var(--text-secondary)]">{c.passages} passages{c.preview && ` · “${c.preview.slice(0, 160)}…”`}</p>
      <div className="flex flex-wrap gap-2">
        {editable && <button type="button" onClick={() => onSave({ ...pages, review_status: "approved" }, `Chapter ${c.number} approved.`)} className="btn-primary inline-flex min-h-0 items-center gap-1 px-3 py-1.5 text-sm"><CheckCircle2 className="h-4 w-4" /> {t("Save & approve")}</button>}
        {editable && <button type="button" onClick={() => onSave(pages, "Saved.")} className="btn-secondary min-h-0 px-3 py-1.5 text-sm">{t("Save")}</button>}
        {editable && <button type="button" onClick={() => onSave({ review_status: "rejected" }, `Chapter ${c.number} hidden.`)} className="btn-secondary min-h-0 px-3 py-1.5 text-sm text-[var(--error)]">{t("Reject")}</button>}
        <button type="button" onClick={onLessons} className="btn-secondary min-h-0 px-3 py-1.5 text-sm">{lessonsOpen ? t("Hide lessons") : t("Lessons")}</button>
        {c.review_status === "approved" && can("content:create") && <DraftWithAI chapterId={c.id} onDone={(m, err) => setNote({ m, err: !!err })} />}
      </div>
      {note && <p className={cn("text-sm font-bold", note.err ? "text-[var(--error)]" : "text-[var(--green-dark)]")}>{note.m}</p>}
      {lessonsOpen && <Lessons chapterId={c.id} />}
    </Card>
  )
}

function AddChapter({ onAdd, next }: { onAdd: (b: { number: number; title: string; start_page: number | null; end_page: number | null }) => void; next: number }) {
  const t = useT()
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const f = new FormData(event.currentTarget)
    onAdd({ number: Number(f.get("number")), title: String(f.get("title")), start_page: f.get("start") ? Number(f.get("start")) : null, end_page: f.get("end") ? Number(f.get("end")) : null })
    event.currentTarget.reset()
  }
  const field = "h-9 rounded-lg border border-[var(--border)] px-2 text-sm font-semibold"
  return (
    <form method="post" onSubmit={submit} className="flex flex-wrap items-center gap-2 rounded-xl border border-dashed border-[var(--border)] p-3">
      <span className="text-sm font-bold text-[var(--navy)]">{t("Add a missing chapter:")}</span>
      <input name="number" type="number" min={1} defaultValue={next} aria-label={t("Number")} className={cn(field, "w-16")} />
      <input name="title" required placeholder={t("Title")} aria-label={t("Title")} className={cn(field, "min-w-0 flex-1")} />
      <input name="start" type="number" min={1} placeholder={t("From")} aria-label={t("Start page")} className={cn(field, "w-20")} />
      <input name="end" type="number" min={1} placeholder={t("To")} aria-label={t("End page")} className={cn(field, "w-20")} />
      <button type="submit" className="btn-secondary min-h-0 px-3 py-1.5 text-sm">{t("Add")}</button>
    </form>
  )
}

function Lessons({ chapterId }: { chapterId: string }) {
  const t = useT()
  const { can, user } = useAuth()
  const [lessons, setLessons] = useState<LessonInfo[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const load = useCallback(() => { api.chapterLessons(chapterId).then(setLessons).catch((e) => setError(errorText(e))) }, [chapterId])
  useEffect(load, [load])
  async function act(fn: () => Promise<unknown>) {
    setError(null)
    try { await fn(); load() } catch (e) { setError(errorText(e)) }
  }
  async function create(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const f = new FormData(form)
    await act(() => api.createLesson(chapterId, { title: String(f.get("title")), objectives: String(f.get("objectives") || ""), body: String(f.get("body")) }))
    form.reset()
  }
  if (!lessons) return error ? <ErrorState message={error} /> : <LoadingState />
  return (
    <div className="space-y-2 rounded-xl bg-[var(--soft-blue)] p-3">
      {error && <ErrorState message={error} />}
      {lessons.map((l) => (
        <div key={l.id} className="rounded-lg bg-white p-3">
          <div className="flex flex-wrap items-center gap-2">
            <strong className="text-[var(--navy)]">{l.number}. {l.title}</strong> <Pill v={l.review_status} /> <span className="text-xs text-[var(--text-secondary)]">v{l.version}</span>
          </div>
          <p className="mt-1 line-clamp-3 whitespace-pre-wrap text-sm text-[var(--navy)]">{l.body}</p>
          {l.review_comment && <p className="mt-1 text-xs font-bold text-[var(--orange-text)]">Reviewer: {l.review_comment}</p>}
          <div className="mt-2 flex flex-wrap gap-2">
            {(l.review_status === "draft" || l.review_status === "needs_changes") && l.created_by === user?.id && <button type="button" onClick={() => void act(() => api.submitLesson(l.id))} className="btn-secondary min-h-0 px-3 py-1 text-xs">{t("Submit for review")}</button>}
            {l.review_status === "in_review" && can("content:review") && l.created_by !== user?.id && (
              <>
                <button type="button" onClick={() => void act(() => api.reviewLesson(l.id, "approve"))} className="btn-primary min-h-0 px-3 py-1 text-xs">{t("Approve")}</button>
                <button type="button" onClick={() => { const c = window.prompt(t("What needs to change?")); if (c) void act(() => api.reviewLesson(l.id, "needs_changes", c)) }} className="btn-secondary min-h-0 px-3 py-1 text-xs">{t("Needs changes")}</button>
              </>
            )}
          </div>
        </div>
      ))}
      {can("content:create") && (
        <form method="post" onSubmit={create} className="space-y-2 rounded-lg bg-white p-3">
          <p className="text-sm font-black text-[var(--navy)]">{t("Write a lesson")}</p>
          <input name="title" required minLength={2} maxLength={255} placeholder={t("Lesson title")} aria-label={t("Lesson title")} className="h-9 w-full rounded-lg border border-[var(--border)] px-2 text-sm" />
          <input name="objectives" maxLength={2000} placeholder={t("What students will learn (optional)")} aria-label={t("Objectives")} className="h-9 w-full rounded-lg border border-[var(--border)] px-2 text-sm" />
          <textarea name="body" required minLength={10} maxLength={30000} rows={5} dir="auto" placeholder={t("Lesson text — simple language, short paragraphs, examples")} aria-label={t("Lesson text")} className="w-full rounded-lg border border-[var(--border)] p-2 text-sm" />
          <button type="submit" className="btn-secondary min-h-0 px-4 py-1.5 text-sm">{t("Save draft")}</button>
        </form>
      )}
    </div>
  )
}
