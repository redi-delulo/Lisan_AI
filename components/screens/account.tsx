"use client"

/** Profile (own account) and the admin portal (users, roles, audit log). */
import Link from "next/link"
import { useRouter } from "next/navigation"
import { FormEvent, useCallback, useEffect, useState } from "react"
import { Camera, CircleHelp, Gauge, KeyRound, LogOut, Search, ShieldCheck, Users } from "lucide-react"

import { ModerationPanel, OverviewPanel } from "@/components/screens/admin-console"
import { SystemPanel } from "@/components/screens/admin-system"
import { CompetitionsAdminPanel } from "@/components/screens/competitions"
import { DELETE_EXPLAIN, DeleteAccountDialog } from "@/components/delete-account"
import { useAuth } from "@/components/auth-provider"
import { Field, SelectField, SubmitButton } from "@/components/screens/auth"
import { AIProvidersPanel, AIUsagePanel } from "@/components/screens/admin-ai"
import { ReadingPrefsCard } from "@/components/screens/reading-prefs"
import { SecurityCard } from "@/components/screens/security"
import { InviteFriendsCard } from "@/components/screens/lesson-extras"
import { GiftsCard } from "@/components/screens/gifts"
import { CertificatesCard } from "@/components/screens/certificates"
import { formatBytes, usageThisMonth, useDataSaver } from "@/lib/data-saver"
import { Avatar, Card, EmptyState, ErrorState, LoadingState, roleLabel, SuccessState } from "@/components/shell"
import { AdminUser, api, ApiError, AuditEntry } from "@/lib/api"
import { cn } from "@/lib/utils"
import { useI18n, useT } from "@/components/i18n-provider"

/** Profile photo with Change / Remove. The server re-saves it as a square JPEG without hidden data (like GPS). */
export function PhotoPicker({ name, photoUrl, onPick, onRemove }: { name: string; photoUrl: string | null; onPick: (f: File) => Promise<void>; onRemove: () => Promise<void> }) {
  const t = useT()
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  async function run(job: () => Promise<void>) {
    setBusy(true); setErr(null)
    try { await job() } catch (e) { setErr(e instanceof ApiError ? e.message : t("Could not change the photo.")) } finally { setBusy(false) }
  }
  return (
    <div className="flex shrink-0 flex-col items-center gap-1">
      <Avatar name={name} size="lg" photoUrl={photoUrl} />
      <label className={cn("cursor-pointer text-xs font-bold text-[var(--orange-text)]", busy && "pointer-events-none opacity-60")}>
        {busy ? t("Saving…") : photoUrl ? t("Change photo") : t("Add photo")}
        <input type="file" accept="image/jpeg,image/png,image/webp" className="sr-only" disabled={busy}
          onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) void run(() => onPick(f)) }} />
      </label>
      {photoUrl && !busy && <button type="button" className="text-xs font-bold text-[var(--text-secondary)]" onClick={() => void run(onRemove)}>{t("Remove")}</button>}
      {err && <p role="alert" className="max-w-28 text-center text-[11px] font-bold text-[var(--error)]">{err}</p>}
    </div>
  )
}

export function ProfileScreen() {
  const t = useT()
  const { user, setUser, signOut } = useAuth()
  const router = useRouter()
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [preferred, setPreferred] = useState(user?.profile.preferred_language ?? "en")
  const [learning, setLearning] = useState(user?.profile.learning_language ?? "en")
  const [level, setLevel] = useState(user?.profile.proficiency_level ?? "beginner")
  if (!user) return null

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setBusy(true)
    setMessage(null)
    setError(null)
    try {
      const country = String(form.get("country") || "").trim()
      const updated = await api.updateProfile({
        full_name: String(form.get("full_name")),
        preferred_language: preferred,
        learning_language: learning,
        proficiency_level: level,
        ...(country ? { country } : {}),
      })
      setUser(updated)
      setMessage("Your profile is saved.")
    } catch (e) {
      setError(e instanceof ApiError ? e.message : t("Could not save your profile."))
    } finally {
      setBusy(false)
    }
  }

  async function logout() {
    await signOut()
    router.push("/")
  }

  return (
    <div className="mx-auto max-w-2xl space-y-5">
      <Card className="flex items-center gap-4">
        <PhotoPicker name={user.profile.full_name} photoUrl={user.profile.photo_url ?? null}
          onPick={async (f) => setUser(await api.setMyPhoto(f))} onRemove={async () => setUser(await api.removeMyPhoto())} />
        <div className="min-w-0">
          <h1 className="truncate text-2xl font-black text-[var(--navy)]">{user.profile.full_name}</h1>
          <p className="truncate font-semibold text-[var(--text-secondary)]">{user.email ?? (user.username ? `@${user.username}` : "")}</p>
          <p className="mt-1 text-sm font-bold text-[var(--green-dark)]">{roleLabel(user.roles)}{user.email_verified ? " · Email verified" : ""}</p>
          {!user.email_verified && user.email && <Link href="/verify-email" className="text-sm font-bold text-[var(--orange-text)]">{t("Verify your email")}</Link>}
        </div>
      </Card>

      <Card>
        <form method="post" onSubmit={save} className="space-y-4">
          <h2 className="text-lg font-black text-[var(--navy)]">{t("My details")}</h2>
          {message && <SuccessState message={message} />}
          {error && <ErrorState message={error} />}
          <Field label="Full name" name="full_name" defaultValue={user.profile.full_name} required minLength={2} maxLength={120} />
          <div className="grid gap-4 sm:grid-cols-2">
            <SelectField label="I speak" name="preferred_language" value={preferred} onChange={setPreferred} options={[["am", "Amharic"], ["ar", "Arabic"], ["en", "English"]]} />
            <SelectField label="I want to learn" name="learning_language" value={learning} onChange={setLearning} options={[["en", "English"], ["ar", "Arabic"], ["am", "Amharic"]]} />
            <SelectField label="My level" name="level" value={level} onChange={setLevel} options={[["beginner", "Beginner"], ["intermediate", "Intermediate"], ["advanced", "Advanced"]]} />
            <Field label="Country code" name="country" defaultValue={user.profile.country ?? ""} placeholder="ET" maxLength={2} hint="Two letters, e.g. ET, US, SA." />
          </div>
          <p className="flex items-start gap-2 text-xs font-semibold text-[var(--text-muted)]"><Camera className="mt-0.5 h-4 w-4 shrink-0" /> {t("Your photo is private: only you, a linked parent, and Lisan support can see it. We save a small square copy and remove hidden details such as location.")}</p>
          <SubmitButton busy={busy}>{t("Save Changes")}</SubmitButton>
        </form>
      </Card>

      <ReadingPrefsCard />
      <DataSaverCard />
      {user.roles.includes("student") && <StudyReminderCard />}
      {user.permissions.includes("family:manage") && <WeeklyEmailCard />}
      {!user.is_minor && <InviteFriendsCard />}
      <CertificatesCard />
      {!user.is_minor && <GiftsCard />}
      <YourDataCard />

      <SecurityCard />

      <Card className="space-y-3">
        {user.permissions.includes("family:manage") && <Link href="/family" className="btn-primary flex items-center justify-center gap-2"><Users className="h-5 w-5" /> {t("My Family — children and controls")}</Link>}
        {["content:create", "content:review", "curriculum:manage"].some((p) => user.permissions.includes(p)) && <Link href="/content" className="btn-secondary flex items-center justify-center gap-2"><ShieldCheck className="h-5 w-5" /> {t("School content (textbooks & lessons)")}</Link>}
        {user.permissions.includes("bookings:create") && <Link href="/bookings" className="btn-secondary flex items-center justify-center gap-2"><ShieldCheck className="h-5 w-5" /> {t("My lessons with tutors")}</Link>}
        {(user.permissions.includes("tutor:apply") || user.permissions.includes("tutor:teach")) && <Link href="/teach" className="btn-secondary flex items-center justify-center gap-2"><ShieldCheck className="h-5 w-5" /> {t("Teach on Lisan")}</Link>}
        {user.permissions.includes("tutor:teach") && <Link href="/earnings" className="btn-secondary flex items-center justify-center gap-2"><ShieldCheck className="h-5 w-5" /> {t("Earnings and payouts")}</Link>}
        <Link href="/pricing" className="btn-secondary flex items-center justify-center gap-2"><ShieldCheck className="h-5 w-5" /> {t("My plan and AI limit")}</Link>
        {(user.permissions.includes("finance:read") || user.permissions.includes("plans:manage")) && <Link href="/finance" className="btn-secondary flex items-center justify-center gap-2"><ShieldCheck className="h-5 w-5" /> {t("Finance")}</Link>}
        {user.permissions.includes("tutors:verify") && <Link href="/tutor-verification" className="btn-secondary flex items-center justify-center gap-2"><ShieldCheck className="h-5 w-5" /> {t("Tutor verification")}</Link>}
        {user.permissions.includes("content:review") && <Link href="/review" className="btn-secondary flex items-center justify-center gap-2"><ShieldCheck className="h-5 w-5" /> {t("Siltigna content review")}</Link>}
        <Link href="/help" className="btn-secondary flex items-center justify-center gap-2"><CircleHelp className="h-5 w-5" /> {t("Student Help Center")}</Link>
        <Link href="/change-password" className="btn-secondary flex items-center justify-center gap-2"><KeyRound className="h-5 w-5" /> {t("Change password")}</Link>
        <Link href="/progress" className="btn-secondary flex items-center justify-center gap-2"><ShieldCheck className="h-5 w-5" /> {t("My progress report")}</Link>
        {["users:read", "moderation:manage", "reports:read", "system:read"].some((p) => user.permissions.includes(p)) && <Link href="/admin" className="btn-secondary flex items-center justify-center gap-2"><ShieldCheck className="h-5 w-5" /> {t("Admin portal")}</Link>}
        <button type="button" onClick={logout} className="btn-secondary flex w-full items-center justify-center gap-2 text-[var(--error)]"><LogOut className="h-5 w-5" /> {t("Sign out")}</button>
      </Card>
    </div>
  )
}

const ASSIGNABLE_ROLES = ["student", "parent", "teacher", "school_teacher", "content_contributor", "curriculum_reviewer", "support_agent", "finance_admin", "school_admin", "platform_admin", "super_admin"]

export function AdminScreen() {
  const t = useT()
  const { can } = useAuth()
  const [tab, setTab] = useState<"overview" | "moderation" | "users" | "audit" | "ai" | "usage" | "competitions" | "system">(can("reports:read") ? "overview" : can("moderation:manage") ? "moderation" : can("users:read") ? "users" : can("ai_providers:read") ? "ai" : can("competitions:manage") ? "competitions" : can("system:read") ? "system" : "audit")
  if (!can("users:read") && !can("audit:read") && !can("ai_providers:read") && !can("moderation:manage") && !can("reports:read") && !can("competitions:manage") && !can("system:read")) {
    return <EmptyState title={t("No access")} text="You do not have permission to open the admin portal." />
  }
  return (
    <div className="space-y-5">
      <h1 className="text-3xl font-black text-[var(--navy)]">{t("Admin portal")}</h1>
      <div className="flex flex-wrap gap-2" role="tablist">
        {can("reports:read") && <TabButton on={tab === "overview"} onClick={() => setTab("overview")}>{t("Overview")}</TabButton>}
        {can("moderation:manage") && <TabButton on={tab === "moderation"} onClick={() => setTab("moderation")}>{t("Safety reports")}</TabButton>}
        {can("users:read") && <TabButton on={tab === "users"} onClick={() => setTab("users")}>{t("Users")}</TabButton>}
        {can("ai_providers:read") && <TabButton on={tab === "ai"} onClick={() => setTab("ai")}>{t("AI providers")}</TabButton>}
        {can("ai_providers:read") && <TabButton on={tab === "usage"} onClick={() => setTab("usage")}>{t("AI usage")}</TabButton>}
        {can("competitions:manage") && <TabButton on={tab === "competitions"} onClick={() => setTab("competitions")}>{t("Competitions")}</TabButton>}
        {can("system:read") && <TabButton on={tab === "system"} onClick={() => setTab("system")}>{t("System")}</TabButton>}
        {can("audit:read") && <TabButton on={tab === "audit"} onClick={() => setTab("audit")}>{t("Audit log")}</TabButton>}
      </div>
      {tab === "overview" && can("reports:read") && <OverviewPanel />}
      {tab === "moderation" && can("moderation:manage") && <ModerationPanel />}
      {tab === "users" && can("users:read") && <UsersPanel />}
      {tab === "ai" && <AIProvidersPanel canManage={can("ai_providers:manage")} />}
      {tab === "usage" && <AIUsagePanel />}
      {tab === "audit" && can("audit:read") && <AuditPanel />}
      {tab === "competitions" && can("competitions:manage") && <CompetitionsAdminPanel />}
      {tab === "system" && can("system:read") && <SystemPanel />}
    </div>
  )
}

function TabButton({ on, onClick, children }: { on: boolean; onClick: () => void; children: React.ReactNode }) {
  return <button type="button" role="tab" aria-selected={on} onClick={onClick} className={cn("rounded-xl px-4 py-2 text-sm font-bold", on ? "bg-[var(--navy)] text-white" : "border border-[var(--border)] bg-white text-[var(--navy)]")}>{children}</button>
}

function UsersPanel() {
  const t = useT()
  const { user: me, can } = useAuth()
  const [q, setQ] = useState("")
  const [offset, setOffset] = useState(0)
  const [data, setData] = useState<{ total: number; items: AdminUser[] } | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  const load = useCallback(async (query: string, off: number) => {
    setError(null)
    try {
      setData(await api.adminUsers(query, off))
    } catch (e) {
      setError(e instanceof ApiError ? (e.mfaSetupRequired ? t("Turn on 2-step verification on your Profile page to use admin tools.") : e.message) : t("Could not load users."))
    }
  }, [])

  useEffect(() => { void load("", 0) }, [load])

  async function act(fn: () => Promise<AdminUser>, done: string) {
    setError(null)
    setNotice(null)
    try {
      const updated = await fn()
      setData((d) => d && { ...d, items: d.items.map((u) => (u.id === updated.id ? updated : u)) })
      setNotice(done)
    } catch (e) {
      setError(e instanceof ApiError ? e.message : t("That did not work."))
    }
  }

  return (
    <Card>
      <form method="post" onSubmit={(e) => { e.preventDefault(); setOffset(0); void load(q, 0) }} className="mb-4 flex gap-2">
        <span className="relative flex-1">
          <Search className="absolute start-3 top-1/2 h-5 w-5 -translate-y-1/2 text-[var(--text-muted)]" />
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("Search by name or email")} className="h-11 w-full rounded-xl border border-[var(--border)] ps-10 pe-3 font-semibold outline-none focus:ring-2 focus:ring-[var(--orange)]/30" />
        </span>
        <button type="submit" className="btn-primary min-h-0 px-5">{t("Search")}</button>
      </form>
      {error && <ErrorState message={error} />}
      {notice && <SuccessState message={notice} />}
      {!data && !error && <LoadingState />}
      {data && data.items.length === 0 && <p className="py-6 text-center font-semibold text-[var(--text-secondary)]">{t("No users found.")}</p>}
      {data && data.items.length > 0 && (
        <div className="relative mt-3 overflow-x-auto" tabIndex={0} role="region" aria-label={t("Users")}>
          <table className="w-full min-w-[760px] text-start text-sm">
            <thead className="bg-[var(--soft-blue)] text-[var(--navy)]">
              <tr><th className="p-3">{t("User")}</th><th className="p-3">{t("Roles")}</th><th className="p-3">{t("Status")}</th><th className="p-3">{t("Actions")}</th></tr>
            </thead>
            <tbody>
              {data.items.map((u) => (
                <tr key={u.id} className="border-t border-[var(--border)] align-top">
                  <td className="p-3"><span className="block font-bold text-[var(--navy)]">{u.full_name}</span><span className="text-[var(--text-secondary)]">{u.email}</span></td>
                  <td className="p-3">
                    <div className="flex flex-wrap gap-1">
                      {u.roles.map((r) => (
                        <span key={r} className="inline-flex items-center gap-1 rounded-full bg-[var(--soft-blue)] px-2 py-0.5 text-xs font-bold text-[var(--navy)]">
                          {r}
                          {can("roles:assign") && u.id !== me?.id && (
                            <button type="button" aria-label={t("Remove role {role}", { role: r })} onClick={() => act(() => api.revokeRole(u.id, r), t("Removed {role}.", { role: r }))} className="text-[var(--error)]">×</button>
                          )}
                        </span>
                      ))}
                    </div>
                    {can("roles:assign") && u.id !== me?.id && (
                      <select aria-label={t("Add role")} defaultValue="" onChange={(e) => { const r = e.target.value; e.target.value = ""; if (r) void act(() => api.grantRole(u.id, r), t("Added {role}.", { role: r })) }} className="mt-2 h-8 rounded-lg border border-[var(--border)] px-2 text-xs font-semibold">
                        <option value="">{t("+ Add role")}</option>
                        {ASSIGNABLE_ROLES.filter((r) => !u.roles.includes(r)).map((r) => <option key={r} value={r}>{r}</option>)}
                      </select>
                    )}
                  </td>
                  <td className="p-3">
                    <span className={cn("rounded-full px-2 py-0.5 text-xs font-bold", u.is_active ? "bg-[var(--success-bg)] text-[var(--green-dark)]" : "bg-red-50 text-[var(--error)]")}>{u.is_active ? t("Active") : t("Disabled")}</span>
                    <span className="mt-1 block text-xs text-[var(--text-secondary)]">{u.email_verified ? t("Email verified") : t("Not verified")}</span>
                  </td>
                  <td className="p-3">
                    {can("users:update") && u.id !== me?.id && (
                      <button type="button" onClick={() => act(() => api.setActive(u.id, !u.is_active), u.is_active ? t("Account disabled.") : t("Account enabled."))} className="rounded-lg border border-[var(--border)] px-3 py-1.5 text-xs font-bold text-[var(--navy)]">
                        {u.is_active ? t("Disable") : t("Enable")}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <Pager total={data.total} offset={offset} size={25} onPage={(o) => { setOffset(o); void load(q, o) }} />
        </div>
      )}
    </Card>
  )
}

function AuditPanel() {
  const t = useT()
  const [offset, setOffset] = useState(0)
  const [data, setData] = useState<{ total: number; items: AuditEntry[] } | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    api.auditLogs(offset).then(setData).catch((e) => setError(e instanceof ApiError ? e.message : t("Could not load the audit log.")))
  }, [offset])
  return (
    <Card>
      {error && <ErrorState message={error} />}
      {!data && !error && <LoadingState />}
      {data && (
        <div className="relative overflow-x-auto" tabIndex={0} role="region" aria-label={t("Audit log")}>
          <table className="w-full min-w-[640px] text-start text-sm">
            <thead className="bg-[var(--soft-blue)] text-[var(--navy)]"><tr><th className="p-3">{t("When")}</th><th className="p-3">{t("Action")}</th><th className="p-3">{t("Actor")}</th><th className="p-3">{t("Target")}</th></tr></thead>
            <tbody>
              {data.items.map((a) => (
                <tr key={a.id} className="border-t border-[var(--border)]">
                  <td className="p-3 whitespace-nowrap">{new Date(a.created_at).toLocaleString()}</td>
                  <td className="p-3 font-bold text-[var(--navy)]">{a.action}</td>
                  <td className="p-3 font-mono text-xs">{a.actor_user_id?.slice(0, 8) ?? "—"}</td>
                  <td className="p-3 font-mono text-xs">{a.target_type ? `${a.target_type}:${a.target_id?.slice(0, 8)}` : "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <Pager total={data.total} offset={offset} size={50} onPage={setOffset} />
        </div>
      )}
    </Card>
  )
}

function Pager({ total, offset, size, onPage }: { total: number; offset: number; size: number; onPage: (o: number) => void }) {
  const t = useT()
  if (total <= size) return null
  return (
    <div className="mt-4 flex items-center justify-between text-sm font-bold text-[var(--navy)]">
      <button type="button" disabled={offset === 0} onClick={() => onPage(Math.max(0, offset - size))} className="btn-secondary min-h-0 px-4 py-2">{t("Previous")}</button>
      <span>{t("{from}–{to} of {total}", { from: offset + 1, to: Math.min(offset + size, total), total })}</span>
      <button type="button" disabled={offset + size >= total} onClick={() => onPage(offset + size)} className="btn-secondary min-h-0 px-4 py-2">{t("Next")}</button>
    </div>
  )
}

function DataSaverCard() {
  const t = useT()
  const { locale } = useI18n()
  const { user, setUser } = useAuth()
  const on = useDataSaver()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [used, setUsed] = useState<number | null>(null)
  useEffect(() => { setUsed(usageThisMonth()) }, [])
  if (!user) return null
  async function save(v: boolean) {
    setBusy(true)
    setError(null)
    try { setUser(await api.updateProfile({ data_saver: v })) } catch { setError(t("Could not save. Please try again.")) } finally { setBusy(false) }
  }
  return (
    <Card className="space-y-2" data-testid="data-saver">
      <h2 className="flex items-center gap-2 text-lg font-black text-[var(--navy)]"><Gauge className="h-5 w-5 text-[var(--orange)]" /> {t("Data saver")}</h2>
      <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("For slow or costly internet. Video lessons start with the camera off and show others' cameras in low quality; videos download only when you press play.")}</p>
      <label className="flex items-center gap-2 text-sm font-bold text-[var(--navy)]">
        <input type="checkbox" name="data_saver" checked={on} disabled={busy} onChange={(e) => void save(e.target.checked)} className="h-5 w-5 accent-[var(--orange)]" />
        {t("Use data saver")}
      </label>
      {user.profile.data_saver == null && on && <p className="text-xs font-semibold text-[var(--text-secondary)]">{t("On because your browser asks to save data.")}</p>}
      {used !== null && <p className="text-sm font-semibold text-[var(--navy)]">{t("This month this browser downloaded about {amount} from Lisan (live lessons not counted).", { amount: formatBytes(used, locale) })}</p>}
      {error && <ErrorState message={error} />}
    </Card>
  )
}

function StudyReminderCard() {
  const t = useT()
  const { locale } = useI18n()
  const { user, setUser } = useAuth()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  if (!user) return null
  const p = user.profile
  const on = p.study_reminder === true
  const hour = p.study_reminder_hour ?? 18
  async function save(body: { study_reminder?: boolean; study_reminder_hour?: number; study_reminder_email?: boolean }) {
    setBusy(true)
    setError(null)
    try { setUser(await api.updateProfile(body)) } catch { setError(t("Could not save. Please try again.")) } finally { setBusy(false) }
  }
  const hourLabel = (h: number) => new Intl.DateTimeFormat(locale, { hour: "numeric", minute: "2-digit", timeZone: "UTC" }).format(new Date(Date.UTC(2026, 0, 1, h)))
  return (
    <Card className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-lg font-black text-[var(--navy)]">{t("Daily study reminder")}</h2>
          <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("On days you have not learned yet, we remind you once at the time you choose.")}</p>
        </div>
        <button type="button" role="switch" aria-checked={on} disabled={busy} onClick={() => void save({ study_reminder: !on })} className={cn("relative h-8 w-14 rounded-full transition", on ? "bg-[var(--green)]" : "bg-gray-300")}>
          <span className={cn("absolute top-1 h-6 w-6 rounded-full bg-white shadow transition", on ? "left-7" : "left-1")} />
          <span className="sr-only">{t("Daily study reminder")}</span>
        </button>
      </div>
      {on && (
        <div className="grid gap-3 sm:grid-cols-2">
          <label className="block text-sm font-bold text-[var(--navy)]">
            {t("Remind me at")}
            <select value={hour} disabled={busy} onChange={(e) => void save({ study_reminder_hour: Number(e.target.value) })} className="mt-1 block w-full rounded-[var(--radius-md)] border border-[var(--border)] bg-white px-3 py-2">
              {Array.from({ length: 24 }, (_, h) => <option key={h} value={h}>{hourLabel(h)}</option>)}
            </select>
            <span className="mt-1 block text-xs font-semibold text-[var(--text-muted)]">{t("Your time zone: {zone}", { zone: p.time_zone })}</span>
          </label>
          <label className="flex items-center gap-3 self-center text-sm font-bold text-[var(--navy)]">
            <input type="checkbox" checked={p.study_reminder_email === true} disabled={busy || !user.email_verified} onChange={(e) => void save({ study_reminder_email: e.target.checked })} className="h-5 w-5" />
            {t("Also send it by email")}
          </label>
        </div>
      )}
      {error && <ErrorState message={error} />}
    </Card>
  )
}

function WeeklyEmailCard() {
  const t = useT()
  const { user, setUser } = useAuth()
  const [busy, setBusy] = useState(false)
  if (!user) return null
  const on = user.profile.weekly_report_email !== false
  async function toggle() {
    setBusy(true)
    try { setUser(await api.updateProfile({ weekly_report_email: !on })) } finally { setBusy(false) }
  }
  return (
    <Card className="flex flex-wrap items-center justify-between gap-3">
      <div>
        <h2 className="text-lg font-black text-[var(--navy)]">{t("Weekly report email")}</h2>
        <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("Once a week we email a short summary of each child's learning.")}</p>
      </div>
      <button type="button" role="switch" aria-checked={on} disabled={busy} onClick={() => void toggle()} className={cn("relative h-8 w-14 rounded-full transition", on ? "bg-[var(--green)]" : "bg-gray-300")}>
        <span className={cn("absolute top-1 h-6 w-6 rounded-full bg-white shadow transition", on ? "left-7" : "left-1")} />
        <span className="sr-only">{t("Weekly report email")}</span>
      </button>
    </Card>
  )
}

function YourDataCard() {
  const t = useT()
  const { setUser } = useAuth()
  const [check, setCheck] = useState<{ can_delete: boolean; problems: string[] } | null>(null)
  const [open, setOpen] = useState(false)
  async function startDelete() {
    const c = await api.deletionCheck()
    setCheck(c)
    if (c.can_delete) setOpen(true)
  }
  return (
    <Card className="space-y-3">
      <h2 className="text-lg font-black text-[var(--navy)]">{t("Your data")}</h2>
      <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("Download a copy of everything we keep about you, or delete your account.")} <Link href="/privacy" className="underline">{t("Privacy policy")}</Link>.</p>
      <div className="flex flex-wrap gap-2">
        <a href={api.exportUrl()} download="lisan-my-data.json" className="btn-secondary inline-flex min-h-0 items-center px-4 py-2 text-sm">{t("Download my data")}</a>
        <button type="button" onClick={() => void startDelete()} className="btn-secondary min-h-0 px-4 py-2 text-sm text-[var(--error)]">{t("Delete my account")}</button>
      </div>
      {check && !check.can_delete && (
        <div className="rounded-xl bg-[var(--warning-bg)] p-3 text-sm font-semibold text-[var(--orange-text)]">
          <p className="font-black">{t("Before you can delete your account:")}</p>
          <ul className="mt-1 list-disc pl-5">{check.problems.map((p) => <li key={p}>{p}</li>)}</ul>
        </div>
      )}
      {open && <DeleteAccountDialog title={t("Delete my account")} explain={DELETE_EXPLAIN} onClose={() => setOpen(false)}
        onDelete={async (pw) => { await api.deleteAccount(pw); setUser(null); window.location.assign("/home?deleted=1") }} />}
    </Card>
  )
}
