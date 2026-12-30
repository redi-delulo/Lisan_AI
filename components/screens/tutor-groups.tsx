"use client"

/** Teach page: the tutor's group lessons. Make one, see who joined, open the room, mark it done, write one report, or cancel. */
import Link from "next/link"
import { FormEvent, useCallback, useEffect, useState } from "react"
import { Loader2, Users, Video } from "lucide-react"

import { useT } from "@/components/i18n-provider"
import { Card, ErrorState, LoadingState, SuccessState } from "@/components/shell"
import { HOW } from "@/components/screens/bookings"
import { groupWhen } from "@/components/screens/groups"
import { GroupFiles } from "@/components/screens/lesson-extras"
import { GroupHomework } from "@/components/screens/homework"
import { ApiError, api, HowItWent, MyGroup, MyTutor } from "@/lib/api"
import { cn } from "@/lib/utils"

function errorText(e: unknown) {
  return e instanceof ApiError ? e.message : "Something went wrong. Please try again."
}

function money(amount: number, currency: string) {
  return `${amount.toLocaleString()} ${currency === "ETB" ? "Birr" : currency}`
}

const SEAT_PAY: Record<string, string> = { awaiting_payment: "not paid yet", paid: "paid", not_required: "free", refund_pending: "refund on its way" }

export function GroupsPanel({ me }: { me: MyTutor }) {
  const t = useT()
  const [list, setList] = useState<MyGroup[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const [making, setMaking] = useState(false)
  const [busy, setBusy] = useState(false)
  const [duration, setDuration] = useState(60)
  const full = Math.round((me.hourly_rate * duration) / 60)
  const load = useCallback(() => { api.myGroups().then(setList).catch((e) => setError(errorText(e))) }, [])
  useEffect(load, [load])
  async function create(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const f = new FormData(e.currentTarget)
    const local = String(f.get("start") || "")
    if (!local) return
    setBusy(true)
    setError(null)
    setMsg(null)
    try {
      await api.createGroup({
        start_at: new Date(local).toISOString(), duration_minutes: duration, subject: String(f.get("subject")), title: String(f.get("title") || "").trim(),
        description: String(f.get("description") || "").trim(), seats: Number(f.get("seats")), price_amount: Number(f.get("price")),
        audience: (String(f.get("audience")) as "adults" | "children"),
      })
      setMsg(t("Group lesson added. Students can join it from Find Tutors."))
      setMaking(false)
      load()
    } catch (err) {
      setError(errorText(err))
    }
    setBusy(false)
  }
  async function act(fn: () => Promise<unknown>, done: string) {
    setError(null)
    setMsg(null)
    try { await fn(); setMsg(t(done)); load() } catch (e) { setError(errorText(e)) }
  }
  const sel = "mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-2 text-sm font-semibold"
  return (
    <Card className="space-y-3" data-testid="groups-panel">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="flex items-center gap-2 text-lg font-black text-[var(--navy)]"><Users className="h-5 w-5 text-[var(--orange)]" /> {t("Group lessons")}</h2>
        {!making && <button type="button" onClick={() => setMaking(true)} className="btn-primary min-h-0 px-4 py-2 text-sm">{t("New group lesson")}</button>}
      </div>
      <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("Teach 2 to 6 students at once, at a lower price for each. You choose the time; students join until it is full. You earn 75% of each paid seat. If you cancel, everyone who paid gets a full refund.")}</p>
      {error && <ErrorState message={error} />}
      {msg && <SuccessState message={msg} />}
      {making && (
        <form method="post" onSubmit={create} className="grid gap-3 rounded-lg border border-[var(--border)] p-3 sm:grid-cols-2">
          <label className="text-sm font-bold text-[var(--navy)] sm:col-span-2">{t("Title")}
            <input name="title" required minLength={3} maxLength={100} dir="auto" placeholder={t("e.g. Grade 8 fractions practice")} className={sel} />
          </label>
          <label className="text-sm font-bold text-[var(--navy)]">{t("Day and time")}
            <input name="start" type="datetime-local" required step={900} className={sel} />
          </label>
          <label className="text-sm font-bold text-[var(--navy)]">{t("Lesson length")}
            <select value={duration} onChange={(e) => setDuration(Number(e.target.value))} className={sel}>{[30, 60, 90, 120].map((d) => <option key={d} value={d}>{t("{n} min", { n: d })}</option>)}</select>
          </label>
          <label className="text-sm font-bold text-[var(--navy)]">{t("Subject")}
            <select name="subject" className={sel}>{me.subjects.map((s) => <option key={s}>{s}</option>)}</select>
          </label>
          <label className="text-sm font-bold text-[var(--navy)]">{t("Seats")}
            <select name="seats" defaultValue={4} className={sel}>{[2, 3, 4, 5, 6].map((n) => <option key={n} value={n}>{n}</option>)}</select>
          </label>
          <label className="text-sm font-bold text-[var(--navy)]">{t("Price per student (Birr)")}
            <input name="price" type="number" min={0} max={full} required defaultValue={Math.round(full * 0.6)} className={sel} />
            <span className="mt-1 block text-xs font-semibold text-[var(--text-secondary)]">{t("At most your one-to-one price: {amount}. 0 = free.", { amount: money(full, me.currency) })}</span>
          </label>
          <label className="text-sm font-bold text-[var(--navy)]">{t("Who can join")}
            <select name="audience" className={sel}>
              <option value="adults">{t("Adults (18+)")}</option>
              {me.minors_cleared && <option value="children">{t("Students under 18 (a parent approves each seat)")}</option>}
            </select>
          </label>
          <label className="text-sm font-bold text-[var(--navy)] sm:col-span-2">{t("What you will cover (optional)")}
            <textarea name="description" maxLength={1000} rows={2} dir="auto" className="mt-1 w-full rounded-lg border border-[var(--border)] p-2 text-sm font-normal" />
          </label>
          <p className="text-xs font-semibold text-[var(--text-secondary)] sm:col-span-2">{t("Times are in your device's time zone. The time can't overlap your other lessons or time off.")}</p>
          <div className="flex gap-2 sm:col-span-2">
            <button type="submit" disabled={busy} className="btn-primary inline-flex min-h-0 items-center gap-2 px-4 py-2 text-sm">{busy && <Loader2 className="h-4 w-4 animate-spin" />} {t("Add group lesson")}</button>
            <button type="button" onClick={() => setMaking(false)} className="btn-secondary min-h-0 px-4 py-2 text-sm">{t("Cancel")}</button>
          </div>
        </form>
      )}
      {!list ? <LoadingState /> : list.length === 0 ? (
        !making && <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("No group lessons yet.")}</p>
      ) : (
        <ul className="space-y-3">
          {list.map((g) => <GroupRow key={g.id} g={g} act={act} />)}
        </ul>
      )}
    </Card>
  )
}

function GroupRow({ g, act }: { g: MyGroup; act: (fn: () => Promise<unknown>, done: string) => Promise<void> }) {
  const t = useT()
  const [writing, setWriting] = useState(false)
  const [how, setHow] = useState<HowItWent | null>(g.report?.how_it_went ?? null)
  const roomOpen = g.room_booking_id && g.status === "open" && Date.now() < new Date(g.end_at).getTime() + 30 * 60_000
  const taken = g.seats - g.seats_left
  const state = g.status === "cancelled" ? t("Cancelled") : g.status === "completed" ? t("Completed") : t("{taken} of {seats} seats taken", { taken, seats: g.seats })
  return (
    <li className="space-y-2 rounded-lg border border-[var(--border)] p-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="font-black text-[var(--navy)]" dir="auto">{g.title}</p>
          <p className="text-sm font-semibold text-[var(--text-secondary)]">{g.subject} · {groupWhen(g)} · {g.price_amount === 0 ? t("Free") : `${money(g.price_amount, g.currency)} ${t("per student")}`}</p>
        </div>
        <span className={cn("rounded-full px-2.5 py-1 text-xs font-black", g.status === "cancelled" ? "bg-gray-100 text-gray-600" : "bg-[var(--soft-blue)] text-[var(--navy)]")}>{state}</span>
      </div>
      {g.status_reason && <p className="text-sm font-semibold text-[var(--text-secondary)]">{g.status_reason}</p>}
      {g.students.length > 0 && (
        <p className="text-sm text-[var(--navy)]"><span className="font-bold">{t("Students")}:</span> {g.students.map((s) => `${s.name}${s.is_minor ? ` (${t("under 18")})` : ""}${s.status === "pending_guardian" ? ` – ${t("waiting for a parent")}` : SEAT_PAY[s.payment_status] ? ` – ${t(SEAT_PAY[s.payment_status])}` : ""}`).join(", ")}</p>
      )}
      {g.status !== "cancelled" && <GroupFiles groupId={g.id} />}
      {g.status !== "cancelled" && <GroupHomework groupId={g.id} />}
      {g.report && !writing && (
        <div className="text-sm">
          <p className="font-black text-[var(--navy)]">{t("Lesson report")}</p>
          <p dir="auto"><span className="font-bold">{t("Covered")}:</span> {g.report.covered}</p>
          {g.report.homework && <p dir="auto"><span className="font-bold">{t("Homework")}:</span> {g.report.homework}</p>}
        </div>
      )}
      {writing && (
        <form method="post" onSubmit={(e) => { e.preventDefault(); const f = new FormData(e.currentTarget); void act(() => api.groupReport(g.id, { covered: String(f.get("covered")), homework: String(f.get("homework") || ""), how_it_went: how }), "Report saved. Every student in the group sees it.").then(() => setWriting(false)) }} className="space-y-2">
          <label className="block text-sm font-bold">{t("What did you cover?")}<textarea name="covered" required minLength={3} maxLength={1000} rows={3} defaultValue={g.report?.covered} dir="auto" className="mt-1 w-full rounded-lg border border-[var(--border)] p-2 font-normal" /></label>
          <label className="block text-sm font-bold">{t("Homework (optional)")}<textarea name="homework" maxLength={1000} rows={2} defaultValue={g.report?.homework} dir="auto" className="mt-1 w-full rounded-lg border border-[var(--border)] p-2 font-normal" /></label>
          <fieldset className="flex flex-wrap gap-2 text-sm">
            <legend className="mb-1 font-bold">{t("How did it go? (optional)")}</legend>
            {(Object.keys(HOW) as HowItWent[]).map((k) => <button key={k} type="button" aria-pressed={how === k} onClick={() => setHow(how === k ? null : k)} className={cn("rounded-full border px-3 py-1 font-bold", how === k ? "border-[var(--navy)] bg-[var(--soft-blue)] text-[var(--navy)]" : "border-[var(--border)] text-[var(--text-secondary)]")}>{t(HOW[k][0])}</button>)}
          </fieldset>
          <div className="flex gap-2">
            <button type="submit" className="btn-primary min-h-0 px-4 py-2 text-sm">{t("Save report")}</button>
            <button type="button" onClick={() => setWriting(false)} className="btn-secondary min-h-0 px-4 py-2 text-sm">{t("Cancel")}</button>
          </div>
        </form>
      )}
      <div className="flex flex-wrap gap-2">
        {roomOpen && <Link href={`/lesson?booking=${encodeURIComponent(g.room_booking_id!)}`} className="btn-primary inline-flex min-h-0 items-center gap-1 px-3 py-1.5 text-sm"><Video className="h-4 w-4" /> {t("Open the lesson room")}</Link>}
        {g.can_complete && <button type="button" onClick={() => void act(() => api.completeGroup(g.id), "Marked as completed.")} className="btn-primary min-h-0 px-3 py-1.5 text-sm">{t("Mark as completed")}</button>}
        {g.can_report && !writing && <button type="button" onClick={() => setWriting(true)} className="btn-secondary min-h-0 px-3 py-1.5 text-sm">{t(g.report ? "Change the report" : "Write a lesson report")}</button>}
        {g.can_cancel && <button type="button" onClick={() => { const r = window.prompt(t("Cancel this group lesson? Everyone who paid gets a full refund. Tell the students why (optional).")); if (r !== null) void act(() => api.cancelGroup(g.id, r), "Group lesson cancelled. The students were told.") }} className="btn-secondary min-h-0 px-3 py-1.5 text-sm text-[var(--error)]">{t("Cancel group lesson")}</button>}
      </div>
    </li>
  )
}
