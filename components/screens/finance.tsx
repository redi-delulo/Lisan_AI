"use client"

/** Finance (finance:read / finance:manage): totals, refunds to send, payouts to send, all payments. */
import { useCallback, useEffect, useState } from "react"
import { Eye } from "lucide-react"

import { useAuth } from "@/components/auth-provider"
import { Card, EmptyState, ErrorState, LoadingState, SuccessState } from "@/components/shell"
import { birr } from "@/components/screens/earnings"
import { api, ApiError, FinancePayment, FinanceSummary, Payout } from "@/lib/api"
import { cn } from "@/lib/utils"

function errorText(e: unknown) {
  if (e instanceof ApiError) return e.mfaSetupRequired ? "Turn on 2-step verification on your Profile page to do this." : e.message
  return "Something went wrong."
}

export function FinanceScreen() {
  const { can } = useAuth()
  const [tab, setTab] = useState<"refunds" | "payouts" | "payments">("payouts")
  const [summary, setSummary] = useState<FinanceSummary | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const [tick, setTick] = useState(0)
  useEffect(() => { api.financeSummary().then(setSummary).catch((e) => setError(errorText(e))) }, [tick])
  if (!can("finance:read")) return <EmptyState title="Not available" text="This page is for the finance team." />

  async function act(fn: () => Promise<unknown>, done: string) {
    setError(null)
    setMsg(null)
    try { await fn(); setMsg(done); setTick((t) => t + 1) } catch (e) { setError(errorText(e)) }
  }

  return (
    <div className="space-y-5">
      <h1 className="text-3xl font-black text-[var(--navy)]">Finance</h1>
      {error && <ErrorState message={error} />}
      {msg && <SuccessState message={msg} />}
      {!summary ? <LoadingState /> : (
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          {[["Received", summary.gross_received_cents], ["Lisan fees (kept)", summary.platform_fees_cents], ["Tutors' share", summary.tutor_share_cents], ["Paid to tutors", summary.payouts_paid_cents],
            ["Payouts to send", summary.payouts_requested_cents], ["Refunds to send", summary.refunds_pending_cents], ["Refunded", summary.refunded_cents]].map(([l, v]) => (
            <Card key={String(l)} className="p-4"><p className="text-xl font-black text-[var(--navy)]">{birr(Number(v))}</p><p className="text-xs font-bold text-[var(--text-secondary)]">{l}</p></Card>
          ))}
        </div>
      )}
      <div className="flex flex-wrap gap-2" role="tablist">
        {([["payouts", `Payouts to send (${summary?.payouts_waiting ?? 0})`], ["refunds", `Refunds to send (${summary?.refunds_waiting ?? 0})`], ["payments", "All payments"]] as const).map(([k, l]) => (
          <button key={k} type="button" role="tab" aria-selected={tab === k} onClick={() => setTab(k)} className={cn("rounded-xl px-4 py-2 text-sm font-bold", tab === k ? "bg-[var(--navy)] text-white" : "border border-[var(--border)] bg-white text-[var(--navy)]")}>{l}</button>
        ))}
      </div>
      {tab === "payouts" && <Payouts key={tick} act={act} manage={can("finance:manage")} />}
      {tab === "refunds" && <Payments key={`r${tick}`} status="refund_pending" act={act} manage={can("finance:manage")} />}
      {tab === "payments" && <Payments key={`p${tick}`} act={act} manage={false} />}
    </div>
  )
}

type Act = (fn: () => Promise<unknown>, done: string) => Promise<void>

function Payouts({ act, manage }: { act: Act; manage: boolean }) {
  const [list, setList] = useState<Payout[] | null>(null)
  const [shown, setShown] = useState<Record<string, string>>({})
  const load = useCallback(() => { api.financePayouts("requested").then(setList).catch(() => setList([])) }, [])
  useEffect(load, [load])
  if (!list) return <LoadingState />
  if (list.length === 0) return <Card><EmptyState title="No payouts waiting" text="Tutor payout requests appear here." /></Card>
  return (
    <div className="space-y-3">
      <Card className="text-sm font-semibold text-[var(--text-secondary)]">Send the money from the company account or Chapa transfers, then record the bank or Telebirr reference here. Revealing an account number is recorded in the audit log.</Card>
      {list.map((p) => (
        <Card key={p.id} className="space-y-2 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="font-black text-[var(--navy)]">{p.tutor_name} · {birr(p.amount_cents)}</p>
            <span className="text-xs font-bold text-[var(--text-secondary)]">{new Date(p.created_at).toLocaleString()}</span>
          </div>
          <p className="text-sm font-semibold text-[var(--navy)]">{p.method === "telebirr" ? "Telebirr" : p.bank_name} · {p.account_name} · {shown[p.id] ?? `•••• ${p.account_last4}`}</p>
          {manage && (
            <div className="flex flex-wrap gap-2">
              {!shown[p.id] && <button type="button" onClick={() => void api.revealPayoutAccount(p.id).then((a) => setShown({ ...shown, [p.id]: a.account_number })).catch(() => undefined)} className="btn-secondary inline-flex min-h-0 items-center gap-1 px-3 py-1.5 text-sm"><Eye className="h-4 w-4" /> Show full number</button>}
              <button type="button" onClick={() => { const r = window.prompt("Transfer reference (from the bank or Telebirr receipt)"); if (r && r.trim().length >= 3) void act(() => api.markPayoutPaid(p.id, r.trim()), "Payout recorded as sent. The tutor was emailed.") }} className="btn-primary min-h-0 px-3 py-1.5 text-sm">Mark as sent</button>
              <button type="button" onClick={() => { const n = window.prompt("Why can't this payout be sent? (shown to the tutor)"); if (n && n.trim().length >= 3) void act(() => api.rejectPayout(p.id, n.trim()), "Payout rejected. The amount is back in the tutor's balance.") }} className="btn-secondary min-h-0 px-3 py-1.5 text-sm text-[var(--error)]">Reject</button>
            </div>
          )}
        </Card>
      ))}
    </div>
  )
}

function Payments({ status, act, manage }: { status?: string; act: Act; manage: boolean }) {
  const [list, setList] = useState<FinancePayment[] | null>(null)
  useEffect(() => { api.financePayments(status).then(setList).catch(() => setList([])) }, [status])
  if (!list) return <LoadingState />
  if (list.length === 0) return <Card><EmptyState title="Nothing here" text={status ? "No refunds waiting." : "No payments yet."} /></Card>
  return (
    <div className="space-y-3">
      {status === "refund_pending" && <Card className="text-sm font-semibold text-[var(--text-secondary)]">Refund the payment in the Chapa dashboard (search by the Chapa reference), then record the refund reference here.</Card>}
      {list.map((p) => (
        <Card key={p.id} className="space-y-1 p-4 text-sm">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="font-black text-[var(--navy)]">{birr(p.amount_cents)} · {p.payer_name} → {p.tutor_name}</p>
            <span className="rounded-full bg-[var(--soft-blue)] px-2.5 py-1 text-xs font-bold text-[var(--navy)]">{p.status.replace("_", " ")}</span>
          </div>
          <p className="font-semibold text-[var(--text-secondary)]">{p.subject} lesson {new Date(p.lesson_at).toLocaleString()} · fee {birr(p.platform_fee_cents)} · tutor {birr(p.tutor_amount_cents)}{p.provider_reference && ` · Chapa ref ${p.provider_reference}`}</p>
          {p.refund_reason && <p className="font-semibold text-[var(--orange-dark)]">Refund: {p.refund_reason}{p.refund_reference && ` · ref ${p.refund_reference}`}</p>}
          {p.failure_reason && <p className="font-semibold text-[var(--error)]">{p.failure_reason}</p>}
          {manage && p.status === "refund_pending" && <button type="button" onClick={() => { const r = window.prompt("Refund reference from Chapa"); if (r && r.trim().length >= 3) void act(() => api.markRefunded(p.id, r.trim()), "Refund recorded. The payer was emailed.") }} className="btn-primary mt-1 min-h-0 px-3 py-1.5 text-sm">Record refund</button>}
        </Card>
      ))}
    </div>
  )
}
