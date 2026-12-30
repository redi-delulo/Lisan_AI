"use client"

/** Staff (moderation:manage): conversations someone reported. Only reported conversations can be read; each read is logged. */
import { useCallback, useEffect, useState } from "react"

import { useT } from "@/components/i18n-provider"
import { Card, EmptyState, ErrorState, LoadingState, SuccessState } from "@/components/shell"
import { AdminThread, ApiError, TutorChatMessage, api } from "@/lib/api"
import { cn } from "@/lib/utils"

function errorText(e: unknown) {
  if (e instanceof ApiError) return e.mfaSetupRequired ? "Turn on 2-step verification on your Profile page to do this." : e.message
  return "Something went wrong."
}

export function ReportedMessages() {
  const t = useT()
  const [list, setList] = useState<AdminThread[] | null>(null)
  const [open, setOpen] = useState<Record<string, TutorChatMessage[]>>({})
  const [error, setError] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const load = useCallback(() => { api.reportedThreads().then(setList).catch((e) => setError(errorText(e))) }, [])
  useEffect(load, [load])
  async function read(id: string) {
    setError(null)
    try { const d = await api.adminThread(id); setOpen((o) => ({ ...o, [id]: d.messages })) } catch (e) { setError(errorText(e)) }
  }
  async function decide(id: string, action: "close" | "reopen") {
    setError(null)
    setMsg(null)
    try { await api.decideThread(id, action); setMsg(t(action === "close" ? "Conversation closed for good." : "Report cleared. Both sides can write again.")); load() } catch (e) { setError(errorText(e)) }
  }
  if (!list) return error ? <ErrorState message={error} /> : <LoadingState />
  return (
    <div className="space-y-3">
      <Card className="text-sm font-semibold text-[var(--text-secondary)]">{t("Conversations between students or parents and tutors that one side reported. Reading one is recorded in the audit log. Close it for good, or clear the report if nothing was wrong.")}</Card>
      {error && <ErrorState message={error} />}
      {msg && <SuccessState message={msg} />}
      {list.length === 0 ? <Card><EmptyState title={t("Nothing to check")} text={t("No conversations are reported.")} /></Card> : list.map((th) => (
        <Card key={th.id} className="space-y-2 p-4 text-sm">
          <p className="font-black text-[var(--navy)]">{th.user_name} ↔ {th.tutor_name}{th.child_name && ` · ${t("about {name}", { name: th.child_name })}`}</p>
          <p className="font-semibold text-[var(--orange-text)]">{t("Reported by the {who}: {reason}", { who: t(th.reported_by === "tutor" ? "tutor" : "student or parent"), reason: th.report_reason })}</p>
          {open[th.id] ? (
            <div className="space-y-1 rounded-lg bg-[var(--soft-blue)]/40 p-2">
              {open[th.id].map((m) => <p key={m.id} className={cn("whitespace-pre-wrap", m.sender === "tutor" && "font-semibold")} dir="auto"><span className="font-black">{m.sender === "tutor" ? th.tutor_name : th.user_name}:</span> {m.body}</p>)}
            </div>
          ) : <button type="button" onClick={() => void read(th.id)} className="btn-secondary min-h-0 px-3 py-1.5 text-sm">{t("Read the conversation")}</button>}
          <div className="flex flex-wrap gap-2">
            <button type="button" onClick={() => void decide(th.id, "close")} className="btn-primary min-h-0 px-3 py-1.5 text-sm">{t("Close for good")}</button>
            <button type="button" onClick={() => void decide(th.id, "reopen")} className="btn-secondary min-h-0 px-3 py-1.5 text-sm">{t("Clear the report")}</button>
          </div>
        </Card>
      ))}
    </div>
  )
}
