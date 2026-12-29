"use client"

/** Finance (finance:read / finance:manage): totals, refunds to send, payouts to send, all payments. */
import { useCallback, useEffect, useState } from "react"
import { Eye } from "lucide-react"

import { useAuth } from "@/components/auth-provider"
import { useT } from "@/components/i18n-provider"
import { Card, EmptyState, ErrorState, LoadingState, SuccessState } from "@/components/shell"
import { DisputesPanel } from "@/components/screens/disputes"
import { api, ApiError, DiscountCode, FinancePayment, FinanceSummary, Payout, Plan } from "@/lib/api"
import { cn } from "@/lib/utils"

function errorText(e: unknown) {
  if (e instanceof ApiError) return e.mfaSetupRequired ? "Turn on 2-step verification on your Profile page to do this." : e.message
  return "Something went wrong."
}

export function FinanceScreen() {
  const t = useT()
  const birr = (cents: number) => t("{n} Birr", { n: (cents / 100).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) })
  const { can } = useAuth()
  const [tab, setTab] = useState<"refunds" | "payouts" | "payments" | "codes" | "plans">(can("finance:read") ? "payouts" : "plans")
  const [summary, setSummary] = useState<FinanceSummary | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const [tick, setTick] = useState(0)
  const finance = can("finance:read")
  useEffect(() => { if (finance) api.financeSummary().then(setSummary).catch((e) => setError(errorText(e))) }, [tick, finance])
  if (!can("finance:read") && !can("plans:manage")) return <EmptyState title={t("Not available")} text={t("This page is for the finance team.")} />

  async function act(fn: () => Promise<unknown>, done: string) {
    setError(null)
    setMsg(null)
    try { await fn(); setMsg(done); setTick((n) => n + 1) } catch (e) { setError(errorText(e)) }
  }

  return (
    <div className="space-y-5">
      <h1 className="text-3xl font-black text-[var(--navy)]">{finance ? t("Finance") : t("Plans")}</h1>
      {error && <ErrorState message={error} />}
      {msg && <SuccessState message={msg} />}
      {!finance ? null : !summary ? <LoadingState /> : (
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          {[["Received", summary.gross_received_cents], ["Memberships", summary.membership_revenue_cents], ["Lisan fees (kept)", summary.platform_fees_cents], ["Tutors' share", summary.tutor_share_cents], ["Paid to tutors", summary.payouts_paid_cents],
            ["Payouts to send", summary.payouts_requested_cents], ["Refunds to send", summary.refunds_pending_cents], ["Refunded", summary.refunded_cents], ["Discount codes given", summary.discounts_given_cents ?? 0]].map(([l, v]) => (
            <Card key={String(l)} className="p-4"><p className="text-xl font-black text-[var(--navy)]">{birr(Number(v))}</p><p className="text-xs font-bold text-[var(--text-secondary)]">{t(String(l))}</p></Card>
          ))}
        </div>
      )}
      <div className="flex flex-wrap gap-2" role="tablist">
        {([...(finance ? [["payouts", t("Payouts to send ({n})", { n: summary?.payouts_waiting ?? 0 })], ["refunds", t("Refunds to send ({n})", { n: summary?.refunds_waiting ?? 0 })], ["payments", t("All payments")], ["codes", t("Discount codes")]] as const : []), ...(can("plans:manage") ? [["plans", t("Plans")] as const] : [])] as const).map(([k, l]) => (
          <button key={k} type="button" role="tab" aria-selected={tab === k} onClick={() => setTab(k)} className={cn("rounded-xl px-4 py-2 text-sm font-bold", tab === k ? "bg-[var(--navy)] text-white" : "border border-[var(--border)] bg-white text-[var(--navy)]")}>{l}</button>
        ))}
      </div>
      {tab === "payouts" && <Payouts key={tick} act={act} manage={can("finance:manage")} />}
      {tab === "refunds" && <DisputesPanel key={`d${tick}`} />}
      {tab === "refunds" && <Payments key={`r${tick}`} status="refund_pending" act={act} manage={can("finance:manage")} />}
      {tab === "payments" && <Payments key={`p${tick}`} act={act} manage={false} />}
      {tab === "codes" && <Codes key={`c${tick}`} act={act} manage={can("finance:manage")} />}
      {tab === "plans" && <Plans act={act} />}
    </div>
  )
}

type Act = (fn: () => Promise<unknown>, done: string) => Promise<void>

function Payouts({ act, manage }: { act: Act; manage: boolean }) {
  const t = useT()
  const birr = (cents: number) => t("{n} Birr", { n: (cents / 100).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) })
  const [list, setList] = useState<Payout[] | null>(null)
  const [shown, setShown] = useState<Record<string, string>>({})
  const load = useCallback(() => { api.financePayouts("requested").then(setList).catch(() => setList([])) }, [])
  useEffect(load, [load])
  if (!list) return <LoadingState />
  if (list.length === 0) return <Card><EmptyState title={t("No payouts waiting")} text={t("Tutor payout requests appear here.")} /></Card>
  return (
    <div className="space-y-3">
      <Card className="text-sm font-semibold text-[var(--text-secondary)]">{t("Send the money from the company account or Chapa transfers, then record the bank or Telebirr reference here. Revealing an account number is recorded in the audit log.")}</Card>
      {list.map((p) => (
        <Card key={p.id} className="space-y-2 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="font-black text-[var(--navy)]">{p.tutor_name} · {birr(p.amount_cents)}</p>
            <span className="text-xs font-bold text-[var(--text-secondary)]">{new Date(p.created_at).toLocaleString()}</span>
          </div>
          <p className="text-sm font-semibold text-[var(--navy)]">{p.method === "telebirr" ? t("Telebirr") : p.bank_name} · {p.account_name} · {shown[p.id] ?? `•••• ${p.account_last4}`}</p>
          {manage && (
            <div className="flex flex-wrap gap-2">
              {!shown[p.id] && <button type="button" onClick={() => void api.revealPayoutAccount(p.id).then((a) => setShown({ ...shown, [p.id]: a.account_number })).catch(() => undefined)} className="btn-secondary inline-flex min-h-0 items-center gap-1 px-3 py-1.5 text-sm"><Eye className="h-4 w-4" /> {t("Show full number")}</button>}
              <button type="button" onClick={() => { const r = window.prompt(t("Transfer reference (from the bank or Telebirr receipt)")); if (r && r.trim().length >= 3) void act(() => api.markPayoutPaid(p.id, r.trim()), t("Payout recorded as sent. The tutor was emailed.")) }} className="btn-primary min-h-0 px-3 py-1.5 text-sm">{t("Mark as sent")}</button>
              <button type="button" onClick={() => { const n = window.prompt(t("Why can't this payout be sent? (shown to the tutor)")); if (n && n.trim().length >= 3) void act(() => api.rejectPayout(p.id, n.trim()), t("Payout rejected. The amount is back in the tutor's balance.")) }} className="btn-secondary min-h-0 px-3 py-1.5 text-sm text-[var(--error)]">{t("Reject")}</button>
            </div>
          )}
        </Card>
      ))}
    </div>
  )
}

function Payments({ status, act, manage }: { status?: string; act: Act; manage: boolean }) {
  const t = useT()
  const birr = (cents: number) => t("{n} Birr", { n: (cents / 100).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) })
  const [list, setList] = useState<FinancePayment[] | null>(null)
  useEffect(() => { api.financePayments(status).then(setList).catch(() => setList([])) }, [status])
  if (!list) return <LoadingState />
  if (list.length === 0) return <Card><EmptyState title={t("Nothing here")} text={status ? t("No refunds waiting.") : t("No payments yet.")} /></Card>
  return (
    <div className="space-y-3">
      {status === "refund_pending" && <Card className="text-sm font-semibold text-[var(--text-secondary)]">{t("Refund the payment in the Chapa dashboard (search by the Chapa reference), then record the refund reference here.")}</Card>}
      {list.map((p) => (
        <Card key={p.id} className="space-y-1 p-4 text-sm">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="font-black text-[var(--navy)]">{birr(p.amount_cents)} · {p.payer_name} → {p.tutor_name}</p>
            <span className="rounded-full bg-[var(--soft-blue)] px-2.5 py-1 text-xs font-bold text-[var(--navy)]">{t(p.status.replace("_", " "))}</span>
          </div>
          <p className="font-semibold text-[var(--text-secondary)]">{t("{subject} lesson {date}", { subject: t(p.subject), date: new Date(p.lesson_at).toLocaleString() })} · {t("fee {amount}", { amount: birr(p.platform_fee_cents) })} · {t("tutor {amount}", { amount: birr(p.tutor_amount_cents) })}{p.provider_reference && ` · ${t("Chapa ref {ref}", { ref: p.provider_reference })}`}{p.discount_code && ` · ${t("code {code}: {amount} off", { code: p.discount_code, amount: birr(p.discount_cents) })}`}</p>
          {p.refund_reason && <p className="font-semibold text-[var(--orange-text)]">{t("Refund: {reason}", { reason: p.refund_reason })}{p.refund_reference && ` · ${t("ref {ref}", { ref: p.refund_reference })}`}</p>}
          {p.failure_reason && <p className="font-semibold text-[var(--error)]">{p.failure_reason}</p>}
          {p.disputed && <p className="font-black text-[var(--orange-text)]">{t("The tutor disputes this missed lesson: decide the dispute above first.")}</p>}
          {manage && p.status === "refund_pending" && !p.disputed && <button type="button" onClick={() => { const r = window.prompt(t("Refund reference from Chapa")); if (r && r.trim().length >= 3) void act(() => api.markRefunded(p.id, r.trim()), t("Refund recorded. The payer was emailed.")) }} className="btn-primary mt-1 min-h-0 px-3 py-1.5 text-sm">{t("Record refund")}</button>}
        </Card>
      ))}
    </div>
  )
}

const APPLIES: Record<DiscountCode["applies_to"], string> = { lessons: "Lessons and packages", membership: "Membership plans", all: "Everything" }

function Codes({ act, manage }: { act: Act; manage: boolean }) {
  const t = useT()
  const birr = (cents: number) => t("{n} Birr", { n: (cents / 100).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) })
  const [list, setList] = useState<DiscountCode[] | null>(null)
  const [applies, setApplies] = useState<DiscountCode["applies_to"]>("lessons")
  const load = useCallback(() => { api.discountCodes().then(setList).catch(() => setList([])) }, [])
  useEffect(load, [load])
  const top = applies === "membership" ? 90 : 25
  if (!list) return <LoadingState />
  return (
    <div className="space-y-3">
      <Card className="text-sm font-semibold text-[var(--text-secondary)]">{t("Each person can use a code once. For lessons Lisan pays the discount from its 25%, so lesson codes take at most 25% off and tutors still get their full share. Codes can't be deleted; switch them off instead.")}</Card>
      {manage && (
        <Card className="p-4">
          <form method="post" onSubmit={(e) => {
            e.preventDefault()
            const f = new FormData(e.currentTarget)
            const form = e.currentTarget
            const ends = String(f.get("ends") || "")
            void act(() => api.createCode({ code: String(f.get("code")).trim(), percent: Number(f.get("percent")), applies_to: applies, max_uses: f.get("max") ? Number(f.get("max")) : null,
              ends_at: ends ? new Date(`${ends}T23:59:00`).toISOString() : null, note: String(f.get("note") || "") }).then(() => { form.reset(); load() }), t("Discount code added."))
          }} className="grid gap-2 sm:grid-cols-6">
            <label className="text-xs font-bold text-[var(--navy)] sm:col-span-2">{t("Code")}<input name="code" required minLength={3} maxLength={24} pattern="[A-Za-z0-9][A-Za-z0-9-]{2,23}" placeholder={"WELCOME20"} className="mt-1 h-9 w-full rounded-lg border border-[var(--border)] px-2 text-sm font-bold uppercase" /></label>
            <label className="text-xs font-bold text-[var(--navy)]">{t("For")}
              <select value={applies} onChange={(e) => setApplies(e.target.value as DiscountCode["applies_to"])} className="mt-1 h-9 w-full rounded-lg border border-[var(--border)] px-2 text-sm">
                {(Object.keys(APPLIES) as DiscountCode["applies_to"][]).map((k) => <option key={k} value={k}>{t(APPLIES[k])}</option>)}
              </select>
            </label>
            <label className="text-xs font-bold text-[var(--navy)]">{t("Percent off")}<input name="percent" type="number" min={5} max={top} step={5} defaultValue={Math.min(20, top)} required className="mt-1 h-9 w-full rounded-lg border border-[var(--border)] px-2 text-sm" /></label>
            <label className="text-xs font-bold text-[var(--navy)]">{t("Uses in total (empty = no limit)")}<input name="max" type="number" min={1} className="mt-1 h-9 w-full rounded-lg border border-[var(--border)] px-2 text-sm" /></label>
            <label className="text-xs font-bold text-[var(--navy)]">{t("Last day (optional)")}<input name="ends" type="date" className="mt-1 h-9 w-full rounded-lg border border-[var(--border)] px-2 text-sm" /></label>
            <label className="text-xs font-bold text-[var(--navy)] sm:col-span-5">{t("Note for staff (optional)")}<input name="note" maxLength={500} className="mt-1 h-9 w-full rounded-lg border border-[var(--border)] px-2 text-sm" /></label>
            <div className="self-end"><button type="submit" className="btn-primary min-h-0 w-full px-4 py-1.5 text-sm">{t("Add code")}</button></div>
          </form>
        </Card>
      )}
      {list.length === 0 ? <Card><EmptyState title={t("No discount codes yet")} text={t("Codes you add appear here with how often they were used.")} /></Card> : list.map((c) => (
        <Card key={c.id} className="flex flex-wrap items-center justify-between gap-2 p-4 text-sm">
          <div>
            <p className="font-black text-[var(--navy)]"><span className="font-mono">{c.code}</span> · {t("{n}% off", { n: c.percent })} · {t(APPLIES[c.applies_to])}</p>
            <p className="font-semibold text-[var(--text-secondary)]">{t("Used {n} times", { n: c.uses })}{c.max_uses !== null && ` / ${c.max_uses}`} · {t("{amount} given", { amount: birr(c.discount_given_cents) })}{c.ends_at && ` · ${t("until {date}", { date: new Date(c.ends_at).toLocaleDateString() })}`}{c.note && ` · ${c.note}`}</p>
          </div>
          <div className="flex items-center gap-2">
            <span className={cn("rounded-full px-2.5 py-1 text-xs font-black", c.active ? "bg-[var(--success-bg)] text-[var(--green-dark)]" : "bg-gray-100 text-gray-600")}>{t(c.active ? "On" : "Off")}</span>
            {manage && <button type="button" onClick={() => void act(() => api.editCode(c.id, { active: !c.active }).then(load), t(c.active ? "Code switched off." : "Code switched on."))} className="btn-secondary min-h-0 px-3 py-1.5 text-sm">{t(c.active ? "Switch off" : "Switch on")}</button>}
          </div>
        </Card>
      ))}
    </div>
  )
}

function Plans({ act }: { act: Act }) {
  const t = useT()
  const [list, setList] = useState<Plan[] | null>(null)
  const load = useCallback(() => { api.adminPlans().then(setList).catch(() => setList([])) }, [])
  useEffect(load, [load])
  if (!list) return <LoadingState />
  return (
    <div className="space-y-3">
      <Card className="text-sm font-semibold text-[var(--text-secondary)]">{t("Changes apply to new purchases only. People who already paid keep the limit they bought until their 30 days end. Every change is audit-logged.")}</Card>
      {list.map((p) => (
        <Card key={p.key} className="p-4">
          <form method="post" onSubmit={(e) => {
            e.preventDefault()
            const f = new FormData(e.currentTarget)
            void act(() => api.editPlan(p.key, { name: String(f.get("name")), price_birr: Number(f.get("price")), period_days: Number(f.get("days")), ai_uses_per_day: Number(f.get("ai")),
              description: String(f.get("description") || ""), features: String(f.get("features") || "").split("\n").map((x) => x.trim()).filter(Boolean), active: f.get("active") === "on" }).then(load), t("{name} saved.", { name: String(f.get("name")) }))
          }} className="grid gap-2 sm:grid-cols-4">
            <label className="text-xs font-bold text-[var(--navy)]">{t("Name")}<input name="name" defaultValue={p.name} required className="mt-1 h-9 w-full rounded-lg border border-[var(--border)] px-2 text-sm" /></label>
            <label className="text-xs font-bold text-[var(--navy)]">{t("Price (Birr)")}<input name="price" type="number" min={0} defaultValue={p.price_birr} disabled={p.key === "free"} className="mt-1 h-9 w-full rounded-lg border border-[var(--border)] px-2 text-sm" /></label>
            <label className="text-xs font-bold text-[var(--navy)]">{t("Days")}<input name="days" type="number" min={1} max={366} defaultValue={p.period_days} className="mt-1 h-9 w-full rounded-lg border border-[var(--border)] px-2 text-sm" /></label>
            <label className="text-xs font-bold text-[var(--navy)]">{t("AI uses per day")}<input name="ai" type="number" min={0} defaultValue={p.ai_uses_per_day} className="mt-1 h-9 w-full rounded-lg border border-[var(--border)] px-2 text-sm" /></label>
            <label className="text-xs font-bold text-[var(--navy)] sm:col-span-4">{t("Short description")}<input name="description" defaultValue={p.description} maxLength={500} className="mt-1 h-9 w-full rounded-lg border border-[var(--border)] px-2 text-sm" /></label>
            <label className="text-xs font-bold text-[var(--navy)] sm:col-span-4">{t("What's included (one per line)")}<textarea name="features" defaultValue={p.features.join("\n")} rows={3} className="mt-1 w-full rounded-lg border border-[var(--border)] p-2 text-sm" /></label>
            {p.key === "free" && <input type="hidden" name="price" value={0} />}
            <label className="flex items-center gap-2 text-sm font-bold text-[var(--navy)]"><input type="checkbox" name="active" defaultChecked={p.active} disabled={p.key === "free"} className="h-4 w-4" /> {t("Offered")}</label>
            {p.key === "free" && <input type="hidden" name="active" value="on" />}
            <div className="sm:col-span-3 sm:text-end"><button type="submit" className="btn-primary min-h-0 px-4 py-1.5 text-sm">{t("Save {name}", { name: p.name })}</button></div>
          </form>
        </Card>
      ))}
    </div>
  )
}
