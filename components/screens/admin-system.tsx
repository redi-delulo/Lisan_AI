"use client"

// Admin → System: the pre-launch check and background jobs (GET /admin/system, permission system:read).
// The same list as `python -m app.ops.preflight` on the server.
import { useCallback, useEffect, useState } from "react"
import { AlertTriangle, CheckCircle2, RefreshCw, XCircle } from "lucide-react"

import { useI18n, useT } from "@/components/i18n-provider"
import { Card, ErrorState, LoadingState } from "@/components/shell"
import { api, ApiError, SystemStatus } from "@/lib/api"

/** Names and texts the server sends (backend/app/ops/preflight.py), so they are translated. A backend test checks this list. */
export const SYSTEM_TEXTS = (t: (s: string) => string) => [
  t("Video lessons"),
  t("Call server and backup set"),
  t("Call server set, no backup"),
  t("Off: CALLS_URL, CALLS_API_KEY and CALLS_API_SECRET are not set (see docs/VIDEO_LESSONS.md)"),
  t("AI providers approved for children: {n}"),
  t("AI providers for adults: {n}"),
  t("AI tutor"),
  t("AI tutor (under 18)"),
  t("Addresses"),
  t("Admin"),
  t("Cannot write to {path} ({error})"),
  t("Chapa live key set"),
  t("Chapa test key set"),
  t("Database"),
  t("Database changes"),
  t("Database type"),
  t("Does not answer ({error})"),
  t("EMAIL_FROM is still the example address; use your verified sending address"),
  t("ENVIRONMENT is {value}; staging and production must use ENVIRONMENT=production"),
  t("Email"),
  t("Emails are only written to the log (EMAIL_BACKEND=console)"),
  t("Environment"),
  t("Firebase is set up"),
  t("Last success: {time}"),
  t("Late: no success since {time}. Check the cron service."),
  t("Malware scan"),
  t("Never ran: check the cron service (docs/DEPLOYMENT.md)"),
  t("No AI provider is on: the AI tutor shows 'unavailable' (Admin → AI providers)"),
  t("No Chapa key: paid plans and paid lessons are off"),
  t("No Redis: run only ONE backend server (limits are per server)"),
  t("No provider is allowed for under-18s: children see 'not available yet'"),
  t("No super admin has 2-step verification on (admin tools stay locked)"),
  t("No super admin: python -m app.cli create-superadmin --email ... --name ..."),
  t("Off: FCM_SERVICE_ACCOUNT_JSON is not set (see docs/PUSH_NOTIFICATIONS.md)"),
  t("Payments"),
  t("Phone notifications"),
  t("PostgreSQL answers"),
  t("Production settings are safe"),
  t("Production uses a Chapa TEST key: no real money will be taken"),
  t("RATE_LIMIT_REDIS_URL is set but Redis does not answer ({error})"),
  t("Recordings"),
  t("Redis answers"),
  t("Required, ClamAV at {host}"),
  t("Resend, from {sender}"),
  t("Shared limits"),
  t("Staging must use a Chapa TEST key (CHASECK_TEST-...), never the live key"),
  t("Study reminders job (hourly)"),
  t("Lesson reminders job (every 10 minutes)"),
  t("Lesson room closing job (every 5 minutes)"),
  t("Super admins with 2-step verification: {n}"),
  t("TRUSTED_PROXY_HOPS is 0: after the first deploy, check sign-in IPs in Admin → Audit log"),
  t("TRUSTED_PROXY_HOPS={n} (confirm IPs in Admin → Audit log)"),
  t("The database is at {current}, the code needs {head}: run alembic upgrade head"),
  t("The last run failed ({error}). Check the cron service logs."),
  t("UPLOAD_DIR is {path}: use a mounted volume (for example /data/uploads) or files are lost on redeploy"),
  t("Unsafe settings: {problems}"),
  t("Up to date ({head})"),
  t("Uploads"),
  t("Uploads are not scanned (set CLAMAV_HOST and REQUIRE_MALWARE_SCAN=true)"),
  t("Visitor addresses"),
  t("Website {web}, API {api}"),
  t("Weekly report job (Mondays)"),
  t("ffmpeg found"),
  t("ffmpeg not found: Siltigna pronunciation recordings can't be added"),
  t("{dialect}, not PostgreSQL"),
  t("{path} is writable"),
  t("{setting} must be the public https address (now {url})"),
]

const LEVEL = {
  FAIL: { icon: XCircle, color: "text-[var(--error)]", label: "To fix" },
  WARN: { icon: AlertTriangle, color: "text-[#b45309]", label: "Warning" },
  PASS: { icon: CheckCircle2, color: "text-[var(--green-dark)]", label: "Fine" },
} as const

export function SystemPanel() {
  const t = useT()
  const { locale } = useI18n()
  const [data, setData] = useState<SystemStatus | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const when = (iso: string | null) => {
    if (!iso) return "—"
    const d = new Date(iso)
    return Number.isNaN(d.getTime()) ? iso : new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeStyle: "short" }).format(d)
  }
  const load = useCallback(async () => {
    setBusy(true)
    setError(null)
    try { setData(await api.adminSystem()) } catch (e) { setError(e instanceof ApiError ? e.message : t("Something went wrong. Please try again.")) } finally { setBusy(false) }
  }, [t])
  useEffect(() => { void load() }, [load])

  if (error) return <ErrorState message={error} onRetry={() => void load()} />
  if (!data) return <LoadingState />
  const fill = (p: Record<string, string>) => Object.fromEntries(Object.entries(p).map(([k, v]) => [k, k === "time" ? when(v) : v]))
  const jobState = (s: string) => s === "ok" ? t("On time") : s === "never ran" ? t("Never ran") : s === "late" ? t("Late") : t("Failed")
  const jobName: Record<string, string> = { reminders: t("Study reminders job (hourly)"), weekly: t("Weekly report job (Mondays)"),
    lesson_reminders: t("Lesson reminders job (every 10 minutes)"), lesson_rooms: t("Lesson room closing job (every 5 minutes)") }
  return (
    <div className="space-y-4">
      <Card className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-xl font-black text-[var(--navy)]">{t("System status")}</h2>
          <p className="text-sm font-semibold text-[var(--text-secondary)]">
            {data.stage === "staging" ? t("Staging") : t("Production")} · {t("Checked {time}", { time: when(data.checked_at) })} · {t("Database version {db}, code version {code}", { db: data.database_version ?? "—", code: data.code_version })}
          </p>
        </div>
        <button type="button" onClick={() => void load()} disabled={busy} className="btn-secondary inline-flex min-h-0 items-center gap-2 px-4 py-2">
          <RefreshCw className={`h-4 w-4 ${busy ? "animate-spin" : ""}`} aria-hidden /> {t("Check again")}
        </button>
      </Card>
      <div className="grid grid-cols-3 gap-3" role="status">
        {(["FAIL", "WARN", "PASS"] as const).map((l) => {
          const L = LEVEL[l]
          return (
            <Card key={l} className="flex items-center gap-3 p-4">
              <L.icon className={`h-6 w-6 shrink-0 ${L.color}`} aria-hidden />
              <span><strong className="block text-2xl font-black text-[var(--navy)]">{data.summary[l]}</strong><span className="text-sm font-bold text-[var(--text-secondary)]">{t(L.label)}</span></span>
            </Card>
          )
        })}
      </div>
      <Card className="p-0">
        <ul className="divide-y divide-[var(--border)]">
          {data.checks.map((c, i) => {
            const L = LEVEL[c.level]
            return (
              <li key={i} className="flex gap-3 p-4">
                <L.icon className={`mt-0.5 h-5 w-5 shrink-0 ${L.color}`} aria-hidden />
                <div className="min-w-0">
                  <p className="font-black text-[var(--navy)]"><span className="sr-only">{t(L.label)}: </span>{t(c.name)}</p>
                  <p className="break-words text-sm font-semibold text-[var(--text-secondary)]">{t(c.text, fill(c.params))}</p>
                </div>
              </li>
            )
          })}
        </ul>
      </Card>
      <Card className="overflow-x-auto relative">
        <h3 className="mb-2 font-black text-[var(--navy)]">{t("Background jobs")}</h3>
        <table className="w-full text-sm">
          <thead><tr className="text-start text-xs uppercase text-[var(--text-secondary)]">
            <th scope="col" className="py-2 text-start">{t("Job")}</th><th scope="col" className="py-2 text-start">{t("State")}</th>
            <th scope="col" className="py-2 text-start">{t("Last run")}</th><th scope="col" className="py-2 text-start">{t("Last success")}</th><th scope="col" className="py-2 text-start">{t("Sent")}</th>
          </tr></thead>
          <tbody>
            {data.jobs.map((j) => (
              <tr key={j.name} className="border-t border-[var(--border)] font-semibold text-[var(--navy)]">
                <th scope="row" className="py-2 pe-3 text-start font-bold">{jobName[j.name] ?? j.name}</th>
                <td className="py-2 pe-3">{jobState(j.state)}</td><td className="py-2 pe-3">{when(j.last_run)}</td><td className="py-2 pe-3">{when(j.last_success)}</td><td className="py-2">{j.sent ?? "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
      <p className="text-xs font-semibold text-[var(--text-secondary)]">{t("The same list is shown by python -m app.ops.preflight on the server. See docs/OPERATIONS.md.")}</p>
    </div>
  )
}
