"use client"

/** Group lessons for students (join a seat) and "Ask the tutor a question" on a tutor's page. */
import Link from "next/link"
import { useRouter } from "next/navigation"
import { FormEvent, useEffect, useState } from "react"
import { Loader2, MessageCircle, Users } from "lucide-react"

import { useAuth } from "@/components/auth-provider"
import { Card, EmptyState, ErrorState, LoadingState } from "@/components/shell"
import { useT } from "@/components/i18n-provider"
import { ApiError, api, Child, GroupCard } from "@/lib/api"
import { cn } from "@/lib/utils"

function errorText(e: unknown) {
  return e instanceof ApiError ? e.message : "Something went wrong. Please try again."
}

function money(amount: number, currency: string) {
  return `${amount.toLocaleString()} ${currency === "ETB" ? "Birr" : currency}`
}

export function groupWhen(g: { start_at: string; duration_minutes: number }) {
  const s = new Date(g.start_at)
  return `${s.toLocaleDateString(undefined, { weekday: "short", month: "short", day: "numeric" })}, ${s.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" })} · ${g.duration_minutes} min`
}

export function GroupCardView({ g, showTutor = true }: { g: GroupCard; showTutor?: boolean }) {
  const t = useT()
  const router = useRouter()
  const { user } = useAuth()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [left, setLeft] = useState(g.seats_left)
  const [mine, setMine] = useState(g.my_booking_id)
  const [place, setPlace] = useState<number | null>(g.my_waitlist_place ?? null)
  const [waiting, setWaiting] = useState(g.waiting ?? 0)
  const canBook = user?.permissions.includes("bookings:create")
  async function join() {
    setBusy(true)
    setError(null)
    try {
      const r = await api.joinGroup(g.id)
      setMine(r.booking_id)
      setLeft((n) => n - 1)
      router.push(`/bookings?created=${r.status === "pending_guardian" ? "pending_guardian" : "group"}`)
    } catch (e) {
      setError(errorText(e))
      setBusy(false)
    }
  }
  async function waitlist(join: boolean) {
    setBusy(true)
    setError(null)
    try {
      const c = join ? await api.waitForSeat(g.id) : await api.leaveWaitlist(g.id)
      setPlace(c.my_waitlist_place ?? null)
      setWaiting(c.waiting ?? 0)
    } catch (e) { setError(errorText(e)) }
    setBusy(false)
  }
  const saving = g.full_price > g.price_amount ? Math.round(100 - (g.price_amount * 100) / g.full_price) : 0
  return (
    <Card className="space-y-2" data-testid="group-card">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="flex items-center gap-1.5 font-black text-[var(--navy)]" dir="auto"><Users className="h-4 w-4 shrink-0 text-[var(--orange)]" /> {g.title}</p>
          <p className="text-sm font-semibold text-[var(--text-secondary)]">{g.subject} · {groupWhen(g)}{showTutor && <> · <Link href={`/tutors?tutor=${g.tutor_id}`} className="underline">{g.tutor_name}</Link></>}</p>
        </div>
        <p className="shrink-0 text-right font-black text-[var(--navy)]">{g.price_amount === 0 ? t("Free") : money(g.price_amount, g.currency)}
          <span className="block text-xs font-bold text-[var(--text-secondary)]">{t("per student")}{saving > 0 && ` · ${t("{n}% less than one-to-one", { n: saving })}`}</span></p>
      </div>
      {g.description && <p className="text-sm text-[var(--navy)]" dir="auto">{g.description}</p>}
      <div className="flex flex-wrap items-center gap-2 text-xs font-black">
        <span className={cn("rounded-full px-2.5 py-1", left > 0 ? "bg-[var(--success-bg)] text-[var(--green-dark)]" : "bg-gray-100 text-gray-600")}>{left > 0 ? t("{n} of {seats} seats left", { n: left, seats: g.seats }) : t("Full")}</span>
        <span className="rounded-full bg-[var(--soft-blue)] px-2.5 py-1 text-[var(--navy)]">{t(g.audience === "children" ? "For students under 18" : "For adults")}</span>
      </div>
      {error && <p className="text-sm font-bold text-[var(--error)]" role="alert">{t(error)}</p>}
      {mine ? (
        <Link href="/bookings" className="inline-flex items-center text-sm font-black text-[var(--green-dark)] underline">{t("You have a seat. See it in Lessons.")}</Link>
      ) : !user ? (
        <Link href={`/signin?next=${encodeURIComponent(showTutor ? "/tutors?view=groups" : `/tutors?tutor=${g.tutor_id}`)}`} className="text-sm font-black text-[var(--orange-text)] underline">{t("Sign in to join")}</Link>
      ) : canBook && left > 0 ? (
        <button type="button" disabled={busy} onClick={() => void join()} className="btn-primary inline-flex min-h-0 items-center gap-2 px-4 py-2 text-sm">
          {busy && <Loader2 className="h-4 w-4 animate-spin" />} {g.price_amount === 0 ? t("Join for free") : t("Join for {amount}", { amount: money(g.price_amount, g.currency) })}
        </button>
      ) : canBook && g.status === "open" ? (
        <div className="space-y-1" data-testid="waitlist">
          {place ? (
            <p className="flex flex-wrap items-center gap-2 text-sm font-black text-[var(--navy)]">{t("You are number {n} on the waiting list.", { n: place })}
              <button type="button" disabled={busy} onClick={() => void waitlist(false)} className="text-sm font-bold text-[var(--text-secondary)] underline">{t("Leave the list")}</button></p>
          ) : (
            <button type="button" disabled={busy} onClick={() => void waitlist(true)} className="btn-secondary inline-flex min-h-0 items-center gap-2 px-4 py-2 text-sm">
              {busy && <Loader2 className="h-4 w-4 animate-spin" />} {t("Join the waiting list")}</button>
          )}
          <p className="text-xs font-semibold text-[var(--text-secondary)]">{waiting > 0 ? t("{n} people waiting. If a seat frees up, the first in line gets it and we tell them.", { n: waiting }) : t("If a seat frees up, the first in line gets it and we tell them.")}</p>
        </div>
      ) : null}
      {canBook && !mine && left > 0 && g.price_amount > 0 && <p className="text-xs font-semibold text-[var(--text-secondary)]">{t(g.audience === "children" ? "Your parent approves your seat and pays in Family. Cancel at least 24 hours before for a full refund." : "You pay in Lessons to keep your seat. Cancel at least 24 hours before for a full refund.")}</p>}
    </Card>
  )
}

/** All upcoming group lessons (the "Group lessons" tab of Find Tutors). */
export function GroupList() {
  const t = useT()
  const [list, setList] = useState<GroupCard[] | null>(null)
  const [subject, setSubject] = useState("")
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    setList(null)
    const id = window.setTimeout(() => { api.groups(subject.trim() || undefined).then(setList).catch((e) => setError(errorText(e))) }, 250)
    return () => window.clearTimeout(id)
  }, [subject])
  return (
    <div className="space-y-4">
      <Card className="p-4">
        <label className="block text-sm font-bold text-[var(--navy)]">{t("Subject")}<input value={subject} onChange={(e) => setSubject(e.target.value)} placeholder={t("e.g. Mathematics, English")} className="mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-3 text-sm font-semibold sm:w-80" /></label>
        <p className="mt-2 text-sm font-semibold text-[var(--text-secondary)]">{t("Learn with 2 to 6 students at once, for a lower price. Everyone meets in one video room and sees each other by first name.")}</p>
      </Card>
      {error && <ErrorState message={error} />}
      {!list ? <LoadingState /> : list.length === 0 ? (
        <Card><EmptyState title={t("No group lessons yet")} text={t("Tutors add group lessons here. Check again soon, or book a one-to-one lesson.")} /></Card>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">{list.map((g) => <GroupCardView key={g.id} g={g} />)}</div>
      )}
    </div>
  )
}

/** A tutor's upcoming group lessons, on their page. Nothing is shown when there are none. */
export function TutorGroups({ tutorId }: { tutorId: string }) {
  const t = useT()
  const [list, setList] = useState<GroupCard[]>([])
  useEffect(() => { api.tutorGroups(tutorId).then(setList).catch(() => undefined) }, [tutorId])
  if (list.length === 0) return null
  return (
    <section className="space-y-3">
      <h2 className="flex items-center gap-2 text-xl font-black text-[var(--navy)]"><Users className="h-5 w-5 text-[var(--orange)]" /> {t("Group lessons")}</h2>
      <div className="grid gap-4 md:grid-cols-2">{list.map((g) => <GroupCardView key={g.id} g={g} showTutor={false} />)}</div>
    </section>
  )
}

/** "Ask {name} a question": starts (or continues) a conversation in Messages. Children ask a parent to write. */
export function AskTutor({ tutorId, name, teachesMinors }: { tutorId: string; name: string; teachesMinors: boolean }) {
  const t = useT()
  const router = useRouter()
  const { user } = useAuth()
  const [open, setOpen] = useState(false)
  const [text, setText] = useState("")
  const [kids, setKids] = useState<Child[]>([])
  const [about, setAbout] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const parent = user?.permissions.includes("family:manage")
  useEffect(() => { if (open && parent && teachesMinors) api.children().then(setKids).catch(() => undefined) }, [open, parent, teachesMinors])
  async function send(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const th = await api.writeToTutor(tutorId, text, about || undefined)
      router.push(`/messages?thread=${encodeURIComponent(th.id)}`)
    } catch (err) {
      setError(errorText(err))
      setBusy(false)
    }
  }
  if (!user || user.is_minor) return null  // children ask a parent to write for them
  if (!open) {
    return <button type="button" onClick={() => setOpen(true)} className="btn-secondary inline-flex min-h-0 items-center gap-1 px-3 py-1 text-sm"><MessageCircle className="h-4 w-4" /> {t("Message")}</button>
  }
  return (
    <form method="post" onSubmit={send} className="w-full space-y-2 rounded-lg border border-[var(--border)] p-3" data-testid="ask-tutor">
      <p className="text-sm font-black text-[var(--navy)]">{t("Ask {name} a question", { name })}</p>
      {kids.length > 0 && (
        <label className="block text-sm font-bold text-[var(--navy)]">{t("About")}
          <select value={about} onChange={(e) => setAbout(e.target.value)} className="ms-2 h-9 rounded-lg border border-[var(--border)] px-2 text-sm font-semibold">
            <option value="">{t("Me")}</option>{kids.map((k) => <option key={k.id} value={k.id}>{k.full_name}</option>)}
          </select>
        </label>
      )}
      <textarea required maxLength={1000} rows={3} value={text} onChange={(e) => setText(e.target.value)} dir="auto" aria-label={t("Your message")}
        placeholder={t("e.g. Do you teach Grade 9 algebra? Which times suit you?")} className="w-full rounded-lg border border-[var(--border)] p-2 text-sm" />
      <p className="text-xs font-semibold text-[var(--text-secondary)]">{t("Keep it on Lisan: links, phone numbers and email addresses can't be sent. Book and pay only through Lisan.")}</p>
      {error && <p className="text-sm font-bold text-[var(--error)]" role="alert">{t(error)}</p>}
      <div className="flex gap-2">
        <button type="submit" disabled={busy || !text.trim()} className="btn-primary inline-flex min-h-0 items-center gap-2 px-4 py-2 text-sm">{busy && <Loader2 className="h-4 w-4 animate-spin" />} {t("Send")}</button>
        <button type="button" onClick={() => setOpen(false)} className="btn-secondary min-h-0 px-4 py-2 text-sm">{t("Cancel")}</button>
      </div>
    </form>
  )
}
