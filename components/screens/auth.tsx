"use client"

/** Sign up, sign in, email verification and password screens — all backed by the real API. */
import Link from "next/link"
import { useRouter, useSearchParams } from "next/navigation"
import { FormEvent, InputHTMLAttributes, ReactNode, useEffect, useRef, useState } from "react"
import { Loader2, Lock, Mail, User } from "lucide-react"

import { useAuth } from "@/components/auth-provider"
import { AppLogo, Card, ErrorState, SuccessState } from "@/components/shell"
import { api, ApiError, LanguageCode } from "@/lib/api"

function safeNext(value: string | null): string {
  // Only allow same-site relative paths (prevents open redirects).
  return value && value.startsWith("/") && !value.startsWith("//") ? value : "/home"
}

function errorText(error: unknown) {
  return error instanceof ApiError ? error.message : "Something went wrong. Please try again."
}

export function AuthShell({ title, subtitle, children }: { title: string; subtitle: string; children: ReactNode }) {
  return (
    <section className="mx-auto grid min-h-[calc(100vh-3rem)] max-w-6xl items-center gap-8 lg:grid-cols-[1fr_1fr]">
      <div className="hidden rounded-[var(--radius-xl)] bg-gradient-to-br from-[var(--navy)] to-[var(--deep-navy)] p-10 text-white lg:block">
        <img src="/icons/favicon.png" alt="" className="h-24 w-24 object-contain" />
        <p className="mt-6 text-4xl font-black leading-tight">Learn Smarter.<br /><span className="text-[var(--orange-light)]">Practice More.</span><br />Achieve More.</p>
        <p className="mt-4 font-medium text-white/80">AI practice for English, Arabic and Amharic — with Ethiopian school learning on the way.</p>
      </div>
      <Card className="mx-auto w-full max-w-md p-6 sm:p-8">
        <AppLogo centered />
        <div className="my-6 text-center">
          <h1 className="text-2xl font-black text-[var(--navy)]">{title}</h1>
          <p className="mt-1 text-sm font-semibold text-[var(--text-secondary)]">{subtitle}</p>
        </div>
        {children}
      </Card>
    </section>
  )
}

export function Field({ label, icon: Icon, hint, ...props }: InputHTMLAttributes<HTMLInputElement> & { label: string; icon?: typeof Mail; hint?: string }) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-sm font-black text-[var(--navy)]">{label}</span>
      <span className="relative block">
        {Icon && <Icon className="pointer-events-none absolute left-3.5 top-1/2 h-5 w-5 -translate-y-1/2 text-[var(--text-muted)]" />}
        <input
          {...props}
          className={`h-12 w-full rounded-xl border border-[var(--border)] bg-white ${Icon ? "pl-11" : "pl-4"} pr-4 text-base font-semibold text-[var(--navy)] shadow-sm outline-none focus:border-[var(--orange)] focus:ring-2 focus:ring-[var(--orange)]/30`}
        />
      </span>
      {hint && <span className="mt-1 block text-xs font-semibold text-[var(--text-secondary)]">{hint}</span>}
    </label>
  )
}

export function SelectField({ label, name, value, onChange, options }: { label: string; name: string; value: string; onChange: (v: string) => void; options: Array<[string, string]> }) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-sm font-black text-[var(--navy)]">{label}</span>
      <select name={name} value={value} onChange={(e) => onChange(e.target.value)} className="h-12 w-full rounded-xl border border-[var(--border)] bg-white px-3 text-base font-semibold text-[var(--navy)] shadow-sm outline-none focus:ring-2 focus:ring-[var(--orange)]/30">
        {options.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
      </select>
    </label>
  )
}

export function SubmitButton({ busy, children }: { busy: boolean; children: ReactNode }) {
  return (
    <button type="submit" disabled={busy} className="btn-primary flex h-12 w-full items-center justify-center gap-2 text-base">
      {busy && <Loader2 className="h-5 w-5 animate-spin" />} {children}
    </button>
  )
}

export function SignInScreen() {
  const router = useRouter()
  const params = useSearchParams()
  const { setUser } = useAuth()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setBusy(true)
    setError(null)
    try {
      const session = await api.login(String(form.get("email")), String(form.get("password")))
      setUser(session.user)
      router.push(safeNext(params?.get("next") ?? null))
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthShell title="Sign In" subtitle="Learn Smarter. Practice More. Achieve More.">
      <form onSubmit={submit} className="space-y-4" noValidate={false}>
        {error && <ErrorState message={error} />}
        <Field label="Email address" name="email" type="email" autoComplete="email" placeholder="you@example.com" icon={Mail} required />
        <Field label="Password" name="password" type="password" autoComplete="current-password" placeholder="Your password" icon={Lock} required />
        <div className="text-right"><Link href="/forgot-password" className="text-sm font-bold text-[var(--orange-dark)]">Forgot password?</Link></div>
        <SubmitButton busy={busy}>Sign In</SubmitButton>
      </form>
      <p className="mt-6 text-center text-sm font-semibold text-[var(--text-secondary)]">
        No account yet? <Link href="/signup" className="font-black text-[var(--orange-dark)]">Create account</Link>
      </p>
    </AuthShell>
  )
}

export function SignUpScreen() {
  const router = useRouter()
  const { setUser } = useAuth()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [role, setRole] = useState("student")
  const [nativeLang, setNativeLang] = useState("am")
  const [targetLang, setTargetLang] = useState("en")

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setBusy(true)
    setError(null)
    try {
      const session = await api.signup({
        full_name: String(form.get("full_name")),
        email: String(form.get("email")),
        password: String(form.get("password")),
        role: role as "student" | "parent",
        preferred_language: nativeLang as LanguageCode,
        learning_language: targetLang as LanguageCode,
        time_zone: Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC",
      })
      setUser(session.user)
      router.push("/verify-email")
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthShell title="Create Account" subtitle="Free to start. No card needed.">
      <form onSubmit={submit} className="space-y-4">
        {error && <ErrorState message={error} />}
        <Field label="Full name" name="full_name" autoComplete="name" placeholder="Your full name" icon={User} required minLength={2} maxLength={120} />
        <Field label="Email address" name="email" type="email" autoComplete="email" placeholder="you@example.com" icon={Mail} required />
        <Field label="Password" name="password" type="password" autoComplete="new-password" placeholder="At least 10 characters" icon={Lock} required minLength={10} hint="Use 10+ characters with letters and numbers." />
        <SelectField label="I am a" name="role" value={role} onChange={setRole} options={[["student", "Student"], ["parent", "Parent / Guardian"]]} />
        <div className="grid gap-4 sm:grid-cols-2">
          <SelectField label="I speak" name="preferred_language" value={nativeLang} onChange={setNativeLang} options={[["am", "Amharic"], ["ar", "Arabic"], ["en", "English"]]} />
          <SelectField label="I want to learn" name="learning_language" value={targetLang} onChange={setTargetLang} options={[["en", "English"], ["ar", "Arabic"], ["am", "Amharic"]]} />
        </div>
        <p className="text-xs font-semibold text-[var(--text-secondary)]">
          Under 18? Ask your parent or guardian to create a parent account first. Teachers can apply when the tutor marketplace opens.
        </p>
        <SubmitButton busy={busy}>Create Account</SubmitButton>
      </form>
      <p className="mt-6 text-center text-sm font-semibold text-[var(--text-secondary)]">
        Already have an account? <Link href="/signin" className="font-black text-[var(--orange-dark)]">Sign in</Link>
      </p>
    </AuthShell>
  )
}

export function VerifyEmailScreen() {
  const params = useSearchParams()
  const token = params?.get("token") ?? null
  const { user, refresh } = useAuth()
  const [state, setState] = useState<"idle" | "working" | "done" | "error">(token ? "working" : "idle")
  const [message, setMessage] = useState<string | null>(null)
  const started = useRef(false)

  useEffect(() => {
    if (!token || started.current) return
    started.current = true
    api.verifyEmail(token)
      .then(async () => { setState("done"); await refresh() })
      .catch((e) => { setState("error"); setMessage(errorText(e)) })
  }, [token, refresh])

  async function resend() {
    setMessage(null)
    try {
      await api.resendVerification()
      setMessage("We sent a new link. Please check your email.")
    } catch (e) {
      setMessage(errorText(e))
    }
  }

  return (
    <AuthShell title="Verify your email" subtitle="This keeps your account safe.">
      <div className="space-y-4">
        {state === "working" && <p className="flex items-center gap-2 font-bold text-[var(--navy)]"><Loader2 className="h-5 w-5 animate-spin" /> Checking your link...</p>}
        {state === "done" && <SuccessState message="Your email is verified. You can now use the AI tutor." />}
        {state === "error" && message && <ErrorState message={message} />}
        {state === "idle" && (
          user?.email_verified ? <SuccessState message="Your email is already verified." /> : (
            <p className="font-semibold text-[var(--text-secondary)]">
              We sent a link to <strong className="text-[var(--navy)]">{user?.email ?? "your email"}</strong>. Open it to finish setting up your account.
            </p>
          )
        )}
        {state !== "working" && state !== "done" && user && !user.email_verified && (
          <>
            {state === "idle" && message && <SuccessState message={message} />}
            <button type="button" onClick={resend} className="btn-secondary w-full">Send a new link</button>
          </>
        )}
        <Link href="/home" className="btn-primary flex items-center justify-center">Continue</Link>
      </div>
    </AuthShell>
  )
}

export function ForgotPasswordScreen() {
  const [busy, setBusy] = useState(false)
  const [done, setDone] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const res = await api.forgotPassword(String(new FormData(event.currentTarget).get("email")))
      setDone(res.message)
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthShell title="Forgot Password" subtitle="We will email you a reset link.">
      {done ? <SuccessState message={done} /> : (
        <form onSubmit={submit} className="space-y-4">
          {error && <ErrorState message={error} />}
          <Field label="Email address" name="email" type="email" autoComplete="email" icon={Mail} required />
          <SubmitButton busy={busy}>Send reset link</SubmitButton>
        </form>
      )}
      <p className="mt-6 text-center text-sm font-semibold"><Link href="/signin" className="font-black text-[var(--orange-dark)]">Back to sign in</Link></p>
    </AuthShell>
  )
}

export function ResetPasswordScreen() {
  const params = useSearchParams()
  const token = params?.get("token") ?? null
  const [busy, setBusy] = useState(false)
  const [done, setDone] = useState(false)
  const [error, setError] = useState<string | null>(token ? null : "This reset link is missing its code. Please request a new link.")

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    if (form.get("password") !== form.get("confirm")) {
      setError("The two passwords do not match.")
      return
    }
    setBusy(true)
    setError(null)
    try {
      await api.resetPassword(token ?? "", String(form.get("password")))
      setDone(true)
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthShell title="Choose a new password" subtitle="You will be signed out on all devices.">
      {done ? (
        <div className="space-y-4">
          <SuccessState message="Your password has been changed." />
          <Link href="/signin" className="btn-primary flex items-center justify-center">Sign in</Link>
        </div>
      ) : (
        <form onSubmit={submit} className="space-y-4">
          {error && <ErrorState message={error} />}
          <Field label="New password" name="password" type="password" autoComplete="new-password" icon={Lock} required minLength={10} />
          <Field label="Repeat new password" name="confirm" type="password" autoComplete="new-password" icon={Lock} required minLength={10} />
          <SubmitButton busy={busy || !token}>Save new password</SubmitButton>
        </form>
      )}
    </AuthShell>
  )
}

export function ChangePasswordScreen() {
  const [busy, setBusy] = useState(false)
  const [done, setDone] = useState(false)
  const [error, setError] = useState<string | null>(null)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const formEl = event.currentTarget
    const form = new FormData(formEl)
    if (form.get("password") !== form.get("confirm")) {
      setError("The two new passwords do not match.")
      return
    }
    setBusy(true)
    setError(null)
    try {
      await api.changePassword(String(form.get("current")), String(form.get("password")))
      setDone(true)
      formEl.reset()
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthShell title="Change Password" subtitle="Other devices will be signed out.">
      <form onSubmit={submit} className="space-y-4">
        {error && <ErrorState message={error} />}
        {done && <SuccessState message="Your password has been changed." />}
        <Field label="Current password" name="current" type="password" autoComplete="current-password" icon={Lock} required />
        <Field label="New password" name="password" type="password" autoComplete="new-password" icon={Lock} required minLength={10} />
        <Field label="Repeat new password" name="confirm" type="password" autoComplete="new-password" icon={Lock} required minLength={10} />
        <SubmitButton busy={busy}>Save Changes</SubmitButton>
      </form>
      <p className="mt-6 text-center text-sm font-semibold"><Link href="/profile" className="font-black text-[var(--orange-dark)]">Back to profile</Link></p>
    </AuthShell>
  )
}
