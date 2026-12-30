"use client"

/** Admin tabs: AI provider settings (with test calls) and AI usage / cost report. */
import { FormEvent, useCallback, useEffect, useState } from "react"
import { AlertTriangle, CheckCircle2, PlayCircle, XCircle } from "lucide-react"

import { useT } from "@/components/i18n-provider"
import { Card, ErrorState, LoadingState, SuccessState } from "@/components/shell"
import { AIProvider, api, ApiError, UsageReport } from "@/lib/api"
import { cn } from "@/lib/utils"

const NAMES: Record<string, string> = { gemini: "Gemini", groq: "Groq", openrouter: "OpenRouter", openai: "OpenAI" }

function errorText(e: unknown) {
  if (e instanceof ApiError) return e.mfaSetupRequired ? "Turn on 2-step verification on your Profile page to use admin tools." : e.message
  return "Something went wrong."
}

export function AIProvidersPanel({ canManage }: { canManage: boolean }) {
  const t = useT()
  const [rows, setRows] = useState<AIProvider[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const load = useCallback(() => {
    api.aiProviders().then(setRows).catch((e) => setError(errorText(e)))
  }, [])
  useEffect(load, [load])

  if (error) return <ErrorState message={error} onRetry={() => { setError(null); load() }} />
  if (!rows) return <LoadingState />
  return (
    <div className="space-y-4">
      <Card className="text-sm font-semibold text-[var(--text-secondary)]">
        {t("API keys are set only in the server environment and are never shown here. Providers are tried from the lowest priority number.")}{" "}
        {t("Students under 18 are served only by providers where you have confirmed the provider's terms allow it.")}
      </Card>
      {rows.map((p) => <ProviderCard key={p.key} p={p} canManage={canManage} onSaved={(u) => setRows((list) => list?.map((x) => (x.key === u.key ? u : x)).sort((a, b) => a.priority - b.priority) ?? list)} />)}
    </div>
  )
}

function ProviderCard({ p, canManage, onSaved }: { p: AIProvider; canManage: boolean; onSaved: (p: AIProvider) => void }) {
  const t = useT()
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [minors, setMinors] = useState(p.allow_minor_users)
  const [confirmTerms, setConfirmTerms] = useState(false)
  const [test, setTest] = useState<null | { ok: boolean; text: string }>(null)

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const f = new FormData(event.currentTarget)
    const num = (k: string) => (String(f.get(k) ?? "").trim() === "" ? null : Number(f.get(k)))
    setBusy(true)
    setMsg(null)
    setError(null)
    try {
      const updated = await api.updateAIProvider(p.key, {
        enabled: f.get("enabled") === "on",
        priority: Number(f.get("priority")),
        model_chat: String(f.get("model_chat") ?? "").trim() || null,
        model_practice: String(f.get("model_practice") ?? "").trim() || null,
        allow_minor_users: minors,
        confirm_terms_allow_minors: confirmTerms,
        daily_request_limit: num("daily_request_limit"),
        monthly_token_budget: num("monthly_token_budget"),
        input_cost_per_mtok: String(f.get("input_cost_per_mtok") || "0"),
        output_cost_per_mtok: String(f.get("output_cost_per_mtok") || "0"),
      })
      onSaved(updated)
      setMsg(t("Saved."))
      setConfirmTerms(false)
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  async function runTest() {
    setTest(null)
    setError(null)
    try {
      const r = await api.testAIProvider(p.key)
      setTest(r.ok ? { ok: true, text: `${t("{model} answered in {ms} ms:", { model: String(r.model), ms: String(r.latency_ms) })} “${String(r.reply?.reply ?? "")}” ${t("Correction:")} ${String(r.reply?.correction ?? "—")}` } : { ok: false, text: t("{model} failed ({error}) after {ms} ms.", { model: String(r.model), error: String(r.error), ms: String(r.latency_ms) }) })
    } catch (e) {
      setError(errorText(e))
    }
  }

  const input = "h-10 w-full rounded-lg border border-[var(--border)] px-3 text-sm font-semibold disabled:bg-[var(--soft-blue)]"
  return (
    <Card>
      <form method="post" onSubmit={save} className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-xl font-black text-[var(--navy)]">{NAMES[p.key] ?? p.key}</h2>
          <div className="flex flex-wrap gap-2 text-xs font-bold">
            <Badge ok={p.key_configured}>{p.key_configured ? t("API key set") : t("No API key")}</Badge>
            <Badge ok={p.usable}>{p.usable ? t("In use") : t("Not in use")}</Badge>
            {p.over_budget && <Badge ok={false}>{t("Limit reached")}</Badge>}
            <Badge ok={p.allow_minor_users}>{p.allow_minor_users ? t("Under-18s allowed") : t("Adults only")}</Badge>
          </div>
        </div>
        {p.notes && <p className="flex gap-2 rounded-lg bg-[var(--warning-bg)] p-3 text-sm font-semibold text-[var(--orange-text)]"><AlertTriangle className="h-4 w-4 shrink-0" /> {p.notes}</p>}
        {error && <ErrorState message={error} />}
        {msg && <SuccessState message={msg} />}
        <fieldset disabled={!canManage} className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <label className="flex items-center gap-2 text-sm font-bold text-[var(--navy)]"><input type="checkbox" name="enabled" defaultChecked={p.enabled} className="h-5 w-5 accent-[var(--orange)]" /> {t("Enabled")}</label>
          <label className="text-sm font-bold text-[var(--navy)]">{t("Priority")}<input name="priority" type="number" min={0} max={1000} defaultValue={p.priority} className={input} /></label>
          <label className="text-sm font-bold text-[var(--navy)]">{t("Chat model")}<input name="model_chat" defaultValue={p.model_chat ?? ""} placeholder={p.env_default_model ?? t("set in env")} className={input} /></label>
          <label className="text-sm font-bold text-[var(--navy)]">{t("Practice model")}<input name="model_practice" defaultValue={p.model_practice ?? ""} placeholder={p.effective_model_chat ?? t("same as chat")} className={input} /></label>
          <label className="text-sm font-bold text-[var(--navy)]">{t("Requests per day")}<input name="daily_request_limit" type="number" min={0} defaultValue={p.daily_request_limit ?? ""} placeholder={t("No limit")} className={input} /></label>
          <label className="text-sm font-bold text-[var(--navy)]">{t("Tokens per month")}<input name="monthly_token_budget" type="number" min={0} defaultValue={p.monthly_token_budget ?? ""} placeholder={t("No limit")} className={input} /></label>
          <label className="text-sm font-bold text-[var(--navy)]">{t("$ per 1M input tokens")}<input name="input_cost_per_mtok" type="number" min={0} step="0.0001" defaultValue={p.input_cost_per_mtok} className={input} /></label>
          <label className="text-sm font-bold text-[var(--navy)]">{t("$ per 1M output tokens")}<input name="output_cost_per_mtok" type="number" min={0} step="0.0001" defaultValue={p.output_cost_per_mtok} className={input} /></label>
        </fieldset>
        <div className="rounded-lg border border-[var(--border)] p-3">
          <label className="flex items-center gap-2 text-sm font-bold text-[var(--navy)]">
            <input type="checkbox" checked={minors} disabled={!canManage || p.minors_forbidden_by_terms} onChange={(e) => setMinors(e.target.checked)} className="h-5 w-5 accent-[var(--orange)]" />
            {t("Allow this provider to serve students under 18")}
          </label>
          {p.minors_forbidden_by_terms && <p className="mt-1 text-xs font-semibold text-[var(--text-secondary)]">{t("This provider's terms do not allow apps used by people under 18. It is used for adults only.")}</p>}
          {minors && !p.allow_minor_users && (
            <label className="mt-2 flex items-start gap-2 text-sm font-semibold text-[var(--orange-text)]">
              <input type="checkbox" checked={confirmTerms} onChange={(e) => setConfirmTerms(e.target.checked)} className="mt-0.5 h-5 w-5 accent-[var(--orange)]" />
              {t("I have read this provider's current terms and they allow apps used by people under 18 (and its data use is acceptable for children).")}
            </label>
          )}
        </div>
        <p className="text-xs font-semibold text-[var(--text-secondary)]">{t("Today: {n} requests · This month: {tokens} tokens", { n: p.requests_today, tokens: p.tokens_this_month.toLocaleString() })}</p>
        {test && <p className={cn("flex gap-2 rounded-lg p-3 text-sm font-semibold", test.ok ? "bg-[var(--success-bg)] text-[var(--green-dark)]" : "bg-red-50 text-[var(--error)]")}>{test.ok ? <CheckCircle2 className="h-4 w-4 shrink-0" /> : <XCircle className="h-4 w-4 shrink-0" />} {test.text}</p>}
        {canManage && (
          <div className="flex flex-wrap gap-2">
            <button type="submit" disabled={busy} className="btn-primary min-h-0 px-5 py-2.5">{t("Save")}</button>
            <button type="button" onClick={runTest} disabled={!p.key_configured} className="btn-secondary inline-flex min-h-0 items-center gap-2 px-5 py-2.5"><PlayCircle className="h-4 w-4" /> {t("Send test message")}</button>
          </div>
        )}
      </form>
    </Card>
  )
}

function Badge({ ok, children }: { ok: boolean; children: React.ReactNode }) {
  return <span className={cn("rounded-full px-2.5 py-1", ok ? "bg-[var(--success-bg)] text-[var(--green-dark)]" : "bg-[var(--soft-blue)] text-[var(--text-secondary)]")}>{children}</span>
}

export function AIUsagePanel() {
  const t = useT()
  const [days, setDays] = useState(7)
  const [data, setData] = useState<UsageReport | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    setData(null)
    api.aiUsage(days).then(setData).catch((e) => setError(errorText(e)))
  }, [days])
  if (error) return <ErrorState message={error} />
  return (
    <Card>
      <div className="mb-4 flex flex-wrap items-center gap-2">
        {[1, 7, 30].map((d) => (
          <button key={d} type="button" onClick={() => setDays(d)} className={cn("rounded-lg px-3 py-1.5 text-sm font-bold", d === days ? "bg-[var(--navy)] text-white" : "border border-[var(--border)]")}>{d === 1 ? t("Today") : t("{n} days", { n: d })}</button>
        ))}
      </div>
      {!data ? <LoadingState /> : (
        <>
          <div className="mb-4 grid gap-3 sm:grid-cols-3">
            <Stat label="Requests" value={data.total_requests.toLocaleString()} />
            <Stat label="Estimated cost (USD)" value={`$${Number(data.total_cost_estimate_usd).toFixed(4)}`} />
            <Stat label="Errors" value={Object.values(data.error_codes).reduce((a, b) => a + b, 0).toLocaleString()} />
          </div>
          {data.rows.length === 0 ? <p className="py-6 text-center font-semibold text-[var(--text-secondary)]">{t("No AI usage in this period.")}</p> : (
            <div className="relative overflow-x-auto" tabIndex={0} role="region" aria-label={t("AI usage")}>
              <table className="w-full min-w-[720px] text-start text-sm">
                <thead className="bg-[var(--soft-blue)] text-[var(--navy)]"><tr>{["Provider", "Model", "Workload", "Requests", "Errors", "Tokens in/out", "Avg latency", "Cost"].map((h) => <th key={h} className="p-3">{t(h)}</th>)}</tr></thead>
                <tbody>
                  {data.rows.map((r) => (
                    <tr key={`${r.provider}-${r.model}-${r.workload}`} className="border-t border-[var(--border)]">
                      <td className="p-3 font-bold">{NAMES[r.provider] ?? r.provider}</td><td className="p-3 font-mono text-xs">{r.model}</td><td className="p-3">{t(r.workload)}</td>
                      <td className="p-3">{r.requests}</td><td className={cn("p-3", r.errors > 0 && "font-bold text-[var(--error)]")}>{r.errors}</td>
                      <td className="p-3">{r.input_tokens.toLocaleString()} / {r.output_tokens.toLocaleString()}</td><td className="p-3">{r.avg_latency_ms} ms</td>
                      <td className="p-3">${Number(r.cost_estimate_usd).toFixed(4)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {Object.keys(data.error_codes).length > 0 && (
            <p className="mt-3 text-sm font-semibold text-[var(--text-secondary)]">{t("Error types:")} {Object.entries(data.error_codes).map(([k, v]) => `${k} (${v})`).join(", ")}</p>
          )}
          <p className="mt-3 text-xs font-semibold text-[var(--text-secondary)]">{t("Costs are estimates from the prices entered on the Providers tab. Check each provider's own billing page for real charges.")}</p>
        </>
      )}
    </Card>
  )
}

function Stat({ label, value }: { label: string; value: string }) {
  return <div className="rounded-xl bg-[var(--soft-blue)] p-3"><span className="block text-xs font-bold text-[var(--text-secondary)]">{label}</span><strong className="text-2xl font-black text-[var(--navy)]">{value}</strong></div>
}
