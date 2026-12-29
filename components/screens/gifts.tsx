"use client"

/** Gifts on the Profile page: claim a gift code, see gift money left, and buy a lesson gift for someone. */
import { FormEvent, useCallback, useEffect, useState } from "react"
import { useSearchParams } from "next/navigation"
import { Gift, Loader2 } from "lucide-react"

import { Card, ErrorState, SuccessState } from "@/components/shell"
import { useI18n } from "@/components/i18n-provider"
import { ApiError, api, MyGifts } from "@/lib/api"

function errorText(e: unknown) {
  return e instanceof ApiError ? e.message : "Something went wrong. Please try again."
}

const field = "mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-3 text-sm font-semibold"
const AMOUNTS = [100, 200, 400, 800, 1200, 2000]

export function GiftsCard() {
  const { locale, t } = useI18n()
  const params = useSearchParams()
  const paymentId = params?.get("payment")
  const [g, setG] = useState<MyGifts | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const [buying, setBuying] = useState(false)
  const birr = (cents: number) => t("{n} Birr", { n: (cents / 100).toLocaleString(locale) })
  const day = (iso: string | null) => (iso ? new Date(iso).toLocaleDateString(locale, { dateStyle: "medium" }) : "")
  const load = useCallback(() => { api.gifts().then(setG).catch(() => setG(null)) }, [])
  useEffect(load, [load])
  useEffect(() => {
    if (!paymentId) return
    let tries = 0
    let stop = false
    const check = async () => {
      try {
        const p = await api.paymentStatus(paymentId)
        if (stop || p.purpose !== "gift") return
        if (p.status === "paid") { setMsg(t("Gift paid. Its code is below: send it to the person, or we emailed it if you gave their email.")); load(); return }
        if (p.status === "failed") { setError(t("The payment did not go through.")); return }
        if (++tries < 6) window.setTimeout(() => void check(), 2500)
      } catch { /* not a payment of this person */ }
    }
    void check()
    return () => { stop = true }
  }, [paymentId]) // eslint-disable-line react-hooks/exhaustive-deps
  if (!g) return null

  async function claim(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const form = e.currentTarget
    setError(null)
    setMsg(null)
    try {
      const x = await api.claimGift(String(new FormData(form).get("gift_code")))
      setMsg(t("Gift added: {amount} for your lessons.", { amount: birr(x.balance_cents ?? 0) }))
      form.reset()
      load()
    } catch (x) { setError(errorText(x)) }
  }
  async function buy(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const f = new FormData(e.currentTarget)
    setBusy(true)
    setError(null)
    try {
      const p = await api.buyGift({ amount_birr: Number(f.get("amount")), recipient_name: String(f.get("name")), recipient_email: String(f.get("email") || "") || null, message: String(f.get("message") || "") })
      if (p.checkout_url) window.location.assign(p.checkout_url)
      else setBusy(false)
    } catch (x) { setError(errorText(x)); setBusy(false) }
  }
  return (
    <Card className="space-y-3" data-testid="gifts">
      <h2 className="flex items-center gap-2 text-lg font-black text-[var(--navy)]"><Gift className="h-5 w-5 text-[var(--orange)]" /> {t("Gifts")}</h2>
      {error && <ErrorState message={error} />}
      {msg && <SuccessState message={msg} />}
      {g.mine.length > 0 && (
        <div className="space-y-1">
          <p className="text-sm font-black text-[var(--navy)]">{t("Your gift money: {amount}", { amount: birr(g.balance_cents) })}</p>
          <p className="text-xs font-semibold text-[var(--text-secondary)]">{t("It pays for lessons and packages when you press Pay (for you, or for your child).")}</p>
          <ul className="space-y-1">
            {g.mine.map((x) => (
              <li key={x.id} className="flex flex-wrap justify-between gap-2 border-t border-[var(--border)] pt-1 text-sm font-semibold text-[var(--navy)]">
                <span>{x.code} · {t("{left} of {amount} left", { left: birr(x.balance_cents ?? 0), amount: birr(x.amount_cents) })}</span>
                <span className="text-xs text-[var(--text-secondary)]">{x.status === "expired" ? t("expired") : t("until {date}", { date: day(x.expires_at) })}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
      <form method="post" onSubmit={claim} className="flex flex-wrap items-end gap-2">
        <label className="text-sm font-bold text-[var(--navy)]">{t("Got a gift code?")}<input name="gift_code" required minLength={6} maxLength={24} autoComplete="off" placeholder="GIFT-…" className={`${field} w-52 uppercase`} /></label>
        <button type="submit" className="btn-secondary min-h-0 px-4 py-2 text-sm">{t("Add gift")}</button>
      </form>
      {g.bought.length > 0 && (
        <div className="space-y-1">
          <p className="text-sm font-black text-[var(--navy)]">{t("Gifts you sent")}</p>
          {g.bought.map((x) => (
            <p key={x.id} className="text-sm font-semibold text-[var(--navy)]">{x.recipient_name} · {birr(x.amount_cents)} · {x.code ?? ""} · {x.claimed ? t("claimed") : t("not claimed yet")}</p>
          ))}
        </div>
      )}
      {!buying ? <button type="button" onClick={() => setBuying(true)} className="inline-flex items-center gap-1.5 text-sm font-black text-[var(--orange-text)] underline"><Gift className="h-4 w-4" /> {t("Send a lesson gift")}</button> : (
        <form method="post" onSubmit={buy} className="grid gap-2 rounded-lg border border-[var(--border)] p-3 sm:grid-cols-2" data-testid="buy-gift">
          <label className="text-sm font-bold text-[var(--navy)]">{t("Amount")}<select name="amount" defaultValue={400} className={field}>{AMOUNTS.map((n) => <option key={n} value={n}>{t("{n} Birr", { n: n.toLocaleString(locale) })}</option>)}</select></label>
          <label className="text-sm font-bold text-[var(--navy)]">{t("Their name")}<input name="name" required minLength={2} maxLength={100} dir="auto" className={field} /></label>
          <label className="text-sm font-bold text-[var(--navy)] sm:col-span-2">{t("Their email (optional: we email them the code)")}<input name="email" type="email" maxLength={320} className={field} /></label>
          <label className="text-sm font-bold text-[var(--navy)] sm:col-span-2">{t("Message (optional)")}<input name="message" maxLength={200} dir="auto" className={field} placeholder={t("e.g. Good luck with your exams!")} /></label>
          <p className="text-xs font-semibold text-[var(--text-secondary)] sm:col-span-2">{t("The gift works for a year, for lessons and lesson packages with any tutor. Pay with Chapa (Telebirr, bank or card).")}</p>
          <div className="flex gap-2 sm:col-span-2">
            <button type="submit" disabled={busy} className="btn-primary inline-flex min-h-0 items-center gap-1 px-4 py-2 text-sm">{busy && <Loader2 className="h-4 w-4 animate-spin" />} {t("Pay for the gift")}</button>
            <button type="button" onClick={() => setBuying(false)} className="btn-secondary min-h-0 px-4 py-2 text-sm">{t("Cancel")}</button>
          </div>
        </form>
      )}
    </Card>
  )
}
