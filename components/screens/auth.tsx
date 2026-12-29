"use client"

/** Sign up, sign in, email verification and password screens — all backed by the real API. */
import Link from "next/link"
import { useRouter, useSearchParams } from "next/navigation"
import { FormEvent, InputHTMLAttributes, ReactNode, useEffect, useRef, useState } from "react"
import { Loader2, Lock, Mail, User } from "lucide-react"

import { useAuth } from "@/components/auth-provider"
import { useI18n, useT } from "@/components/i18n-provider"
import { MfaCodeForm } from "@/components/mfa-code-form"
import { AppLogo, Card, ErrorState, SuccessState } from "@/components/shell"
import { api, ApiError, LanguageCode } from "@/lib/api"

function safeNext(value: string | null): string {
  // Only allow same-site relative paths (prevents open redirects). Browsers treat "/\\evil.com" like
  // "//evil.com", so backslashes and control characters are refused too.
  return value && /^\/(?![\/\\])[^\\\s]*$/.test(value) ? value : "/home"
}

export function ageFrom(isoDate: string): number {
  const dob = new Date(isoDate + "T00:00:00")
  const now = new Date()
  let age = now.getFullYear() - dob.getFullYear()
  if (now.getMonth() < dob.getMonth() || (now.getMonth() === dob.getMonth() && now.getDate() < dob.getDate())) age -= 1
  return age
}

function errorText(error: unknown) {
  return error instanceof ApiError ? error.message : "Something went wrong. Please try again."
}

export function AuthShell({ title, subtitle, children }: { title: string; subtitle: string; children: ReactNode }) {
  const t = useT()
  return (
    <section className="mx-auto grid min-h-[calc(100vh-3rem)] max-w-6xl items-center gap-8 lg:grid-cols-[1fr_1fr]">
      <div className="hidden rounded-[var(--radius-xl)] bg-gradient-to-br from-[var(--navy)] to-[var(--deep-navy)] p-10 text-white lg:block">
        <img src="/icons/logo-mark-192.webp" alt="" width={96} height={96} className="h-24 w-24 object-contain" />
        <p className="mt-6 text-4xl font-black leading-tight">{t("Learn Smarter.")}<br /><span className="text-[var(--orange-light)]">{t("Practice More.")}</span><br />{t("Achieve More.")}</p>
        <p className="mt-4 font-medium text-white/80">{t("AI practice for English, Arabic and Amharic, plus Ethiopian school learning for Grades 1–12.")}</p>
      </div>
      <Card className="mx-auto w-full max-w-md p-6 sm:p-8">
        <AppLogo centered />
        <div className="my-6 text-center">
          <h1 className="text-2xl font-black text-[var(--navy)]">{t(title)}</h1>
          <p className="mt-1 text-sm font-semibold text-[var(--text-secondary)]">{t(subtitle)}</p>
        </div>
        {children}
      </Card>
    </section>
  )
}

export function Field({ label, icon: Icon, hint, placeholder, ...props }: InputHTMLAttributes<HTMLInputElement> & { label: string; icon?: typeof Mail; hint?: string }) {
  const t = useT()
  return (
    <label className="block">
      <span className="mb-1.5 block text-sm font-black text-[var(--navy)]">{t(label)}</span>
      <span className="relative block">
        {Icon && <Icon className="pointer-events-none absolute start-3.5 top-1/2 h-5 w-5 -translate-y-1/2 text-[var(--text-muted)]" />}
        <input
          {...props}
          placeholder={placeholder ? t(placeholder) : undefined}
          dir={props.type === "email" || props.type === "password" || props.name === "login" ? "ltr" : undefined}
          className={`h-12 w-full rounded-xl border border-[var(--border)] bg-white ${Icon ? "ps-11" : "ps-4"} pe-4 text-base font-semibold text-[var(--navy)] shadow-sm outline-none focus:border-[var(--orange)] focus:ring-2 focus:ring-[var(--orange)]/30`}
        />
      </span>
      {hint && <span className="mt-1 block text-xs font-semibold text-[var(--text-secondary)]">{t(hint)}</span>}
    </label>
  )
}

export function SelectField({ label, name, value, onChange, options }: { label: string; name: string; value: string; onChange: (v: string) => void; options: Array<[string, string]> }) {
  const t = useT()
  return (
    <label className="block">
      <span className="mb-1.5 block text-sm font-black text-[var(--navy)]">{t(label)}</span>
      <select name={name} value={value} onChange={(e) => onChange(e.target.value)} className="h-12 w-full rounded-xl border border-[var(--border)] bg-white px-3 text-base font-semibold text-[var(--navy)] shadow-sm outline-none focus:ring-2 focus:ring-[var(--orange)]/30">
        {options.map(([v, l]) => <option key={v} value={v}>{t(l)}</option>)}
      </select>
    </label>
  )
}

export function SubmitButton({ busy, children }: { busy: boolean; children: ReactNode }) {
  const t = useT()
  // Disabled until the page is interactive: on a slow phone, pressing it earlier would make the browser send
  // the form itself (and the page would just reload) instead of our code handling it.
  const [ready, setReady] = useState(false)
  useEffect(() => setReady(true), [])
  return (
    <button type="submit" disabled={busy || !ready} className="btn-primary flex h-12 w-full items-center justify-center gap-2 text-base">
      {busy && <Loader2 className="h-5 w-5 animate-spin" />} {typeof children === "string" ? t(children) : children}
    </button>
  )
}

export function SignInScreen() {
  const t = useT()
  const router = useRouter()
  const params = useSearchParams()
  const { setUser } = useAuth()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [needsCode, setNeedsCode] = useState(false)
  const next = safeNext(params?.get("next") ?? null)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setBusy(true)
    setError(null)
    try {
      const session = await api.login(String(form.get("login")), String(form.get("password")))
      setUser(session.user)
      if (session.user.mfa_pending) {
        setNeedsCode(true)
        return
      }
      router.push(next)
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthShell title="Sign In" subtitle="Learn Smarter. Practice More. Achieve More.">
      {needsCode ? <MfaCodeForm onDone={() => router.push(next)} /> : (
      <form method="post" onSubmit={submit} className="space-y-4" noValidate={false}>
        {error && <ErrorState message={error} />}
        <Field label="Email or username" name="login" autoComplete="username" placeholder="you@example.com" icon={Mail} required minLength={3} hint="Children whose parent made their account use their username." />
        <Field label="Password" name="password" type="password" autoComplete="current-password" placeholder="Your password" icon={Lock} required />
        <div className="text-end"><Link href="/forgot-password" className="text-sm font-bold text-[var(--orange-text)]">{t("Forgot password?")}</Link></div>
        <SubmitButton busy={busy}>Sign In</SubmitButton>
      </form>
      )}
      <p className="mt-6 text-center text-sm font-semibold text-[var(--text-secondary)]">
        {t("No account yet?")} <Link href="/signup" className="font-black text-[var(--orange-text)]">{t("Create account")}</Link>
      </p>
    </AuthShell>
  )
}

export function SignUpScreen() {
  const t = useT()
  const router = useRouter()
  const { setUser } = useAuth()
  const params = useSearchParams()
  const ref = (params?.get("ref") ?? "").trim().toUpperCase().slice(0, 16)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [role, setRole] = useState("student")
  const { locale } = useI18n()
  const [nativeLang, setNativeLang] = useState<string>(locale)  // starts as the language they are browsing in
  const [targetLang, setTargetLang] = useState("en")
  const [dob, setDob] = useState("")
  const [grade, setGrade] = useState("")
  const age = dob ? ageFrom(dob) : null
  const minorStudent = role === "student" && age !== null && age < 18
  const tooYoung = role === "student" && age !== null && age < 13
  const tooYoungParent = role === "parent" && age !== null && age < 18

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
        date_of_birth: dob,
        guardian_email: minorStudent ? String(form.get("guardian_email") || "") || null : null,
        grade_level: role === "student" && grade ? Number(grade) : null,
        preferred_language: nativeLang as LanguageCode,
        learning_language: targetLang as LanguageCode,
        time_zone: Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC",
        ref: ref || null,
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
      <form method="post" onSubmit={submit} className="space-y-4">
        {ref && <p className="rounded-xl bg-[var(--success-bg)] p-3 text-sm font-bold text-[var(--green-dark)]" data-testid="invited">{t("A friend invited you. After your first paid lesson, you both get a discount on a lesson.")}</p>}
        {error && <ErrorState message={error} />}
        <Field label="Full name" name="full_name" autoComplete="name" placeholder="Your full name" icon={User} required minLength={2} maxLength={120} />
        <Field label="Email address" name="email" type="email" autoComplete="email" placeholder="you@example.com" icon={Mail} required />
        <Field label="Password" name="password" type="password" autoComplete="new-password" placeholder="At least 10 characters" icon={Lock} required minLength={10} hint="Use 10+ characters with letters and numbers." />
        <SelectField label="I am a" name="role" value={role} onChange={setRole} options={[["student", "Student"], ["parent", "Parent / Guardian"]]} />
        <Field label="Date of birth" name="date_of_birth" type="date" required value={dob} onChange={(e) => setDob(e.target.value)} max={new Date().toISOString().slice(0, 10)} hint="We use this to keep younger students safe." />
        {tooYoung && (
          <div className="rounded-xl border border-orange-200 bg-[var(--warning-bg)] p-3 text-sm font-bold text-[var(--orange-text)]">
            {t("Students under 13 need a parent to create their account. Ask your parent to sign up as a Parent and add you from their Family page.")}
          </div>
        )}
        {tooYoungParent && <div className="rounded-xl bg-[var(--warning-bg)] p-3 text-sm font-bold text-[var(--orange-text)]">{t("Parent accounts are for adults (18 or older).")}</div>}
        {minorStudent && !tooYoung && (
          <Field label="Parent or guardian's email" name="guardian_email" type="email" required icon={Mail} hint="We will ask them to approve your account. You can use the AI tutor after they approve." />
        )}
        {role === "student" && (
          <SelectField label="Grade (optional)" name="grade_level" value={grade} onChange={setGrade} options={[["", "Not in school / prefer not to say"], ...Array.from({ length: 12 }, (_, i) => [String(i + 1), t("Grade {n}", { n: i + 1 })] as [string, string])]} />
        )}
        <div className="grid gap-4 sm:grid-cols-2">
          <SelectField label="I speak" name="preferred_language" value={nativeLang} onChange={setNativeLang} options={[["am", "Amharic"], ["ar", "Arabic"], ["en", "English"]]} />
          <SelectField label="I want to learn" name="learning_language" value={targetLang} onChange={setTargetLang} options={[["en", "English"], ["ar", "Arabic"], ["am", "Amharic"]]} />
        </div>
        <p className="text-xs font-semibold text-[var(--text-secondary)]">{t("Want to teach on Lisan? Create an account, then apply on the Teach page.")}</p>
        <p className="text-xs font-semibold text-[var(--text-secondary)]">{t("By creating an account you agree to our terms of use and privacy policy.")}{" "}
          <Link href="/terms" className="underline">{t("Terms of use")}</Link> · <Link href="/privacy" className="underline">{t("Privacy policy")}</Link></p>
        <SubmitButton busy={busy || tooYoung || tooYoungParent}>Create Account</SubmitButton>
      </form>
      <p className="mt-6 text-center text-sm font-semibold text-[var(--text-secondary)]">
        {t("Already have an account?")} <Link href="/signin" className="font-black text-[var(--orange-text)]">{t("Sign in")}</Link>
      </p>
    </AuthShell>
  )
}

export function VerifyEmailScreen() {
  const t = useT()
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
      setMessage(t("We sent a new link. Please check your email."))
    } catch (e) {
      setMessage(errorText(e))
    }
  }

  return (
    <AuthShell title="Verify your email" subtitle="This keeps your account safe.">
      <div className="space-y-4">
        {state === "working" && <p className="flex items-center gap-2 font-bold text-[var(--navy)]"><Loader2 className="h-5 w-5 animate-spin" /> Checking your link...</p>}
        {state === "done" && <SuccessState message={t("Your email is verified. You can now use the AI tutor.")} />}
        {state === "error" && message && <ErrorState message={message} />}
        {state === "idle" && (
          user?.email_verified ? <SuccessState message={t("Your email is already verified.")} /> : (
            <p className="font-semibold text-[var(--text-secondary)]">
              We sent a link to <strong className="text-[var(--navy)]">{user?.email ?? "your email"}</strong>. Open it to finish setting up your account.
            </p>
          )
        )}
        {state !== "working" && state !== "done" && user && !user.email_verified && (
          <>
            {state === "idle" && message && <SuccessState message={message} />}
            <button type="button" onClick={resend} className="btn-secondary w-full">{t("Send a new link")}</button>
          </>
        )}
        {user?.is_minor && user.guardian_status !== "active" && <GuardianPending />}
        <Link href="/home" className="btn-primary flex items-center justify-center">{t("Continue")}</Link>
      </div>
    </AuthShell>
  )
}

/** Shown to under-18 students whose guardian has not approved yet; lets them resend the invitation. */
export function GuardianPending() {
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setMsg(null)
    setError(null)
    try {
      setMsg((await api.sendGuardianInvite(String(new FormData(event.currentTarget).get("guardian_email")))).message)
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }
  return (
    <div className="space-y-3 rounded-xl border border-orange-200 bg-[var(--warning-bg)] p-4">
      <p className="font-black text-[var(--orange-text)]">Waiting for your parent or guardian</p>
      <p className="text-sm font-semibold text-[var(--navy)]">We emailed them a link to approve your account. You can use the AI tutor after they approve. Did they not get it? Send it again:</p>
      {msg && <SuccessState message={msg} />}
      {error && <ErrorState message={error} />}
      <form method="post" onSubmit={submit} className="flex flex-col gap-2 sm:flex-row">
        <input name="guardian_email" type="email" required placeholder="parent@example.com" aria-label="Parent or guardian's email" className="h-11 flex-1 rounded-xl border border-[var(--border)] bg-white px-3 font-semibold outline-none focus:ring-2 focus:ring-[var(--orange)]/30" />
        <button type="submit" disabled={busy} className="btn-primary min-h-0 px-4 py-2">Send</button>
      </form>
    </div>
  )
}

export function ForgotPasswordScreen() {
  const t = useT()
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
        <form method="post" onSubmit={submit} className="space-y-4">
          {error && <ErrorState message={error} />}
          <Field label="Email address" name="email" type="email" autoComplete="email" icon={Mail} required />
          <SubmitButton busy={busy}>Send reset link</SubmitButton>
        </form>
      )}
      <p className="mt-6 text-center text-sm font-semibold"><Link href="/signin" className="font-black text-[var(--orange-text)]">{t("Back to sign in")}</Link></p>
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
        <form method="post" onSubmit={submit} className="space-y-4">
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
      <form method="post" onSubmit={submit} className="space-y-4">
        {error && <ErrorState message={error} />}
        {done && <SuccessState message="Your password has been changed." />}
        <Field label="Current password" name="current" type="password" autoComplete="current-password" icon={Lock} required />
        <Field label="New password" name="password" type="password" autoComplete="new-password" icon={Lock} required minLength={10} />
        <Field label="Repeat new password" name="confirm" type="password" autoComplete="new-password" icon={Lock} required minLength={10} />
        <SubmitButton busy={busy}>Save Changes</SubmitButton>
      </form>
      <p className="mt-6 text-center text-sm font-semibold"><Link href="/profile" className="font-black text-[var(--orange-text)]">Back to profile</Link></p>
    </AuthShell>
  )
}
