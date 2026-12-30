"use client"

/** Siltigna learning: dictionary search, word cards, proverbs, quiz and native-speaker suggestions. */
import { FormEvent, useEffect, useState } from "react"
import { BookOpen, CheckCircle2, Clock3, HandHeart, Languages, Lightbulb, Loader2, MessageSquarePlus, Search, ShieldCheck, XCircle } from "lucide-react"

import { useAuth } from "@/components/auth-provider"
import { useI18n, useT } from "@/components/i18n-provider"
import { SaveToReview } from "@/components/screens/reviews"
import { Card, EmptyState, ErrorState, LoadingState, SuccessState } from "@/components/shell"
import { PhraseRequest, SiltignaGuide, api, ApiError, SiltignaEntry } from "@/lib/api"
import { cn } from "@/lib/utils"
import { PlayPronunciation } from "@/components/pronunciation"

/** Topic names (keys from the server, app/siltigna/prompts.py). */
export const TOPIC_NAMES: Record<string, string> = {
  greetings: "Greetings", family: "Family", numbers: "Numbers", food: "Food and drink", market: "Market and money",
  time: "Time", school: "School", body: "Body", home: "Home",
}
/** Listed so the topic names are translated. */
export const TOPIC_TEXTS = (t: (s: string) => string) => [
  t("Greetings"), t("Family"), t("Numbers"), t("Food and drink"), t("Market and money"), t("Time"), t("School"), t("Body"), t("Home"),
]

function errorText(e: unknown) {
  return e instanceof ApiError ? e.message : "Something went wrong. Please try again."
}

type Tab = "guide" | "dictionary" | "words" | "proverbs" | "quiz"

export function SiltignaScreen() {
  const { can } = useAuth()
  const { locale, t } = useI18n()
  const [status, setStatus] = useState<{ published_entries: number; published_words: number; published_proverbs: number } | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [tab, setTab] = useState<Tab>("guide")

  useEffect(() => {
    api.siltignaStatus().then(setStatus).catch((e) => setError(errorText(e)))
  }, [])

  if (error) return <ErrorState message={error} />
  if (!status) return <LoadingState />

  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <header>
        <h1 className="flex items-center gap-2 text-3xl font-black text-[var(--navy)]"><Languages className="h-8 w-8 text-[var(--orange)]" /> {t("Siltigna")} {locale !== "am" && <span className="font-ethiopic text-2xl text-[var(--green-dark)]">ስልጥኛ</span>}</h1>
        <p className="mt-1 font-semibold text-[var(--text-secondary)]">{t("Words and proverbs checked by native-speaker reviewers, from licensed sources.")}</p>
      </header>

      {status.published_entries === 0 ? (
        <>
          <Card>
            <p className="font-bold text-[var(--navy)]">{t("Dictionary, word cards and proverbs are being prepared")}</p>
            <p className="mt-1 text-sm font-semibold text-[var(--text-secondary)]">{t("We are getting permission from the authors of the Siltigna dictionary and proverbs, and native speakers are checking every word. You can already learn how Siltigna sounds and is written.")}</p>
          </Card>
          <Guide />
        </>
      ) : (
        <>
          <p className="flex items-center gap-2 text-sm font-bold text-[var(--green-dark)]"><ShieldCheck className="h-5 w-5" /> {t("{n} checked words", { n: status.published_words.toLocaleString(locale) })} · {t("{n} proverbs", { n: status.published_proverbs.toLocaleString(locale) })}</p>
          <div className="flex flex-wrap gap-2" role="tablist">
            {([["guide", "Sounds & spelling"], ["dictionary", "Dictionary"], ["words", "Word cards"], ["proverbs", "Proverbs"], ["quiz", "Quiz"]] as const).map(([k, l]) => (
              <button key={k} type="button" role="tab" aria-selected={tab === k} onClick={() => setTab(k)} className={cn("rounded-xl px-4 py-2 text-sm font-bold", tab === k ? "bg-[var(--navy)] text-white" : "border border-[var(--border)] bg-white text-[var(--navy)]")}>{t(l)}</button>
            ))}
          </div>
          {tab === "dictionary" && <Dictionary />}
          {tab === "words" && <WordCards />}
          {tab === "proverbs" && <Proverbs />}
          {tab === "guide" && <Guide />}
          {tab === "quiz" && <Quiz />}
        </>
      )}
      {can("content:suggest") && <PhraseRequests />}
      {can("content:suggest") && <SuggestForm />}
    </div>
  )
}

function EntryCard({ e }: { e: SiltignaEntry }) {
  const t = useT()
  return (
    <Card className="space-y-1 p-4">
      <div className="flex items-start justify-between gap-2">
        <p className="font-ethiopic text-xl font-black text-[var(--navy)]">{e.siltigna_text}</p>
        {e.has_audio && <PlayPronunciation entryId={e.id} label={e.siltigna_text} />}
      </div>
      <p className="font-ethiopic font-semibold text-[var(--text-secondary)]">አማርኛ: {e.amharic_text}{e.part_of_speech && <span className="ms-2 text-xs uppercase">{e.part_of_speech}</span>}</p>
      {e.english_text && <p className="text-sm font-semibold text-[var(--navy)]">{t("English: {text}", { text: e.english_text })}</p>}
      {e.example_siltigna && <p className="font-ethiopic text-sm italic text-[var(--navy)]">“{e.example_siltigna}” — {e.example_amharic}</p>}
      {e.note && <p className="font-ethiopic text-sm text-[var(--text-secondary)]">{e.note}</p>}
      <p className="text-xs font-semibold text-[var(--text-muted)]">{t("Source: {name}", { name: e.source_title + (e.source_ref ? `, ${e.source_ref}` : "") })}</p>
      {(e.entry_type === "word" || e.entry_type === "phrase") && <SaveToReview card={{ source: "siltigna", entry_id: e.id }} />}
    </Card>
  )
}

function Dictionary() {
  const t = useT()
  const [q, setQ] = useState("")
  const [results, setResults] = useState<SiltignaEntry[] | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  async function submit(event: FormEvent) {
    event.preventDefault()
    if (!q.trim()) return
    setBusy(true)
    setError(null)
    try {
      setResults(await api.siltignaSearch(q.trim()))
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="space-y-3">
      <form method="post" onSubmit={submit} className="flex gap-2">
        <span className="relative flex-1">
          <Search className="absolute start-3 top-1/2 h-5 w-5 -translate-y-1/2 text-[var(--text-muted)]" />
          <input value={q} onChange={(e) => setQ(e.target.value)} maxLength={60} placeholder={t("Search in Amharic or Siltigna (e.g. ውሃ)")} aria-label={t("Search the dictionary")} className="font-ethiopic h-12 w-full rounded-xl border border-[var(--border)] ps-10 pe-3 font-semibold outline-none focus:ring-2 focus:ring-[var(--orange)]/30" />
        </span>
        <button type="submit" disabled={busy} className="btn-primary min-h-0 px-5">{busy ? <Loader2 className="h-5 w-5 animate-spin" /> : t("Search")}</button>
      </form>
      {error && <ErrorState message={error} />}
      {results && results.length === 0 && <p className="font-semibold text-[var(--text-secondary)]">{t("No checked entry found yet. If you know this word, you can suggest it below.")}</p>}
      <div className="grid gap-3 sm:grid-cols-2">{results?.map((e) => <EntryCard key={e.id} e={e} />)}</div>
    </div>
  )
}

function WordCards() {
  const t = useT()
  const [cards, setCards] = useState<SiltignaEntry[] | null>(null)
  const [open, setOpen] = useState<Set<string>>(new Set())
  const [topics, setTopics] = useState<Array<{ topic: string; count: number }>>([])
  const [topic, setTopic] = useState<string | null>(null)
  const load = (tp: string | null = topic) => { setCards(null); setOpen(new Set()); api.siltignaFlashcards(8, tp ?? undefined).then(setCards).catch(() => setCards([])) }
  useEffect(() => { load(null); api.siltignaTopics().then(setTopics).catch(() => {}) }, []) // eslint-disable-line react-hooks/exhaustive-deps
  if (!cards) return <LoadingState />
  return (
    <div className="space-y-3">
      {topics.length > 0 && (
        <div className="flex flex-wrap gap-2" aria-label={t("Topics")} role="group">
          {[null, ...topics.map((x) => x.topic)].map((k) => (
            <button key={k ?? "all"} type="button" aria-pressed={topic === k} onClick={() => { setTopic(k); load(k) }}
              className={cn("rounded-full px-3 py-1.5 text-sm font-bold", topic === k ? "bg-[var(--green-dark)] text-white" : "border border-[var(--border)] bg-white text-[var(--navy)]")}>
              {k ? `${t(TOPIC_NAMES[k] ?? k)} · ${topics.find((x) => x.topic === k)?.count ?? 0}` : t("All topics")}
            </button>
          ))}
        </div>
      )}
      <div className="grid gap-3 sm:grid-cols-2">
        {cards.map((c) => (
          <div key={c.id} className="relative rounded-[var(--radius-lg)] border border-[var(--border)] bg-white shadow-[var(--shadow-card)]">
            <button type="button" onClick={() => setOpen((s) => { const n = new Set(s); if (n.has(c.id)) n.delete(c.id); else n.add(c.id); return n })} className="block w-full p-4 pe-16 text-start" aria-expanded={open.has(c.id)}>
              <span className="font-ethiopic block text-2xl font-black text-[var(--navy)]">{c.siltigna_text}</span>
              {open.has(c.id) ? <span className="font-ethiopic mt-2 block font-semibold text-[var(--green-dark)]">አማርኛ: {c.amharic_text}</span> : <span className="mt-2 block text-sm font-bold text-[var(--orange-text)]">{t("Show meaning")}</span>}
            </button>
            {c.has_audio && <PlayPronunciation entryId={c.id} label={c.siltigna_text} className="absolute end-3 top-3" />}
            <SaveToReview card={{ source: "siltigna", entry_id: c.id }} className="mx-4 mb-3" />
          </div>
        ))}
      </div>
      <button type="button" onClick={() => load()} className="btn-secondary px-5">{t("New cards")}</button>
    </div>
  )
}

function Proverbs() {
  const t = useT()
  const [items, setItems] = useState<SiltignaEntry[] | null>(null)
  const load = () => { setItems(null); api.siltignaProverbs(5).then(setItems).catch(() => setItems([])) }
  useEffect(load, [])
  if (!items) return <LoadingState />
  return (
    <div className="space-y-3">
      {items.length === 0 && <p className="font-semibold text-[var(--text-secondary)]">{t("No checked proverbs yet.")}</p>}
      {items.map((p) => (
        <Card key={p.id} className="space-y-1 p-4">
          <p className="font-ethiopic flex gap-2 text-lg font-black text-[var(--navy)]"><Lightbulb className="h-5 w-5 shrink-0 text-[var(--orange)]" /> {p.siltigna_text}</p>
          <p className="font-ethiopic font-semibold text-[var(--text-secondary)]">{p.amharic_text}</p>
          {p.note && <p className="font-ethiopic text-sm text-[var(--text-secondary)]">({p.note})</p>}
          <p className="text-xs font-semibold text-[var(--text-muted)]">{t("Source: {name}", { name: `${p.source_title}, ${p.source_ref}` })}</p>
        </Card>
      ))}
      <button type="button" onClick={load} className="btn-secondary px-5">{t("More proverbs")}</button>
    </div>
  )
}

function Quiz() {
  const t = useT()
  const [qs, setQs] = useState<Array<{ entry_id: string; siltigna_text: string; options: string[] }> | null>(null)
  const [i, setI] = useState(0)
  const [picked, setPicked] = useState<string | null>(null)
  const [result, setResult] = useState<{ correct: boolean; answer: string } | null>(null)
  const [score, setScore] = useState(0)
  const start = () => { setQs(null); setI(0); setScore(0); setPicked(null); setResult(null); api.siltignaQuiz(5).then(setQs).catch(() => setQs([])) }
  useEffect(start, [])
  if (!qs) return <LoadingState />
  if (qs.length === 0) return <p className="font-semibold text-[var(--text-secondary)]">{t("The quiz needs at least 4 checked words. Please come back soon.")}</p>
  if (i >= qs.length) {
    return <Card className="space-y-3 text-center"><p className="text-2xl font-black text-[var(--navy)]">{t("{score} / {n} correct", { score, n: qs.length })}</p><button type="button" onClick={start} className="btn-primary px-6">{t("Play again")}</button></Card>
  }
  const q = qs[i]
  async function choose(o: string) {
    if (result) return
    setPicked(o)
    const r = await api.siltignaQuizCheck(q.entry_id, o)
    setResult(r)
    if (r.correct) setScore((s) => s + 1)
  }
  return (
    <Card className="space-y-4">
      <p className="text-sm font-bold text-[var(--text-secondary)]">{t("Question {i} of {n} — What does this mean in Amharic?", { i: i + 1, n: qs.length })}</p>
      <p className="font-ethiopic text-3xl font-black text-[var(--navy)]">{q.siltigna_text}</p>
      <div className="grid gap-2">
        {q.options.map((o) => (
          <button key={o} type="button" onClick={() => void choose(o)} disabled={Boolean(result)} className={cn("font-ethiopic rounded-xl border p-3 text-start font-bold", result && o === result.answer ? "border-[var(--green)] bg-[var(--success-bg)]" : result && o === picked ? "border-[var(--error)] bg-red-50" : "border-[var(--border)]")}>{o}</button>
        ))}
      </div>
      {result && (
        <>
          <p className={cn("flex items-center gap-2 font-black", result.correct ? "text-[var(--green-dark)]" : "text-[var(--orange-text)]")}>{result.correct ? <><CheckCircle2 className="h-5 w-5" /> {t("Correct!")}</> : <><XCircle className="h-5 w-5" /> {t("The answer is")} <span className="font-ethiopic">{result.answer}</span></>}</p>
          <button type="button" onClick={() => { setI(i + 1); setPicked(null); setResult(null) }} className="btn-primary w-full">{t("Next")}</button>
        </>
      )}
    </Card>
  )
}

/** Everyday words and sentences we still need. Native speakers give the Siltigna; reviewers check every answer. */
function PhraseRequests() {
  const t = useT()
  const [data, setData] = useState<{ topics: string[]; items: PhraseRequest[] } | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [topic, setTopic] = useState("greetings")
  const [agree, setAgree] = useState(false)
  const [answers, setAnswers] = useState<Record<string, string>>({})
  const [busy, setBusy] = useState<string | null>(null)
  const [sent, setSent] = useState<string | null>(null)
  useEffect(() => { api.siltignaPrompts().then(setData).catch((e) => setError(errorText(e))) }, [])
  if (error) return <ErrorState message={error} />
  if (!data) return null
  const left = data.items.filter((i) => i.status === "needed").length
  async function send(p: PhraseRequest) {
    const text = (answers[p.key] ?? "").trim()
    if (!text) return
    setBusy(p.key)
    setError(null)
    try {
      await api.siltignaSuggest({ prompt_key: p.key, siltigna_text: text, comment: "", agree_to_license: agree })
      setData((d) => d && { ...d, items: d.items.map((i) => (i.key === p.key ? { ...i, status: "waiting", answered_by_me: true } : i)) })
      setSent(p.key)
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(null)
    }
  }
  return (
    <Card className="space-y-4" aria-labelledby="help-build">
      <div>
        <h2 id="help-build" className="flex items-center gap-2 text-xl font-black text-[var(--navy)]"><HandHeart className="h-6 w-6 text-[var(--orange)]" /> {t("Help build Siltigna")}</h2>
        <p className="mt-1 text-sm font-semibold text-[var(--text-secondary)]">{t("Do you speak Siltigna? Tell us how you say these everyday words. A reviewer checks every answer before students see it.")}</p>
        <p className="mt-1 text-sm font-bold text-[var(--green-dark)]">{t("{n} still needed", { n: left })}</p>
      </div>
      <div className="flex flex-wrap gap-2" role="group" aria-label={t("Topics")}>
        {data.topics.map((k) => (
          <button key={k} type="button" aria-pressed={topic === k} onClick={() => setTopic(k)}
            className={cn("rounded-full px-3 py-1.5 text-sm font-bold", topic === k ? "bg-[var(--navy)] text-white" : "border border-[var(--border)] bg-white text-[var(--navy)]")}>{t(TOPIC_NAMES[k] ?? k)}</button>
        ))}
      </div>
      <label className="flex items-start gap-2 text-sm font-semibold text-[var(--navy)]"><input type="checkbox" checked={agree} onChange={(e) => setAgree(e.target.checked)} className="mt-0.5 h-5 w-5 accent-[var(--orange)]" /> {t("I wrote this myself and I allow Lisan AI Tutor to use it in lessons after a reviewer checks it.")}</label>
      <ul className="divide-y divide-[var(--border)]">
        {data.items.filter((i) => i.topic === topic).map((p) => (
          <li key={p.key} className="flex flex-wrap items-center gap-3 py-3">
            <div className="min-w-[10rem] flex-1">
              <p className="font-ethiopic text-lg font-black text-[var(--navy)]" lang="am">{p.amharic}</p>
              <p className="text-sm font-semibold text-[var(--text-secondary)]" lang="en">{p.english}</p>
            </div>
            {p.status === "done" ? (
              <span className="inline-flex items-center gap-1 text-sm font-bold text-[var(--green-dark)]"><CheckCircle2 className="h-4 w-4" /> {t("Done — thank you!")}</span>
            ) : p.status === "waiting" ? (
              <span className="inline-flex items-center gap-1 text-sm font-bold text-[var(--text-secondary)]"><Clock3 className="h-4 w-4" /> {p.answered_by_me ? t("Sent. A reviewer will check it.") : t("Someone answered. Waiting for a reviewer.")}</span>
            ) : (
              <form method="post" className="flex flex-1 gap-2" onSubmit={(e) => { e.preventDefault(); void send(p) }}>
                <input value={answers[p.key] ?? ""} onChange={(e) => setAnswers((a) => ({ ...a, [p.key]: e.target.value }))} maxLength={500} lang="stv"
                  aria-label={t("Siltigna for “{text}”", { text: p.english })} placeholder={t("In Siltigna")} className="font-ethiopic h-11 min-w-0 flex-1 rounded-xl border border-[var(--border)] px-3" />
                <button type="submit" disabled={!agree || busy === p.key || !(answers[p.key] ?? "").trim()} className="btn-primary min-h-0 px-4">{busy === p.key ? <Loader2 className="h-4 w-4 animate-spin" /> : t("Send")}</button>
              </form>
            )}
          </li>
        ))}
      </ul>
      {!agree && <p className="text-xs font-semibold text-[var(--text-secondary)]">{t("Tick the box above to send answers.")}</p>}
      {sent && <p className="sr-only" role="status">{t("Sent. A reviewer will check it.")}</p>}
    </Card>
  )
}

function SuggestForm() {
  const t = useT()
  const [open, setOpen] = useState(false)
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const formEl = event.currentTarget
    const f = new FormData(formEl)
    setBusy(true)
    setMsg(null)
    setError(null)
    try {
      const r = await api.siltignaSuggest({
        siltigna_text: String(f.get("siltigna_text") || "") || undefined,
        amharic_text: String(f.get("amharic_text") || "") || undefined,
        english_text: String(f.get("english_text") || "") || undefined,
        comment: String(f.get("comment") || ""),
        agree_to_license: f.get("agree") === "on",
      })
      setMsg(r.message)
      formEl.reset()
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }
  return (
    <Card>
      <button type="button" onClick={() => setOpen((v) => !v)} className="flex w-full items-center gap-2 text-start font-black text-[var(--navy)]" aria-expanded={open}>
        <MessageSquarePlus className="h-5 w-5 text-[var(--orange)]" /> {t("Do you speak Siltigna? Suggest a word")}
      </button>
      {open && (
        <form method="post" onSubmit={submit} className="mt-4 space-y-3">
          {msg && <SuccessState message={msg} />}
          {error && <ErrorState message={error} />}
          <div className="grid gap-3 sm:grid-cols-3">
            {[["siltigna_text", "Siltigna"], ["amharic_text", "Amharic meaning"], ["english_text", "English (optional)"]].map(([n, l]) => (
              <label key={n} className="block text-sm font-bold text-[var(--navy)]">{t(l)}<input name={n} maxLength={500} className="font-ethiopic mt-1 h-11 w-full rounded-xl border border-[var(--border)] px-3" /></label>
            ))}
          </div>
          <label className="block text-sm font-bold text-[var(--navy)]">{t("Comment (region, how it is used)")}<textarea name="comment" maxLength={1000} rows={2} className="mt-1 w-full rounded-xl border border-[var(--border)] p-3" /></label>
          <label className="flex items-start gap-2 text-sm font-semibold text-[var(--navy)]"><input type="checkbox" name="agree" required className="mt-0.5 h-5 w-5 accent-[var(--orange)]" /> {t("I wrote this myself and I allow Lisan AI Tutor to use it in lessons after a reviewer checks it.")}</label>
          <p className="text-xs font-semibold text-[var(--text-secondary)]">{t("Please do not include names, phone numbers or other personal details.")}</p>
          <button type="submit" disabled={busy} className="btn-primary inline-flex items-center gap-2 px-5"><BookOpen className="h-4 w-4" /> {t("Send suggestion")}</button>
        </form>
      )}
    </Card>
  )
}

function Guide() {
  const { locale, t } = useI18n()
  const [g, setG] = useState<SiltignaGuide | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => { setG(null); api.siltignaGuide(locale).then(setG).catch(() => setError(t("Could not load the guide."))) }, [locale, t])
  if (error) return <ErrorState message={error} />
  if (!g) return <LoadingState />
  return (
    <div className="space-y-4">
      <Card className="space-y-2">
        <h2 className="text-xl font-black text-[var(--navy)]">{t("How Siltigna sounds and is written")}</h2>
        <ul className="space-y-2">{g.facts.map((f) => <li key={f} className="flex gap-2 font-medium text-[var(--navy)]"><span className="font-black text-[var(--orange)]">•</span><span className="font-ethiopic">{f}</span></li>)}</ul>
      </Card>
      <Card className="space-y-3">
        <h2 className="text-xl font-black text-[var(--navy)]">{t("Reading the 7 letter forms")}</h2>
        <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("Each Ethiopic letter has 7 forms. In Siltigna they stand for 10 vowels, so the same spelling can have a short or long vowel.")}</p>
        <div className="relative overflow-x-auto" tabIndex={0} role="region" aria-label={t("Reading the 7 letter forms")}>
          <table className="w-full min-w-[520px] text-start text-sm">
            <thead><tr className="text-xs text-[var(--text-secondary)]"><th className="py-1">{t("Form")}</th><th>{t("Letter")}</th><th>{t("Read as")}</th><th>{t("Examples")}</th></tr></thead>
            <tbody>
              {g.vowel_orders.map((v) => (
                <tr key={v.order} className="border-t border-[var(--border)] align-top text-[var(--navy)]">
                  <td className="py-2 font-bold">{v.order}</td>
                  <td className="font-ethiopic text-2xl">{v.example_letter}</td>
                  <td className="font-semibold">{v.reads_as}</td>
                  <td className="space-y-1">{v.examples.map(([eth, tr, meaning]) => <div key={tr}><span className="font-ethiopic text-lg font-bold">{eth}</span> <span className="font-semibold">{tr}</span> <span className="text-[var(--text-secondary)]">‘{meaning}’</span></div>)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
      <p className="text-xs font-semibold text-[var(--text-muted)]">{g.attribution.text} <a href={g.attribution.url} target="_blank" rel="noopener noreferrer" className="underline">{t("Source")}</a> · {g.attribution.license}</p>
    </div>
  )
}
