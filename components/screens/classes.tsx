"use client"

/** Classes: students join with a code and see homework; teachers run classes; guardians allow children to join. */
import Link from "next/link"
import { FormEvent, useCallback, useEffect, useState } from "react"
import { CheckCircle2, ClipboardList, Copy, Loader2, Plus, RefreshCw, School, Trash2, Users, XCircle } from "lucide-react"

import { useAuth } from "@/components/auth-provider"
import { useI18n, useT } from "@/components/i18n-provider"
import { Card, EmptyState, ErrorState, LoadingState, SuccessState } from "@/components/shell"
import { ClassReportView } from "@/components/screens/class-report"
import { ClassBoardPanel } from "@/components/screens/goals"
import { ClassNotesList, DuelsPanel, TeacherNotes } from "@/components/screens/class-extras"
import { api, ApiError, ClassCard, ClassDetail, GuardianClassRequest, HomeworkItem, MyClasses } from "@/lib/api"
import { cn } from "@/lib/utils"

function errorText(e: unknown, t: (s: string) => string) {
  return e instanceof ApiError ? e.message : t("Something went wrong. Please try again.")
}

function useDate() {
  const { locale } = useI18n()
  return (iso: string) => new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeStyle: "short" }).format(new Date(iso))
}

function gsLabel(gs: { grade: number; subject: string } | null | undefined, t: (s: string, v?: Record<string, string | number>) => string) {
  return gs ? t("Grade {n} · {subject}", { n: gs.grade, subject: t(gs.subject) }) : null
}

export function ClassesScreen() {
  const t = useT()
  const { can } = useAuth()
  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <header>
        <h1 className="flex items-center gap-2 text-3xl font-black text-[var(--navy)]"><School className="h-8 w-8 text-[var(--orange)]" /> {t("Classes")}</h1>
        <p className="mt-1 font-semibold text-[var(--text-secondary)]">{t("Join your teacher's class with a code and see your homework.")}</p>
      </header>
      {can("classes:teach") && <Teaching />}
      {can("exams:take") && <StudentClasses quiet={can("classes:teach")} />}
    </div>
  )
}

// --- Students ------------------------------------------------------------------------------
function StudentClasses({ quiet = false }: { quiet?: boolean }) {
  const t = useT()
  const date = useDate()
  const [data, setData] = useState<MyClasses | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [code, setCode] = useState("")
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState<string | null>(null)
  const load = () => api.myClasses().then(setData).catch((e) => setError(errorText(e, t)))
  useEffect(() => { void load() }, []) // eslint-disable-line react-hooks/exhaustive-deps

  async function join(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    setMsg(null)
    try {
      const r = await api.joinClass(code)
      setMsg(r.status === "active" ? t("You joined {name}.", { name: r.class_name }) : t("Asked your parent or guardian to allow {name}.", { name: r.class_name }))
      setCode("")
      await load()
    } catch (err) {
      setError(errorText(err, t))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="space-y-4" aria-labelledby="my-classes">
      <h2 id="my-classes" className="text-xl font-black text-[var(--navy)]">{t("My classes")}</h2>
      <Card>
        <form method="post" onSubmit={join} className="flex flex-wrap items-end gap-3">
          <label className="min-w-[12rem] flex-1 text-sm font-bold text-[var(--navy)]">{t("Class code from your teacher")}
            <input value={code} onChange={(e) => setCode(e.target.value)} maxLength={12} autoCapitalize="characters" autoComplete="off" spellCheck={false}
              className="mt-1 h-12 w-full rounded-xl border border-[var(--border)] px-3 font-mono text-lg uppercase tracking-widest" />
          </label>
          <button type="submit" disabled={busy || code.trim().length < 4} className="btn-primary px-6">{busy ? <Loader2 className="h-5 w-5 animate-spin" /> : t("Join")}</button>
        </form>
        <p className="mt-2 text-xs font-semibold text-[var(--text-secondary)]">{t("By joining, your teacher sees your name, your results on this class's homework, your practice in this class's subject and how many days you studied. Never what you asked the AI.")}</p>
        {msg && <div className="mt-3"><SuccessState message={msg} /></div>}
        {error && <div className="mt-3"><ErrorState message={error} /></div>}
      </Card>
      {!data && !error && <LoadingState />}
      {data && data.waiting_for_guardian.map((c) => (
        <Card key={c.id} className="border-dashed"><p className="font-bold text-[var(--navy)]">{c.name}</p><p className="text-sm font-semibold text-[var(--text-secondary)]">{t("Waiting for your parent or guardian to allow this class.")}</p></Card>
      ))}
      {!quiet && data && data.classes.length === 0 && data.waiting_for_guardian.length === 0 && <EmptyState title="No classes yet" text="When your teacher gives you a class code, type it above." />}
      {data?.classes.map((c) => (
        <Card key={c.id} className="space-y-3">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <div>
              <h3 className="text-lg font-black text-[var(--navy)]">{c.name}</h3>
              <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("Teacher: {name}", { name: c.teacher })}{c.grade_subject ? ` · ${gsLabel(c.grade_subject, t)}` : ""}</p>
            </div>
            <button type="button" onClick={async () => { if (window.confirm(t("Leave this class?"))) { await api.leaveClass(c.id).catch(() => {}); void load() } }} className="text-sm font-bold text-[var(--text-secondary)] hover:underline">{t("Leave class")}</button>
          </div>
          <ClassNotesList notes={c.announcements ?? []} />
          {c.homework.length === 0 ? <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("No homework yet.")}</p> : (
            <ul className="divide-y divide-[var(--border)]">
              {c.homework.map((h) => <StudentHomework key={h.id} h={h} date={date} />)}
            </ul>
          )}
          <ShareWeek membershipId={c.membership_id} on={c.shares_week} canChange={c.shares_week ? c.can_stop : c.can_share} teacher={c.teacher}
            help={c.can_share ? undefined : t("Your parent or guardian can turn this on.")} onChanged={() => void load()} />
          {c.duels_on && <DuelsPanel classId={c.id} />}
          {c.leaderboard_on && (
            <>
              <ClassBoardPanel key={`${c.id}-${c.on_board}`} classId={c.id} />
              <BoardSwitch membershipId={c.membership_id} on={!!c.on_board} canChange={c.on_board ? true : !!c.can_show_on_board}
                help={c.can_show_on_board ? undefined : t("Your parent or guardian can put you back on the board.")} onChanged={() => void load()} />
            </>
          )}
        </Card>
      ))}
    </section>
  )
}

/** Share this week's numbers (days studied, practice in the class's subject) with the teacher, or stop. */
function ShareWeek({ membershipId, on, canChange, teacher, help, child, onChanged }: { membershipId: string; on: boolean; canChange: boolean; teacher: string; help?: string; child?: string; onChanged: () => void }) {
  const t = useT()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const id = `share-${membershipId}`
  async function toggle() {
    setBusy(true)
    setError(null)
    try { await api.setClassSharing(membershipId, !on); onChanged() } catch (e) { setError(errorText(e, t)) } finally { setBusy(false) }
  }
  return (
    <div className="rounded-xl bg-[var(--soft-blue)] p-3">
      <div className="flex items-center gap-3">
        <label htmlFor={id} className="min-w-0 flex-1 text-sm font-bold text-[var(--navy)]">
          {child ? t("Share {child}'s week with {teacher}", { child, teacher }) : t("Share my week with {teacher}", { teacher })}
          <span className="block text-xs font-semibold text-[var(--text-secondary)]">{t("How many days studied and practice in this class's subject. Never what was asked of the AI.")}</span>
        </label>
        <button id={id} type="button" role="switch" aria-checked={on} disabled={busy || !canChange} onClick={() => void toggle()}
          className={cn("relative h-7 w-12 shrink-0 rounded-full transition disabled:opacity-50", on ? "bg-[var(--green-dark)]" : "bg-[#9aa5b4]")}>
          <span className={cn("absolute top-1 h-5 w-5 rounded-full bg-white transition-all", on ? "start-6" : "start-1")} aria-hidden />
        </button>
      </div>
      {help && !on && <p className="mt-1 text-xs font-semibold text-[var(--text-secondary)]">{help}</p>}
      {error && <p role="alert" className="mt-1 text-sm font-bold text-[var(--error)]">{error}</p>}
    </div>
  )
}

/** Show me (or my child) on the class's weekly board, by first name only. */
function BoardSwitch({ membershipId, on, canChange, help, child, onChanged }: { membershipId: string; on: boolean; canChange: boolean; help?: string; child?: string; onChanged: () => void }) {
  const t = useT()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const id = `board-${membershipId}`
  async function toggle() {
    setBusy(true)
    setError(null)
    try { await api.setOnBoard(membershipId, !on); onChanged() } catch (e) { setError(errorText(e, t)) } finally { setBusy(false) }
  }
  return (
    <div className="rounded-xl bg-[var(--soft-blue)] p-3">
      <div className="flex items-center gap-3">
        <label htmlFor={id} className="min-w-0 flex-1 text-sm font-bold text-[var(--navy)]">
          {child ? t("Show {child} on the class board", { child }) : t("Show me on the class board")}
          <span className="block text-xs font-semibold text-[var(--text-secondary)]">{t("Only the first name and this week's points. Classmates and the teacher can see it.")}</span>
        </label>
        <button id={id} type="button" role="switch" aria-checked={on} disabled={busy || !canChange} onClick={() => void toggle()}
          className={cn("relative h-7 w-12 shrink-0 rounded-full transition disabled:opacity-50", on ? "bg-[var(--green-dark)]" : "bg-[#9aa5b4]")}>
          <span className={cn("absolute top-1 h-5 w-5 rounded-full bg-white transition-all", on ? "start-6" : "start-1")} aria-hidden />
        </button>
      </div>
      {help && !on && <p className="mt-1 text-xs font-semibold text-[var(--text-secondary)]">{help}</p>}
      {error && <p role="alert" className="mt-1 text-sm font-bold text-[var(--error)]">{error}</p>}
    </div>
  )
}

/** Guardians: their children's classes, with sharing on or off (My Family). */
export function GuardianClasses() {
  const t = useT()
  const [items, setItems] = useState<Awaited<ReturnType<typeof api.guardianClasses>> | null>(null)
  const load = useCallback(() => { api.guardianClasses().then(setItems).catch(() => setItems([])) }, [])
  useEffect(() => { load() }, [load])
  if (!items || items.length === 0) return null
  return (
    <section aria-labelledby="child-classes" className="space-y-3">
      <h2 id="child-classes" className="text-xl font-black text-[var(--navy)]">{t("Your children's classes")}</h2>
      {items.map((m) => (
        <Card key={m.membership_id} className="space-y-2">
          <p className="font-black text-[var(--navy)]">{m.child} · {m.class_name}</p>
          <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("Teacher: {name}", { name: m.teacher })}{m.grade_subject ? ` · ${gsLabel(m.grade_subject, t)}` : ""}</p>
          <ShareWeek membershipId={m.membership_id} on={m.shares_week} canChange teacher={m.teacher} child={m.child} onChanged={load} />
          <ClassNotesList notes={m.announcements ?? []} />
          {m.board_on && <BoardSwitch membershipId={m.membership_id} on={!!m.on_board} canChange child={m.child} onChanged={load} />}
        </Card>
      ))}
    </section>
  )
}

function StudentHomework({ h, date }: { h: HomeworkItem; date: (iso: string) => string }) {
  const t = useT()
  const done = h.status === "done"
  return (
    <li className="flex flex-wrap items-center gap-3 py-3">
      <ClipboardList className="h-5 w-5 shrink-0 text-[var(--orange-text)]" aria-hidden />
      <div className="min-w-[12rem] flex-1">
        <p className="font-bold text-[var(--navy)]">{h.title}</p>
        <p className="text-xs font-semibold text-[var(--text-secondary)]">{h.kind === "assessment" ? t("Quiz") : t("Chapter practice")}{h.due_at ? ` · ${t("Due {date}", { date: date(h.due_at) })}` : ""}</p>
        {h.instructions && <p className="mt-1 text-sm text-[var(--navy)]" dir="auto">{h.instructions}</p>}
      </div>
      {done ? (
        <span className={cn("inline-flex items-center gap-1 text-sm font-bold", h.late ? "text-[var(--orange-text)]" : "text-[var(--green-dark)]")}>
          <CheckCircle2 className="h-4 w-4" aria-hidden /> {h.best_percent != null ? t("Done · {n}%", { n: h.best_percent }) : t("Done")}{h.late ? ` · ${t("late")}` : ""}
        </span>
      ) : (
        <Link href={h.kind === "assessment" ? "/exams" : "/school"} className="btn-primary min-h-0 px-4 py-2 text-sm">{h.kind === "assessment" ? t("Open Exams") : t("Open the chapter")}</Link>
      )}
    </li>
  )
}

// --- Teachers ------------------------------------------------------------------------------
function Teaching() {
  const t = useT()
  const [classes, setClasses] = useState<ClassCard[] | null>(null)
  const [gss, setGss] = useState<Array<{ id: string; grade: number; subject: string }>>([])
  const [open, setOpen] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const load = () => api.teachingClasses().then(setClasses).catch((e) => setError(errorText(e, t)))
  useEffect(() => { void load(); api.classGradeSubjects().then(setGss).catch(() => {}) }, []) // eslint-disable-line react-hooks/exhaustive-deps

  async function create(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const form = e.currentTarget
    const f = new FormData(form)
    setBusy(true)
    setError(null)
    try {
      const c = await api.createClass({ name: String(f.get("name") || ""), grade_subject_id: String(f.get("gs") || "") || null })
      form.reset()
      await load()
      setOpen(c.id)
    } catch (err) {
      setError(errorText(err, t))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="space-y-4" aria-labelledby="teaching">
      <h2 id="teaching" className="text-xl font-black text-[var(--navy)]">{t("Classes I teach")}</h2>
      <Card>
        <form method="post" onSubmit={create} className="grid gap-3 sm:grid-cols-[1fr_1fr_auto] sm:items-end">
          <label className="text-sm font-bold text-[var(--navy)]">{t("Class name")}<input name="name" required maxLength={120} placeholder={t("e.g. Grade 7 A — Mathematics")} className="mt-1 h-11 w-full rounded-xl border border-[var(--border)] px-3" /></label>
          <label className="text-sm font-bold text-[var(--navy)]">{t("Grade and subject (optional)")}
            <select name="gs" className="mt-1 h-11 w-full rounded-xl border border-[var(--border)] bg-white px-3">
              <option value="">{t("Any")}</option>
              {gss.map((g) => <option key={g.id} value={g.id}>{gsLabel(g, t)}</option>)}
            </select>
          </label>
          <button type="submit" disabled={busy} className="btn-primary inline-flex items-center gap-2 px-5"><Plus className="h-4 w-4" /> {t("Create class")}</button>
        </form>
      </Card>
      {error && <ErrorState message={error} />}
      {!classes && !error && <LoadingState />}
      {classes?.length === 0 && <EmptyState title="No classes yet" text="Create a class, then give your students its code." />}
      <div className="grid gap-3 md:grid-cols-2">
        {classes?.map((c) => (
          <button key={c.id} type="button" onClick={() => setOpen(open === c.id ? null : c.id)} aria-expanded={open === c.id}
            className={cn("rounded-[var(--radius-lg)] border bg-white p-4 text-start shadow-[var(--shadow-card)]", open === c.id ? "border-[var(--orange)]" : "border-[var(--border)]", c.status === "archived" && "opacity-70")}>
            <span className="block text-lg font-black text-[var(--navy)]">{c.name}{c.status === "archived" && <span className="ms-2 text-xs font-bold text-[var(--text-secondary)]">({t("archived")})</span>}</span>
            <span className="mt-1 block text-sm font-semibold text-[var(--text-secondary)]">{[gsLabel(c.grade_subject, t), t("Students: {n}", { n: c.students }), c.waiting ? t("Waiting: {n}", { n: c.waiting }) : null, t("Homework: {n}", { n: c.homework })].filter(Boolean).join(" · ")}</span>
            <span className="mt-2 inline-block rounded-lg bg-[#F3F7FC] px-2 py-1 font-mono text-base font-black tracking-widest text-[var(--navy)]" aria-label={t("Join code {code}", { code: c.join_code })}>{c.join_code}</span>
          </button>
        ))}
      </div>
      {open && <ClassPanel key={open} id={open} onChanged={() => void load()} />}
    </section>
  )
}

function ClassPanel({ id, onChanged }: { id: string; onChanged: () => void }) {
  const t = useT()
  const date = useDate()
  const [c, setC] = useState<ClassDetail | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [copied, setCopied] = useState(false)
  const [tick, setTick] = useState(0)
  const load = () => api.classDetail(id).then(setC).catch((e) => setError(errorText(e, t)))
  useEffect(() => { void load() }, [id]) // eslint-disable-line react-hooks/exhaustive-deps
  if (error) return <ErrorState message={error} />
  if (!c) return <LoadingState />
  const active = c.students_list.filter((s) => s.status === "active")
  async function run(f: () => Promise<unknown>) {
    setError(null)
    try { await f(); await load(); setTick((n) => n + 1); onChanged() } catch (e) { setError(errorText(e, t)) }
  }
  return (
    <section aria-label={c.name}><Card className="space-y-5">
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="me-auto text-xl font-black text-[var(--navy)]">{c.name}</h3>
        <button type="button" onClick={() => { void navigator.clipboard?.writeText(c.join_code); setCopied(true) }} className="btn-secondary inline-flex min-h-0 items-center gap-1 px-3 py-2 text-sm"><Copy className="h-4 w-4" /> {copied ? t("Copied") : t("Copy code {code}", { code: c.join_code })}</button>
        <button type="button" onClick={() => window.confirm(t("Make a new code? The old code will stop working.")) && void run(() => api.newClassCode(c.id))} className="btn-secondary inline-flex min-h-0 items-center gap-1 px-3 py-2 text-sm"><RefreshCw className="h-4 w-4" /> {t("New code")}</button>
        <button type="button" onClick={() => void run(() => api.updateClass(c.id, { status: c.status === "active" ? "archived" : "active" }))} className="btn-secondary min-h-0 px-3 py-2 text-sm">{c.status === "active" ? t("Archive") : t("Reopen")}</button>
      </div>

      <div className="space-y-3 rounded-xl border border-[var(--border)] p-3">
        <div className="flex flex-wrap items-center gap-3">
          <p className="me-auto text-sm font-bold text-[var(--navy)]">{t("Weekly class board")}
            <span className="block text-xs font-semibold text-[var(--text-secondary)]">{t("Off by default. Shows first names and points for this week. Students and guardians can take a name off.")}</span>
          </p>
          <button type="button" data-testid="board-toggle" onClick={() => void run(() => api.updateClass(c.id, { leaderboard_on: !c.leaderboard_on }))} className="btn-secondary min-h-0 px-3 py-2 text-sm">{c.leaderboard_on ? t("Turn off the board") : t("Turn on the board")}</button>
        </div>
        {c.leaderboard_on && <ClassBoardPanel key={tick} classId={c.id} />}
      </div>

      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-[var(--border)] p-3">
        <p className="me-auto text-sm font-bold text-[var(--navy)]">{t("Quiz duels")}
          <span className="block text-xs font-semibold text-[var(--text-secondary)]">{t("Off by default. Students challenge a classmate to 5 checked questions from this class's subject. First names only, no chat.")}</span>
        </p>
        <button type="button" data-testid="duels-toggle" onClick={() => void run(() => api.updateClass(c.id, { duels_on: !c.duels_on }))} className="btn-secondary min-h-0 px-3 py-2 text-sm">{c.duels_on ? t("Turn off duels") : t("Turn on duels")}</button>
      </div>

      {c.status === "active" && <TeacherNotes classId={c.id} />}

      {c.status === "active" && <HomeworkForm classId={c.id} onSaved={() => void run(async () => {})} />}

      {active.length > 0 && <ClassReportView classId={c.id} reload={tick} />}

      <div>
        <h4 className="mb-2 flex items-center gap-2 font-black text-[var(--navy)]"><Users className="h-5 w-5" /> {t("Students and results")}</h4>
        {c.students_list.length === 0 ? <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("No students yet. Give them the code {code}.", { code: c.join_code })}</p> : (
          <div className="relative overflow-x-auto" tabIndex={0} role="region" aria-label={t("Students and results")}>
            <table className="w-full min-w-[32rem] text-sm">
              <thead>
                <tr className="border-b border-[var(--border)] text-start text-xs font-black uppercase text-[var(--text-secondary)]">
                  <th scope="col" className="py-2 pe-3 text-start">{t("Student")}</th>
                  {c.homework_list.map((h) => <th key={h.id} scope="col" className="px-2 py-2 text-start">{h.title}{h.due_at && <span className="block font-semibold normal-case">{t("Due {date}", { date: date(h.due_at) })}</span>}</th>)}
                  <th scope="col"><span className="sr-only">{t("Actions")}</span></th>
                </tr>
              </thead>
              <tbody>
                {c.students_list.map((s) => (
                  <tr key={s.student_id} className="border-b border-[var(--border)]">
                    <th scope="row" className="py-2 pe-3 text-start font-bold text-[var(--navy)]">{s.name}{s.status === "pending_guardian" && <span className="block text-xs font-semibold text-[var(--text-secondary)]">{t("Waiting for a guardian")}</span>}</th>
                    {c.homework_list.map((h) => {
                      const r = s.results?.[h.id]
                      return <td key={h.id} className="px-2 py-2">{!r ? "—" : r.status === "done" ? <span className={cn("font-bold", r.late ? "text-[var(--orange-text)]" : "text-[var(--green-dark)]")}>{r.best_percent != null ? `${r.best_percent}%` : t("Done")}{r.late ? ` · ${t("late")}` : ""}</span> : <span className="text-[var(--text-secondary)]">{t("Not yet")}</span>}</td>
                    })}
                    <td className="py-2 text-end">
                      <button type="button" aria-label={t("Remove {name} from the class", { name: s.name })} onClick={() => window.confirm(t("Remove {name} from the class?", { name: s.name })) && void run(() => api.removeClassStudent(c.id, s.student_id))} className="rounded p-1 text-[var(--error)] hover:bg-red-50"><XCircle className="h-4 w-4" /></button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {active.length > 0 && <p className="mt-2 text-xs font-semibold text-[var(--text-secondary)]">{t("You see students' names, their results on this class's homework, their practice in this class's subject and how many days they studied. Never what they asked the AI, or anything from other classes.")}</p>}
      </div>

      {c.homework_list.length > 0 && (
        <div>
          <h4 className="mb-2 font-black text-[var(--navy)]">{t("Homework")}</h4>
          <ul className="space-y-2">
            {c.homework_list.map((h) => (
              <li key={h.id} className="flex items-center gap-2 text-sm">
                <span className="flex-1 font-semibold text-[var(--navy)]">{h.title} · {h.kind === "assessment" ? t("Quiz") : t("Chapter practice")}</span>
                <button type="button" onClick={() => window.confirm(t("Delete this homework?")) && void run(() => api.deleteHomework(c.id, h.id))} className="inline-flex items-center gap-1 font-bold text-[var(--error)]"><Trash2 className="h-4 w-4" /> {t("Delete")}</button>
              </li>
            ))}
          </ul>
        </div>
      )}
    </Card></section>
  )
}

function HomeworkForm({ classId, onSaved }: { classId: string; onSaved: () => void }) {
  const t = useT()
  const [opts, setOpts] = useState<{ assessments: Array<{ id: string; title: string; kind: string }>; chapters: Array<{ id: string; title: string; number: number; textbook: string }> } | null>(null)
  const [kind, setKind] = useState<"assessment" | "chapter_practice">("assessment")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [done, setDone] = useState(false)
  useEffect(() => { api.homeworkOptions(classId).then(setOpts).catch((e) => setError(errorText(e, t))) }, [classId]) // eslint-disable-line react-hooks/exhaustive-deps
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const form = e.currentTarget
    const f = new FormData(form)
    const due = String(f.get("due") || "")
    setBusy(true)
    setError(null)
    setDone(false)
    try {
      await api.setHomework(classId, { kind, target_id: String(f.get("target") || ""), instructions: String(f.get("instructions") || ""), due_at: due ? new Date(due).toISOString() : null })
      form.reset()
      setDone(true)
      onSaved()
    } catch (err) {
      setError(errorText(err, t))
    } finally {
      setBusy(false)
    }
  }
  if (!opts) return error ? <ErrorState message={error} /> : null
  const list = kind === "assessment" ? opts.assessments.map((a) => ({ id: a.id, label: a.title })) : opts.chapters.map((c) => ({ id: c.id, label: `${c.textbook} — ${t("Chapter {n}", { n: c.number })}: ${c.title}` }))
  return (
    <form method="post" onSubmit={submit} className="space-y-3 rounded-[var(--radius-lg)] bg-[#F3F7FC] p-4" aria-label={t("Set homework")}>
      <p className="font-black text-[var(--navy)]">{t("Set homework")}</p>
      <div className="flex flex-wrap gap-2" role="radiogroup" aria-label={t("Homework type")}>
        {([["assessment", "Quiz or mock exam"], ["chapter_practice", "Chapter practice"]] as const).map(([k, l]) => (
          <button key={k} type="button" role="radio" aria-checked={kind === k} onClick={() => setKind(k)} className={cn("rounded-full px-3 py-1.5 text-sm font-bold", kind === k ? "bg-[var(--navy)] text-white" : "border border-[var(--border)] bg-white text-[var(--navy)]")}>{t(l)}</button>
        ))}
      </div>
      {list.length === 0 ? (
        <p className="text-sm font-semibold text-[var(--text-secondary)]">{kind === "assessment" ? t("No published quizzes for this class yet.") : t("No chapters with checked practice questions for this class yet.")}</p>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="text-sm font-bold text-[var(--navy)] sm:col-span-2">{t("What to do")}
            <select name="target" required className="mt-1 h-11 w-full rounded-xl border border-[var(--border)] bg-white px-3">{list.map((o) => <option key={o.id} value={o.id}>{o.label}</option>)}</select>
          </label>
          <label className="text-sm font-bold text-[var(--navy)]">{t("Due (optional)")}<input type="datetime-local" name="due" className="mt-1 h-11 w-full rounded-xl border border-[var(--border)] bg-white px-3" /></label>
          <label className="text-sm font-bold text-[var(--navy)]">{t("Note for students (optional)")}<input name="instructions" maxLength={2000} className="mt-1 h-11 w-full rounded-xl border border-[var(--border)] bg-white px-3" /></label>
          <div className="sm:col-span-2"><button type="submit" disabled={busy} className="btn-primary px-5">{busy ? <Loader2 className="h-4 w-4 animate-spin" /> : t("Set homework")}</button></div>
        </div>
      )}
      {done && <SuccessState message={t("Homework set. Students got a notice.")} />}
      {error && <ErrorState message={error} />}
    </form>
  )
}

// --- Guardians (shown on My Family) ---------------------------------------------------------
export function ClassRequests({ onChange }: { onChange?: () => void } = {}) {
  const t = useT()
  const [rows, setRows] = useState<GuardianClassRequest[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const load = () => api.guardianClassRequests().then(setRows).catch(() => setRows([]))
  useEffect(() => { void load() }, [])
  if (!rows || rows.length === 0) return null
  async function decide(id: string, decision: "allow" | "decline") {
    setError(null)
    try { await api.decideClassRequest(id, decision); await load(); onChange?.() } catch (e) { setError(errorText(e, t)) }
  }
  return (
    <section aria-label={t("Class requests")}><Card className="space-y-3">
      <h2 className="flex items-center gap-2 text-lg font-black text-[var(--navy)]"><School className="h-5 w-5 text-[var(--orange)]" /> {t("Class requests")}</h2>
      <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("If you allow it, the teacher sees your child's name, results on the class homework, practice in the class's subject and how many days they studied. Never what they asked the AI.")}</p>
      {rows.map((r) => (
        <div key={r.membership_id} className="flex flex-wrap items-center gap-3 border-t border-[var(--border)] pt-3">
          <p className="flex-1 font-semibold text-[var(--navy)]">{t("{child} wants to join “{class_name}” by {teacher}.", { child: r.child, class_name: r.class_name, teacher: r.teacher })}</p>
          <button type="button" onClick={() => void decide(r.membership_id, "allow")} className="btn-primary min-h-0 px-4 py-2">{t("Allow")}</button>
          <button type="button" onClick={() => void decide(r.membership_id, "decline")} className="btn-secondary min-h-0 px-4 py-2">{t("Decline")}</button>
        </div>
      ))}
      {error && <ErrorState message={error} />}
    </Card></section>
  )
}
