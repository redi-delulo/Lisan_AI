"use client"

/**
 * Ethio School for students: Grade → Subject → Textbook → Chapter (lessons, textbook
 * text, ask the AI). Only published, licensed, reviewer-approved content appears.
 * Navigation uses ?grade= / ?book= / ?chapter= so every step has its own link.
 */
import Link from "next/link"
import { useRouter, useSearchParams } from "next/navigation"
import { FormEvent, useEffect, useState } from "react"
import { ArrowLeft, BookOpenCheck, ClipboardCheck, Download, GraduationCap, Loader2, MessageCircleQuestion, Quote, Sparkles } from "lucide-react"

import { useAuth } from "@/components/auth-provider"
import { Card, EmptyState, ErrorState, LoadingState } from "@/components/shell"
import { api, ApiError, LanguageCode, SchoolAnswer, SchoolBook, SchoolChapter } from "@/lib/api"
import { cn } from "@/lib/utils"

function errorText(e: unknown) {
  return e instanceof ApiError ? e.message : "Something went wrong. Please try again."
}

export function SchoolScreen() {
  const params = useSearchParams()
  const { user } = useAuth()
  const chapter = params?.get("chapter")
  const book = params?.get("book")
  const grade = Number(params?.get("grade")) || null

  if (!user) {
    return (
      <EmptyState
        title="Ethio School — Grades 1–12"
        text="Sign in to study textbooks chapter by chapter and ask the AI tutor about each chapter."
        action={<Link href="/signin?next=/school" className="btn-primary inline-flex items-center px-6">Sign In</Link>}
      />
    )
  }
  if (chapter) return <ChapterView id={chapter} />
  if (book) return <BookView id={book} />
  return <GradesView grade={grade} />
}

function GradesView({ grade }: { grade: number | null }) {
  const [grades, setGrades] = useState<Array<{ number: number; name: string; subjects: number; textbooks: number }> | null>(null)
  const [subjects, setSubjects] = useState<Awaited<ReturnType<typeof api.schoolGradeSubjects>> | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => { api.schoolGrades().then(setGrades).catch((e) => setError(errorText(e))) }, [])
  useEffect(() => {
    setSubjects(null)
    if (grade) api.schoolGradeSubjects(grade).then(setSubjects).catch((e) => setError(errorText(e)))
  }, [grade])

  return (
    <div className="space-y-5">
      <header>
        <h1 className="flex items-center gap-2 text-3xl font-black text-[var(--navy)]"><GraduationCap className="h-8 w-8 text-[var(--orange)]" /> Ethio School</h1>
        <p className="mt-1 font-semibold text-[var(--text-secondary)]">Choose your grade, then a subject and a textbook.</p>
        <Link href="/exams" className="btn-secondary mt-3 inline-flex min-h-0 items-center gap-2 px-4 py-2"><ClipboardCheck className="h-5 w-5" /> Exam practice & my results</Link>
      </header>
      {error && <ErrorState message={error} />}
      {!grades ? <LoadingState /> : (
        <div className="flex gap-2 overflow-x-auto pb-1">
          {grades.map((g) => (
            <Link key={g.number} href={`/school?grade=${g.number}`} className={cn("shrink-0 rounded-lg border px-3 py-2 text-sm font-bold", g.number === grade ? "border-[var(--orange)] bg-[var(--orange)] text-white" : "border-[var(--border)] bg-white text-[var(--navy)]")}>
              Grade {g.number}{g.textbooks > 0 && <span className="ml-1 opacity-80">· {g.textbooks}</span>}
            </Link>
          ))}
        </div>
      )}
      {grade && !subjects && !error && <LoadingState />}
      {grade && subjects && (subjects.every((s) => s.textbooks.length === 0) ? (
        <Card>
          <EmptyState title={`Grade ${grade} books are being prepared`} text="We only publish textbooks that are licensed and checked by curriculum reviewers. Until then you can ask the AI tutor about any topic." action={<Link href="/ai-tutor" className="btn-primary inline-flex items-center px-6">Ask the AI Tutor</Link>} />
        </Card>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2">
          {subjects.filter((s) => s.textbooks.length > 0).map((s) => (
            <Card key={s.subject_key} className="space-y-3">
              <h2 className="text-lg font-black text-[var(--navy)]">{s.subject} <span className="font-ethiopic text-base font-bold text-[var(--text-secondary)]">{s.subject_am}</span></h2>
              {s.textbooks.map((b) => (
                <Link key={b.id} href={`/school?book=${b.id}`} className="flex items-center gap-3 rounded-xl border border-[var(--border)] p-3 font-bold text-[var(--navy)] hover:border-[var(--orange)]">
                  <BookOpenCheck className="h-5 w-5 text-[var(--green)]" /> {b.title}
                </Link>
              ))}
            </Card>
          ))}
        </div>
      ))}
      {!grade && grades && <p className="font-semibold text-[var(--text-secondary)]">Tip: the number after a grade shows how many textbooks are ready.</p>}
    </div>
  )
}

function BookView({ id }: { id: string }) {
  const [book, setBook] = useState<SchoolBook | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => { api.schoolBook(id).then(setBook).catch((e) => setError(errorText(e))) }, [id])
  if (error) return <ErrorState message={error} />
  if (!book) return <LoadingState />
  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <Link href={`/school?grade=${book.grade}`} className="inline-flex items-center gap-2 font-bold text-[var(--navy)]"><ArrowLeft className="h-5 w-5" /> Grade {book.grade}</Link>
      <header>
        <p className="text-sm font-bold text-[var(--orange-dark)]">Grade {book.grade} · {book.subject}</p>
        <h1 className="text-3xl font-black text-[var(--navy)]">{book.title}</h1>
        <p className="text-sm font-semibold text-[var(--text-secondary)]">Source: {book.source}</p>
      </header>
      {book.can_download && (
        <a href={`/api/v1/school/textbooks/${book.id}/file`} className="btn-secondary inline-flex items-center gap-2 px-5"><Download className="h-5 w-5" /> Download textbook</a>
      )}
      <div className="space-y-3">
        {book.chapters.map((c) => (
          <Link key={c.id} href={`/school?chapter=${c.id}`} className="block">
            <Card className="flex items-center gap-4 p-4 hover:border-[var(--orange)]">
              <span className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-[var(--navy)] font-black text-white">{c.number}</span>
              <span className="min-w-0 flex-1">
                <span className="block font-black text-[var(--navy)]">{c.title}</span>
                <span className="text-sm font-semibold text-[var(--text-secondary)]">{c.start_page ? `Pages ${c.start_page}–${c.end_page ?? "…"}` : ""}{c.lessons.length > 0 && ` · ${c.lessons.length} lesson${c.lessons.length > 1 ? "s" : ""}`}</span>
              </span>
            </Card>
          </Link>
        ))}
      </div>
    </div>
  )
}

function ChapterView({ id }: { id: string }) {
  const router = useRouter()
  const { user } = useAuth()
  const [ch, setCh] = useState<SchoolChapter | null>(null)
  const [offset, setOffset] = useState(0)
  const [error, setError] = useState<string | null>(null)
  const [tab, setTab] = useState<"lessons" | "read" | "ask">("ask")
  const [practice, setPractice] = useState<number | null>(null)
  const [starting, setStarting] = useState(false)
  const canPractise = user?.permissions.includes("exams:take") ?? false
  useEffect(() => { if (canPractise) api.practiceAvailable(id).then((r) => setPractice(r.questions)).catch(() => setPractice(null)) }, [id, canPractise])
  async function startPractice() {
    setStarting(true)
    try { const a = await api.chapterPractice(id); router.push(`/exams?attempt=${a.id}`) } catch (e) { setError(errorText(e)); setStarting(false) }
  }

  useEffect(() => { api.schoolChapter(id, offset).then((c) => { setCh(c); if (c.lessons.length > 0 && offset === 0) setTab((t) => (t === "ask" ? "lessons" : t)) }).catch((e) => setError(errorText(e))) }, [id, offset])
  if (error) return <ErrorState message={error} />
  if (!ch) return <LoadingState />

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <button type="button" onClick={() => router.push(`/school?book=${ch.textbook_id}`)} className="inline-flex items-center gap-2 font-bold text-[var(--navy)]"><ArrowLeft className="h-5 w-5" /> {ch.textbook_title}</button>
      <header>
        <p className="text-sm font-bold text-[var(--orange-dark)]">Chapter {ch.number}{ch.start_page ? ` · pages ${ch.start_page}–${ch.end_page ?? "…"}` : ""}</p>
        <h1 className="text-3xl font-black text-[var(--navy)]">{ch.title}</h1>
      </header>
      <div className="flex flex-wrap gap-2" role="tablist">
        {([["ask", "Ask the AI"], ["lessons", `Lessons (${ch.lessons.length})`], ["read", "Read the textbook"]] as const).map(([k, l]) => (
          <button key={k} type="button" role="tab" aria-selected={tab === k} onClick={() => setTab(k)} className={cn("rounded-xl px-4 py-2 text-sm font-bold", tab === k ? "bg-[var(--navy)] text-white" : "border border-[var(--border)] bg-white text-[var(--navy)]")}>{l}</button>
        ))}
        {practice !== null && (practice > 0
          ? <button type="button" disabled={starting} onClick={() => void startPractice()} className="inline-flex items-center gap-1 rounded-xl bg-[var(--orange)] px-4 py-2 text-sm font-bold text-white">{starting ? <Loader2 className="h-4 w-4 animate-spin" /> : <ClipboardCheck className="h-4 w-4" />} Practice ({Math.min(practice, 5)} questions)</button>
          : <span className="rounded-xl border border-dashed border-[var(--border)] px-4 py-2 text-sm font-bold text-[var(--text-muted)]">Practice questions coming soon</span>)}
      </div>
      {tab === "lessons" && (ch.lessons.length === 0 ? <p className="font-semibold text-[var(--text-secondary)]">No lessons for this chapter yet.</p> : ch.lessons.map((l) => (
        <Card key={l.id} className="space-y-2">
          <h2 className="text-xl font-black text-[var(--navy)]">{l.number}. {l.title}</h2>
          {l.objectives && <p className="rounded-lg bg-[var(--soft-blue)] p-3 text-sm font-semibold text-[var(--navy)]"><strong>You will learn:</strong> {l.objectives}</p>}
          <div className="whitespace-pre-wrap font-medium leading-7 text-[var(--navy)]" dir="auto">{l.body}</div>
        </Card>
      )))}
      {tab === "read" && (
        <div className="space-y-3">
          {ch.passages.map((p, i) => (
            <Card key={`${offset}-${i}`} className="p-4">
              {p.page && <p className="mb-1 text-xs font-black text-[var(--text-secondary)]">Page {p.page}</p>}
              <p className="whitespace-pre-wrap leading-7 text-[var(--navy)]" dir="auto">{p.text}</p>
            </Card>
          ))}
          <div className="flex items-center justify-between text-sm font-bold text-[var(--navy)]">
            <button type="button" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - 10))} className="btn-secondary min-h-0 px-4 py-2">Previous</button>
            <span>{Math.min(offset + 1, ch.total_passages)}–{Math.min(offset + 10, ch.total_passages)} of {ch.total_passages}</span>
            <button type="button" disabled={offset + 10 >= ch.total_passages} onClick={() => setOffset(offset + 10)} className="btn-secondary min-h-0 px-4 py-2">Next</button>
          </div>
        </div>
      )}
      {tab === "ask" && <Ask chapterId={ch.id} defaultLang={(["en", "am", "ar"].includes(user?.profile.preferred_language ?? "") ? user!.profile.preferred_language : "en") as LanguageCode} />}
    </div>
  )
}

function Ask({ chapterId, defaultLang }: { chapterId: string; defaultLang: LanguageCode }) {
  const { user } = useAuth()
  const [q, setQ] = useState("")
  const [lang, setLang] = useState<LanguageCode>(defaultLang)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [answers, setAnswers] = useState<Array<{ q: string; a: SchoolAnswer }>>([])

  if (user?.is_minor && user.guardian_status !== "active") {
    return <ErrorState message="Your parent or guardian needs to approve your account before you can ask the AI." />
  }

  async function submit(event: FormEvent) {
    event.preventDefault()
    if (q.trim().length < 3) return
    setBusy(true)
    setError(null)
    try {
      const a = await api.schoolAsk(chapterId, q.trim(), lang)
      setAnswers((list) => [{ q: q.trim(), a }, ...list])
      setQ("")
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-4">
      <Card>
        <form onSubmit={submit} className="space-y-3">
          <label className="block font-black text-[var(--navy)]" htmlFor="ask-q"><MessageCircleQuestion className="mr-1 inline h-5 w-5 text-[var(--orange)]" /> What do you want to understand in this chapter?</label>
          <textarea id="ask-q" value={q} onChange={(e) => setQ(e.target.value)} rows={2} maxLength={1000} dir="auto" placeholder="e.g. What is a prime number?" className="w-full rounded-xl border border-[var(--border)] p-3 font-semibold outline-none focus:ring-2 focus:ring-[var(--orange)]/30" />
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-sm font-bold text-[var(--navy)]">Explain in:</span>
            {([["en", "English"], ["am", "Amharic"], ["ar", "Arabic"]] as const).map(([k, l]) => (
              <button key={k} type="button" onClick={() => setLang(k)} className={cn("rounded-lg border px-3 py-1.5 text-sm font-bold", lang === k ? "border-[var(--orange)] bg-[var(--orange)] text-white" : "border-[var(--border)]")}>{l}</button>
            ))}
            <button type="submit" disabled={busy || q.trim().length < 3} className="btn-primary ml-auto inline-flex min-h-0 items-center gap-2 px-5 py-2.5">{busy && <Loader2 className="h-4 w-4 animate-spin" />} Ask</button>
          </div>
        </form>
      </Card>
      {error && <ErrorState message={error} />}
      {answers.map(({ q, a }, i) => (
        <Card key={i} className="space-y-3">
          <p className="text-sm font-black text-[var(--text-secondary)]" dir="auto">{q}</p>
          <p className="text-lg font-semibold leading-7 text-[var(--navy)]" dir="auto">{a.answer}</p>
          {a.from_textbook.length > 0 ? (
            <div className="rounded-xl border border-green-200 bg-[var(--success-bg)] p-3">
              <p className="flex items-center gap-2 text-sm font-black text-[var(--green-dark)]"><Quote className="h-4 w-4" /> From the textbook</p>
              {a.from_textbook.map((f, j) => <p key={j} className="mt-1 text-sm font-semibold text-[var(--navy)]" dir="auto">• {f.text} <span className="text-xs font-bold text-[var(--green-dark)]">({f.label})</span></p>)}
            </div>
          ) : (
            <p className="rounded-xl bg-[var(--warning-bg)] p-3 text-sm font-bold text-[var(--orange-dark)]">This chapter of the textbook does not cover your question. The explanation below is general.</p>
          )}
          {a.explanation && (
            <div className="rounded-xl bg-[var(--soft-blue)] p-3">
              <p className="flex items-center gap-2 text-sm font-black text-[var(--navy)]"><Sparkles className="h-4 w-4 text-[var(--orange)]" /> AI explanation (not from the textbook)</p>
              <p className="mt-1 text-sm font-semibold leading-6 text-[var(--navy)]" dir="auto">{a.explanation}</p>
            </div>
          )}
          {a.follow_up_question && <p className="text-sm font-bold text-[var(--navy)]" dir="auto">👉 {a.follow_up_question}</p>}
        </Card>
      ))}
    </div>
  )
}
