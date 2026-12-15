"use client"

/** Second sign-in step: 6-digit authenticator code or a recovery code. Self-contained (no shell imports). */
import { FormEvent, useState } from "react"
import { Loader2, ShieldCheck } from "lucide-react"

import { useAuth } from "@/components/auth-provider"
import { api, ApiError } from "@/lib/api"

export function MfaCodeForm({ onDone }: { onDone?: () => void }) {
  const { setUser, signOut } = useAuth()
  const [code, setCode] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function submit(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const session = await api.mfaVerify(code.trim())
      setUser(session.user)
      onDone?.()
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Something went wrong. Please try again.")
    } finally {
      setBusy(false)
    }
  }

  return (
    <form method="post" onSubmit={submit} className="mx-auto max-w-sm space-y-4 rounded-[var(--radius-lg)] border border-[var(--border)] bg-white p-6 shadow-[var(--shadow-card)]">
      <p className="flex items-center gap-2 text-lg font-black text-[var(--navy)]"><ShieldCheck className="h-6 w-6 text-[var(--green)]" /> 2-step verification</p>
      <p className="text-sm font-semibold text-[var(--text-secondary)]">Open your authenticator app and enter the 6-digit code for Lisan AI Tutor. You can also use one of your recovery codes.</p>
      {error && <p role="alert" className="rounded-xl bg-red-50 p-3 text-sm font-bold text-[var(--error)]">{error}</p>}
      <input
        value={code}
        onChange={(e) => setCode(e.target.value)}
        inputMode="text"
        autoComplete="one-time-code"
        autoFocus
        required
        minLength={6}
        maxLength={20}
        placeholder="123456"
        aria-label="Verification code"
        className="h-12 w-full rounded-xl border border-[var(--border)] px-4 text-center text-xl font-black tracking-[0.3em] text-[var(--navy)] outline-none focus:ring-2 focus:ring-[var(--orange)]/30"
      />
      <button type="submit" disabled={busy} className="btn-primary flex w-full items-center justify-center gap-2">
        {busy && <Loader2 className="h-5 w-5 animate-spin" />} Verify
      </button>
      <button type="button" onClick={() => void signOut()} className="w-full text-sm font-bold text-[var(--text-secondary)] underline">Cancel and sign out</button>
    </form>
  )
}
