"use client"

/** Word review cards: saved words come back for review when they are due (spaced repetition, SM-2 on the server). */
import Link from "next/link"
import { FormEvent, useEffect, useState } from "react"
import { BookmarkCheck, BookmarkPlus, Layers, Trash2 } from "lucide-react"

import { useAuth } from "@/components/auth-provider"
import { useT } from "@/components/i18n-provider"
import { ListenButton } from "@/components/listen-button"
import { Card, EmptyState, ErrorState, LoadingState, SuccessState } from "@/components/shell"
import { api, ApiError, ReviewCard, ReviewCardIn, ReviewGrade } from "@/lib/api"
import { cn } from "@/lib/utils"

const LANGS: Array<[string, string]> = [["en", "English"], ["ar", "Arabic"], ["am", "Amharic"], ["silt", "Siltigna"]]
const GRADES: Array<[ReviewGrade, string, string]> = [
  ["again", "Again", "I forgot"],
  ["hard", "Hard", "With effort"],
  ["good", "Good", "I remembered"],
  ["easy", "Easy", "Very easy"],
]

function errorText(e: unknown) {
  return e instanceof ApiError ? e.message : "Something went wrong. Please try again."
}

function fontFor(lang: string) {
  return lang === "ar" ? "font-arabic" : lang === "am" || lang === "silt" ? "font-ethiopic" : ""
}

/** A "Save for review" button for a word shown elsewhere (vocabulary sets, the Siltigna dictionary). */
export function SaveToReview({ card, className }: { card: ReviewCardIn; className?: string }) {
  const t = useT()
  const [state, setState] = useState<"idle" | "busy" | "saved" | "error">("idle")
  async function save() {
    setState("busy")
    try { await api.saveReviewCard(card); setState("saved") } catch { setState("error") }
  }
  return (
    <button type="button" onClick={save} disabled={state === "busy" || state === "saved"}
      className={cn("inline-flex items-center gap-1.5 text-sm font-black", state === "saved" ? "text-[var(--green-dark)]" : "text-[var(--navy)] underline", className)}>
      {state === "saved" ? <BookmarkCheck className="h-4 w-4" /> : <BookmarkPlus className="h-4 w-4" />}
      {state === "saved" ? t("Saved for review") : state === "error" ? t("Could not save. Please try again.") : t("Save for review")}
    </button>
  )
}

/** A short line for the Learn page: how many words are due. */
export function ReviewDueLink() {
  const t = useT()
  const { user } = useAuth()
  const [s, setS] = useState<{ due: number; total: number } | null>(null)
  useEffect(() => { if (user) api.reviewSummary().then(setS).catch(() => {}) }, [user])
  if (!s || s.total === 0) return null
  return (
    <Link href="/word-review" className="inline-flex items-center gap-2 rounded-full bg-[var(--soft-blue)] px-3 py-1.5 text-sm font-black text-[var(--navy)]">
      <Layers className="h-4 w-4" /> {s.due > 0 ? t("{n} words to review", { n: s.due }) : t("No words to review now")}
    </Link>
  )
}

export function WordReviewScreen() {
  const t = useT()
  const [tab, setTab] = useState<"review" | "cards">("review")
  return (
    <div className="space-y-4">
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-black text-[var(--navy)]"><Layers className="h-6 w-6 text-[var(--orange)]" /> {t("Word review")}</h1>
        <p className="mt-1 text-sm font-semibold text-[var(--text-secondary)]">{t("Words you saved come back just before you would forget them. The better you know a word, the longer it waits.")}</p>
      </div>
      <div role="tablist" className="flex gap-2">
        {(["review", "cards"] as const).map((k) => (
          <button key={k} role="tab" type="button" aria-selected={tab === k} onClick={() => setTab(k)}
            className={cn("rounded-full px-4 py-2 text-sm font-black", tab === k ? "bg-[var(--navy)] text-white" : "bg-[var(--soft-blue)] text-[var(--navy)]")}>
            {k === "review" ? t("Review now") : t("My words")}
          </button>
        ))}
      </div>
      {tab === "review" ? <ReviewSession onAdd={() => setTab("cards")} /> : <MyCards />}
    </div>
  )
}

function ReviewSession({ onAdd }: { onAdd: () => void }) {
  const t = useT()
  const [queue, setQueue] = useState<ReviewCard[] | null>(null)
  const [open, setOpen] = useState(false)
  const [done, setDone] = useState(0)
  const [summary, setSummary] = useState<{ due: number; total: number; learned: number } | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  function load() {
    setError(null)
    Promise.all([api.reviewDue(20), api.reviewSummary()]).then(([q, s]) => { setQueue(q); setSummary(s); setOpen(false) }).catch((e) => setError(errorText(e)))
  }
  useEffect(load, [])
  if (error) return <ErrorState message={error} />
  if (!queue || !summary) return <LoadingState />
  const card = queue[0]
  async function grade(g: ReviewGrade) {
    if (!card) return
    setBusy(true)
    try {
      await api.gradeReviewCard(card.id, g)
      setDone((n) => n + 1)
      setOpen(false)
      const rest = queue!.slice(1)
      if (rest.length === 0) load()
      else setQueue(rest)
    } catch (e) { setError(errorText(e)) } finally { setBusy(false) }
  }
  if (!card) {
    return summary.total === 0
      ? <EmptyState title={t("No saved words yet")} text={t("Tap “Save for review” on a word in Learn → Vocabulary or in the Siltigna dictionary, or add your own.")} action={<button type="button" onClick={onAdd} className="btn-primary min-h-0 px-4 py-2 text-sm">{t("Add a word")}</button>} />
      : (
        <Card className="space-y-1" data-testid="review-done">
          <p className="text-lg font-black text-[var(--navy)]">{done > 0 ? t("Well done! You reviewed {n} words.", { n: done }) : t("Nothing to review right now.")}</p>
          <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("{total} words saved · {learned} learned. Come back later for the next ones.", { total: summary.total, learned: summary.learned })}</p>
        </Card>
      )
  }
  return (
    <Card className="space-y-4" data-testid="review-card">
      <p className="text-xs font-black uppercase tracking-wide text-[var(--text-secondary)]">{t("{n} left", { n: queue.length })} · {t(LANGS.find(([k]) => k === card.language)?.[1] ?? card.language)}</p>
      <p className={cn("text-center text-4xl font-black text-[var(--navy)]", fontFor(card.language))} dir="auto">{card.front}</p>
      {card.language !== "silt" && <div className="flex justify-center"><ListenButton text={card.front} lang={card.language} /></div>}
      {open ? (
        <div className="space-y-3">
          <div className="rounded-xl bg-[var(--soft-blue)] p-4 text-center">
            <p className="text-lg font-black text-[var(--navy)]" dir="auto">{card.back}</p>
            {card.example && <p className={cn("mt-1 text-sm italic text-[var(--text-secondary)]", fontFor(card.language))} dir="auto">“{card.example}”</p>}
          </div>
          <p className="text-center text-sm font-bold text-[var(--navy)]">{t("How well did you know it?")}</p>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
            {GRADES.map(([g, label, hint]) => (
              <button key={g} type="button" disabled={busy} onClick={() => void grade(g)}
                className={cn("rounded-xl border-2 px-3 py-2 text-center", g === "again" ? "border-[var(--error)]" : g === "good" ? "border-[var(--green-dark)]" : "border-[var(--border)]")}>
                <span className="block font-black text-[var(--navy)]">{t(label)}</span>
                <span className="block text-xs font-semibold text-[var(--text-secondary)]">{t(hint)}</span>
              </button>
            ))}
          </div>
        </div>
      ) : (
        <button type="button" onClick={() => setOpen(true)} className="btn-primary w-full">{t("Show the answer")}</button>
      )}
    </Card>
  )
}

function MyCards() {
  const t = useT()
  const [q, setQ] = useState("")
  const [cards, setCards] = useState<ReviewCard[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const [lang, setLang] = useState("en")
  const [front, setFront] = useState("")
  const [back, setBack] = useState("")
  const [example, setExample] = useState("")
  const [busy, setBusy] = useState(false)
  function load(text = q) { api.reviewCards(text).then(setCards).catch((e) => setError(errorText(e))) }
  useEffect(() => load(""), []) // eslint-disable-line react-hooks/exhaustive-deps
  async function add(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    setMsg(null)
    try {
      await api.saveReviewCard({ source: "own", language: lang, front, back, example })
      setFront(""); setBack(""); setExample("")
      setMsg(t("Word saved. It is ready to review."))
      load()
    } catch (err) { setError(errorText(err)) } finally { setBusy(false) }
  }
  async function remove(c: ReviewCard) {
    try { await api.removeReviewCard(c.id); setCards((cs) => cs?.filter((x) => x.id !== c.id) ?? null) } catch (err) { setError(errorText(err)) }
  }
  const field = "mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-3 text-sm font-semibold"
  return (
    <div className="space-y-4">
      <Card className="space-y-2">
        <h2 className="text-lg font-black text-[var(--navy)]">{t("Add a word")}</h2>
        {msg && <SuccessState message={msg} />}
        <form method="post" onSubmit={add} className="grid gap-2 sm:grid-cols-2">
          <label className="text-sm font-bold text-[var(--navy)]">{t("Language")}
            <select name="language" value={lang} onChange={(e) => setLang(e.target.value)} className={field}>{LANGS.map(([k, v]) => <option key={k} value={k}>{t(v)}</option>)}</select>
          </label>
          <label className="text-sm font-bold text-[var(--navy)]">{t("Word or phrase")}<input name="front" value={front} onChange={(e) => setFront(e.target.value)} required maxLength={120} dir="auto" className={cn(field, fontFor(lang))} /></label>
          <label className="text-sm font-bold text-[var(--navy)]">{t("What it means")}<input name="back" value={back} onChange={(e) => setBack(e.target.value)} required maxLength={300} dir="auto" className={field} /></label>
          <label className="text-sm font-bold text-[var(--navy)]">{t("Example (optional)")}<input name="example" value={example} onChange={(e) => setExample(e.target.value)} maxLength={300} dir="auto" className={cn(field, fontFor(lang))} /></label>
          <button type="submit" disabled={busy} className="btn-primary min-h-0 px-4 py-2 text-sm sm:col-span-2 sm:justify-self-start">{t("Save word")}</button>
        </form>
      </Card>
      {error && <ErrorState message={error} />}
      <form method="get" role="search" onSubmit={(e) => { e.preventDefault(); load() }} className="flex gap-2">
        <input name="q" value={q} onChange={(e) => setQ(e.target.value)} maxLength={60} placeholder={t("Search my words")} aria-label={t("Search my words")} dir="auto" className="h-10 min-w-0 flex-1 rounded-lg border border-[var(--border)] px-3 text-sm font-semibold" />
        <button type="submit" className="btn-secondary min-h-0 px-4 py-2 text-sm">{t("Search")}</button>
      </form>
      {!cards ? <LoadingState /> : cards.length === 0 ? <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("No words found.")}</p> : (
        <ul className="space-y-2">
          {cards.map((c) => (
            <li key={c.id}>
              <Card className="flex items-center justify-between gap-2 p-3">
                <div className="min-w-0">
                  <p className={cn("font-black text-[var(--navy)]", fontFor(c.language))} dir="auto">{c.front}</p>
                  <p className="truncate text-sm font-semibold text-[var(--text-secondary)]" dir="auto">{c.back}</p>
                  <p className="text-xs font-bold text-[var(--text-muted)]">{c.learned ? t("Learned") : t("Next review: {date}", { date: new Date(c.due_at).toLocaleDateString() })}</p>
                </div>
                <button type="button" onClick={() => void remove(c)} aria-label={t("Remove {word}", { word: c.front })} className="rounded-lg p-2 text-[var(--text-secondary)] hover:bg-red-50 hover:text-[var(--error)]"><Trash2 className="h-4 w-4" /></button>
              </Card>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
