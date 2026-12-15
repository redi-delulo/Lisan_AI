"use client"

/** Profile card for 2-step verification (authenticator app codes). */
import { FormEvent, useState } from "react"
import { ShieldCheck } from "lucide-react"

import { useAuth } from "@/components/auth-provider"
import { useT } from "@/components/i18n-provider"
import { Field, SubmitButton } from "@/components/screens/auth"
import { Card, ErrorState, SuccessState } from "@/components/shell"
import { api, ApiError } from "@/lib/api"

const STAFF_ROLES = ["support_agent", "finance_admin", "school_admin", "platform_admin", "super_admin"]

export function SecurityCard() {
  const { user, refresh } = useAuth()
  const t = useT()
  const [setup, setSetup] = useState<{ secret: string; qr_svg_data_uri: string } | null>(null)
  const [codes, setCodes] = useState<string[] | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  if (!user) return null
  const staff = user.roles.some((r) => STAFF_ROLES.includes(r))

  async function start() {
    setError(null)
    try {
      setSetup(await api.mfaSetup())
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not start setup.")
    }
  }

  async function enable(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const res = await api.mfaEnable(String(new FormData(event.currentTarget).get("code")))
      setCodes(res.recovery_codes)
      setSetup(null)
      await refresh()
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not turn on 2-step verification.")
    } finally {
      setBusy(false)
    }
  }

  async function disable(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setBusy(true)
    setError(null)
    try {
      await api.mfaDisable(String(form.get("password")), String(form.get("code")))
      setMsg("2-step verification is off.")
      await refresh()
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not turn it off.")
    } finally {
      setBusy(false)
    }
  }

  return (
    <Card className="space-y-4">
      <h2 className="flex items-center gap-2 text-lg font-black text-[var(--navy)]"><ShieldCheck className="h-5 w-5 text-[var(--green)]" /> {t("2-step verification")}</h2>
      {error && <ErrorState message={error} />}
      {msg && <SuccessState message={msg} />}
      {codes && (
        <div className="rounded-xl border border-green-200 bg-[var(--success-bg)] p-4">
          <p className="font-black text-[var(--green-dark)]">{t("2-step verification is on. Save these recovery codes now.")}</p>
          <p className="text-sm font-semibold text-[var(--navy)]">{t("Each code works once if you lose your phone. They will not be shown again.")}</p>
          <ul className="mt-2 grid grid-cols-2 gap-1 font-mono text-sm font-bold text-[var(--navy)]">{codes.map((c) => <li key={c}>{c}</li>)}</ul>
        </div>
      )}
      {user.mfa_enabled && !codes && (
        staff ? (
          <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("On. Staff accounts must keep 2-step verification on.")}</p>
        ) : (
          <form method="post" onSubmit={disable} className="space-y-3">
            <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("On. To turn it off, enter your password and a current code.")}</p>
            <Field label="Password" name="password" type="password" autoComplete="current-password" required />
            <Field label="Code from your app" name="code" inputMode="numeric" autoComplete="one-time-code" required minLength={6} maxLength={6} />
            <SubmitButton busy={busy}>{t("Turn off")}</SubmitButton>
          </form>
        )
      )}
      {!user.mfa_enabled && !setup && (
        <>
          <p className="text-sm font-semibold text-[var(--text-secondary)]">
            {staff ? t("Required for admin tools.") : t("Recommended for parents.")} {t("Sign-in will also ask for a code from an authenticator app (Google Authenticator, Microsoft Authenticator, Authy…).")}
          </p>
          <button type="button" onClick={start} className="btn-primary w-full">{t("Turn on 2-step verification")}</button>
        </>
      )}
      {setup && (
        <form method="post" onSubmit={enable} className="space-y-3">
          <p className="text-sm font-semibold text-[var(--navy)]">{t("1. Scan this QR code with your authenticator app.")}</p>
          <img src={setup.qr_svg_data_uri} alt={t("QR code for your authenticator app")} className="mx-auto h-48 w-48 rounded-xl border border-[var(--border)] bg-white p-2" />
          <p className="break-all text-center text-xs font-semibold text-[var(--text-secondary)]">{t("Can't scan? Enter this key:")} <span className="font-mono font-bold text-[var(--navy)]">{setup.secret}</span></p>
          <p className="text-sm font-semibold text-[var(--navy)]">{t("2. Enter the 6-digit code the app shows.")}</p>
          <Field label="Code" name="code" inputMode="numeric" autoComplete="one-time-code" required minLength={6} maxLength={6} />
          <SubmitButton busy={busy}>{t("Turn on")}</SubmitButton>
        </form>
      )}
    </Card>
  )
}
