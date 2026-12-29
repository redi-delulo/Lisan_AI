"use client"

/** "Have a discount code?" next to a Pay button. The server checks the code again at checkout. */
import { FormEvent, useEffect, useState } from "react"
import { CreditCard, Gift, Loader2, Tag, X } from "lucide-react"

import { useT } from "@/components/i18n-provider"
import { ApiError, api, PaymentInfo } from "@/lib/api"

export type Purpose = "lesson" | "package" | "membership"

function errorText(e: unknown) {
  return e instanceof ApiError ? e.message : "Something went wrong. Please try again."
}

/** Whole Birr off, as the server works it out. */
export function priceAfter(amount: number, percent: number) {
  return amount - Math.floor((amount * percent) / 100)
}

export function moneyText(amount: number, currency: string) {
  return `${amount.toLocaleString()} ${currency === "ETB" ? "Birr" : currency}`
}

export function DiscountField({ purpose, onChange }: { purpose: Purpose; onChange: (code: { code: string; percent: number } | null) => void }) {
  const t = useT()
  const [open, setOpen] = useState(false)
  const [text, setText] = useState("")
  const [applied, setApplied] = useState<{ code: string; percent: number } | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  async function apply(e: FormEvent) {
    e.preventDefault()
    e.stopPropagation()
    if (!text.trim()) return
    setBusy(true)
    setError(null)
    try {
      const c = await api.checkCode(text.trim(), purpose)
      setApplied(c)
      onChange(c)
    } catch (err) {
      setError(errorText(err))
    }
    setBusy(false)
  }
  if (applied) {
    return (
      <p className="inline-flex flex-wrap items-center gap-2 text-sm font-black text-[var(--green-dark)]" data-testid="discount-applied">
        <Tag className="h-4 w-4" /> {t("{code}: {n}% off", { code: applied.code, n: applied.percent })}
        <button type="button" onClick={() => { setApplied(null); setText(""); onChange(null) }} aria-label={t("Remove the discount code")}
          className="grid h-6 w-6 place-items-center rounded-full text-[var(--text-secondary)] hover:bg-gray-100"><X className="h-4 w-4" /></button>
      </p>
    )
  }
  if (!open) {
    return <button type="button" onClick={() => setOpen(true)} className="text-sm font-black text-[var(--orange-text)] underline">{t("Have a discount code?")}</button>
  }
  return (
    <div className="space-y-1">
      <div className="flex flex-wrap gap-2">
        <input value={text} onChange={(e) => setText(e.target.value.toUpperCase())} maxLength={24} aria-label={t("Discount code")} placeholder={t("Discount code")}
          onKeyDown={(e) => { if (e.key === "Enter") void apply(e) }}
          className="h-9 w-44 rounded-lg border border-[var(--border)] px-2 text-sm font-bold uppercase tracking-wide" autoComplete="off" />
        <button type="button" disabled={busy || !text.trim()} onClick={(e) => void apply(e)} className="btn-secondary inline-flex min-h-0 items-center gap-1 px-3 py-1.5 text-sm">
          {busy && <Loader2 className="h-4 w-4 animate-spin" />} {t("Apply")}
        </button>
      </div>
      {error && <p className="text-sm font-bold text-[var(--error)]" role="alert">{t(error)}</p>}
    </div>
  )
}

/** A Pay button with a discount code field. `pay` starts the checkout with the code; the page then goes to Chapa. `note` is already translated. */
export function PayWithCode({ amount, currency, purpose, pay, note }: { amount: number; currency: string; purpose: Purpose; pay: (code?: string, gift?: string) => Promise<PaymentInfo>; note?: string }) {
  const t = useT()
  const [code, setCode] = useState<{ code: string; percent: number } | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [gift, setGift] = useState<{ code: string; balance: number } | null>(null)
  const [useGift, setUseGift] = useState(false)
  useEffect(() => {
    if (purpose === "membership") return
    api.gifts().then((g) => {
      const best = g.mine.filter((x) => x.code && (x.balance_cents ?? 0) > 0).sort((a, b) => (b.balance_cents ?? 0) - (a.balance_cents ?? 0))[0]
      if (best?.code) { setGift({ code: best.code, balance: best.balance_cents ?? 0 }); setUseGift(true) }
    }).catch(() => undefined)
  }, [purpose])
  const afterCode = code ? priceAfter(amount, code.percent) : amount
  const fromGift = useGift && gift ? Math.min(gift.balance / 100, afterCode) : 0
  const price = Math.round((afterCode - fromGift) * 100) / 100
  async function go() {
    setBusy(true)
    setError(null)
    try {
      const p = await pay(code?.code, useGift && gift ? gift.code : undefined)
      if (p.checkout_url) window.location.assign(p.checkout_url)
      else if (p.status === "paid") window.location.assign(`/bookings?payment=${encodeURIComponent(p.id)}`)
      else setBusy(false)
    } catch (e) {
      setError(errorText(e))
      setBusy(false)
    }
  }
  return (
    <div className="space-y-1.5">
      <div className="flex flex-wrap items-center gap-3">
        <button type="button" disabled={busy} onClick={() => void go()} className="btn-primary inline-flex min-h-0 items-center gap-2 px-4 py-2 text-sm">
          {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <CreditCard className="h-4 w-4" />} {price > 0 ? t("Pay {amount}", { amount: moneyText(price, currency) }) : t("Pay with my gift")}
        </button>
        {(code || fromGift > 0) && <span className="text-sm font-semibold text-[var(--text-secondary)] line-through">{moneyText(amount, currency)}</span>}
        <DiscountField purpose={purpose} onChange={setCode} />
      </div>
      {gift && (
        <label className="flex items-center gap-2 text-sm font-bold text-[var(--navy)]" data-testid="use-gift">
          <input type="checkbox" checked={useGift} onChange={(e) => setUseGift(e.target.checked)} />
          <Gift className="h-4 w-4 text-[var(--orange)]" /> {t("Use my gift ({amount} left)", { amount: moneyText(gift.balance / 100, currency) })}
        </label>
      )}
      {note && <p className="text-xs font-semibold text-[var(--text-secondary)]">{note}</p>}
      {error && <p className="text-sm font-bold text-[var(--error)]" role="alert">{t(error)}</p>}
    </div>
  )
}
