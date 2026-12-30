"use client"

/** Pricing: Free, Standard, Premium, Platinum (30 days, paid with Chapa). Parents can buy for a child. */
import Link from "next/link"
import { useSearchParams } from "next/navigation"
import { useCallback, useEffect, useState } from "react"
import { Check, Crown, Loader2, Sparkles } from "lucide-react"

import { useAuth } from "@/components/auth-provider"
import { useI18n } from "@/components/i18n-provider"
import { Card, ErrorState, LoadingState, SuccessState } from "@/components/shell"
import { api, ApiError, MemberStatus, MyMembership, Plan } from "@/lib/api"
import { cn } from "@/lib/utils"
import { DiscountField, priceAfter } from "@/components/screens/discount"

function errorText(e: unknown) {
  return e instanceof ApiError ? e.message : "Something went wrong. Please try again."
}

export function PricingScreen() {
  const { user } = useAuth()
  const { locale, t } = useI18n()
  const birr = (n: number) => t("{n} Birr", { n: n.toLocaleString(locale) })
  const params = useSearchParams()
  const paymentId = params?.get("payment")
  const [plans, setPlans] = useState<Plan[] | null>(null)
  const [mine, setMine] = useState<MyMembership | null>(null)
  const [forId, setForId] = useState<string>("")
  const [busy, setBusy] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [msg, setMsg] = useState<{ text: string; ok: boolean } | null>(paymentId ? { text: "Checking your payment…", ok: true } : null)

  const loadMine = useCallback(() => { if (user) api.myMembership().then((m) => { setMine(m); setForId((f) => f || (m.can_buy_for_self ? m.me.user_id : m.children[0]?.user_id ?? "")) }).catch(() => undefined) }, [user])
  useEffect(() => { api.plans().then(setPlans).catch((e) => setError(errorText(e))) }, [])
  useEffect(loadMine, [loadMine])
  useEffect(() => {
    if (!paymentId || !user) return
    let tries = 0
    let stop = false
    const check = async () => {
      try {
        const p = await api.paymentStatus(paymentId)
        if (stop) return
        if (p.status === "paid") { setMsg({ text: t("Payment received. Your plan is active now."), ok: true }); loadMine(); return }
        if (p.status === "failed") { setMsg({ text: `${t("The payment did not go through.")} ${p.failure_reason}`, ok: false }); return }
        if (++tries < 6) window.setTimeout(() => void check(), 2500)
        else setMsg({ text: t("We haven't received confirmation yet. It can take a few minutes — refresh later."), ok: false })
      } catch (e) {
        setMsg({ text: errorText(e), ok: false })
      }
    }
    void check()
    return () => { stop = true }
  }, [paymentId, user, loadMine])

  const [code, setCode] = useState<{ code: string; percent: number } | null>(null)

  async function buy(plan: Plan) {
    setBusy(plan.key)
    setError(null)
    try {
      const p = await api.buyPlan(plan.key, forId && mine && forId !== mine.me.user_id ? forId : undefined, code?.code)
      if (p.checkout_url) window.location.assign(p.checkout_url)
    } catch (e) {
      setError(errorText(e))
      setBusy(null)
    }
  }

  if (!plans) return error ? <ErrorState message={error} /> : <LoadingState />
  const people: MemberStatus[] = mine ? [...(mine.can_buy_for_self ? [mine.me] : []), ...mine.children] : []
  const target = people.find((p) => p.user_id === forId)
  const canBuy = !!user && people.length > 0

  return (
    <div className="space-y-5">
      <header>
        <h1 className="text-3xl font-black text-[var(--navy)]">{t("Plans")}</h1>
        <p className="mt-1 font-semibold text-[var(--text-secondary)]">{t("Ethio School, exam practice and the Siltigna dictionary are free for everyone. Plans give you more AI tutor time. Each plan lasts 30 days — there is no automatic renewal.")}</p>
      </header>
      {msg && (msg.ok ? <SuccessState message={msg.text} /> : <ErrorState message={msg.text} />)}
      {error && <ErrorState message={error} />}
      {mine && (
        <Card className="flex flex-wrap items-center justify-between gap-3 p-4">
          <div>
            <p className="font-black text-[var(--navy)]">{t("Your plan: {name}", { name: t(mine.me.plan_name) })}{mine.me.ends_at && ` · ${t("until {date}", { date: new Date(mine.me.ends_at).toLocaleDateString(locale) })}`}</p>
            <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("AI used today: {used} of {limit}", { used: mine.me.ai_used_today, limit: mine.me.ai_limit_today })}</p>
          </div>
          {people.length > 1 && (
            <label className="text-sm font-bold text-[var(--navy)]">{t("Buy for")}
              <select value={forId} onChange={(e) => setForId(e.target.value)} className="ms-2 h-10 rounded-lg border border-[var(--border)] px-2 font-semibold">
                {people.map((p) => <option key={p.user_id} value={p.user_id}>{p.user_id === mine.me.user_id ? t("Me") : p.name} ({t(p.plan_name)})</option>)}
              </select>
            </label>
          )}
          {user && people.length === 0 && <p className="text-sm font-bold text-[var(--orange-text)]">{t("Ask your parent or guardian to choose a plan for you.")}</p>}
        </Card>
      )}
      {canBuy && <div data-testid="plan-discount"><DiscountField purpose="membership" onChange={setCode} /></div>}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {plans.map((p) => {
          const current = target?.plan_key === p.key
          const otherActive = target && target.plan_key !== "free" && target.plan_key !== p.key
          return (
            <Card key={p.key} className={cn("flex flex-col", p.key === "premium" && "ring-2 ring-[var(--orange)]")}>
              <div className="flex items-center justify-between">
                {p.key === "platinum" ? <Crown className="h-7 w-7 text-[var(--orange)]" /> : <Sparkles className="h-7 w-7 text-[var(--orange)]" />}
                {current && <span className="rounded-full bg-[var(--success-bg)] px-2.5 py-1 text-xs font-black text-[var(--green-dark)]">{t("Current")}</span>}
                {!current && p.key === "premium" && <span className="rounded-full bg-[var(--warning-bg)] px-2.5 py-1 text-xs font-black text-[var(--orange-text)]">{t("Popular")}</span>}
              </div>
              <h2 className="mt-3 text-xl font-black text-[var(--navy)]">{t(p.name)}</h2>
              <p className="mt-1 text-3xl font-black text-[var(--navy)]">{p.price_birr === 0 ? t("Free") : birr(p.price_birr)}{p.price_birr > 0 && <span className="text-sm font-bold text-[var(--text-secondary)]"> / {t("{n} days", { n: p.period_days })}</span>}</p>
              <p className="mt-1 text-sm font-semibold text-[var(--text-secondary)]">{t(p.description)}</p>
              <ul className="mt-3 flex-1 space-y-1.5">
                {p.features.map((f) => <li key={f} className="flex gap-2 text-sm font-semibold text-[var(--navy)]"><Check className="mt-0.5 h-4 w-4 shrink-0 text-[var(--green)]" /> {t(f)}</li>)}
              </ul>
              {p.price_birr === 0 ? (
                user ? <span className="btn-secondary mt-5 flex items-center justify-center opacity-70">{t("Included")}</span> : <Link href="/signup" className="btn-primary mt-5 flex items-center justify-center">{t("Start free")}</Link>
              ) : !user ? (
                <Link href={`/signin?next=${encodeURIComponent("/pricing")}`} className="btn-primary mt-5 flex items-center justify-center">{t("Sign in to buy")}</Link>
              ) : (
                <button type="button" disabled={!canBuy || !!otherActive || busy !== null} onClick={() => void buy(p)} className="btn-primary mt-5 inline-flex items-center justify-center gap-2">
                  {busy === p.key && <Loader2 className="h-4 w-4 animate-spin" />}
                  {current ? t("Renew (+30 days)") : otherActive ? t("Available after {name} ends", { name: t(target?.plan_name ?? "") }) : t("Pay {amount}", { amount: birr(code ? priceAfter(p.price_birr, code.percent) : p.price_birr) })}
                </button>
              )}
            </Card>
          )
        })}
      </div>
      <p className="text-xs font-semibold text-[var(--text-muted)]">{t("Secure payment with Chapa (Telebirr, bank or card). The AI limit counts tutor messages, practice sets and textbook questions, and resets every day. Tutor lessons are paid separately.")}</p>
    </div>
  )
}
