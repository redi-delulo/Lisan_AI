"use client"

/** AI tutor chat with saved conversations and structured grammar feedback. */
import Link from "next/link"
import { useSearchParams } from "next/navigation"
import { FormEvent, useCallback, useEffect, useRef, useState } from "react"
import { Loader2, Plus, Send, ShieldCheck, Sparkles, X } from "lucide-react"

import { useAuth } from "@/components/auth-provider"
import { ReportButton } from "@/components/report-button"
import { ListenButton } from "@/components/listen-button"
import { MicButton } from "@/components/mic-button"
import { GuardianPending } from "@/components/screens/auth"
import { CHAT_TIPS } from "@/components/screens/help"
import { Avatar, Card, EmptyState, ErrorState, LoadingState, TutorAvatar } from "@/components/shell"
import { api, ApiError, ChatMessage, Conversation, LanguageCode, Level } from "@/lib/api"
import { cn } from "@/lib/utils"
import { useT } from "@/components/i18n-provider"

const LANG_LABEL: Record<string, string> = { en: "English", ar: "Arabic", am: "Amharic", sil: "Siltigna" }
const cap = (s: string) => s[0].toUpperCase() + s.slice(1)
const RTL = new Set(["ar"])

/** Arabic needs right-to-left; `dir="auto"` keeps mixed English/Arabic text readable. */
function textDir(content: string) {
  return /[؀-ۿ]/.test(content) ? "auto" : undefined
}

function timeLabel(iso: string) {
  return new Date(iso).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })
}

export function ChatScreen() {
  const t = useT()
  const { user } = useAuth()
  const params = useSearchParams()
  const [conversations, setConversations] = useState<Conversation[] | null>(null)
  const [active, setActive] = useState<Conversation | null>(null)
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [loadError, setLoadError] = useState<string | null>(null)
  const [sendError, setSendError] = useState<string | null>(null)
  const [sending, setSending] = useState(false)
  const [input, setInput] = useState("")
  const [showNew, setShowNew] = useState(false)
  const endRef = useRef<HTMLDivElement>(null)
  const [aiAvailable, setAiAvailable] = useState<boolean | null>(null)

  useEffect(() => {
    api.aiStatus().then((s) => setAiAvailable(s.available)).catch(() => setAiAvailable(null))
  }, [])

  const loadConversations = useCallback(async () => {
    setLoadError(null)
    try {
      const list = await api.conversations()
      setConversations(list)
      if (list.length === 0) setShowNew(true)
      else setActive((current) => current ?? list[0])
    } catch (e) {
      setLoadError(e instanceof ApiError ? e.message : t("Could not load your conversations."))
    }
  }, [])

  // Guardian-created child accounts have no email; their guardian's consent stands in for verification.
  const canChat = Boolean(user && (user.email_verified || !user.email) && !(user.is_minor && user.guardian_status !== "active"))
  useEffect(() => {
    if (canChat) void loadConversations()
  }, [canChat, loadConversations])

  useEffect(() => {
    if (!active) return
    setMessages([])
    api.messages(active.id).then(setMessages).catch((e) => setLoadError(e instanceof ApiError ? e.message : t("Could not load messages.")))
  }, [active])

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" })
  }, [messages, sending])

  if (!user) return null
  if (!user.email_verified && user.email) {
    return (
      <EmptyState
        title={t("Verify your email first")}
        text={t("To keep the AI tutor safe and fair for everyone, please verify your email address.")}
        action={<Link href="/verify-email" className="btn-primary inline-flex items-center px-6">{t("Verify email")}</Link>}
      />
    )
  }

  if (user.is_minor && user.guardian_status !== "active") {
    return (
      <div className="mx-auto max-w-xl space-y-4">
        <EmptyState title={t("Almost ready!")} text={t("Because you are under 18, your parent or guardian needs to approve your account first.")} />
        <GuardianPending />
      </div>
    )
  }

  async function submit(event: FormEvent) {
    event.preventDefault()
    const text = input.trim()
    if (!text || !active || sending) return
    setSending(true)
    setSendError(null)
    try {
      const [userMsg, aiMsg] = await api.sendMessage(active.id, text)
      setMessages((list) => [...list, userMsg, aiMsg])
      setInput("")
      setConversations((list) => list?.map((c) => (c.id === active.id && c.title === "New conversation" ? { ...c, title: text.slice(0, 60) } : c)) ?? list)
    } catch (e) {
      // The typed text stays in the box so the student can try again.
      setSendError(e instanceof ApiError ? e.message : t("The AI tutor is not available right now."))
    } finally {
      setSending(false)
    }
  }

  function created(conv: Conversation) {
    setConversations((list) => [conv, ...(list ?? [])])
    setActive(conv)
    setShowNew(false)
  }

  return (
    <div className="grid gap-5 lg:grid-cols-[280px_1fr]">
      <aside className="hidden lg:block">
        <button type="button" onClick={() => setShowNew(true)} className="btn-primary mb-3 flex w-full items-center justify-center gap-2"><Plus className="h-5 w-5" /> {t("New conversation")}</button>
        <div className="space-y-2">
          {conversations === null && !loadError && <LoadingState />}
          {conversations?.map((c) => (
            <button key={c.id} type="button" onClick={() => { setActive(c); setShowNew(false) }} className={cn("w-full rounded-xl border p-3 text-start", active?.id === c.id && !showNew ? "border-[var(--orange)] bg-[var(--warning-bg)]" : "border-[var(--border)] bg-white")}>
              <span className="block truncate text-sm font-bold text-[var(--navy)]">{c.title}</span>
              <span className="text-xs font-semibold text-[var(--text-secondary)]">{t(LANG_LABEL[c.learning_language])} · {t(cap(c.level))}</span>
            </button>
          ))}
        </div>
      </aside>

      <section className="flex min-w-0 flex-col">
        <Card className="mb-4 flex items-center gap-3 p-3">
          <TutorAvatar />
          <div className="min-w-0 flex-1">
            <h1 className="text-xl font-black text-[var(--navy)]">{t("AI Tutor")}</h1>
            <p className="truncate text-sm font-semibold text-[var(--text-secondary)]">
              {active && !showNew ? `${t(LANG_LABEL[active.learning_language])} · ${t(cap(active.level))} · ${t("explanations in {lang}", { lang: t(LANG_LABEL[active.explanation_language]) })}` : t("Start a new practice conversation")}
            </p>
          </div>
          <button type="button" onClick={() => setShowNew(true)} className="grid h-11 w-11 place-items-center rounded-xl border border-[var(--border)] lg:hidden" aria-label={t("New conversation")}><Plus className="h-5 w-5" /></button>
        </Card>

        <ChatTips />
        {aiAvailable === false && (
          <div className="mb-4"><ErrorState message={t("The AI tutor is not set up yet. Please try again later.")} /></div>
        )}
        {loadError && <ErrorState message={loadError} onRetry={() => void loadConversations()} />}

        {showNew || !active ? (
          conversations === null && !loadError ? <LoadingState /> : <NewConversation defaultLang={params?.get("lang") ?? null} onCreated={created} onCancel={conversations?.length ? () => setShowNew(false) : undefined} />
        ) : (
          <>
            <div className="space-y-4 pb-44 lg:pb-32" aria-live="polite">
              {messages.length === 0 && (
                <p className="rounded-xl bg-[var(--soft-blue)] p-4 text-sm font-semibold text-[var(--navy)]">
                  {t("Write a sentence in {lang} and the tutor will reply, correct mistakes and ask you a question.", { lang: t(LANG_LABEL[active.learning_language]) })}
                </p>
              )}
              {messages.map((m) => (m.role === "user" ? <UserBubble key={m.id} msg={m} name={user.profile.full_name} /> : <AiBubble key={m.id} msg={m} rtl={RTL.has(active.learning_language)} lang={active.learning_language} />))}
              {sending && <p className="flex items-center gap-2 ps-2 text-sm font-bold text-[var(--text-secondary)]"><Loader2 className="h-4 w-4 animate-spin" /> {t("The tutor is thinking...")}</p>}
              {sendError && <ErrorState message={sendError} />}
              <div ref={endRef} />
            </div>

            <form method="post" onSubmit={submit} className="fixed inset-x-0 bottom-[78px] z-30 mx-auto w-full max-w-3xl px-4 lg:static lg:bottom-auto lg:mt-auto lg:max-w-none lg:px-0">
              <div className="flex items-end gap-2 rounded-2xl border border-[var(--border)] bg-white p-2 shadow-[0_8px_28px_rgba(8,43,95,0.14)]">
                <MicButton lang={active.learning_language} getBase={() => input} onText={setInput} onError={setSendError} />
                <textarea
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); void submit(e) } }}
                  rows={1}
                  maxLength={2000}
                  dir="auto"
                  placeholder={t("Type a message...")}
                  aria-label={t("Type a message")}
                  className="max-h-32 min-h-11 flex-1 resize-none bg-transparent px-1 py-2.5 text-base font-semibold text-[var(--navy)] outline-none"
                />
                <button type="submit" disabled={sending || !input.trim()} aria-label={t("Send message")} className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-[var(--orange-light)] to-[var(--orange-dark)] text-white disabled:opacity-50">
                  {sending ? <Loader2 className="h-5 w-5 animate-spin" /> : <Send className="h-5 w-5" />}
                </button>
              </div>
            </form>
          </>
        )}
      </section>
    </div>
  )
}

function NewConversation({ defaultLang, onCreated, onCancel }: { defaultLang: string | null; onCreated: (c: Conversation) => void; onCancel?: () => void }) {
  const t = useT()
  const { user } = useAuth()
  const initialLang = (["en", "ar", "am"].includes(defaultLang ?? "") ? defaultLang : user?.profile.learning_language && ["en", "ar", "am"].includes(user.profile.learning_language) ? user.profile.learning_language : "en") as LanguageCode
  const initialExplain = (["en", "ar", "am"].includes(user?.profile.preferred_language ?? "") ? user?.profile.preferred_language : "en") as LanguageCode
  const [lang, setLang] = useState<LanguageCode>(initialLang)
  const [explain, setExplain] = useState<LanguageCode>(initialExplain)
  const [level, setLevel] = useState<Level>((user?.profile.proficiency_level as Level) || "beginner")
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [siltignaReady, setSiltignaReady] = useState(false)
  useEffect(() => { api.siltignaStatus().then((s) => setSiltignaReady(s.tutoring_available)).catch(() => setSiltignaReady(false)) }, [])

  async function create(event: FormEvent) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      onCreated(await api.createConversation({ learning_language: lang, explanation_language: explain, level }))
    } catch (e) {
      setError(e instanceof ApiError ? e.message : t("Could not start a conversation."))
    } finally {
      setBusy(false)
    }
  }

  const choice = (value: string, current: string, set: (v: never) => void, label: string) => (
    <button key={value} type="button" onClick={() => set(value as never)} aria-pressed={current === value} className={cn("rounded-xl border px-4 py-2.5 text-sm font-bold", current === value ? "border-[var(--orange-text)] bg-[var(--orange-text)] text-white" : "border-[var(--border)] bg-white text-[var(--navy)]")}>
      {label}
    </button>
  )

  return (
    <Card>
      <form method="post" onSubmit={create} className="space-y-5">
        <h2 className="flex items-center gap-2 text-lg font-black text-[var(--navy)]"><Sparkles className="h-5 w-5 text-[var(--orange)]" /> {t("New practice conversation")}</h2>
        {error && <ErrorState message={error} />}
        <fieldset>
          <legend className="mb-2 text-sm font-black text-[var(--navy)]">{t("I want to practise")}</legend>
          <div className="flex flex-wrap gap-2">
            {(["en", "ar", "am"] as const).map((l) => choice(l, lang, setLang, t(LANG_LABEL[l])))}
            {siltignaReady ? choice("sil", lang, setLang, t("Siltigna")) : <span className="inline-flex items-center rounded-xl border border-dashed border-[var(--border)] px-4 py-2.5 text-sm font-bold text-[var(--text-muted)]">{t("Siltigna — coming soon")}</span>}
          </div>
        </fieldset>
        <fieldset>
          <legend className="mb-2 text-sm font-black text-[var(--navy)]">{t("Explain to me in")}</legend>
          <div className="flex flex-wrap gap-2">{(["en", "am", "ar"] as const).map((l) => choice(l, explain, setExplain, t(LANG_LABEL[l])))}</div>
        </fieldset>
        <fieldset>
          <legend className="mb-2 text-sm font-black text-[var(--navy)]">{t("My level")}</legend>
          <div className="flex flex-wrap gap-2">{(["beginner", "intermediate", "advanced"] as const).map((l) => choice(l, level, setLevel, t(cap(l))))}</div>
        </fieldset>
        <div className="flex gap-3">
          <button type="submit" disabled={busy} className="btn-primary flex-1">{busy ? t("Starting...") : t("Start practising")}</button>
          {onCancel && <button type="button" onClick={onCancel} className="btn-secondary px-5">{t("Cancel")}</button>}
        </div>
      </form>
    </Card>
  )
}

function UserBubble({ msg, name }: { msg: ChatMessage; name: string }) {
  return (
    <div className="flex items-start justify-end gap-2">
      <div className="max-w-[80%] rounded-2xl rounded-tr-md bg-[var(--success-bg)] px-4 py-3 text-base font-semibold leading-relaxed text-[var(--navy)]" dir={textDir(msg.content)}>
        <p className="whitespace-pre-wrap break-words">{msg.content}</p>
        <span className="mt-1 block text-end text-xs font-bold text-[var(--text-secondary)]">{timeLabel(msg.created_at)}</span>
      </div>
      <Avatar name={name} size="sm" />
    </div>
  )
}

function AiBubble({ msg, rtl, lang }: { msg: ChatMessage; rtl: boolean; lang: string }) {
  const t = useT()
  const fb = msg.feedback
  return (
    <div className="flex items-start gap-2">
      <TutorAvatar size="sm" />
      <div className="max-w-[85%] rounded-2xl rounded-tl-md border border-[var(--border)] bg-white px-4 py-3 text-base font-medium leading-relaxed text-[var(--navy)] shadow-[var(--shadow-card)]">
        <p className="whitespace-pre-wrap break-words" dir={textDir(msg.content)}>{msg.content}</p>
        {fb?.correction && (
          <div className="mt-3 border-s-4 border-[var(--orange)] ps-3 text-sm">
            <p className="font-black text-[var(--orange-text)]">✨ {fb.feedback_type === "grammar" ? t("Grammar feedback") : t("Feedback")}</p>
            <p className="mt-1">{t("Correction:")} <strong className={cn("text-[var(--green-dark)]", rtl && "font-arabic")} dir={textDir(fb.correction)}>{fb.correction}</strong></p>
            {fb.explanation && <p className="mt-1">{fb.explanation}</p>}
            {fb.tip && <p className="mt-1">💡 {fb.tip}</p>}
          </div>
        )}
        {fb?.sources && fb.sources.length > 0 && (
          <div className="mt-3 rounded-lg bg-[var(--soft-blue)] p-2 text-xs font-semibold text-[var(--navy)]">
            <p className="font-black">{t("Checked Siltigna sources")}</p>
            {fb.sources.map((s) => <p key={s.label} className="font-ethiopic">[{s.label}] {s.siltigna} — {s.amharic} ({s.source_ref})</p>)}
          </div>
        )}
        {fb?.follow_up_question && <p className="mt-3 text-sm font-bold text-[var(--navy)]" dir={textDir(fb.follow_up_question)}>👉 {fb.follow_up_question}</p>}
        <span className="mt-1 flex items-center justify-between gap-2 text-xs font-bold text-[var(--text-secondary)]">
          <span className="flex flex-wrap gap-1">
            {fb?.correction && <ListenButton text={fb.correction} lang={lang} label={t("Listen to correction")} />}
            <ReportButton targetType="ai_message" targetId={msg.id} label={t("Report answer")} />
          </span>
          {timeLabel(msg.created_at)}
        </span>
      </div>
    </div>
  )
}

const TIPS_KEY = "lisan-chat-tips-dismissed"

/** "Before you start" safety and study tips. Remembered per browser; storage may be unavailable. */
function ChatTips() {
  const t = useT()
  const [hidden, setHidden] = useState(true)
  useEffect(() => {
    try {
      setHidden(window.localStorage.getItem(TIPS_KEY) === "1")
    } catch {
      setHidden(false)
    }
  }, [])
  if (hidden) return null
  function close() {
    setHidden(true)
    try { window.localStorage.setItem(TIPS_KEY, "1") } catch { /* ignore */ }
  }
  return (
    <div className="relative mb-4 rounded-[var(--radius-lg)] border border-green-200 bg-[var(--success-bg)] p-4 pe-12">
      <button type="button" onClick={close} aria-label={t("Close tips")} className="absolute end-2 top-2 grid h-9 w-9 place-items-center rounded-lg text-[var(--green-dark)] hover:bg-white/60"><X className="h-5 w-5" /></button>
      <p className="flex items-center gap-2 font-black text-[var(--green-dark)]"><ShieldCheck className="h-5 w-5" /> {t("Before you start")}</p>
      <ul className="mt-2 list-disc space-y-1 ps-5 text-sm font-semibold text-[var(--navy)]">
        {CHAT_TIPS.map((tip) => <li key={tip}>{t(tip)}</li>)}
      </ul>
      <Link href="/help" className="mt-2 inline-block text-sm font-black text-[var(--orange-text)] underline">{t("Read the full Student Help Center")}</Link>
    </div>
  )
}
