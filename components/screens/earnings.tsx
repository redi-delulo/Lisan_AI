"use client"

/** Tutor earnings: 75 % of each paid lesson, payout account, payout requests. */
import { FormEvent, useCallback, useEffect, useState } from "react"
import { BarChart3, Banknote, Download, Wallet } from "lucide-react"

import { useI18n } from "@/components/i18n-provider"
import { Card, EmptyState, ErrorState, LoadingState, SuccessState } from "@/components/shell"
import { useReauth } from "@/components/screens/family"
import { api, ApiError, EarningMonths, Earnings } from "@/lib/api"
import { cn } from "@/lib/utils"

function errorText(e: unknown) {
  return e instanceof ApiError ? e.message : "Something went wrong. Please try again."
}
export const birr = (cents: number) => `${(cents / 100).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })} Birr`

export function EarningsScreen() {
  const { locale, t } = useI18n()
  const money = (cents: number) => t("{n} Birr", { n: (cents / 100).toLocaleString(locale, { minimumFractionDigits: 2, maximumFractionDigits: 2 }) })
  const day = (iso: string) => new Date(iso).toLocaleDateString(locale)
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
      await run(async () => { await api.setPayoutAccount(body); setEditing(false); setMsg(t("Payout account saved. We emailed you about the change.")); load() })
    } catch (x) {
      setError(errorText(x))
    }
  }

  async function requestPayout(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const amount = Math.round(Number(new FormData(event.currentTarget).get("amount")) * 100)
    setError(null)
    try { await api.requestPayout(amount); setMsg(t("Payout requested. Our finance team usually sends it within 3 working days.")); load() } catch (x) { setError(errorText(x)) }
  }

  const field = "mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-3 text-sm font-semibold"
  return (
    <div className="mx-auto max-w-3xl space-y-5">
      {prompt}
      <header>
        <h1 className="flex items-center gap-2 text-3xl font-black text-[var(--navy)]"><Wallet className="h-8 w-8 text-[var(--orange)]" /> {t("Earnings")}</h1>
        <p className="mt-1 font-semibold text-[var(--text-secondary)]">{t("You earn {you}% of each paid lesson. Lisan keeps {fee}% for the platform and payment costs.", { you: 100 - e.platform_fee_percent, fee: e.platform_fee_percent })}</p>
      </header>
      {error && <ErrorState message={error} />}
      {msg && <SuccessState message={msg} />}
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {[["Available", e.available_cents, "text-[var(--green-dark)]"], ["After lessons finish", e.pending_cents, "text-[var(--navy)]"], ["Payout requested", e.requested_cents, "text-[var(--orange-text)]"], ["Paid to you", e.paid_out_cents, "text-[var(--navy)]"]].map(([l, v, c]) => (
          <Card key={String(l)} className="p-4"><p className={cn("text-xl font-black", String(c))}>{money(Number(v))}</p><p className="text-xs font-bold text-[var(--text-secondary)]">{t(String(l))}</p></Card>
        ))}
      </div>

      <Card className="space-y-3">
        <h2 className="flex items-center gap-2 text-lg font-black text-[var(--navy)]"><Banknote className="h-5 w-5" /> {t("Payout account")}</h2>
        {e.account && !editing ? (
          <div className="flex flex-wrap items-center justify-between gap-2">
            <p className="font-semibold text-[var(--navy)]">{e.account.method === "telebirr" ? t("Telebirr") : e.account.bank_name} · {e.account.account_name} · {t("ending in {n}", { n: e.account.account_last4 })}</p>
            <button type="button" onClick={() => setEditing(true)} className="btn-secondary min-h-0 px-4 py-1.5 text-sm">{t("Change")}</button>
          </div>
        ) : (
          <form method="post" onSubmit={saveAccount} className="grid gap-3 sm:grid-cols-2">
            <label className="text-sm font-bold text-[var(--navy)]">{t("Method")}<select name="method" defaultValue={e.account?.method ?? "bank"} className={field}><option value="bank">{t("Bank account")}</option><option value="telebirr">{t("Telebirr")}</option></select></label>
            <label className="text-sm font-bold text-[var(--navy)]">{t("Bank name (for bank accounts)")}<input name="bank" maxLength={100} defaultValue={e.account?.bank_name} placeholder={t("e.g. Commercial Bank of Ethiopia")} className={field} /></label>
            <label className="text-sm font-bold text-[var(--navy)]">{t("Name on the account")}<input name="name" required minLength={2} maxLength={150} defaultValue={e.account?.account_name} className={field} /></label>
            <label className="text-sm font-bold text-[var(--navy)]">{t("Account or Telebirr number")}<input name="number" required minLength={6} maxLength={34} inputMode="numeric" autoComplete="off" className={field} /></label>
            <p className="text-xs font-semibold text-[var(--text-secondary)] sm:col-span-2">{t("For your safety we ask for your password, store the number encrypted, and email you whenever it changes.")}</p>
            <div className="flex gap-2 sm:col-span-2">
              <button type="submit" className="btn-primary min-h-0 px-5 py-2">{t("Save")}</button>
              {e.account && <button type="button" onClick={() => setEditing(false)} className="btn-secondary min-h-0 px-5 py-2">{t("Cancel")}</button>}
            </div>
          </form>
        )}
      </Card>

      {e.account && (
        <Card>
          <form method="post" onSubmit={requestPayout} className="flex flex-wrap items-end gap-2">
            <label className="text-sm font-bold text-[var(--navy)]">{t("Amount (Birr)")}<input name="amount" type="number" step="0.01" min={e.min_payout_cents / 100} max={e.available_cents / 100} required defaultValue={(e.available_cents / 100).toFixed(2)} className={cn(field, "w-40")} /></label>
            <button type="submit" disabled={e.available_cents < e.min_payout_cents || e.requested_cents > 0} className="btn-primary min-h-0 px-5 py-2.5">{t("Request payout")}</button>
            <p className="w-full text-xs font-semibold text-[var(--text-secondary)]">{e.requested_cents > 0 ? t("You have a payout request waiting.") : t("Smallest payout: {amount}. Money becomes available after a lesson is marked completed.", { amount: money(e.min_payout_cents) })}</p>
          </form>
        </Card>
      )}

      <ByMonth money={money} />

      <Card className="space-y-2">
        <h2 className="text-lg font-black text-[var(--navy)]">{t("Paid lessons")}</h2>
        {e.lines.length === 0 ? <EmptyState title={t("No paid lessons yet")} text={t("When a student pays for a lesson it appears here.")} /> : (
          <div className="relative overflow-x-auto" tabIndex={0} role="region" aria-label={t("Paid lessons")}>
            <table className="w-full min-w-[480px] text-start text-sm">
              <thead><tr className="text-xs text-[var(--text-secondary)]"><th className="py-1">{t("Lesson")}</th><th>{t("Status")}</th><th className="text-end">{t("Paid")}</th><th className="text-end">{t("Lisan {n}%", { n: e.platform_fee_percent })}</th><th className="text-end">{t("You")}</th></tr></thead>
              <tbody>
                {e.lines.map((l) => (
                  <tr key={l.booking_id} className="border-t border-[var(--border)] font-semibold text-[var(--navy)]">
                    <td className="py-2">{t(l.subject)} · {day(l.start_at)}</td><td>{l.booking_status === "accepted" ? t("upcoming") : l.booking_status === "cancelled" ? t("late cancel") : t(l.booking_status)}</td>
                    <td className="text-end">{money(l.amount_cents)}</td><td className="text-end">{money(l.platform_fee_cents)}</td><td className="text-end font-black">{money(l.tutor_amount_cents)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {e.payouts.length > 0 && (
        <Card className="space-y-2">
          <h2 className="text-lg font-black text-[var(--navy)]">{t("Payouts")}</h2>
          {e.payouts.map((p) => (
            <p key={p.id} className="flex flex-wrap justify-between gap-2 border-t border-[var(--border)] pt-2 text-sm font-semibold text-[var(--navy)] first:border-0 first:pt-0">
              <span>{day(p.created_at)} · {money(p.amount_cents)} · {t("ending in {n}", { n: p.account_last4 })}</span>
              <span className={cn("font-black", p.status === "paid" ? "text-[var(--green-dark)]" : p.status === "rejected" ? "text-[var(--error)]" : "text-[var(--orange-text)]")}>{t(p.status)}{p.reference && ` · ${t("ref {ref}", { ref: p.reference })}`}{p.status === "rejected" && p.note && ` · ${p.note}`}</span>
            </p>
          ))}
        </Card>
      )}
    </div>
  )
}

/** Earnings by month: a bar for each of the last 12 months (the tutor's share of lessons taught), a table, and a yearly statement. */
function ByMonth({ money }: { money: (cents: number) => string }) {
  const { locale, t } = useI18n()
  const [m, setM] = useState<EarningMonths | null>(null)
  const [hover, setHover] = useState<number | null>(null)
  const [year, setYear] = useState<number | null>(null)
  useEffect(() => { api.earningsMonths().then((x) => { setM(x); setYear(x.years[0] ?? null) }).catch(() => setM(null)) }, [])
  if (!m) return null
  const label = (k: string, style: "short" | "long" = "short") => new Date(`${k}-01T12:00:00`).toLocaleDateString(locale, { month: style, year: style === "long" ? "numeric" : "2-digit" })
  const max = Math.max(...m.months.map((x) => x.earned_cents), 1)
  const total = m.months.reduce((a, x) => a + x.earned_cents, 0)
  const W = 640, H = 180, pad = 24, bw = (W - pad * 2) / m.months.length
  return (
    <Card className="space-y-3" data-testid="earnings-months">
      <h2 className="flex items-center gap-2 text-lg font-black text-[var(--navy)]"><BarChart3 className="h-5 w-5" /> {t("By month")}</h2>
      <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("Your share of lessons taught in the last 12 months: {amount}.", { amount: money(total) })}</p>
      {total > 0 && (
        <div className="relative">
          <svg viewBox={`0 0 ${W} ${H + 22}`} className="w-full" role="img" aria-label={t("Your share of lessons taught in the last 12 months: {amount}.", { amount: money(total) })} onMouseLeave={() => setHover(null)}>
            <line x1={pad} x2={W - pad} y1={H} y2={H} stroke="var(--border)" strokeWidth={1} />
            {m.months.map((x, i) => {
              const h = Math.round((x.earned_cents / max) * (H - 20))
              const cx = pad + i * bw
              return (
                <g key={x.month} onMouseEnter={() => setHover(i)} onFocus={() => setHover(i)} tabIndex={0} aria-label={`${label(x.month, "long")}: ${money(x.earned_cents)}`}>
                  <rect x={cx} y={0} width={bw} height={H} fill="transparent" />
                  {h > 0 && <path d={`M${cx + bw * 0.25},${H} V${H - h + 4} q0,-4 4,-4 H${cx + bw * 0.75 - 4} q4,0 4,4 V${H} Z`} fill={hover === i ? "var(--orange)" : "var(--navy)"} />}
                  <text x={cx + bw / 2} y={H + 16} textAnchor="middle" fontSize={11} fontWeight={700} fill="var(--text-secondary)">{label(x.month)}</text>
                </g>
              )
            })}
          </svg>
          {hover !== null && (
            <div className="pointer-events-none absolute top-0 rounded-lg border border-[var(--border)] bg-white px-3 py-2 text-xs font-bold text-[var(--navy)] shadow" style={{ insetInlineStart: `${Math.min(80, (hover / m.months.length) * 100)}%` }}>
              <p className="font-black">{label(m.months[hover].month, "long")}</p>
              <p>{t("{n} lessons", { n: m.months[hover].lessons })} · {money(m.months[hover].earned_cents)}</p>
            </div>
          )}
        </div>
      )}
      <div className="relative overflow-x-auto" tabIndex={0} role="region" aria-label={t("By month")}>
        <table className="w-full min-w-[520px] text-start text-sm">
          <thead><tr className="text-xs text-[var(--text-secondary)]"><th className="py-1">{t("Month")}</th><th className="text-end">{t("Lessons")}</th><th className="text-end">{t("Paid")}</th><th className="text-end">{t("Lisan fee")}</th><th className="text-end">{t("You")}</th><th className="text-end">{t("Paid to you")}</th></tr></thead>
          <tbody>
            {[...m.months].reverse().filter((x) => x.lessons || x.upcoming_cents || x.paid_out_cents).map((x) => (
              <tr key={x.month} className="border-t border-[var(--border)] font-semibold text-[var(--navy)]">
                <td className="py-2">{label(x.month, "long")}{x.upcoming_cents > 0 && <span className="block text-xs text-[var(--text-secondary)]">{t("{amount} more after upcoming lessons", { amount: money(x.upcoming_cents) })}</span>}</td>
                <td className="text-end">{x.lessons}</td><td className="text-end">{money(x.paid_cents)}</td><td className="text-end">{money(x.platform_fee_cents)}</td>
                <td className="text-end font-black">{money(x.earned_cents)}</td><td className="text-end">{money(x.paid_out_cents)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {m.years.length > 0 && year !== null && (
        <div className="flex flex-wrap items-end gap-2">
          <label className="text-sm font-bold text-[var(--navy)]">{t("Year")}<select value={year} onChange={(e) => setYear(Number(e.target.value))} className="mt-1 h-10 rounded-lg border border-[var(--border)] px-3 text-sm font-semibold">{m.years.map((y) => <option key={y} value={y}>{y}</option>)}</select></label>
          <a href={api.earningsStatementUrl(year)} download className="btn-secondary inline-flex min-h-0 items-center gap-1.5 px-4 py-2 text-sm"><Download className="h-4 w-4" /> {t("Download statement (CSV)")}</a>
          <p className="w-full text-xs font-semibold text-[var(--text-secondary)]">{t("Each lesson taught or cancelled late, and each payout, for your records or taxes. Opens in Excel or Google Sheets.")}</p>
        </div>
      )}
    </Card>
  )
}
