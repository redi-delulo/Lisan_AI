"use client"

/**
 * Competitions run by Lisan (math, science, English, coding) on the exam engine.
 * Learners register, sit the paper once inside the time window, and see ranked results after staff publish them.
 * Staff create and manage competitions in Admin → Competitions. Nothing is shown that did not really happen.
 */
import { FormEvent, useEffect, useState } from "react"
import { useRouter } from "next/navigation"
import { Calculator, Clock, Code2, FlaskConical, Languages, Medal, Trophy, Users } from "lucide-react"

import { useAuth } from "@/components/auth-provider"
import { useI18n, useT } from "@/components/i18n-provider"
import { Card, EmptyState, ErrorState, LoadingState, SuccessState } from "@/components/shell"
import { api, ApiError, AssessmentInfo, Competition, CompetitionInput, CompetitionResults } from "@/lib/api"
import { cn } from "@/lib/utils"

const ICON = { math: Calculator, science: FlaskConical, english: Languages, coding: Code2, other: Trophy }
const CATEGORY = { math: "Mathematics", science: "Science", english: "English", coding: "Coding", other: "General" }
const WHEN = new Intl.DateTimeFormat(undefined, { weekday: "short", day: "numeric", month: "short", hour: "numeric", minute: "2-digit" })
const whenIn = (locale: string) => new Intl.DateTimeFormat(locale === "am" ? "am-ET" : locale === "ar" ? "ar" : undefined, { weekday: "short", day: "numeric", month: "short", hour: "numeric", minute: "2-digit" })
const PHASE: Record<string, [string, string]> = {
  open: ["Open now", "bg-[var(--success-bg)] text-[var(--green-dark)]"],
  upcoming: ["Upcoming", "bg-[var(--soft-blue)] text-[var(--navy)]"],
  closed: ["Finished", "bg-[var(--border)] text-[var(--text-secondary)]"],
  cancelled: ["Cancelled", "bg-red-50 text-[var(--error)]"],
  draft: ["Draft", "bg-[var(--warning-bg)] text-[var(--orange-text)]"],
}
const msg = (e: unknown) => (e instanceof ApiError ? e.message : "Something went wrong. Please try again.")

export function PhaseBadge({ phase }: { phase: string }) {
  const t = useT()
  const [label, cls] = PHASE[phase] ?? [phase, ""]
  return <span className={cn("rounded-full px-2.5 py-0.5 text-xs font-black", cls)}>{t(label)}</span>
}

export function CompetitionsScreen() {
  const { user } = useAuth()
  const t = useT()
  const [list, setList] = useState<Competition[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [results, setResults] = useState<CompetitionResults | null>(null)
  useEffect(() => { api.competitions().then(setList).catch((e) => setError(msg(e))) }, [])
  if (!user) return null
  if (results) return <ResultsView r={results} onBack={() => setResults(null)} />
  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <header>
        <h1 className="flex items-center gap-2 text-3xl font-black text-[var(--navy)]"><Trophy className="h-8 w-8 text-[var(--orange)]" /> {t("Competitions")}</h1>
        <p className="mt-1 font-semibold text-[var(--text-secondary)]">{t("Maths, science, English and coding challenges run by Lisan. One try each, marked on the server, ranked by score and then by time.")}</p>
      </header>
      {error && <ErrorState message={error} />}
      {!list && !error && <LoadingState label={t("Loading competitions…")} />}
      {list && list.length === 0 && <Card><EmptyState title={t("No competitions yet")} text={t("When Lisan announces a competition, it appears here. You can register before it starts.")} /></Card>}
      {list?.map((c) => <CompetitionCard key={c.id} c={c} minor={user.is_minor} onChanged={(n) => setList((l) => l?.map((x) => (x.id === n.id ? n : x)) ?? l)} onResults={setResults} />)}
    </div>
  )
}

function CompetitionCard({ c, minor, onChanged, onResults }: { c: Competition; minor: boolean; onChanged: (c: Competition) => void; onResults: (r: CompetitionResults) => void }) {
  const router = useRouter()
  const { locale, t } = useI18n()
  const when = whenIn(locale)
  const [showName, setShowName] = useState(c.show_name)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const Icon = ICON[c.category] ?? Trophy
  const finished = c.my_attempt_status && c.my_attempt_status !== "in_progress"
  async function run(job: () => Promise<void>) {
    setBusy(true); setError(null)
    try { await job() } catch (e) { setError(msg(e)) } finally { setBusy(false) }
  }
  return (
    <Card className="space-y-3">
      <div className="flex items-start gap-3">
        <span className="grid h-12 w-12 shrink-0 place-items-center rounded-xl bg-[var(--warning-bg)] text-[var(--orange-text)]"><Icon className="h-6 w-6" /></span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2"><h2 className="text-lg font-black text-[var(--navy)]">{c.title}</h2><PhaseBadge phase={c.phase} /></div>
          <p className="text-sm font-bold text-[var(--text-secondary)]">{t(CATEGORY[c.category])} · {t("Grades {a}–{b}", { a: c.grade_min, b: c.grade_max })} · {t("{n} questions", { n: c.questions })}{c.time_limit_minutes ? ` · ${t("{n} min", { n: c.time_limit_minutes })}` : ""}</p>
        </div>
      </div>
      {c.description && <p className="text-sm font-semibold text-[var(--navy)]">{c.description}</p>}
      <p className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs font-bold text-[var(--text-secondary)]">
        <span className="inline-flex items-center gap-1"><Clock className="h-4 w-4" /> {when.format(new Date(c.starts_at))} – {when.format(new Date(c.ends_at))}</span>
        <span className="inline-flex items-center gap-1"><Users className="h-4 w-4" /> {t("{n} registered", { n: c.entrants })}</span>
      </p>
      {c.rules && <details className="text-sm"><summary className="cursor-pointer font-bold text-[var(--navy)]">{t("Rules")}</summary><p className="mt-1 whitespace-pre-line font-semibold text-[var(--text-secondary)]">{c.rules}</p></details>}
      {error && <p role="alert" className="text-sm font-bold text-[var(--error)]">{error}</p>}
      {c.phase !== "cancelled" && (
        <div className="flex flex-wrap items-center gap-3">
          {!c.registered && (c.phase === "open" || c.phase === "upcoming") && (
            <>
              {!minor && (
                <label className="flex items-center gap-2 text-sm font-semibold text-[var(--navy)]">
                  <input type="checkbox" checked={showName} onChange={(e) => setShowName(e.target.checked)} className="h-4 w-4 accent-[var(--orange)]" />
                  {t("Show my name on the results (e.g. “Sara A.”)")}
                </label>
              )}
              <button type="button" disabled={busy} className="btn-primary px-5" onClick={() => run(async () => onChanged(await api.registerCompetition(c.id, showName)))}>{t("Register")}</button>
            </>
          )}
          {c.registered && !finished && c.phase === "upcoming" && <SuccessState message={t("You are registered. Come back when it opens.")} />}
          {c.registered && !finished && c.phase === "open" && (
            <button type="button" disabled={busy} className="btn-primary px-5" onClick={() => run(async () => { const a = await api.startCompetition(c.id); router.push(`/exams?attempt=${a.id}`) })}>
              {c.my_attempt_id ? t("Continue") : t("Start now")}
            </button>
          )}
          {finished && <p className="text-sm font-bold text-[var(--green-dark)]">{t("You have taken this competition.")}{c.phase !== "closed" ? ` ${t("Answers and results come after it ends.")}` : ""}</p>}
          {c.phase === "closed" && (c.results_published
            ? <button type="button" disabled={busy} className="btn-secondary px-5" onClick={() => run(async () => onResults(await api.competitionResults(c.id)))}><Medal className="me-1 inline h-4 w-4" /> {t("See results")}</button>
            : <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("Results will be published soon.")}</p>)}
        </div>
      )}
      {minor && !c.registered && <p className="text-xs font-semibold text-[var(--text-muted)]">{t("For your safety, children are never shown by name on results.")}</p>}
    </Card>
  )
}

function ResultsView({ r, onBack }: { r: CompetitionResults; onBack: () => void }) {
  const t = useT()
  return (
    <div className="mx-auto max-w-3xl space-y-4">
      <button type="button" onClick={onBack} className="font-bold text-[var(--navy)]"><span aria-hidden className="inline-block rtl:rotate-180">←</span> {t("All competitions")}</button>
      <h1 className="text-2xl font-black text-[var(--navy)]">{t("{title} — results", { title: r.competition.title })}</h1>
      <p className="font-semibold text-[var(--text-secondary)]">{t("{n} took part. Ranked by score, then by time taken.", { n: r.participants })}</p>
      {r.my_row && <Card className="bg-[var(--warning-bg)]"><p className="text-lg font-black text-[var(--navy)]">{t("Your place: {rank} of {n}", { rank: r.my_row.rank, n: r.participants })} · {r.my_row.score}/{r.my_row.max_score} ({r.my_row.percent}%)</p></Card>}
      <Card className="overflow-x-auto p-0">
        <table className="w-full text-sm">
          <thead><tr className="border-b border-[var(--border)] text-start text-xs uppercase text-[var(--text-secondary)]"><th className="p-3">#</th><th className="p-3">{t("Name")}</th><th className="p-3">{t("Score")}</th><th className="p-3">{t("Time")}</th></tr></thead>
          <tbody>
            {r.rows.map((row, i) => (
              <tr key={i} className={cn("border-b border-[var(--border)] last:border-0", row.is_me && "bg-[var(--warning-bg)] font-black")}>
                <td className="p-3 font-black text-[var(--navy)]">{row.rank <= 3 ? ["🥇", "🥈", "🥉"][row.rank - 1] : row.rank}</td>
                <td className="p-3 font-bold text-[var(--navy)]">{row.name}{row.is_me ? ` ${t("(you)")}` : ""}</td>
                <td className="p-3 font-bold">{row.score}/{row.max_score}</td>
                <td className="p-3 font-semibold text-[var(--text-secondary)]">{t("{n} min", { n: row.minutes })}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
    </div>
  )
}

/** Admin → Competitions: create from a published "competition" paper, publish, cancel, publish results. */
export function CompetitionsAdminPanel() {
  const t = useT()
  const [list, setList] = useState<Competition[] | null>(null)
  const [papers, setPapers] = useState<AssessmentInfo[]>([])
  const [error, setError] = useState<string | null>(null)
  const [done, setDone] = useState<string | null>(null)
  const load = () => api.adminCompetitions().then(setList).catch((e) => setError(msg(e)))
  useEffect(() => {
    void load()
    api.assessments().then((a) => setPapers(a.filter((x) => x.kind === "competition" && x.status === "published"))).catch(() => setPapers([]))
  }, [])

  async function create(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const f = new FormData(e.currentTarget)
    const iso = (k: string) => new Date(String(f.get(k))).toISOString()
    const body: CompetitionInput = {
      title: String(f.get("title")), category: f.get("category") as CompetitionInput["category"], description: String(f.get("description") || ""),
      rules: String(f.get("rules") || ""), grade_min: Number(f.get("grade_min")), grade_max: Number(f.get("grade_max")),
      assessment_id: String(f.get("assessment_id")), starts_at: iso("starts_at"), ends_at: iso("ends_at"),
    }
    setError(null); setDone(null)
    try { await api.createCompetition(body); setDone(t("Draft saved. Check it, then publish.")); e.currentTarget?.reset(); await load() } catch (err) { setError(msg(err)) }
  }

  async function act(id: string, action: "publish" | "cancel" | "publish-results") {
    if (action === "cancel" && !window.confirm(t("Cancel this competition? Learners will see it as cancelled."))) return
    setError(null); setDone(null)
    try { await api.competitionAction(id, action); await load() } catch (err) { setError(msg(err)) }
  }

  const field = "h-11 w-full rounded-xl border border-[var(--border)] px-3 text-sm font-semibold"
  return (
    <div className="space-y-4">
      <Card>
        <form method="post" onSubmit={create} className="grid gap-3 sm:grid-cols-2">
          <h2 className="text-lg font-black text-[var(--navy)] sm:col-span-2">{t("New competition")}</h2>
          {papers.length === 0 && <p className="text-sm font-semibold text-[var(--orange-text)] sm:col-span-2">{t("First make a paper in Content → Exams with type “Competition paper”, add questions, and publish it.")}</p>}
          <label className="text-sm font-bold text-[var(--navy)] sm:col-span-2">{t("Title")}<input name="title" required minLength={3} maxLength={160} className={field} /></label>
          <label className="text-sm font-bold text-[var(--navy)]">{t("Subject")}<select name="category" className={field}>{Object.entries(CATEGORY).map(([k, l]) => <option key={k} value={k}>{t(l)}</option>)}</select></label>
          <label className="text-sm font-bold text-[var(--navy)]">{t("Paper")}<select name="assessment_id" required className={field}>{papers.map((p) => <option key={p.id} value={p.id}>{p.title} ({p.grade_subject})</option>)}</select></label>
          <label className="text-sm font-bold text-[var(--navy)]">{t("From grade")}<input name="grade_min" type="number" min={1} max={12} defaultValue={1} className={field} /></label>
          <label className="text-sm font-bold text-[var(--navy)]">{t("To grade")}<input name="grade_max" type="number" min={1} max={12} defaultValue={12} className={field} /></label>
          <label className="text-sm font-bold text-[var(--navy)]">{t("Opens (your time)")}<input name="starts_at" type="datetime-local" required className={field} /></label>
          <label className="text-sm font-bold text-[var(--navy)]">{t("Closes (your time)")}<input name="ends_at" type="datetime-local" required className={field} /></label>
          <label className="text-sm font-bold text-[var(--navy)] sm:col-span-2">{t("Description")}<textarea name="description" maxLength={3000} rows={2} className="w-full rounded-xl border border-[var(--border)] p-3 text-sm font-semibold" /></label>
          <label className="text-sm font-bold text-[var(--navy)] sm:col-span-2">{t("Rules")}<textarea name="rules" maxLength={3000} rows={3} className="w-full rounded-xl border border-[var(--border)] p-3 text-sm font-semibold" /></label>
          <button type="submit" disabled={papers.length === 0} className="btn-primary sm:col-span-2">{t("Save draft")}</button>
        </form>
      </Card>
      {error && <ErrorState message={error} />}
      {done && <SuccessState message={done} />}
      {list?.map((c) => (
        <Card key={c.id} className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="flex items-center gap-2 font-black text-[var(--navy)]">{c.title} <PhaseBadge phase={c.phase} /></p>
            <p className="text-xs font-bold text-[var(--text-secondary)]">{WHEN.format(new Date(c.starts_at))} – {WHEN.format(new Date(c.ends_at))} · {t("{n} registered", { n: c.entrants })}{c.results_published ? ` · ${t("results published")}` : ""}</p>
          </div>
          <div className="flex gap-2">
            {c.status === "draft" && <button type="button" className="btn-primary px-4 py-2" onClick={() => act(c.id, "publish")}>{t("Publish")}</button>}
            {c.phase === "closed" && !c.results_published && <button type="button" className="btn-primary px-4 py-2" onClick={() => act(c.id, "publish-results")}>{t("Publish results")}</button>}
            {c.status !== "cancelled" && !c.results_published && <button type="button" className="btn-secondary px-4 py-2" onClick={() => act(c.id, "cancel")}>{t("Cancel")}</button>}
          </div>
        </Card>
      ))}
    </div>
  )
}
