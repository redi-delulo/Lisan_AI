"use client"

/** Messages with tutors: questions before booking and between lessons. ?thread=<id> opens one conversation. */
import Link from "next/link"
import { useRouter, useSearchParams } from "next/navigation"
import { FormEvent, useCallback, useEffect, useRef, useState } from "react"
import { ArrowLeft, Flag, Loader2, MessageCircle, Send, ShieldCheck } from "lucide-react"

import { useAuth } from "@/components/auth-provider"
import { Card, EmptyState, ErrorState, LoadingState } from "@/components/shell"
import { useT } from "@/components/i18n-provider"
import { ApiError, api, MessageThread, TutorThreadDetail } from "@/lib/api"
import { cn } from "@/lib/utils"

function errorText(e: unknown) {
  return e instanceof ApiError ? e.message : "Something went wrong. Please try again."
}

function stamp(iso: string) {
  const d = new Date(iso)
  const today = new Date().toDateString() === d.toDateString()
  return today ? d.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" }) : d.toLocaleDateString(undefined, { month: "short", day: "numeric" })
}

export function MessagesScreen() {
  const t = useT()
  const { user } = useAuth()
  const params = useSearchParams()
  const router = useRouter()
  const open = params?.get("thread") ?? null
  const [list, setList] = useState<MessageThread[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const load = useCallback(() => { api.tutorThreads().then(setList).catch((e) => setError(errorText(e))) }, [])
  useEffect(load, [load, open])
  return (
    <div className="mx-auto max-w-5xl space-y-5">
      <header>
        <h1 className="flex items-center gap-2 text-3xl font-black text-[var(--navy)]"><MessageCircle className="h-8 w-8 text-[var(--orange)]" /> {t("Messages")}</h1>
        <p className="mt-1 font-semibold text-[var(--text-secondary)]">{t("Ask tutors about lessons before you book. Keep everything on Lisan: book, pay and meet here.")}</p>
      </header>
      {user?.is_minor && <Card className="p-4"><p className="font-semibold text-[var(--navy)]">{t("Please ask your parent or guardian to message the tutor for you.")}</p></Card>}
      {error && <ErrorState message={error} />}
      <div className="grid gap-4 md:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
        <div className={cn(open && "hidden md:block")}>
          {!list ? <LoadingState /> : list.length === 0 ? (
            <Card><EmptyState title={t("No messages yet")} text={t("Open a tutor's page and press Message to ask a question.")} action={<Link href="/tutors" className="btn-primary inline-flex items-center px-6">{t("Find Tutors")}</Link>} /></Card>
          ) : (
            <Card className="p-0">
              <ul className="divide-y divide-[var(--border)]">
                {list.map((th) => (
                  <li key={th.id}>
                    <button type="button" onClick={() => router.push(`/messages?thread=${encodeURIComponent(th.id)}`)} aria-current={open === th.id ? "true" : undefined}
                      className={cn("flex w-full items-start gap-3 px-4 py-3 text-start hover:bg-[var(--soft-blue)]", open === th.id && "bg-[var(--soft-blue)]")}>
                      <div className="min-w-0 flex-1">
                        <p className="flex items-center justify-between gap-2 font-black text-[var(--navy)]">
                          <span className="truncate">{th.other_name}{th.child_name && <span className="font-semibold text-[var(--text-secondary)]"> · {t("about {name}", { name: th.child_name })}</span>}</span>
                          <span className="shrink-0 text-xs font-bold text-[var(--text-secondary)]">{stamp(th.last_message_at)}</span>
                        </p>
                        <p className="truncate text-sm text-[var(--text-secondary)]" dir="auto">{th.last_from_me && `${t("You")}: `}{th.last_message}</p>
                        {th.blocked && <p className="text-xs font-bold text-[var(--text-secondary)]">{t("Closed")}</p>}
                      </div>
                      {th.unread > 0 && <span className="grid h-6 min-w-6 place-items-center rounded-full bg-[var(--orange)] px-1.5 text-xs font-black text-white" aria-label={t("{n} new", { n: th.unread })}>{th.unread}</span>}
                    </button>
                  </li>
                ))}
              </ul>
            </Card>
          )}
        </div>
        <div className={cn(!open && "hidden md:block")}>
          {open ? <Conversation id={open} onChanged={load} onBack={() => router.push("/messages")} /> : (
            list && list.length > 0 && <Card><EmptyState title={t("Choose a conversation")} text={t("Your messages with tutors appear here.")} /></Card>
          )}
        </div>
      </div>
    </div>
  )
}

function Conversation({ id, onChanged, onBack }: { id: string; onChanged: () => void; onBack: () => void }) {
  const t = useT()
  const [th, setTh] = useState<TutorThreadDetail | null>(null)
  const [text, setText] = useState("")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const end = useRef<HTMLDivElement>(null)
  useEffect(() => {
    setTh(null)
    setError(null)
    api.tutorThread(id).then((d) => { setTh(d); onChanged() }).catch((e) => setError(errorText(e)))
  }, [id]) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { end.current?.scrollIntoView({ block: "nearest" }) }, [th?.messages.length])
  async function send(e: FormEvent) {
    e.preventDefault()
    if (!text.trim()) return
    setBusy(true)
    setError(null)
    try { setTh(await api.sendTutorMessage(id, text)); setText(""); onChanged() } catch (err) { setError(errorText(err)) }
    setBusy(false)
  }
  async function act(fn: () => Promise<TutorThreadDetail>) {
    setError(null)
    try { setTh(await fn()); onChanged() } catch (err) { setError(errorText(err)) }
  }
  if (!th) return error ? <ErrorState message={error} /> : <LoadingState />
  return (
    <Card className="flex flex-col gap-3" data-testid="conversation">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <button type="button" onClick={onBack} className="grid h-9 w-9 place-items-center rounded-full hover:bg-gray-100 md:hidden" aria-label={t("Back")}><ArrowLeft className="h-5 w-5" /></button>
          <div>
            <p className="font-black text-[var(--navy)]">{th.role === "user" ? <Link href={`/tutors?tutor=${th.tutor_id}`} className="underline">{th.other_name}</Link> : th.other_name}</p>
            {th.child_name && <p className="text-xs font-bold text-[var(--text-secondary)]">{t("About {name}", { name: th.child_name })}</p>}
          </div>
        </div>
        <div className="flex flex-wrap gap-2">
          {!th.blocked && <button type="button" onClick={() => { if (window.confirm(t("Close this conversation? Nobody can send more messages until you open it again."))) void act(() => api.blockThread(id)) }} className="btn-secondary min-h-0 px-3 py-1 text-xs">{t("Close")}</button>}
          {th.blocked_by_me && !th.reported && <button type="button" onClick={() => void act(() => api.unblockThread(id))} className="btn-secondary min-h-0 px-3 py-1 text-xs">{t("Open again")}</button>}
          {!th.reported && <button type="button" onClick={() => { const r = window.prompt(t("What is wrong? Our team reads this conversation and the conversation is closed.")); if (r && r.trim().length >= 3) void act(() => api.reportThread(id, r.trim())) }} className="btn-secondary inline-flex min-h-0 items-center gap-1 px-3 py-1 text-xs text-[var(--error)]"><Flag className="h-3.5 w-3.5" /> {t("Report")}</button>}
        </div>
      </div>
      <div className="max-h-[55vh] space-y-2 overflow-y-auto rounded-lg bg-[var(--soft-blue)]/40 p-3" aria-live="polite">
        {th.messages.map((m) => (
          <div key={m.id} className={cn("flex", m.mine ? "justify-end" : "justify-start")}>
            <div className={cn("max-w-[85%] rounded-2xl px-3 py-2 text-sm", m.mine ? "bg-[var(--navy)] text-white" : "bg-white text-[var(--navy)] shadow-sm")}>
              <p className="whitespace-pre-wrap" dir="auto">{m.body}</p>
              <p className={cn("mt-1 text-[11px] font-bold", m.mine ? "text-white/70" : "text-[var(--text-secondary)]")}>{stamp(m.created_at)}</p>
            </div>
          </div>
        ))}
        <div ref={end} />
      </div>
      {th.reported && <p className="text-sm font-bold text-[var(--text-secondary)]">{t("This conversation was reported. Our team will look at it.")}</p>}
      {th.blocked && !th.reported && <p className="text-sm font-bold text-[var(--text-secondary)]">{t(th.blocked_by_me ? "You closed this conversation." : "This conversation is closed.")}</p>}
      {th.can_send && (
        <form method="post" onSubmit={send} className="space-y-1">
          <div className="flex gap-2">
            <textarea value={text} onChange={(e) => setText(e.target.value)} maxLength={1000} rows={2} dir="auto" aria-label={t("Your message")} placeholder={t("Write a message…")}
              onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); void send(e) } }}
              className="min-w-0 flex-1 rounded-lg border border-[var(--border)] p-2 text-sm" />
            <button type="submit" disabled={busy || !text.trim()} className="btn-primary inline-flex min-h-0 items-center gap-1 self-end px-4 py-2 text-sm">
              {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />} {t("Send")}
            </button>
          </div>
          <p className="flex items-center gap-1 text-xs font-semibold text-[var(--text-secondary)]"><ShieldCheck className="h-3.5 w-3.5" /> {t("Links, phone numbers and email addresses can't be sent. Never pay a tutor outside Lisan.")}</p>
        </form>
      )}
      {error && <p className="text-sm font-bold text-[var(--error)]" role="alert">{t(error)}</p>}
    </Card>
  )
}
