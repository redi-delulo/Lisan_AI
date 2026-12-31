"use client"

/** Class notes (teacher announcements) and quiz duels between classmates. */
import { useCallback, useEffect, useState } from "react"
import { Megaphone, Swords, Trash2 } from "lucide-react"

import { useI18n, useT } from "@/components/i18n-provider"
import { ErrorState, LoadingState } from "@/components/shell"
import { QuestionCard } from "@/components/screens/exams"
import { ApiError, AttemptQuestion, ClassNote, DuelCard, ExamResponse, api } from "@/lib/api"
import { cn } from "@/lib/utils"

function useDate() {
  const { locale } = useI18n()
  return (iso: string) => new Date(iso).toLocaleString(locale === "am" ? "am-ET" : locale === "ar" ? "ar" : "en-GB", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })
}

const errText = (e: unknown, t: (s: string) => string) => (e instanceof ApiError ? e.message : t("Something went wrong. Please try again."))

/** Read-only list of the latest notes (students and guardians). */
export function ClassNotesList({ notes }: { notes: ClassNote[] }) {
  const t = useT()
  const date = useDate()
  if (!notes.length) return null
  return (
    <div className="space-y-2 rounded-xl border border-[var(--border)] p-3" data-testid="class-notes">
      <p className="flex items-center gap-2 text-sm font-black text-[var(--navy)]"><Megaphone className="h-4 w-4 text-[var(--orange)]" /> {t("Notes from the teacher")}</p>
      {notes.map((n) => (
        <div key={n.id} className="rounded-lg bg-[var(--soft-blue)] p-2">
          <p className="whitespace-pre-line text-sm font-semibold text-[var(--navy)]" dir="auto">{n.text}</p>
          <p className="text-xs font-semibold text-[var(--text-secondary)]">{n.author} · {date(n.created_at)}</p>
        </div>
      ))}
    </div>
  )
}

/** Teacher: write a note to the class and see or delete past notes. */
export function TeacherNotes({ classId }: { classId: string }) {
  const t = useT()
  const date = useDate()
  const [notes, setNotes] = useState<ClassNote[] | null>(null)
  const [text, setText] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const load = useCallback(() => { api.classNotes(classId).then(setNotes).catch((e) => setError(errText(e, t))) }, [classId, t])
  useEffect(() => { load() }, [load])
  async function post() {
    setBusy(true); setError(null)
    try { await api.postClassNote(classId, text.trim()); setText(""); load() } catch (e) { setError(errText(e, t)) } finally { setBusy(false) }
  }
  return (
    <div className="space-y-3 rounded-xl border border-[var(--border)] p-3">
      <p className="flex items-center gap-2 text-sm font-bold text-[var(--navy)]"><Megaphone className="h-4 w-4 text-[var(--orange)]" /> {t("Class notes")}
        <span className="block text-xs font-semibold text-[var(--text-secondary)]">{t("Students get a notice. For students under 18, their parent or guardian does too.")}</span>
      </p>
      <label className="block text-sm font-bold text-[var(--navy)]">{t("New note")}
        <textarea value={text} onChange={(e) => setText(e.target.value)} maxLength={1000} rows={3} data-testid="note-text" dir="auto"
          className="mt-1 w-full rounded-xl border border-[var(--border)] p-3 font-semibold" placeholder={t("For example: Bring your ruler tomorrow.")} />
      </label>
      {error && <ErrorState message={error} />}
      <button type="button" disabled={busy || !text.trim()} onClick={() => void post()} className="btn-primary min-h-0 px-4 py-2 text-sm disabled:opacity-60">{t("Post note")}</button>
      {!notes ? <LoadingState /> : notes.length === 0 ? <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("No notes yet.")}</p> : (
        <ul className="space-y-2">
          {notes.map((n) => (
            <li key={n.id} className="flex items-start gap-2 rounded-lg bg-[var(--soft-blue)] p-2">
              <div className="min-w-0 flex-1">
                <p className="whitespace-pre-line text-sm font-semibold text-[var(--navy)]" dir="auto">{n.text}</p>
                <p className="text-xs font-semibold text-[var(--text-secondary)]">{date(n.created_at)}</p>
              </div>
              <button type="button" aria-label={t("Delete note")} onClick={() => window.confirm(t("Delete this note?")) && void api.deleteClassNote(classId, n.id).then(load).catch((e) => setError(errText(e, t)))} className="rounded p-1 text-[var(--error)] hover:bg-red-50"><Trash2 className="h-4 w-4" /></button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

function resultLine(d: DuelCard, t: (s: string, v?: Record<string, string | number>) => string): string {
  if (d.status === "declined") return t("{name} said no to this duel.", { name: d.other })
  if (d.status === "expired") return t("This duel ran out of time.")
  if (d.status === "done") {
    const score = t("You {mine} – {theirs} {name}", { mine: d.my_score ?? 0, theirs: d.other_score ?? 0, name: d.other })
    return `${d.result === "win" ? t("You won!") : d.result === "loss" ? t("{name} won.", { name: d.other }) : t("A tie.")} ${score}`
  }
  if (d.my_state === "done") return t("You got {n} of {total}. Waiting for {name}.", { n: d.my_score ?? 0, total: d.questions, name: d.other })
  return d.i_challenged ? t("You challenged {name}.", { name: d.other }) : t("{name} challenged you.", { name: d.other })
}

/** Student: challenge a classmate and play duels in this class. */
export function DuelsPanel({ classId }: { classId: string }) {
  const t = useT()
  const [opp, setOpp] = useState<Awaited<ReturnType<typeof api.duelOpponents>> | null>(null)
  const [duels, setDuels] = useState<DuelCard[] | null>(null)
  const [pick, setPick] = useState("")
  const [play, setPlay] = useState<{ id: string; items: AttemptQuestion[] } | null>(null)
  const [answers, setAnswers] = useState<Record<string, ExamResponse>>({})
  const [done, setDone] = useState<DuelCard | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const load = useCallback(() => {
    api.duelOpponents(classId).then((o) => { setOpp(o); setPick((p) => p || o.opponents[0]?.membership_id || "") }).catch((e) => setError(errText(e, t)))
    api.myDuels().then((ds) => setDuels(ds.filter((d) => d.class_id === classId))).catch(() => setDuels([]))
  }, [classId, t])
  useEffect(() => { load() }, [load])

  async function act(f: () => Promise<unknown>) {
    setBusy(true); setError(null)
    try { await f(); load() } catch (e) { setError(errText(e, t)) } finally { setBusy(false) }
  }
  async function start(id: string) {
    setBusy(true); setError(null); setDone(null)
    try { const r = await api.startDuel(id); setPlay({ id, items: r.items }); setAnswers({}) } catch (e) { setError(errText(e, t)) } finally { setBusy(false) }
  }
  async function finish() {
    if (!play) return
    setBusy(true); setError(null)
    try {
      const r = await api.finishDuel(play.id, Object.entries(answers).map(([question_id, a]) => ({ ...a, question_id })))
      setPlay(null); setDone(r); load()
    } catch (e) { setError(errText(e, t)) } finally { setBusy(false) }
  }

  if (play) {
    return (
      <div className="space-y-3 rounded-xl border-2 border-[var(--orange)] p-3" data-testid="duel-play">
        <p className="flex items-center gap-2 font-black text-[var(--navy)]"><Swords className="h-5 w-5 text-[var(--orange)]" /> {t("Quiz duel")}</p>
        <p className="text-xs font-semibold text-[var(--text-secondary)]">{t("Answer all {n}. If you both get the same number right, the faster one wins.", { n: play.items.length })}</p>
        {play.items.map((q, i) => <QuestionCard key={q.id} n={i + 1} q={{ ...q, points: 1, response: null }} closed={false} value={answers[q.id]} onAnswer={(a) => setAnswers((x) => ({ ...x, [q.id]: a }))} />)}
        {error && <ErrorState message={error} />}
        <button type="button" data-testid="duel-finish" disabled={busy} onClick={() => void finish()} className="btn-primary px-6 disabled:opacity-60">{t("Send my answers")}</button>
      </div>
    )
  }

  return (
    <div className="space-y-3 rounded-xl border border-[var(--border)] p-3" data-testid="duels">
      <p className="flex items-center gap-2 text-sm font-black text-[var(--navy)]"><Swords className="h-4 w-4 text-[var(--orange)]" /> {t("Quiz duels")}
        <span className="block text-xs font-semibold text-[var(--text-secondary)]">{t("Answer the same 5 questions as a classmate, each in your own time (48 hours). Only first names are shown. There is no chat.")}</span>
      </p>
      {error && <ErrorState message={error} />}
      {done && <p className="rounded-lg bg-[var(--success-bg)] p-2 text-sm font-bold text-[var(--navy)]" data-testid="duel-done">{resultLine(done, t)}</p>}
      {!opp ? <LoadingState /> : !opp.enough_questions ? <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("Duels need at least 5 checked questions for this class's subject. Ask your teacher.")}</p> : opp.opponents.length === 0 ? null : (
        <div className="flex flex-wrap items-end gap-2">
          <label className="text-sm font-bold text-[var(--navy)]">{t("Classmate")}
            <select value={pick} onChange={(e) => setPick(e.target.value)} data-testid="duel-opponent" className="mt-1 block h-10 rounded-xl border border-[var(--border)] bg-white px-3">
              {opp.opponents.map((o) => <option key={o.membership_id} value={o.membership_id}>{o.name}</option>)}
            </select>
          </label>
          <button type="button" disabled={busy || !pick} onClick={() => void act(() => api.challenge(classId, pick))} className="btn-secondary min-h-0 px-4 py-2 text-sm">{t("Challenge")}</button>
        </div>
      )}
      {duels && duels.length > 0 && (
        <ul className="space-y-2">
          {duels.slice(0, 6).map((d) => (
            <li key={d.id} className={cn("flex flex-wrap items-center gap-2 rounded-lg p-2 text-sm", d.status === "open" ? "bg-[var(--warning-bg)]" : "bg-[var(--soft-blue)]")}>
              <span className="min-w-0 flex-1 font-semibold text-[var(--navy)]">{resultLine(d, t)}</span>
              {d.status === "open" && d.my_state !== "done" && <button type="button" data-testid={`duel-play-${d.id}`} disabled={busy} onClick={() => void start(d.id)} className="rounded-lg bg-[var(--orange-text)] px-3 py-1 font-bold text-white">{t("Play")}</button>}
              {d.status === "open" && !d.i_challenged && d.my_state === "not_started" && <button type="button" disabled={busy} onClick={() => void act(() => api.declineDuel(d.id))} className="rounded-lg px-3 py-1 font-bold text-[var(--text-secondary)]">{t("No thanks")}</button>}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
