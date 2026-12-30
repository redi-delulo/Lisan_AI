"use client"

/** Ratings: tutors see theirs and answer each one once (Teach page); administrators hide or show them (Tutor checking). */
import { useCallback, useEffect, useState } from "react"
import { Eye, EyeOff, Flag, MessageSquareReply } from "lucide-react"

import { useT } from "@/components/i18n-provider"
import { Card, EmptyState, ErrorState, LoadingState, SuccessState } from "@/components/shell"
import { AdminReview, api, ApiError, MyReview, TutorReview } from "@/lib/api"
import { cn } from "@/lib/utils"

function errorText(e: unknown) {
  return e instanceof ApiError ? e.message : "Something went wrong. Please try again."
}

function Head({ r }: { r: TutorReview }) {
  const t = useT()
  return (
    <p className="flex flex-wrap items-center gap-2 text-sm font-black text-[var(--navy)]">
      <span aria-label={t("{n} stars", { n: r.rating })}>{"★".repeat(r.rating)}<span className="text-[var(--border)]">{"★".repeat(5 - r.rating)}</span></span>
      <span>{r.by_parent ? t("A parent") : r.student || t("A student")}</span>
      <span className="text-xs font-bold text-[var(--text-secondary)]">{new Date(r.created_at).toLocaleDateString()}</span>
    </p>
  )
}

export function MyReviews() {
  const t = useT()
  const [list, setList] = useState<MyReview[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const load = useCallback(() => { api.myReviews().then(setList).catch((e) => setError(errorText(e))) }, [])
  useEffect(load, [load])
  if (error && !list) return <ErrorState message={error} />
  if (!list) return <LoadingState />
  return (
    <Card className="space-y-3">
      <h2 className="text-xl font-black text-[var(--navy)]">{t("Your ratings")}</h2>
      {list.length === 0 ? <EmptyState title={t("No ratings yet")} text={t("Students and parents can rate a lesson after it is completed.")} /> : (
        <>
          <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("You can answer each rating once. Your answer shows under it on your page. Keep it polite and short, and never share contact details.")}</p>
          {list.map((r) => <MyReviewRow key={r.id} r={r} onSaved={(x) => setList((l) => l?.map((y) => (y.id === x.id ? x : y)) ?? null)} />)}
        </>
      )}
    </Card>
  )
}

function MyReviewRow({ r, onSaved }: { r: MyReview; onSaved: (r: MyReview) => void }) {
  const t = useT()
  const [open, setOpen] = useState(false)
  const [text, setText] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  async function send() {
    setBusy(true)
    setError(null)
    try { onSaved(await api.replyToReview(r.id, text.trim())); setOpen(false) } catch (e) { setError(errorText(e)) }
    setBusy(false)
  }
  return (
    <div className="space-y-1 border-t border-[var(--border)] pt-3">
      <Head r={r} />
      <p className="text-xs font-bold text-[var(--text-secondary)]">{r.subject} · {new Date(r.lesson_at).toLocaleDateString()}{r.hidden && ` · ${t("Hidden by our team")}`}</p>
      {r.comment && <p className="text-sm text-[var(--navy)]" dir="auto">{r.comment}</p>}
      {r.reply && <p className="border-s-4 border-[var(--soft-blue)] ps-3 text-sm text-[var(--navy)]" dir="auto"><span className="font-black">{t("Your answer:")}</span> {r.reply}</p>}
      {r.can_reply && !open && (
        <button type="button" onClick={() => setOpen(true)} className="btn-secondary inline-flex min-h-0 items-center gap-1 px-3 py-1.5 text-sm"><MessageSquareReply className="h-4 w-4" /> {t("Answer")}</button>
      )}
      {open && (
        <div className="space-y-2">
          {error && <ErrorState message={error} />}
          <label className="block text-sm font-bold text-[var(--navy)]">{t("Your answer")}
            <textarea value={text} onChange={(e) => setText(e.target.value)} maxLength={1000} rows={2} dir="auto" className="mt-1 w-full rounded-lg border border-[var(--border)] p-2 text-sm" />
          </label>
          <div className="flex gap-2">
            <button type="button" disabled={busy || !text.trim()} onClick={() => void send()} className="btn-primary min-h-0 px-4 py-1.5 text-sm">{t("Send answer")}</button>
            <button type="button" onClick={() => setOpen(false)} className="btn-secondary min-h-0 px-4 py-1.5 text-sm">{t("Cancel")}</button>
          </div>
        </div>
      )}
    </div>
  )
}

export function AdminReviews() {
  const t = useT()
  const [filter, setFilter] = useState<"all" | "shown" | "hidden">("all")
  const [list, setList] = useState<AdminReview[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const load = useCallback(() => {
    setList(null)
    api.adminReviews(filter === "all" ? undefined : filter === "hidden").then(setList).catch((e) => setError(errorText(e)))
  }, [filter])
  useEffect(load, [load])
  async function toggle(r: AdminReview) {
    setError(null)
    try { await (r.hidden ? api.showReview(r.id) : api.hideReview(r.id)); setMsg(r.hidden ? "The review shows on the tutor's page again." : "The review is hidden from the tutor's page."); load() } catch (e) { setError(errorText(e)) }
  }
  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-xl font-black text-[var(--navy)]">{t("Ratings")}</h2>
        <div className="flex gap-1" role="tablist" aria-label={t("Ratings")}>
          {([["all", t("All")], ["shown", t("Shown")], ["hidden", t("Hidden")]] as const).map(([k, l]) => (
            <button key={k} type="button" role="tab" aria-selected={filter === k} onClick={() => setFilter(k)} className={cn("rounded-xl px-3 py-1.5 text-sm font-bold", filter === k ? "bg-[var(--navy)] text-white" : "border border-[var(--border)] bg-white text-[var(--navy)]")}>{l}</button>
          ))}
        </div>
      </div>
      <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("Hide a rating that is abusive, shares contact details or is about something other than the lesson. Hidden ratings don't count in the tutor's stars.")}</p>
      {error && <ErrorState message={error} />}
      {msg && <SuccessState message={msg} />}
      {!list ? <LoadingState /> : list.length === 0 ? <EmptyState title={t("No ratings here")} text={t("Ratings appear after lessons are completed.")} /> : list.map((r) => (
        <div key={r.id} className={cn("space-y-1 border-t border-[var(--border)] pt-3", r.hidden && "opacity-70")}>
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <Head r={r} />
              <p className="text-xs font-bold text-[var(--text-secondary)]">{t("Tutor: {name}", { name: r.tutor_name })}{r.reports > 0 && <span className="ms-2 inline-flex items-center gap-1 text-[var(--error)]"><Flag className="h-3.5 w-3.5" /> {t("Reported {n} times", { n: r.reports })}</span>}</p>
            </div>
            <button type="button" onClick={() => void toggle(r)} className="btn-secondary inline-flex min-h-0 items-center gap-1 px-3 py-1.5 text-sm">
              {r.hidden ? <><Eye className="h-4 w-4" /> {t("Show again")}</> : <><EyeOff className="h-4 w-4" /> {t("Hide")}</>}
            </button>
          </div>
          {r.comment && <p className="text-sm text-[var(--navy)]" dir="auto">{r.comment}</p>}
          {r.reply && <p className="border-s-4 border-[var(--soft-blue)] ps-3 text-sm text-[var(--navy)]" dir="auto"><span className="font-black">{t("Tutor's answer:")}</span> {r.reply}</p>}
        </div>
      ))}
    </Card>
  )
}
