"use client"

/** Tutor earnings: 75 % of each paid lesson, payout account, payout requests. */
import { FormEvent, useCallback, useEffect, useState } from "react"
import { Banknote, Wallet } from "lucide-react"

import { Card, EmptyState, ErrorState, LoadingState, SuccessState } from "@/components/shell"
import { useReauth } from "@/components/screens/family"
import { api, ApiError, Earnings } from "@/lib/api"
import { cn } from "@/lib/utils"

function errorText(e: unknown) {
  return e instanceof ApiError ? e.message : "Something went wrong. Please try again."
}
export const birr = (cents: number) => `${(cents / 100).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} Birr`

export function EarningsScreen() {
  const [e, setE] = useState<Earnings | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const [editing, setEditing] = useState(false)
  const { run, prompt } = useReauth()
  const load = useCallback(() => { api.earnings().then(setE).catch((x) => setError(errorText(x))) }, [])
  useEffect(load, [load])
  if (!e) return error ? <ErrorState message={error} /> : <LoadingState />

  async function saveAccount(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const f = new FormData(event.currentTarget)
    const body = { method: String(f.get("method")) as "bank" | "telebirr", bank_name: String(f.get("bank") || ""), account_name: String(f.get("name")), account_number: String(f.get("number")) }
    setError(null)
    try {
      await run(async () => { await api.setPayoutAccount(body); setEditing(false); setMsg("Payout account saved. We emailed you about the change."); load() })
    } catch (x) {
      setError(errorText(x))
    }
  }

  async function requestPayout(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const amount = Math.round(Number(new FormData(event.currentTarget).get("amount")) * 100)
    setError(null)
    try { await api.requestPayout(amount); setMsg("Payout requested. Our finance team usually sends it within 3 working days."); load() } catch (x) { setError(errorText(x)) }
  }

  const field = "mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-3 text-sm font-semibold"
  return (
    <div className="mx-auto max-w-3xl space-y-5">
      {prompt}
      <header>
        <h1 className="flex items-center gap-2 text-3xl font-black text-[var(--navy)]"><Wallet className="h-8 w-8 text-[var(--orange)]" /> Earnings</h1>
        <p className="mt-1 font-semibold text-[var(--text-secondary)]">You earn {100 - e.platform_fee_percent}% of each paid lesson. Lisan keeps {e.platform_fee_percent}% for the platform and payment costs.</p>
      </header>
      {error && <ErrorState message={error} />}
      {msg && <SuccessState message={msg} />}
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {[["Available", e.available_cents, "text-[var(--green-dark)]"], ["After lessons finish", e.pending_cents, "text-[var(--navy)]"], ["Payout requested", e.requested_cents, "text-[var(--orange-dark)]"], ["Paid to you", e.paid_out_cents, "text-[var(--navy)]"]].map(([l, v, c]) => (
          <Card key={String(l)} className="p-4"><p className={cn("text-xl font-black", String(c))}>{birr(Number(v))}</p><p className="text-xs font-bold text-[var(--text-secondary)]">{l}</p></Card>
        ))}
      </div>

      <Card className="space-y-3">
        <h2 className="flex items-center gap-2 text-lg font-black text-[var(--navy)]"><Banknote className="h-5 w-5" /> Payout account</h2>
        {e.account && !editing ? (
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="font-semibold text-[var(--navy)]">{e.account.method === "telebirr" ? "Telebirr" : e.account.bank_name} · {e.account.account_name} · ending in {e.account.account_last4}</p>
            <button type="button" onClick={() => setEditing(true)} className="btn-secondary min-h-0 px-4 py-1.5 text-sm">Change</button>
          </div>
        ) : (
          <form onSubmit={saveAccount} className="grid gap-3 sm:grid-cols-2">
            <label className="text-sm font-bold text-[var(--navy)]">Method<select name="method" defaultValue={e.account?.method ?? "bank"} className={field}><option value="bank">Bank account</option><option value="telebirr">Telebirr</option></select></label>
            <label className="text-sm font-bold text-[var(--navy)]">Bank name (for bank accounts)<input name="bank" maxLength={100} defaultValue={e.account?.bank_name} placeholder="e.g. Commercial Bank of Ethiopia" className={field} /></label>
            <label className="text-sm font-bold text-[var(--navy)]">Name on the account<input name="name" required minLength={2} maxLength={150} defaultValue={e.account?.account_name} className={field} /></label>
            <label className="text-sm font-bold text-[var(--navy)]">Account or Telebirr number<input name="number" required minLength={6} maxLength={34} inputMode="numeric" autoComplete="off" className={field} /></label>
            <p className="text-xs font-semibold text-[var(--text-secondary)] sm:col-span-2">For your safety we ask for your password, store the number encrypted, and email you whenever it changes.</p>
            <div className="flex gap-2 sm:col-span-2">
              <button type="submit" className="btn-primary min-h-0 px-5 py-2">Save</button>
              {e.account && <button type="button" onClick={() => setEditing(false)} className="btn-secondary min-h-0 px-5 py-2">Cancel</button>}
            </div>
          </form>
        )}
      </Card>

      {e.account && (
        <Card>
          <form onSubmit={requestPayout} className="flex flex-wrap items-end gap-2">
            <label className="text-sm font-bold text-[var(--navy)]">Amount (Birr)<input name="amount" type="number" step="0.01" min={e.min_payout_cents / 100} max={e.available_cents / 100} required defaultValue={(e.available_cents / 100).toFixed(2)} className={cn(field, "w-40")} /></label>
            <button type="submit" disabled={e.available_cents < e.min_payout_cents || e.requested_cents > 0} className="btn-primary min-h-0 px-5 py-2.5">Request payout</button>
            <p className="w-full text-xs font-semibold text-[var(--text-secondary)]">{e.requested_cents > 0 ? "You have a payout request waiting." : `Smallest payout: ${birr(e.min_payout_cents)}. Money becomes available after a lesson is marked completed.`}</p>
          </form>
        </Card>
      )}

      <Card className="space-y-2">
        <h2 className="text-lg font-black text-[var(--navy)]">Paid lessons</h2>
        {e.lines.length === 0 ? <EmptyState title="No paid lessons yet" text="When a student pays for a lesson it appears here." /> : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[480px] text-left text-sm">
              <thead><tr className="text-xs text-[var(--text-secondary)]"><th className="py-1">Lesson</th><th>Status</th><th className="text-right">Paid</th><th className="text-right">Lisan {e.platform_fee_percent}%</th><th className="text-right">You</th></tr></thead>
              <tbody>
                {e.lines.map((l) => (
                  <tr key={l.booking_id} className="border-t border-[var(--border)] font-semibold text-[var(--navy)]">
                    <td className="py-2">{l.subject} · {new Date(l.start_at).toLocaleDateString()}</td><td>{l.booking_status === "accepted" ? "upcoming" : l.booking_status === "cancelled" ? "late cancel" : l.booking_status}</td>
                    <td className="text-right">{birr(l.amount_cents)}</td><td className="text-right">{birr(l.platform_fee_cents)}</td><td className="text-right font-black">{birr(l.tutor_amount_cents)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {e.payouts.length > 0 && (
        <Card className="space-y-2">
          <h2 className="text-lg font-black text-[var(--navy)]">Payouts</h2>
          {e.payouts.map((p) => (
            <p key={p.id} className="flex flex-wrap justify-between gap-2 border-t border-[var(--border)] pt-2 text-sm font-semibold text-[var(--navy)] first:border-0 first:pt-0">
              <span>{new Date(p.created_at).toLocaleDateString()} · {birr(p.amount_cents)} · ending {p.account_last4}</span>
              <span className={cn("font-black", p.status === "paid" ? "text-[var(--green-dark)]" : p.status === "rejected" ? "text-[var(--error)]" : "text-[var(--orange-dark)]")}>{p.status}{p.reference && ` · ref ${p.reference}`}{p.status === "rejected" && p.note && ` · ${p.note}`}</span>
            </p>
          ))}
        </Card>
      )}
    </div>
  )
}
