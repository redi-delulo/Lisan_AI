"use client"

/** Homework from tutors (set, hand in, mark), moving a lesson to another time, and "the tutor didn't come". */
import { FormEvent, useCallback, useEffect, useRef, useState } from "react"
import { CalendarClock, CheckCircle2, ClipboardCheck, FileText, Loader2, Paperclip, Trash2, UserX } from "lucide-react"

import { Card } from "@/components/shell"
import { useI18n, useT } from "@/components/i18n-provider"
import { ApiError, api, Booking, TutorHomework as Homework } from "@/lib/api"
import { cn } from "@/lib/utils"

function errorText(e: unknown) {
  return e instanceof ApiError ? e.message : "Something went wrong. Please try again."
}

function useWhen() {
  const { locale } = useI18n()
  return (iso: string) => new Date(iso).toLocaleString(locale, { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" })
}

/** "2026-12-31T18:00" in the device's time zone, for a datetime-local input. */
function localInput(d: Date) {
  const p = (n: number) => String(n).padStart(2, "0")
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`
}

const field = "mt-1 w-full rounded-lg border border-[var(--border)] px-3 py-2 text-sm font-semibold"

// --- Homework ------------------------------------------------------------------------------------
function NewHomework({ save, onDone }: { save: (body: { title: string; instructions: string; due_at: string }) => Promise<Homework>; onDone: (h: Homework) => void }) {
  const t = useT()
  const [open, setOpen] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const due = new Date(Date.now() + 7 * 86400000)
  due.setHours(18, 0, 0, 0)
  if (!open) return <button type="button" onClick={() => setOpen(true)} className="inline-flex items-center gap-1.5 text-sm font-black text-[var(--orange-text)] underline"><ClipboardCheck className="h-4 w-4" /> {t("Set homework")}</button>
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const f = new FormData(e.currentTarget)
    setBusy(true)
    setError(null)
    try {
      const h = await save({ title: String(f.get("title")), instructions: String(f.get("instructions") || ""), due_at: new Date(String(f.get("due"))).toISOString() })
      onDone(h)
      setOpen(false)
    } catch (x) { setError(errorText(x)) }
    setBusy(false)
  }
  return (
    <form method="post" onSubmit={submit} className="space-y-2 rounded-lg border border-[var(--border)] p-3" data-testid="new-homework">
      <label className="block text-sm font-bold text-[var(--navy)]">{t("Homework title")}<input name="title" required minLength={2} maxLength={120} dir="auto" className={field} placeholder={t("e.g. Fractions, page 12")} /></label>
      <label className="block text-sm font-bold text-[var(--navy)]">{t("What to do (optional)")}<textarea name="instructions" maxLength={3000} rows={3} dir="auto" className={field} /></label>
      <label className="block text-sm font-bold text-[var(--navy)]">{t("Due")}<input name="due" type="datetime-local" required defaultValue={localInput(due)} min={localInput(new Date(Date.now() + 3600000))} className={cn(field, "max-w-xs")} /></label>
      {error && <p className="text-sm font-bold text-[var(--error)]" role="alert">{t(error)}</p>}
      <div className="flex gap-2">
        <button type="submit" disabled={busy} className="btn-primary min-h-0 px-4 py-1.5 text-sm">{t("Set homework")}</button>
        <button type="button" onClick={() => setOpen(false)} className="btn-secondary min-h-0 px-4 py-1.5 text-sm">{t("Cancel")}</button>
      </div>
    </form>
  )
}

function MarkForm({ h, subId, onDone }: { h: Homework; subId: string; onDone: (h: Homework) => void }) {
  const t = useT()
  const [error, setError] = useState<string | null>(null)
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const f = new FormData(e.currentTarget)
    const raw = String(f.get("score") || "").trim()
    setError(null)
    try { onDone(await api.markHomework(h.id, subId, raw === "" ? null : Number(raw), String(f.get("feedback") || ""))) } catch (x) { setError(errorText(x)) }
  }
  return (
    <form method="post" onSubmit={submit} className="mt-2 flex flex-wrap items-end gap-2">
      <label className="text-xs font-bold text-[var(--navy)]">{t("Score out of 100 (optional)")}<input name="score" type="number" min={0} max={100} className={cn(field, "w-28")} /></label>
      <label className="min-w-0 flex-1 text-xs font-bold text-[var(--navy)]">{t("Comment")}<input name="feedback" maxLength={2000} dir="auto" className={field} /></label>
      <button type="submit" className="btn-primary min-h-0 px-4 py-2 text-sm">{t("Mark")}</button>
      {error && <p className="w-full text-sm font-bold text-[var(--error)]" role="alert">{t(error)}</p>}
    </form>
  )
}

function Result({ score, feedback }: { score: number | null; feedback: string }) {
  const t = useT()
  return (
    <p className="text-sm font-bold text-[var(--green-dark)]">
      <CheckCircle2 className="me-1 inline h-4 w-4" />{t("Marked")}{score !== null && ` · ${t("{n} out of 100", { n: score })}`}
      {feedback && <span className="block font-semibold text-[var(--navy)]" dir="auto">“{feedback}”</span>}
    </p>
  )
}

function HandIn({ h, onDone }: { h: Homework; onDone: (h: Homework) => void }) {
  const t = useT()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [file, setFile] = useState<File | null>(null)
  const input = useRef<HTMLInputElement>(null)
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    if (file && file.size > 10 * 1024 * 1024) { setError(t("The file is larger than {n} MB.", { n: 10 })); return }
    setBusy(true)
    setError(null)
    try { onDone(await api.handInHomework(h.id, String(new FormData(e.currentTarget).get("text") || ""), file)); setFile(null); window.dispatchEvent(new Event("lisan:homework")) } catch (x) { setError(errorText(x)) }
    setBusy(false)
  }
  return (
    <form method="post" onSubmit={submit} className="mt-2 space-y-2" data-testid="hand-in">
      <label className="block text-sm font-bold text-[var(--navy)]">{t("Your answer")}<textarea name="text" maxLength={5000} rows={3} dir="auto" defaultValue={h.mine?.text ?? ""} className={field} /></label>
      <input ref={input} type="file" accept=".pdf,.docx,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png" className="hidden" aria-label={t("Add a file (PDF, Word, JPG or PNG, up to 10 MB)")}
        onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
      <div className="flex flex-wrap items-center gap-2">
        <button type="button" onClick={() => input.current?.click()} className="inline-flex items-center gap-1.5 text-sm font-black text-[var(--orange-text)] underline"><Paperclip className="h-4 w-4" /> {file ? file.name : h.mine?.file_name ? t("Replace the file") : t("Add a file (PDF, Word, JPG or PNG, up to 10 MB)")}</button>
        <button type="submit" disabled={busy} className="btn-primary ms-auto inline-flex min-h-0 items-center gap-1 px-4 py-1.5 text-sm">{busy && <Loader2 className="h-4 w-4 animate-spin" />} {h.mine ? t("Update my answer") : t("Hand in")}</button>
      </div>
      {error && <p className="text-sm font-bold text-[var(--error)]" role="alert">{t(error)}</p>}
    </form>
  )
}

export function HomeworkItem({ h, role, onChange }: { h: Homework; role: "student" | "tutor" | "guardian"; onChange: (h: Homework | null) => void }) {
  const t = useT()
  const when = useWhen()
  const [error, setError] = useState<string | null>(null)
  async function remove() {
    if (!window.confirm(t("Remove this homework?"))) return
    try { await api.removeHomework(h.id); onChange(null) } catch (x) { setError(errorText(x)) }
  }
  return (
    <li className="space-y-1 rounded-lg border border-[var(--border)] p-3" data-testid="homework">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <p className="font-black text-[var(--navy)]" dir="auto">{h.title}</p>
        <span className={cn("rounded-full px-2 py-0.5 text-xs font-black", h.overdue ? "bg-red-50 text-[var(--error)]" : "bg-[var(--soft-blue)] text-[var(--navy)]")}>{t("Due {when}", { when: when(h.due_at) })}</span>
      </div>
      <p className="text-xs font-semibold text-[var(--text-secondary)]">{t(h.subject)}{role !== "tutor" && ` · ${h.tutor_name}`}{h.for_group && ` · ${t("for the whole group")}`}</p>
      {h.instructions && <p className="whitespace-pre-line text-sm text-[var(--navy)]" dir="auto">{h.instructions}</p>}
      {role === "tutor" ? (
        <>
          <p className="text-xs font-bold text-[var(--text-secondary)]">{t("{n} of {m} handed in", { n: h.submissions.length, m: h.seats })}</p>
          {h.submissions.map((s) => (
            <div key={s.id} className="border-t border-[var(--border)] pt-2">
              <p className="text-sm font-black text-[var(--navy)]">{s.student_name} · {when(s.submitted_at)}{s.late && ` · ${t("late")}`}</p>
              {s.text && <p className="whitespace-pre-line text-sm text-[var(--navy)]" dir="auto">{s.text}</p>}
              {s.file_name && <a href={api.homeworkFileUrl(s.id)} download className="inline-flex items-center gap-1 text-sm font-bold text-[var(--navy)] underline"><FileText className="h-4 w-4 text-[var(--orange)]" /> <span dir="auto">{s.file_name}</span></a>}
              {s.marked_at ? <Result score={s.score} feedback={s.feedback} /> : <MarkForm h={h} subId={s.id} onDone={onChange} />}
            </div>
          ))}
          {h.submissions.length === 0 && <button type="button" onClick={() => void remove()} className="inline-flex items-center gap-1 text-xs font-bold text-[var(--text-secondary)] underline"><Trash2 className="h-3.5 w-3.5" /> {t("Remove")}</button>}
        </>
      ) : (
        <>
          {h.mine && (
            <div className="text-sm">
              <p className="font-bold text-[var(--navy)]">{t("Handed in {when}", { when: when(h.mine.submitted_at) })}{h.mine.late && ` · ${t("late")}`}</p>
              {h.mine.file_name && <a href={api.homeworkFileUrl(h.mine.id)} download className="inline-flex items-center gap-1 font-bold text-[var(--navy)] underline"><FileText className="h-4 w-4 text-[var(--orange)]" /> <span dir="auto">{h.mine.file_name}</span></a>}
              {role === "guardian" && h.mine.text && <p className="whitespace-pre-line text-[var(--navy)]" dir="auto">{h.mine.text}</p>}
              {h.mine.marked_at && <Result score={h.mine.score} feedback={h.mine.feedback} />}
            </div>
          )}
          {!h.mine && role === "guardian" && <p className="text-sm font-semibold text-[var(--text-secondary)]">{h.overdue ? t("Not handed in, and the due date has passed.") : t("Not handed in yet.")}</p>}
          {h.can_submit && <HandIn h={h} onDone={onChange} />}
        </>
      )}
      {error && <p className="text-sm font-bold text-[var(--error)]" role="alert">{t(error)}</p>}
    </li>
  )
}

function HomeworkList({ load, save, role }: { load: () => Promise<Homework[]>; save?: (body: { title: string; instructions: string; due_at: string }) => Promise<Homework>; role: "student" | "tutor" | "guardian" }) {
  const t = useT()
  const [list, setList] = useState<Homework[] | null>(null)
  const reload = useCallback(() => { load().then(setList).catch(() => setList([])) }, [load])
  useEffect(reload, [reload])
  if (!list || (list.length === 0 && !save)) return null
  const put = (id: string) => (h: Homework | null) => setList((l) => (l ?? []).flatMap((x) => (x.id === id ? (h ? [h] : []) : [x])))
  return (
    <div className="space-y-2" data-testid="lesson-homework">
      {list.length > 0 && <p className="flex items-center gap-1.5 text-sm font-black text-[var(--navy)]"><ClipboardCheck className="h-4 w-4" /> {t("Homework")}</p>}
      <ul className="space-y-2">{list.map((h) => <HomeworkItem key={h.id} h={h} role={role} onChange={put(h.id)} />)}</ul>
      {save && <NewHomework save={save} onDone={(h) => setList((l) => [...(l ?? []), h])} />}
    </div>
  )
}

/** The homework of one lesson, inside its card. */
export function LessonHomework({ b }: { b: Booking }) {
  const id = b.id
  const load = useCallback(() => api.lessonHomework(id), [id])
  const confirmed = ["accepted", "completed"].includes(b.status) && ["paid", "not_required"].includes(b.payment_status)
  if (!confirmed) return null
  const save = b.role === "tutor" && !b.group_id ? (body: { title: string; instructions: string; due_at: string }) => api.setLessonHomework(id, body) : undefined
  return <HomeworkList load={load} save={save} role={b.role} />
}

/** A group lesson's homework, for the tutor's group card. */
export function GroupHomework({ groupId }: { groupId: string }) {
  const load = useCallback(() => api.groupHomework(groupId), [groupId])
  return <HomeworkList load={load} save={(body) => api.setGroupHomework(groupId, body)} role="tutor" />
}

/** A child's homework, for the parent's Family page. */
export function ChildHomework({ childId }: { childId: string }) {
  const t = useT()
  const load = useCallback(() => api.childHomework(childId), [childId])
  const [any, setAny] = useState(true)
  useEffect(() => { api.childHomework(childId).then((l) => setAny(l.length > 0)).catch(() => setAny(false)) }, [childId])
  if (!any) return null
  return (
    <Card className="space-y-2">
      <h2 className="flex items-center gap-2 text-lg font-black text-[var(--navy)]"><ClipboardCheck className="h-5 w-5" /> {t("Homework from tutors")}</h2>
      <HomeworkList load={load} role="guardian" />
    </Card>
  )
}

/** On the Lessons page: homework still to hand in. */
export function HomeworkToDo() {
  const t = useT()
  const when = useWhen()
  const [list, setList] = useState<Homework[] | null>(null)
  useEffect(() => {
    const load = () => { api.myHomework().then(setList).catch(() => setList([])) }
    load()
    window.addEventListener("lisan:homework", load)
    return () => window.removeEventListener("lisan:homework", load)
  }, [])
  const open = (list ?? []).filter((h) => h.can_submit && !h.mine)
  if (open.length === 0) return null
  return (
    <Card className="space-y-2 border-[var(--orange)]" data-testid="homework-todo">
      <h2 className="flex items-center gap-2 text-lg font-black text-[var(--navy)]"><ClipboardCheck className="h-5 w-5 text-[var(--orange)]" /> {t("Homework to hand in")}</h2>
      <ul className="space-y-1">
        {open.map((h) => (
          <li key={h.id} className="flex flex-wrap justify-between gap-2 text-sm font-semibold text-[var(--navy)]">
            <span dir="auto">{h.title} · {t(h.subject)}</span>
            <span className={h.overdue ? "font-black text-[var(--error)]" : "text-[var(--text-secondary)]"}>{t("Due {when}", { when: when(h.due_at) })}</span>
          </li>
        ))}
      </ul>
      <p className="text-xs font-semibold text-[var(--text-secondary)]">{t("Open the lesson below to hand it in.")}</p>
    </Card>
  )
}

// --- Moving a lesson, and the tutor didn't come --------------------------------------------------
type Act = (fn: () => Promise<unknown>, done: string | ((out: unknown) => string)) => Promise<void>

export function LessonTimeTools({ b, act }: { b: Booking; act: Act }) {
  const t = useT()
  const when = useWhen()
  const [open, setOpen] = useState(false)
  const [times, setTimes] = useState<string[] | null>(null)
  const tutor = b.role === "tutor"
  useEffect(() => {
    if (open && !tutor && times === null) api.tutorOpenTimes(b.tutor_id, b.duration_minutes).then((x) => setTimes(x.filter((s) => s !== b.start_at))).catch(() => setTimes([]))
  }, [open, tutor, times, b.tutor_id, b.duration_minutes, b.start_at])
  const m = b.move
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const f = new FormData(e.currentTarget)
    const raw = String(f.get("start"))
    const start = tutor ? new Date(raw).toISOString() : raw
    void act(() => api.moveLesson(b.id, start, String(f.get("note") || "")), "Request sent. The lesson moves when the other side accepts.")
    setOpen(false)
  }
  return (
    <div className="space-y-2" data-testid="lesson-time">
      {b.free_cancel_until && b.role !== "tutor" && ["requested", "accepted", "pending_guardian"].includes(b.status) && ["paid", "awaiting_payment"].includes(b.payment_status) && !b.package_id && (
        <p className="text-xs font-semibold text-[var(--text-secondary)]">
          {new Date(b.free_cancel_until).getTime() > Date.now() ? t("Free cancellation until {when}. After that, the lesson isn't refunded.", { when: when(b.free_cancel_until) }) : t("The free cancellation time has passed: if you cancel now, the lesson isn't refunded.")}
        </p>
      )}
      {m && (
        <div className="rounded-lg bg-[var(--warning-bg)] p-3 text-sm" data-testid="move-request">
          <p className="font-black text-[var(--navy)]"><CalendarClock className="me-1 inline h-4 w-4" />{m.by_me ? t("You asked to move this lesson to {when}.", { when: when(m.start_at) }) : t("Asked to move this lesson to {when}.", { when: when(m.start_at) })}</p>
          {m.note && <p className="text-[var(--navy)]" dir="auto">“{m.note}”</p>}
          <div className="mt-2 flex flex-wrap gap-2">
            {m.by_me ? <button type="button" onClick={() => void act(() => api.answerMove(b.id, m.id, "withdraw"), "Request withdrawn.")} className="btn-secondary min-h-0 px-3 py-1.5 text-sm">{t("Withdraw")}</button> : (
              <>
                <button type="button" onClick={() => void act(() => api.answerMove(b.id, m.id, "accept"), "The lesson was moved.")} className="btn-primary min-h-0 px-3 py-1.5 text-sm">{t("Accept new time")}</button>
                <button type="button" onClick={() => void act(() => api.answerMove(b.id, m.id, "decline"), "Declined. The lesson keeps its time.")} className="btn-secondary min-h-0 px-3 py-1.5 text-sm">{t("Keep the old time")}</button>
              </>
            )}
          </div>
        </div>
      )}
      {b.can_move && !open && <button type="button" onClick={() => setOpen(true)} className="inline-flex items-center gap-1.5 text-sm font-black text-[var(--navy)] underline"><CalendarClock className="h-4 w-4" /> {t("Move to another time")}</button>}
      {b.can_move && open && (
        <form method="post" onSubmit={submit} className="space-y-2 rounded-lg border border-[var(--border)] p-3" data-testid="move-form">
          {tutor ? (
            <label className="block text-sm font-bold text-[var(--navy)]">{t("New time")}<input name="start" type="datetime-local" required step={900} className={cn(field, "max-w-xs")} /></label>
          ) : times === null ? <Loader2 className="h-5 w-5 animate-spin text-[var(--navy)]" /> : times.length === 0 ? (
            <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("The tutor has no other free times in the next 2 weeks.")}</p>
          ) : (
            <label className="block text-sm font-bold text-[var(--navy)]">{t("New time")}<select name="start" required className={cn(field, "max-w-xs")}>{times.map((x) => <option key={x} value={x}>{when(x)}</option>)}</select></label>
          )}
          <label className="block text-sm font-bold text-[var(--navy)]">{t("Note (optional)")}<input name="note" maxLength={300} dir="auto" className={field} /></label>
          <p className="text-xs font-semibold text-[var(--text-secondary)]">{t("A lesson can be moved up to {n} more times, until the free cancellation time. The payment stays with the lesson.", { n: b.moves_left })}</p>
          <div className="flex gap-2">
            <button type="submit" disabled={!tutor && !times?.length} className="btn-primary min-h-0 px-4 py-1.5 text-sm">{t("Ask to move")}</button>
            <button type="button" onClick={() => setOpen(false)} className="btn-secondary min-h-0 px-4 py-1.5 text-sm">{t("Cancel")}</button>
          </div>
        </form>
      )}
      {b.can_report_no_show && (
        <button type="button" onClick={() => { if (window.confirm(t("Did the tutor not come to the lesson? The lesson is cancelled and you get your money back in full."))) void act(() => api.tutorNoShow(b.id), "Thank you for telling us. The lesson is cancelled and your money comes back in full.") }}
          className="inline-flex items-center gap-1.5 text-sm font-black text-[var(--error)] underline"><UserX className="h-4 w-4" /> {t("The tutor didn't come")}</button>
      )}
    </div>
  )
}
