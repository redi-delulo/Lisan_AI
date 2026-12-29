"use client"

/** Tutor verification for staff (tutors:verify): check documents, approve, reject or suspend. */
import { useCallback, useEffect, useState } from "react"
import { ExternalLink } from "lucide-react"

import { useAuth } from "@/components/auth-provider"
import { useI18n, useT } from "@/components/i18n-provider"
import { Card, EmptyState, ErrorState, LoadingState, SuccessState } from "@/components/shell"
import { AdminReviews } from "@/components/screens/tutor-reviews"
import { ReportedMessages } from "@/components/screens/reported-messages"
import { LANG_NAMES, money } from "@/components/screens/tutors"
import { AdminTutor, api, ApiError } from "@/lib/api"
import { cn } from "@/lib/utils"

function errorText(e: unknown) {
  if (e instanceof ApiError) return e.mfaSetupRequired ? "Turn on 2-step verification on your Profile page to do this." : e.message
  return "Something went wrong."
}

const KIND: Record<string, string> = { id_document: "Identity document", qualification: "Qualification", background_check: "Background check" }

export function TutorVerificationScreen() {
  const { can } = useAuth()
  const t = useT()
  const [status, setStatus] = useState("submitted")
  const [list, setList] = useState<AdminTutor[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const load = useCallback(() => { if (status === "ratings" || status === "messages") return; setList(null); api.adminTutors(status || undefined).then(setList).catch((e) => setError(errorText(e))) }, [status])
  useEffect(load, [load])
  if (!can("tutors:verify")) return <EmptyState title={t("Not available")} text={t("This page is for the tutor verification team.")} />

  async function act(fn: () => Promise<unknown>, done: string) {
    setError(null)
    setMsg(null)
    try { await fn(); setMsg(done); load() } catch (e) { setError(errorText(e)) }
  }

  return (
    <div className="space-y-5">
      <h1 className="text-3xl font-black text-[var(--navy)]">{t("Tutor verification")}</h1>
      <div className="flex flex-wrap gap-2" role="tablist">
        {[["submitted", "Waiting"], ["approved", "Live"], ["rejected", "Needs changes"], ["suspended", "Suspended"], ["draft", "Drafts"], ["video", "Intro videos"], ["documents", "New documents"], ["ratings", "Ratings"], ...(can("moderation:manage") ? [["messages", "Reported messages"]] : [])].map(([k, l]) => (
          <button key={k} type="button" role="tab" aria-selected={status === k} onClick={() => setStatus(k)} className={cn("rounded-xl px-4 py-2 text-sm font-bold", status === k ? "bg-[var(--navy)] text-white" : "border border-[var(--border)] bg-white text-[var(--navy)]")}>{t(l)}</button>
        ))}
      </div>
      {error && <ErrorState message={error} />}
      {msg && <SuccessState message={msg} />}
      {status === "messages" ? <ReportedMessages /> : status === "ratings" ? <AdminReviews /> : !list ? <LoadingState /> : list.length === 0 ? <Card><EmptyState title={t("Nothing here")} text={t("No tutor profiles with this status.")} /></Card> : list.map((t) => <TutorReviewCard key={t.id} t={t} act={act} />)}
    </div>
  )
}

function TutorReviewCard({ t, act }: { t: AdminTutor; act: (fn: () => Promise<unknown>, done: string) => Promise<void> }) {
  const { locale, t: tr } = useI18n()
  const [minors, setMinors] = useState(t.minors_cleared)
  const [comment, setComment] = useState("")
  const bgOk = t.documents.some((d) => d.kind === "background_check" && d.status === "accepted")
  const idOk = t.documents.some((d) => d.kind === "id_document" && d.status === "accepted")
  return (
    <Card className="space-y-3">
      {t.video_status !== "none" && (
        <div className="space-y-2 rounded-lg border border-[var(--border)] p-3">
          <p className="text-sm font-black text-[var(--navy)]">{tr("Intro video")}: {t.video_status === "pending" ? tr("Waiting for a check") : t.video_status === "approved" ? tr("Approved") : tr("Not approved")}</p>
          <video controls preload="metadata" className="w-full max-w-md rounded-lg bg-black" src={api.adminVideoUrl(t.id)}><track kind="captions" /></video>
          <p className="text-xs font-semibold text-[var(--text-secondary)]">{tr("Approve only if it is the tutor, it is about teaching, under about 2 minutes, and shows no contact details.")}</p>
          <div className="flex flex-wrap gap-2">
            {t.video_status !== "approved" && <button type="button" onClick={() => void act(() => api.decideVideo(t.id, "approve"), "The video is live on the tutor's page.")} className="btn-primary min-h-0 px-4 py-1.5 text-sm">{tr("Approve video")}</button>}
            <button type="button" onClick={() => { const n = window.prompt(tr("What should the tutor change? (shown to them)")); if (n) void act(() => api.decideVideo(t.id, "reject", n), "The tutor was asked for a new video.") }} className="btn-secondary min-h-0 px-4 py-1.5 text-sm">{tr("Ask for a new video")}</button>
          </div>
        </div>
      )}
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-lg font-black text-[var(--navy)]">{t.name}</h2>
          <p className="text-sm font-semibold text-[var(--text-secondary)]">{t.email} · {tr("born {date}", { date: t.date_of_birth ?? "—" })} · {t.time_zone} · {tr("{price} per hour", { price: money(t.hourly_rate, t.currency) })}</p>
        </div>
        {t.submitted_at && <span className="text-xs font-bold text-[var(--text-secondary)]">{tr("Sent {date}", { date: new Date(t.submitted_at).toLocaleString(locale) })}</span>}
      </div>
      <p className="font-bold text-[var(--navy)]" dir="auto">{t.headline}</p>
      <p className="whitespace-pre-wrap text-sm text-[var(--navy)]" dir="auto">{t.bio}</p>
      <p className="text-xs font-bold text-[var(--text-secondary)]">{t.subjects.join(", ")} · {t.languages.map((l) => tr(LANG_NAMES[l] ?? l)).join(", ")}{t.grades.length > 0 && ` · ${tr("Grades {list}", { list: t.grades.join(", ") })}`} · {tr("{n} weekly time windows", { n: t.availability.length })}{t.wants_to_teach_minors && ` · ${tr("wants to teach under-18s")}`}</p>
      <div className="space-y-2">
        {t.documents.length === 0 && <p className="text-sm font-bold text-[var(--orange-text)]">{tr("No documents uploaded.")}</p>}
        {t.documents.map((d) => (
          <div key={d.id} className="flex flex-wrap items-center gap-2 rounded-lg border border-[var(--border)] p-2 text-sm">
            <span className="font-bold text-[var(--navy)]">{tr(KIND[d.kind])}</span>
            {d.title && <span className="font-semibold text-[var(--navy)]" dir="auto">“{d.title}”</span>}
            <a href={api.tutorDocumentUrl(d.id)} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 font-semibold text-[var(--orange-text)] underline">{d.file_name} <ExternalLink className="h-3.5 w-3.5" /></a>
            <span className={cn("rounded-full px-2 py-0.5 text-xs font-bold", d.status === "accepted" ? "bg-[var(--success-bg)] text-[var(--green-dark)]" : d.status === "rejected" ? "bg-red-50 text-[var(--error)]" : "bg-[var(--warning-bg)] text-[var(--orange-text)]")}>{tr(d.status)}</span>
            <span className="ms-auto flex gap-1">
              <button type="button" onClick={() => void act(() => api.decideTutorDocument(d.id, "accepted"), tr("Document accepted."))} className="btn-secondary min-h-0 px-2 py-1 text-xs">{tr("Accept")}</button>
              <button type="button" onClick={() => void act(() => api.decideTutorDocument(d.id, "rejected"), tr("Document rejected."))} className="btn-secondary min-h-0 px-2 py-1 text-xs text-[var(--error)]">{tr("Reject")}</button>
            </span>
          </div>
        ))}
        <p className="text-xs font-semibold text-[var(--text-muted)]">{tr("Opening a document is recorded in the audit log.")}</p>
      </div>
      <label className="flex items-center gap-2 text-sm font-bold text-[var(--navy)]"><input type="checkbox" checked={minors} disabled={!bgOk} onChange={(e) => setMinors(e.target.checked)} className="h-5 w-5 accent-[var(--orange)]" /> {tr("Cleared to teach students under 18")} {!bgOk && <span className="font-semibold text-[var(--text-muted)]">{tr("(accept a background check first)")}</span>}</label>
      <textarea value={comment} onChange={(e) => setComment(e.target.value)} rows={2} maxLength={2000} placeholder={tr("Message to the tutor (required to reject or suspend)")} aria-label={tr("Message to the tutor")} className="w-full rounded-lg border border-[var(--border)] p-2 text-sm" />
      <div className="flex flex-wrap gap-2">
        {t.status === "submitted" && <button type="button" disabled={!idOk} onClick={() => void act(() => api.reviewTutorApplication(t.id, { decision: "approve", comment, minors_cleared: minors }), tr("{name} is now live.", { name: t.name }))} className="btn-primary min-h-0 px-4 py-2 text-sm">{tr("Approve")}</button>}
        {(t.status === "submitted" || t.status === "draft") && <button type="button" disabled={!comment.trim()} onClick={() => void act(() => api.reviewTutorApplication(t.id, { decision: "reject", comment, minors_cleared: false }), tr("Sent back for changes."))} className="btn-secondary min-h-0 px-4 py-2 text-sm">{tr("Needs changes")}</button>}
        {t.status === "approved" && <button type="button" disabled={!comment.trim()} onClick={() => { if (window.confirm(tr("Suspend this tutor? Their open lessons will be cancelled."))) void act(() => api.reviewTutorApplication(t.id, { decision: "suspend", comment, minors_cleared: false }), tr("Suspended.")) }} className="btn-secondary min-h-0 px-4 py-2 text-sm text-[var(--error)]">{tr("Suspend")}</button>}
      </div>
    </Card>
  )
}
