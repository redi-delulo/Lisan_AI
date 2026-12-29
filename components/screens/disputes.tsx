"use client"

/** Missed-lesson disputes: the tutor's "I did come" button on the lesson, and the finance panel that decides them. */
import { FormEvent, useCallback, useEffect, useState } from "react"
import { Scale } from "lucide-react"

import { Card, EmptyState, ErrorState, SuccessState } from "@/components/shell"
import { useI18n, useT } from "@/components/i18n-provider"
import { ApiError, api, Booking, Dispute } from "@/lib/api"
import { cn } from "@/lib/utils"

function errorText(e: unknown) {
  return e instanceof ApiError ? e.message : "Something went wrong. Please try again."
}

type Act = (fn: () => Promise<unknown>, done: string | ((out: unknown) => string)) => Promise<void>

/** On a lesson the student marked as missed: the tutor can dispute; everyone sees the state. */
export function DisputeTools({ b, act }: { b: Booking; act?: Act }) {
  const { locale, t } = useI18n()
  const d = b.dispute
  if (!d) return null
  if (d.status === "can_dispute") {
    if (b.role !== "tutor" || !act) return null
    return (
      <div className="space-y-1" data-testid="dispute">
        <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("The student said you didn't come. If you were there, you can dispute it until {when}.", { when: new Date(d.until ?? "").toLocaleString(locale, { dateStyle: "medium", timeStyle: "short" }) })}</p>
        <button type="button" onClick={() => {
          const note = window.prompt(t("What happened? (at least 10 characters, for our team)"))
          if (note) void act(() => api.disputeLesson(b.id, note), "Thank you. Our team checks the video-room records and decides; the refund waits until then.")
        }} className="inline-flex items-center gap-1.5 text-sm font-black text-[var(--orange-text)] underline"><Scale className="h-4 w-4" /> {t("I did come: dispute")}</button>
      </div>
    )
  }
  const text = d.status === "open" ? t("Missed lesson disputed: our team is checking.") : d.status === "refunded" ? t("Missed lesson checked: refunded.") : t("Missed lesson checked: it counts as taught.")
  return (
    <p className={cn("text-sm font-black", d.status === "open" ? "text-[var(--orange-text)]" : "text-[var(--navy)]")} data-testid="dispute">
      <Scale className="me-1 inline h-4 w-4" />{text}{d.decision_note && <span className="block font-semibold" dir="auto">“{d.decision_note}”</span>}
    </p>
  )
}

/** Finance: disputes to decide, with the room records. */
export function DisputesPanel() {
  const { locale, t } = useI18n()
  const [list, setList] = useState<Dispute[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const load = useCallback(() => { api.disputes().then(setList).catch((e) => setError(errorText(e))) }, [])
  useEffect(load, [load])
  const when = (iso: string) => new Date(iso).toLocaleString(locale, { dateStyle: "medium", timeStyle: "short" })
  async function decide(e: FormEvent<HTMLFormElement>, d: Dispute) {
    e.preventDefault()
    const f = new FormData(e.currentTarget)
    const decision = (e.nativeEvent as SubmitEvent).submitter?.getAttribute("value") as "refund" | "pay_tutor"
    setError(null)
    setMsg(null)
    try { await api.decideDispute(d.id, decision, String(f.get("note"))); setMsg(t("Decision saved. Both sides were told.")); load() } catch (x) { setError(errorText(x)) }
  }
  if (!list) return error ? <ErrorState message={error} /> : null
  const open = list.filter((d) => d.status === "open")
  return (
    <Card className="space-y-3" data-testid="disputes">
      <h2 className="flex items-center gap-2 text-lg font-black text-[var(--navy)]"><Scale className="h-5 w-5" /> {t("Missed-lesson disputes")} {open.length > 0 && <span className="rounded-full bg-[var(--warning-bg)] px-2 py-0.5 text-xs text-[var(--orange-text)]">{t("{n} to decide", { n: open.length })}</span>}</h2>
      {error && <ErrorState message={error} />}
      {msg && <SuccessState message={msg} />}
      {list.length === 0 ? <EmptyState title={t("No disputes")} text={t("When a tutor says they came to a lesson the student marked as missed, it appears here. The refund waits until you decide.")} /> : list.slice(0, 20).map((d) => (
        <div key={d.id} className="space-y-1 border-t border-[var(--border)] pt-3 text-sm first:border-0 first:pt-0">
          <p className="font-black text-[var(--navy)]">{d.subject} · {when(d.start_at)} · {d.tutor_name} / {d.student_name}</p>
          <p className="text-[var(--navy)]" dir="auto"><strong>{t("Student:")}</strong> {d.student_note}</p>
          <p className="text-[var(--navy)]" dir="auto"><strong>{t("Tutor:")}</strong> {d.tutor_note}</p>
          <p className="text-xs font-semibold text-[var(--text-secondary)]">{t("Video room:")} {d.joins.length === 0 ? t("nobody was let in") : d.joins.map((j) => `${t(j.role)} ${when(j.joined_at)}`).join(" · ")}</p>
          {d.status === "open" ? (
            <form method="post" onSubmit={(e) => void decide(e, d)} className="flex flex-wrap items-end gap-2">
              <label className="min-w-0 flex-1 text-xs font-bold text-[var(--navy)]">{t("Reason (shown to both)")}<input name="note" required minLength={3} maxLength={1000} className="mt-1 h-9 w-full rounded-lg border border-[var(--border)] px-2 text-sm" /></label>
              <button type="submit" value="refund" className="btn-secondary min-h-0 px-3 py-1.5 text-sm">{t("Refund the student")}</button>
              <button type="submit" value="pay_tutor" className="btn-primary min-h-0 px-3 py-1.5 text-sm">{t("Pay the tutor")}</button>
            </form>
          ) : <p className="text-xs font-black text-[var(--navy)]">{d.status === "refunded" ? t("Refunded") : t("Tutor paid")} · {d.decision_note}</p>}
        </div>
      ))}
    </Card>
  )
}
