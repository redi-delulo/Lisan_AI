"use client"

import { MonthlyReportsList } from "@/components/screens/monthly-reports"
/**
 * Parent / guardian portal: add children, approve teen accounts, set parental
 * controls and review learning activity. All rules are enforced by the API;
 * this screen only presents them.
 */
import Link from "next/link"
import { useRouter, useSearchParams } from "next/navigation"
import { FormEvent, useCallback, useEffect, useRef, useState } from "react"
import { ArrowLeft, ClipboardCheck, Clock, KeyRound, Lock, MessageCircle, Plus, ShieldCheck, Unlink, User, Users } from "lucide-react"

import { useAuth } from "@/components/auth-provider"
import { useI18n, useT } from "@/components/i18n-provider"
import { ageFrom, Field, SelectField, SubmitButton } from "@/components/screens/auth"
import { DeleteAccountDialog } from "@/components/delete-account"
import { BookingSummary, ReviewForm } from "@/components/screens/bookings"
import { ChildHomework, LessonTimeTools } from "@/components/screens/homework"
import { ProgressView } from "@/components/screens/exams"
import { AchievementsView } from "@/components/achievements"
import { WeeklyGoalCard } from "@/components/screens/goals"
import { PhotoPicker } from "@/components/screens/account"
import { ReportView } from "@/components/screens/progress"
import { Card, EmptyState, ErrorState, LoadingState, SuccessState } from "@/components/shell"
import { api, ApiError, Booking, ChatMessage, Child, Conversation, LanguageCode, ParentControls } from "@/lib/api"
import { cn } from "@/lib/utils"
import { ClassRequests, GuardianClasses } from "@/components/screens/classes"
import { FamilyWeek } from "@/components/screens/family-week"

function errorText(e: unknown) {
  return e instanceof ApiError ? e.message : "Something went wrong. Please try again."
}

/**
 * Runs a sensitive action; if the API asks for the password again, shows a
 * password prompt and retries once after it is confirmed.
 */
export function useReauth() {
  const [pending, setPending] = useState<null | (() => Promise<void>)>(null)
  const run = useCallback(async (action: () => Promise<void>) => {
    try {
      await action()
    } catch (e) {
      if (e instanceof ApiError && e.reauthRequired) {
        setPending(() => action)
        return
      }
      throw e
    }
  }, [])
  const prompt = pending ? <ReauthDialog onCancel={() => setPending(null)} onConfirmed={async () => { const a = pending; setPending(null); await a() }} /> : null
  return { run, prompt }
}

function ReauthDialog({ onCancel, onConfirmed }: { onCancel: () => void; onConfirmed: () => Promise<void> }) {
  const t = useT()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await api.reauth(String(new FormData(event.currentTarget).get("password")))
      await onConfirmed()
    } catch (e) {
      setError(errorText(e))
      setBusy(false)
    }
  }
  return (
    <div role="dialog" aria-modal="true" aria-labelledby="reauth-title" className="fixed inset-0 z-50 grid place-items-center bg-black/40 p-4">
      <form method="post" onSubmit={submit} className="w-full max-w-sm space-y-4 rounded-[var(--radius-lg)] bg-white p-6 shadow-2xl">
        <h2 id="reauth-title" className="flex items-center gap-2 text-lg font-black text-[var(--navy)]"><Lock className="h-5 w-5" /> {t("Confirm your password")}</h2>
        <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("For your child's safety, we ask for your password before changing these settings.")}</p>
        {error && <ErrorState message={error} />}
        <Field label="Password" name="password" type="password" autoComplete="current-password" required autoFocus />
        <div className="flex gap-2">
          <SubmitButton busy={busy}>{t("Confirm")}</SubmitButton>
          <button type="button" onClick={onCancel} className="btn-secondary px-5">{t("Cancel")}</button>
        </div>
      </form>
    </div>
  )
}

export function FamilyScreen() {
  const t = useT()
  const { user, can } = useAuth()
  const [children, setChildren] = useState<Child[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [selected, setSelected] = useState<string | null>(null)
  const [adding, setAdding] = useState(false)
  const [weekTick, setWeekTick] = useState(0)

  const load = useCallback(async () => {
    setError(null)
    try {
      setChildren(await api.children())
    } catch (e) {
      setError(errorText(e))
    }
  }, [])

  useEffect(() => {
    if (user && can("family:manage") && user.email_verified) void load()
  }, [user, can, load])

  if (!user) return null
  if (!can("family:manage")) {
    return <EmptyState title={t("For parents and guardians")} text="The family page is for parent and guardian accounts. Students can ask a parent to sign up as a Parent." />
  }
  if (!user.email_verified) {
    return <EmptyState title={t("Verify your email first")} text="To protect children, please verify your email before adding or managing child accounts." action={<Link href="/verify-email" className="btn-primary inline-flex items-center px-6">{t("Verify email")}</Link>} />
  }

  const child = children?.find((c) => c.id === selected)
  if (child) {
    return <ChildDetail child={child} onBack={() => setSelected(null)} onChanged={(c) => setChildren((list) => list?.map((x) => (x.id === c.id ? c : x)) ?? list)} onRemoved={() => { setSelected(null); void load() }} />
  }

  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-black text-[var(--navy)]">{t("My Family")}</h1>
          <p className="font-semibold text-[var(--text-secondary)]">{t("Add your children, set safe limits and follow their learning.")}</p>
        </div>
        <button type="button" onClick={() => setAdding((v) => !v)} className="btn-primary inline-flex items-center gap-2 px-5"><Plus className="h-5 w-5" /> {t("Add a child")}</button>
      </header>

      <ClassRequests onChange={() => setWeekTick((n) => n + 1)} />
      <FamilyWeek reload={weekTick} onOpenChild={setSelected} />
      <GuardianClasses key={weekTick} />
      {adding && <AddChild onCreated={(c) => { setChildren((list) => [...(list ?? []), c]); setAdding(false) }} onCancel={() => setAdding(false)} />}
      {error && <ErrorState message={error} onRetry={() => void load()} />}
      {children === null && !error && <LoadingState />}
      {children?.length === 0 && !adding && (
        <Card>
          <EmptyState title={t("No children yet")} text="Add a child account, or approve your teenager's account from the email we sent you." />
        </Card>
      )}
      <div className="grid gap-4 sm:grid-cols-2">
        {children?.map((c) => (
          <Card key={c.id} className="flex flex-col gap-3">
            <div className="flex items-center gap-3">
              <span className="grid h-12 w-12 place-items-center rounded-full bg-[var(--navy)] text-white"><User className="h-6 w-6" /></span>
              <div className="min-w-0">
                <h2 className="truncate text-lg font-black text-[var(--navy)]">{c.full_name}</h2>
                <p className="text-sm font-semibold text-[var(--text-secondary)]">
                  {t("Age {n}", { n: c.age })}{c.grade_level ? ` · ${t("Grade {n}", { n: c.grade_level })}` : ""}{c.username ? ` · @${c.username}` : ""}
                </p>
              </div>
            </div>
            <div className="grid grid-cols-2 gap-2 text-center text-sm">
              <div className="rounded-xl bg-[var(--soft-blue)] p-2"><strong className="block text-xl text-[var(--navy)]">{c.ai_messages_last_7_days}</strong>{t("AI messages (7 days)")}</div>
              <div className="rounded-xl bg-[var(--soft-blue)] p-2"><strong className="block text-xl text-[var(--navy)]">{c.conversations}</strong>{t("Conversations")}</div>
            </div>
            <p className="text-sm font-semibold text-[var(--text-secondary)]">
              {t("AI tutor:")} <strong className={c.controls.ai_chat_enabled ? "text-[var(--green-dark)]" : "text-[var(--error)]"}>{c.controls.ai_chat_enabled ? t("On") : t("Off")}</strong>
              {" · "}{t("{n} messages/day", { n: c.controls.daily_ai_messages })}
              {c.controls.allowed_start && ` · ${c.controls.allowed_start}–${c.controls.allowed_end}`}
            </p>
            <button type="button" onClick={() => setSelected(c.id)} className="btn-secondary">{t("Manage")}</button>
          </Card>
        ))}
      </div>
    </div>
  )
}

function AddChild({ onCreated, onCancel }: { onCreated: (c: Child) => void; onCancel: () => void }) {
  const t = useT()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [grade, setGrade] = useState("")
  const [speaks, setSpeaks] = useState("am")
  const [learns, setLearns] = useState("en")
  const [dob, setDob] = useState("")
  const age = dob ? ageFrom(dob) : null

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setBusy(true)
    setError(null)
    try {
      onCreated(await api.createChild({
        full_name: String(form.get("full_name")),
        username: String(form.get("username")).trim().toLowerCase(),
        password: String(form.get("password")),
        date_of_birth: dob,
        grade_level: grade ? Number(grade) : null,
        preferred_language: speaks as LanguageCode,
        learning_language: learns as LanguageCode,
      }))
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card>
      <form method="post" onSubmit={submit} className="space-y-4">
        <h2 className="text-lg font-black text-[var(--navy)]">{t("Add a child account")}</h2>
        <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("Your child will sign in with the username and password you choose. No email is needed.")}</p>
        {error && <ErrorState message={error} />}
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Child's name" name="full_name" required minLength={2} maxLength={120} />
          <Field label="Date of birth" name="date_of_birth" type="date" required value={dob} onChange={(e) => setDob(e.target.value)} max={new Date().toISOString().slice(0, 10)} hint={age !== null ? `Age ${age}` : undefined} />
          <Field label="Username" name="username" required pattern="[a-z0-9][a-z0-9._]{2,31}" autoCapitalize="none" hint="3–32 small letters, numbers, dot or _ (e.g. abel.k)" />
          <Field label="Password" name="password" type="password" autoComplete="new-password" required minLength={10} hint="10+ characters with letters and numbers" />
          <SelectField label="Grade" name="grade" value={grade} onChange={setGrade} options={[["", "Not in school yet"], ...Array.from({ length: 12 }, (_, i) => [String(i + 1), t("Grade {n}", { n: i + 1 })] as [string, string])]} />
          <SelectField label="Speaks" name="speaks" value={speaks} onChange={setSpeaks} options={[["am", "Amharic"], ["ar", "Arabic"], ["en", "English"]]} />
          <SelectField label="Wants to learn" name="learns" value={learns} onChange={setLearns} options={[["en", "English"], ["ar", "Arabic"], ["am", "Amharic"]]} />
        </div>
        <div className="flex gap-2">
          <SubmitButton busy={busy || (age !== null && (age < 3 || age >= 18))}>{t("Create child account")}</SubmitButton>
          <button type="button" onClick={onCancel} className="btn-secondary px-5">{t("Cancel")}</button>
        </div>
      </form>
    </Card>
  )
}

function ChildDetail({ child, onBack, onChanged, onRemoved }: { child: Child; onBack: () => void; onChanged: (c: Child) => void; onRemoved: () => void }) {
  const t = useT()
  const [tab, setTab] = useState<"report" | "controls" | "activity" | "exams" | "lessons" | "account">("report")
  return (
    <div className="mx-auto max-w-4xl space-y-5">
      <button type="button" onClick={onBack} className="inline-flex items-center gap-2 font-bold text-[var(--navy)]"><ArrowLeft className="h-5 w-5" /> {t("All children")}</button>
      <div className="flex items-center gap-4">
        <PhotoPicker name={child.full_name} photoUrl={child.photo_url ?? null}
          onPick={async (f) => onChanged({ ...child, photo_url: (await api.setChildPhoto(child.id, f)).photo_url })}
          onRemove={async () => { await api.removeChildPhoto(child.id); onChanged({ ...child, photo_url: null }) }} />
        <h1 className="text-3xl font-black text-[var(--navy)]">{child.full_name}</h1>
      </div>
      <div className="flex flex-wrap gap-2" role="tablist">
        {([["controls", "Controls", ShieldCheck], ["activity", "AI activity", MessageCircle], ["report", "Weekly report", ClipboardCheck], ["exams", "Exam results", ClipboardCheck], ["lessons", "Tutor lessons", Users], ["account", "Account", KeyRound]] as const).map(([key, label, Icon]) => (
          <button key={key} type="button" role="tab" aria-selected={tab === key} onClick={() => setTab(key)} className={cn("inline-flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-bold", tab === key ? "bg-[var(--navy)] text-white" : "border border-[var(--border)] bg-white text-[var(--navy)]")}>
            <Icon className="h-4 w-4" /> {t(label)}
          </button>
        ))}
      </div>
      {tab === "controls" && <ControlsPanel child={child} onSaved={(controls) => onChanged({ ...child, controls })} />}
      {tab === "activity" && <ActivityPanel child={child} />}
      {tab === "report" && <div className="space-y-5"><WeeklyGoalCard childId={child.id} /><AchievementsView who="child" load={() => api.childAchievements(child.id)} /><ReportView load={(d) => api.childReport(child.id, d)} /></div>}
      {tab === "exams" && <ChildExams child={child} />}
      {tab === "lessons" && <ChildLessons child={child} />}
      {tab === "account" && <AccountPanel child={child} onRemoved={onRemoved} />}
    </div>
  )
}

function Toggle({ label, hint, checked, onChange }: { label: string; hint?: string; checked: boolean; onChange: (v: boolean) => void }) {
  const t = useT()
  return (
    <label className="flex cursor-pointer items-start justify-between gap-4 rounded-xl border border-[var(--border)] p-3">
      <span>
        <span className="block font-bold text-[var(--navy)]">{t(label)}</span>
        {hint && <span className="block text-xs font-semibold text-[var(--text-secondary)]">{t(hint)}</span>}
      </span>
      <input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} className="mt-1 h-5 w-5 accent-[var(--orange)]" />
    </label>
  )
}

function ControlsPanel({ child, onSaved }: { child: Child; onSaved: (c: ParentControls) => void }) {
  const t = useT()
  const [c, setC] = useState<ParentControls>(child.controls)
  const [limitHours, setLimitHours] = useState(Boolean(child.controls.allowed_start))
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [saved, setSaved] = useState(false)
  const { run, prompt } = useReauth()

  async function save(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    setSaved(false)
    try {
      await run(async () => {
        const updated = await api.updateControls(child.id, {
          ai_chat_enabled: c.ai_chat_enabled,
          daily_ai_messages: c.daily_ai_messages,
          require_tutor_approval: c.require_tutor_approval,
          require_booking_approval: c.require_booking_approval,
          ...(limitHours ? { allowed_start: c.allowed_start ?? "15:00", allowed_end: c.allowed_end ?? "19:00" } : { clear_hours: true }),
        })
        setC(updated)
        onSaved(updated)
        setSaved(true)
      })
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card>
      {prompt}
      <form method="post" onSubmit={save} className="space-y-4">
        {error && <ErrorState message={error} />}
        {saved && <SuccessState message="Settings saved. They apply straight away." />}
        <Toggle label="Allow the AI tutor" hint="Turn off to pause AI practice." checked={c.ai_chat_enabled} onChange={(v) => setC({ ...c, ai_chat_enabled: v })} />
        <label className="block rounded-xl border border-[var(--border)] p-3">
          <span className="block font-bold text-[var(--navy)]">{t("AI messages per day")}</span>
          <span className="block text-xs font-semibold text-[var(--text-secondary)]">{t("About 2–3 minutes of practice per message.")}</span>
          <input type="number" min={0} max={200} value={c.daily_ai_messages} onChange={(e) => setC({ ...c, daily_ai_messages: Math.max(0, Math.min(200, Number(e.target.value))) })} className="mt-2 h-11 w-32 rounded-xl border border-[var(--border)] px-3 font-bold" />
        </label>
        <div className="rounded-xl border border-[var(--border)] p-3">
          <label className="flex cursor-pointer items-center justify-between gap-4">
            <span className="flex items-center gap-2 font-bold text-[var(--navy)]"><Clock className="h-5 w-5" /> {t("Only allow learning between set hours")}</span>
            <input type="checkbox" checked={limitHours} onChange={(e) => setLimitHours(e.target.checked)} className="h-5 w-5 accent-[var(--orange)]" />
          </label>
          {limitHours && (
            <div className="mt-3 flex flex-wrap items-center gap-2 font-semibold text-[var(--navy)]">
              {t("From")} <input type="time" value={c.allowed_start ?? "15:00"} onChange={(e) => setC({ ...c, allowed_start: e.target.value })} className="h-11 rounded-xl border border-[var(--border)] px-2" />
              to <input type="time" value={c.allowed_end ?? "19:00"} onChange={(e) => setC({ ...c, allowed_end: e.target.value })} className="h-11 rounded-xl border border-[var(--border)] px-2" />
              <span className="text-xs text-[var(--text-secondary)]">{t("(your child's time zone)")}</span>
            </div>
          )}
        </div>
        <Toggle label="I must approve human tutors" hint="Your child's lesson requests wait for your approval before the tutor sees them." checked={c.require_tutor_approval} onChange={(v) => setC({ ...c, require_tutor_approval: v })} />
        <Toggle label="I must approve paid bookings" hint="Every lesson request waits for your approval, and you pay for the lessons you approve." checked={c.require_booking_approval} onChange={(v) => setC({ ...c, require_booking_approval: v })} />
        <SubmitButton busy={busy}>{t("Save settings")}</SubmitButton>
      </form>
    </Card>
  )
}

function ChildLessons({ child }: { child: Child }) {
  const t = useT()
  const [list, setList] = useState<Booking[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const load = useCallback(() => { api.childBookings(child.id).then(setList).catch((e) => setError(errorText(e))) }, [child.id])
  useEffect(load, [load])
  async function decide(b: Booking, decision: "approve" | "decline", series = false) {
    const reason = decision === "decline" ? window.prompt(t("Reason (optional, shown to your child)")) : ""
    if (reason === null) return
    setError(null)
    const ok = series ? "Approved. The tutor can now accept the weekly lessons." : "Approved. The tutor can now accept the lesson."
    try { await api.decideChildBooking(b.id, decision, reason, series); setMsg(decision === "approve" ? ok : "Declined."); load() } catch (e) { setError(errorText(e)) }
  }
  async function act(fn: () => Promise<unknown>, done: string | ((out: unknown) => string)) {
    setError(null)
    setMsg(null)
    try { const out = await fn(); setMsg(typeof done === "string" ? done : done(out)); load() } catch (e) { setError(errorText(e)) }
  }
  if (!list) return error ? <ErrorState message={error} /> : <LoadingState />
  return (
    <div className="space-y-3">
      {error && <ErrorState message={error} />}
      {msg && <SuccessState message={msg} />}
      <ChildHomework childId={child.id} />
      <MonthlyReportsList childId={child.id} />
      {list.length === 0 && <Card><EmptyState title={t("No tutor lessons")} text={`When ${child.full_name} requests a lesson with a tutor, you approve it here first (you can change this in Controls).`} /></Card>}
      {list.map((b) => (
        <BookingSummary key={b.id} b={b}>
          {b.needs_guardian && b.series_waiting > 1 && (
            <div className="flex flex-wrap gap-2">
              <button type="button" onClick={() => void decide(b, "approve", true)} className="btn-primary min-h-0 px-4 py-1.5 text-sm">{t("Approve all {n} weekly lessons", { n: b.series_waiting })}</button>
              <button type="button" onClick={() => void decide(b, "decline", true)} className="btn-secondary min-h-0 px-4 py-1.5 text-sm">{t("Decline all")}</button>
              <span className="w-full text-xs font-semibold text-[var(--text-secondary)]">{t("Or answer just this lesson:")}</span>
            </div>
          )}
          {b.needs_guardian && (
            <div className="flex flex-wrap gap-2">
              <button type="button" onClick={() => void decide(b, "approve")} className="btn-primary min-h-0 px-4 py-1.5 text-sm">{t("Approve")}</button>
              <button type="button" onClick={() => void decide(b, "decline")} className="btn-secondary min-h-0 px-4 py-1.5 text-sm">{t("Decline")}</button>
            </div>
          )}
          <LessonTimeTools b={b} act={act} />
          {b.can_review && <ReviewForm b={b} act={act} send={(rating, comment) => api.reviewChildLesson(b.id, rating, comment)} />}
          {b.my_review && <p className="text-sm font-bold text-[var(--navy)]">{t("Your rating:")} {"★".repeat(b.my_review.rating)} {b.my_review.comment}</p>}
        </BookingSummary>
      ))}
    </div>
  )
}

function ChildExams({ child }: { child: Child }) {
  const t = useT()
  const { locale } = useI18n()
  const [data, setData] = useState<Awaited<ReturnType<typeof api.childExams>> | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => { api.childExams(child.id).then(setData).catch((e) => setError(errorText(e))) }, [child.id])
  if (error) return <ErrorState message={error} />
  if (!data) return <LoadingState />
  return (
    <div className="space-y-4">
      {data.plan && (
        <Card className="space-y-1" data-testid="child-plan">
          <h2 className="text-lg font-black text-[var(--navy)]">{t("Study plan: {exam}", { exam: data.plan.exam_name })}</h2>
          <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("{n} days until the exam ({date}). This week: {done} of {planned} practice tasks done.", { n: data.plan.days_left, date: new Date(data.plan.exam_date + "T00:00:00").toLocaleDateString(locale), done: data.plan.done, planned: data.plan.planned })}</p>
        </Card>
      )}
      <ProgressView progress={data.progress} attempts={data.attempts} />
    </div>
  )
}

function ActivityPanel({ child }: { child: Child }) {
  const t = useT()
  const { locale } = useI18n()
  const [convs, setConvs] = useState<Conversation[] | null>(null)
  const [open, setOpen] = useState<Conversation | null>(null)
  const [messages, setMessages] = useState<ChatMessage[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api.childConversations(child.id).then(setConvs).catch((e) => setError(errorText(e)))
  }, [child.id])

  useEffect(() => {
    if (!open) return
    setMessages(null)
    api.childMessages(child.id, open.id).then(setMessages).catch((e) => setError(errorText(e)))
  }, [child.id, open])

  if (error) return <ErrorState message={error} />
  if (!convs) return <LoadingState />
  if (convs.length === 0) return <Card><EmptyState title={t("No AI practice yet")} text={`${child.full_name}'s AI tutor conversations will appear here.`} /></Card>

  return (
    <div className="grid gap-4 lg:grid-cols-[280px_1fr]">
      <div className="space-y-2">
        {convs.map((cv) => (
          <button key={cv.id} type="button" onClick={() => setOpen(cv)} className={cn("w-full rounded-xl border p-3 text-left", open?.id === cv.id ? "border-[var(--orange)] bg-[var(--warning-bg)]" : "border-[var(--border)] bg-white")}>
            <span className="block truncate text-sm font-bold text-[var(--navy)]">{cv.title}</span>
            <span className="text-xs font-semibold text-[var(--text-secondary)]">{new Date(cv.updated_at).toLocaleString()}</span>
          </button>
        ))}
      </div>
      <Card>
        {!open && <p className="font-semibold text-[var(--text-secondary)]">{t("Choose a conversation to read it. Your child is told in the Help Center that guardians can see their conversations.")}</p>}
        {open && !messages && <LoadingState />}
        {open && messages && (
          <div className="space-y-3">
            {messages.map((m) => (
              <div key={m.id} className={cn("rounded-xl p-3 text-sm", m.role === "user" ? "ml-8 bg-[var(--success-bg)]" : "mr-8 border border-[var(--border)]")}>
                <span className="block text-xs font-black uppercase text-[var(--text-secondary)]">{m.role === "user" ? child.full_name : t("AI tutor")} · {new Date(m.created_at).toLocaleTimeString(locale, { hour: "numeric", minute: "2-digit" })}</span>
                <p className="whitespace-pre-wrap break-words font-semibold text-[var(--navy)]" dir="auto">{m.content}</p>
                {m.feedback?.correction && <p className="mt-1 font-bold text-[var(--green-dark)]" dir="auto">✓ {m.feedback.correction}</p>}
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  )
}

function AccountPanel({ child, onRemoved }: { child: Child; onRemoved: () => void }) {
  const t = useT()
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const { run, prompt } = useReauth()
  const formRef = useRef<HTMLFormElement>(null)
  const [deleting, setDeleting] = useState(false)

  async function resetPassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const pw = String(new FormData(event.currentTarget).get("new_password"))
    setBusy(true)
    setMsg(null)
    setError(null)
    try {
      await run(async () => {
        await api.resetChildPassword(child.id, pw)
        setMsg("Password changed. Your child is signed out on all devices.")
        formRef.current?.reset()
      })
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  async function unlink() {
    if (!window.confirm(`Remove ${child.full_name} from your family? You will no longer see their activity or control their settings.`)) return
    setError(null)
    try {
      await run(async () => { await api.unlinkChild(child.id); onRemoved() })
    } catch (e) {
      setError(errorText(e))
    }
  }

  return (
    <Card className="space-y-5">
      {prompt}
      {msg && <SuccessState message={msg} />}
      {error && <ErrorState message={error} />}
      <div>
        <h2 className="font-black text-[var(--navy)]">{t("Sign-in details")}</h2>
        <p className="text-sm font-semibold text-[var(--text-secondary)]">{child.username ? <>{t("Username:")} <strong>@{child.username}</strong></> : <>{t("Email:")} <strong>{child.email}</strong></>}</p>
      </div>
      {child.consent_method === "parent_created" ? (
        <form method="post" ref={formRef} onSubmit={resetPassword} className="space-y-3">
          <h2 className="font-black text-[var(--navy)]">{t("Set a new password")}</h2>
          <Field label="New password" name="new_password" type="password" autoComplete="new-password" required minLength={10} />
          <SubmitButton busy={busy}>{t("Change password")}</SubmitButton>
        </form>
      ) : (
        <div className="space-y-3">
          <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("Your teenager manages their own password (they can use Forgot password).")}</p>
          <button type="button" onClick={unlink} className="btn-secondary inline-flex items-center gap-2 px-5 text-[var(--error)]"><Unlink className="h-5 w-5" /> {t("Remove from my family")}</button>
        </div>
      )}
      <div className="space-y-2 border-t border-[var(--border)] pt-4">
        <h2 className="font-black text-[var(--navy)]">Delete {child.full_name}&apos;s account</h2>
        <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("Removes their sign-in, chats, practice and results for good.")}</p>
        <button type="button" onClick={() => setDeleting(true)} className="btn-secondary min-h-0 px-4 py-2 text-sm text-[var(--error)]">{t("Delete account")}</button>
      </div>
      {deleting && <DeleteAccountDialog title={t("Delete {name}’s account", { name: child.full_name })} explain={[t("{name} is signed out and can no longer sign in.", { name: child.full_name }), "Their AI chats, practice, quiz results and reports are deleted.", "Payment records are kept without their name.", "This cannot be undone."]}
        onClose={() => setDeleting(false)} onDelete={async (pw) => { await api.deleteChildAccount(child.id, pw); onRemoved() }} />}
    </Card>
  )
}

/** Landing page for the guardian-consent link emailed to parents of 13–17-year-olds. */
export function FamilyInviteScreen() {
  const t = useT()
  const params = useSearchParams()
  const router = useRouter()
  const token = params?.get("token") ?? null
  const { user, loading, can } = useAuth()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(token ? null : "This link is missing its code. Please open the link from the email again.")
  const [done, setDone] = useState<Child | null>(null)
  const here = token ? `/family-invite?token=${encodeURIComponent(token)}` : "/family-invite"

  async function accept() {
    if (!token) return
    setBusy(true)
    setError(null)
    try {
      setDone(await api.acceptInvite(token))
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  if (loading) return <LoadingState />
  return (
    <Card className="mx-auto max-w-lg space-y-4">
      <h1 className="flex items-center gap-2 text-2xl font-black text-[var(--navy)]"><Users className="h-7 w-7 text-[var(--orange)]" /> {t("Approve your child's account")}</h1>
      {done ? (
        <>
          <SuccessState message={`Thank you. ${done.full_name}'s account is approved and linked to your family.`} />
          <button type="button" onClick={() => router.push("/family")} className="btn-primary w-full">{t("Set parental controls")}</button>
        </>
      ) : !user ? (
        <>
          <p className="font-semibold text-[var(--text-secondary)]">{t("A student asked you to approve their Lisan AI Tutor account. Please sign in, or create a free Parent account, using the email address this message was sent to.")}</p>
          <div className="flex flex-wrap gap-3">
            <Link href={`/signin?next=${encodeURIComponent(here)}`} className="btn-primary inline-flex items-center px-6">{t("Sign In")}</Link>
            <Link href="/signup" className="btn-secondary inline-flex items-center px-6">{t("Create Parent account")}</Link>
          </div>
          <p className="text-xs font-semibold text-[var(--text-secondary)]">{t("After creating your account, verify your email, then open the link in the email again.")}</p>
        </>
      ) : !can("family:manage") ? (
        <ErrorState message="You are signed in with a student account. Please sign out and sign in with a parent or guardian account." />
      ) : (
        <>
          <p className="font-semibold text-[var(--text-secondary)]">{t("By approving, you confirm you are this student's parent or legal guardian and allow them to use Lisan AI Tutor. You can set limits and see their AI conversations from your Family page.")}</p>
          {error && <ErrorState message={error} />}
          <button type="button" disabled={busy || !token} onClick={accept} className="btn-primary w-full">{t("I am the parent or guardian — approve")}</button>
        </>
      )}
      {!done && !user && error && <ErrorState message={error} />}
    </Card>
  )
}
