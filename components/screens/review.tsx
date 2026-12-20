"use client"

/** Reviewer workspace: licence status of sources, the entry review queue, and native-speaker suggestions. */
import { FormEvent, useCallback, useEffect, useState } from "react"
import { CheckCircle2, FileWarning, Lock, Pencil, ThumbsDown, XCircle } from "lucide-react"

import { useAuth } from "@/components/auth-provider"
import { useT } from "@/components/i18n-provider"
import { useReauth } from "@/components/screens/family"
import { Card, EmptyState, ErrorState, LoadingState, SuccessState } from "@/components/shell"
import { api, ApiError, ContentSource, ReviewEntry, Suggestion } from "@/lib/api"
import { cn } from "@/lib/utils"
import { TOPIC_NAMES } from "@/components/screens/siltigna"
import { RecordPronunciation } from "@/components/pronunciation"

function errorText(e: unknown) {
  if (e instanceof ApiError) return e.mfaSetupRequired ? "Turn on 2-step verification on your Profile page first." : e.message
  return "Something went wrong."
}

const STATUS_STYLE: Record<string, string> = {
  unreviewed: "bg-[var(--soft-blue)] text-[var(--navy)]",
  approved: "bg-[var(--success-bg)] text-[var(--green-dark)]",
  needs_changes: "bg-[var(--warning-bg)] text-[var(--orange-text)]",
  rejected: "bg-red-50 text-[var(--error)]",
  pending_permission: "bg-[var(--warning-bg)] text-[var(--orange-text)]",
  licensed: "bg-[var(--success-bg)] text-[var(--green-dark)]",
  own_content: "bg-[var(--success-bg)] text-[var(--green-dark)]",
  public_domain: "bg-[var(--success-bg)] text-[var(--green-dark)]",
}

function Pill({ value }: { value: string }) {
  const t = useT()
  return <span className={cn("rounded-full px-2.5 py-1 text-xs font-bold", STATUS_STYLE[value] ?? "bg-[var(--soft-blue)]")}>{t(value.replace("_", " "))}</span>
}

export function ReviewScreen() {
  const t = useT()
  const { can } = useAuth()
  const [tab, setTab] = useState<"queue" | "sources" | "suggestions">("queue")
  if (!can("content:review")) return <EmptyState title={t("Reviewers only")} text={t("This page is for curriculum and language reviewers.")} />
  return (
    <div className="space-y-5">
      <h1 className="text-3xl font-black text-[var(--navy)]">{t("Siltigna content review")}</h1>
      <div className="flex flex-wrap gap-2" role="tablist">
        {([["queue", "Review queue"], ["suggestions", "Suggestions"], ["sources", "Sources & licences"]] as const).map(([k, l]) => (
          <button key={k} type="button" role="tab" aria-selected={tab === k} onClick={() => setTab(k)} className={cn("rounded-xl px-4 py-2 text-sm font-bold", tab === k ? "bg-[var(--navy)] text-white" : "border border-[var(--border)] bg-white text-[var(--navy)]")}>{t(l)}</button>
        ))}
      </div>
      {tab === "queue" && <Queue />}
      {tab === "sources" && <Sources canLicense={can("content:license")} />}
      {tab === "suggestions" && <Suggestions />}
    </div>
  )
}

function Queue() {
  const t = useT()
  const [status, setStatus] = useState("unreviewed")
  const [type, setType] = useState("")
  const [q, setQ] = useState("")
  const [offset, setOffset] = useState(0)
  const [data, setData] = useState<{ total: number; items: ReviewEntry[] } | null>(null)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback((off = 0) => {
    setData(null)
    setOffset(off)
    api.reviewEntries({ status, entry_type: type, q, offset: off }).then(setData).catch((e) => setError(errorText(e)))
  }, [status, type, q])
  useEffect(() => { load(0) }, [status, type])

  return (
    <div className="space-y-4">
      <Card className="flex flex-wrap items-end gap-3">
        <label className="text-sm font-bold text-[var(--navy)]">{t("Status")}
          <select value={status} onChange={(e) => setStatus(e.target.value)} className="mt-1 block h-10 rounded-lg border border-[var(--border)] px-2">
            {["unreviewed", "needs_changes", "approved", "rejected"].map((s) => <option key={s} value={s}>{t(s.replace("_", " "))}</option>)}
          </select>
        </label>
        <label className="text-sm font-bold text-[var(--navy)]">{t("Type")}
          <select value={type} onChange={(e) => setType(e.target.value)} className="mt-1 block h-10 rounded-lg border border-[var(--border)] px-2">
            <option value="">{t("All")}</option><option value="word">{t("Words")}</option><option value="phrase">{t("Phrases")}</option><option value="proverb">{t("Proverbs")}</option>
          </select>
        </label>
        <form method="post" onSubmit={(e) => { e.preventDefault(); load(0) }} className="flex flex-1 gap-2">
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("Search")} aria-label={t("Search entries")} className="font-ethiopic h-10 min-w-0 flex-1 rounded-lg border border-[var(--border)] px-3" />
          <button type="submit" className="btn-secondary min-h-0 px-4">{t("Go")}</button>
        </form>
      </Card>
      {error && <ErrorState message={error} />}
      {!data && !error && <LoadingState />}
      {data && data.items.length === 0 && <p className="font-semibold text-[var(--text-secondary)]">{t("Nothing here. 🎉")}</p>}
      {data && data.items.map((e) => (
        <ReviewCard
          key={e.id}
          entry={e}
          // Entries that leave the current filter (e.g. approved from the "unreviewed" queue) drop out of the list.
          onDone={(u) => setData((d) => d && (u.review_status === status
            ? { ...d, items: d.items.map((x) => (x.id === u.id ? u : x)) }
            : { total: d.total - 1, items: d.items.filter((x) => x.id !== u.id) }))}
        />
      ))}
      {data && data.total > 20 && (
        <div className="flex items-center justify-between text-sm font-bold text-[var(--navy)]">
          <button type="button" disabled={offset === 0} onClick={() => load(Math.max(0, offset - 20))} className="btn-secondary min-h-0 px-4 py-2">{t("Previous")}</button>
          <span>{t("{from}–{to} of {total}", { from: offset + 1, to: Math.min(offset + 20, data.total), total: data.total.toLocaleString() })}</span>
          <button type="button" disabled={offset + 20 >= data.total} onClick={() => load(offset + 20)} className="btn-secondary min-h-0 px-4 py-2">{t("Next")}</button>
        </div>
      )}
    </div>
  )
}

function ReviewCard({ entry, onDone }: { entry: ReviewEntry; onDone: (e: ReviewEntry) => void }) {
  const t = useT()
  const [editing, setEditing] = useState(false)
  const [comment, setComment] = useState("")
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  async function act(action: string, edits?: Record<string, string | null>) {
    setBusy(true)
    setError(null)
    try {
      onDone(await api.reviewEntry(entry.id, { action, comment, edits }))
      setEditing(false)
      setComment("")
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }

  function saveEdits(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const f = new FormData(event.currentTarget)
    const edits: Record<string, string | null> = {}
    for (const k of ["siltigna_text", "amharic_text", "english_text", "part_of_speech", "example_siltigna", "example_amharic", "dialect"]) edits[k] = String(f.get(k) ?? "")
    edits.topic = String(f.get("topic") ?? "") || null
    void act("edit", edits)
  }

  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2 text-xs font-bold text-[var(--text-secondary)]">
          <Pill value={entry.review_status} /> <span>{t(entry.entry_type)}</span> <span>v{entry.version}</span> <span>{entry.source_ref}</span>
          {!["licensed", "own_content", "public_domain"].includes(entry.license_status) && <span className="inline-flex items-center gap-1 text-[var(--orange-text)]"><Lock className="h-3 w-3" /> {t("source not licensed — hidden from students")}</span>}
        </div>
      </div>
      {error && <ErrorState message={error} />}
      {editing ? (
        <form method="post" onSubmit={saveEdits} className="grid gap-2 sm:grid-cols-2">
          {([["siltigna_text", "Siltigna"], ["amharic_text", "Amharic"], ["english_text", "English (verified)"], ["part_of_speech", "Part of speech"], ["example_siltigna", "Example (Siltigna)"], ["example_amharic", "Example (Amharic)"], ["dialect", "Dialect / variant"]] as const).map(([k, l]) => (
            <label key={k} className="text-xs font-bold text-[var(--navy)]">{t(l)}<input name={k} defaultValue={(entry[k] as string | null) ?? ""} className="font-ethiopic mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-2 text-sm" /></label>
          ))}
          <label className="text-xs font-bold text-[var(--navy)]">{t("Topic")}
            <select name="topic" defaultValue={entry.topic ?? ""} className="mt-1 h-10 w-full rounded-lg border border-[var(--border)] bg-white px-2 text-sm">
              <option value="">{t("No topic")}</option>
              {Object.entries(TOPIC_NAMES).map(([k, l]) => <option key={k} value={k}>{t(l)}</option>)}
            </select>
          </label>
          <div className="flex gap-2 sm:col-span-2">
            <button type="submit" disabled={busy} className="btn-primary min-h-0 px-4 py-2">{t("Save edit")}</button>
            <button type="button" onClick={() => setEditing(false)} className="btn-secondary min-h-0 px-4 py-2">{t("Cancel")}</button>
          </div>
        </form>
      ) : (
        <div className="space-y-1">
          <p className="font-ethiopic text-xl font-black text-[var(--navy)]">{entry.siltigna_text}</p>
          <p className="font-ethiopic font-semibold text-[var(--text-secondary)]">አማርኛ: {entry.amharic_text}{entry.sense ? ` (${t("sense {n}", { n: entry.sense })})` : ""}{entry.part_of_speech ? ` · ${entry.part_of_speech}` : ""}{entry.parent_headword ? ` · ${t("under {word}", { word: entry.parent_headword })}` : ""}</p>
          {entry.english_text && <p className="text-sm font-semibold">{t("English: {text}", { text: entry.english_text })}</p>}
          {entry.example_siltigna && <p className="font-ethiopic text-sm italic">“{entry.example_siltigna}” — {entry.example_amharic}</p>}
          {entry.note && <p className="font-ethiopic text-sm text-[var(--text-secondary)]">{entry.note}</p>}
          {entry.see_also && <p className="font-ethiopic text-xs text-[var(--text-secondary)]">{t("See also: {words}", { words: entry.see_also })}</p>}
        </div>
      )}
      {!editing && <RecordPronunciation entry={entry} onSaved={onDone} />}
      {!editing && (
        <>
          <input value={comment} onChange={(e) => setComment(e.target.value)} maxLength={2000} placeholder={t("Comment (required to reject or request changes)")} aria-label={t("Review comment")} className="h-10 w-full rounded-lg border border-[var(--border)] px-3 text-sm" />
          <div className="flex flex-wrap gap-2">
            <button type="button" disabled={busy} onClick={() => void act("approve")} className="btn-primary inline-flex min-h-0 items-center gap-1 px-4 py-2"><CheckCircle2 className="h-4 w-4" /> {t("Approve")}</button>
            <button type="button" disabled={busy} onClick={() => setEditing(true)} className="btn-secondary inline-flex min-h-0 items-center gap-1 px-4 py-2"><Pencil className="h-4 w-4" /> {t("Edit")}</button>
            <button type="button" disabled={busy} onClick={() => void act("needs_changes")} className="btn-secondary inline-flex min-h-0 items-center gap-1 px-4 py-2"><FileWarning className="h-4 w-4" /> {t("Needs changes")}</button>
            <button type="button" disabled={busy} onClick={() => void act("reject")} className="btn-secondary inline-flex min-h-0 items-center gap-1 px-4 py-2 text-[var(--error)]"><ThumbsDown className="h-4 w-4" /> {t("Reject")}</button>
          </div>
        </>
      )}
    </Card>
  )
}

function Sources({ canLicense }: { canLicense: boolean }) {
  const t = useT()
  const [rows, setRows] = useState<ContentSource[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => { api.reviewSources().then(setRows).catch((e) => setError(errorText(e))) }, [])
  if (error) return <ErrorState message={error} />
  if (!rows) return <LoadingState />
  if (rows.length === 0) return <Card><EmptyState title={t("No sources imported")} text={`${t("Run the importer on the server:")} python -m app.siltigna.importer lexicon <file.pdf>`} /></Card>
  return <div className="space-y-4">{rows.map((s) => <SourceCard key={s.id} s={s} canLicense={canLicense} onSaved={(u) => setRows((r) => r?.map((x) => (x.id === u.id ? u : x)) ?? r)} />)}</div>
}

function SourceCard({ s, canLicense, onSaved }: { s: ContentSource; canLicense: boolean; onSaved: (s: ContentSource) => void }) {
  const t = useT()
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [status, setStatus] = useState(s.license_status)
  const { run, prompt } = useReauth()
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const f = new FormData(event.currentTarget)
    setBusy(true)
    setMsg(null)
    setError(null)
    try {
      await run(async () => {
        onSaved(await api.recordLicense(s.id, { license_status: status, permission_reference: String(f.get("ref") || ""), license_notes: String(f.get("notes") || "") }))
        setMsg(t("Licence status saved."))
      })
    } catch (e) {
      setError(errorText(e))
    } finally {
      setBusy(false)
    }
  }
  const total = Object.values(s.counts).reduce((a, b) => a + b, 0)
  return (
    <Card className="space-y-3">
      {prompt}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-ethiopic text-lg font-black text-[var(--navy)]">{s.title}</h2>
        <Pill value={s.license_status} />
      </div>
      <p className="text-sm font-semibold text-[var(--text-secondary)]">{s.author}{s.year ? `, ${s.year}` : ""} · {t("{n} entries:", { n: total.toLocaleString() })} {Object.entries(s.counts).map(([k, v]) => `${v.toLocaleString()} ${t(k.replace("_", " "))}`).join(", ")}</p>
      {s.license_notes && <p className="text-sm font-semibold text-[var(--navy)]">{s.license_notes}</p>}
      {s.permission_reference && <p className="text-sm font-semibold text-[var(--green-dark)]">{t("Permission: {ref}", { ref: s.permission_reference })}</p>}
      {msg && <SuccessState message={msg} />}
      {error && <ErrorState message={error} />}
      {canLicense ? (
        <form method="post" onSubmit={save} className="grid gap-2 sm:grid-cols-[180px_1fr_auto] sm:items-end">
          <label className="text-xs font-bold text-[var(--navy)]">{t("Licence status")}
            <select value={status} onChange={(e) => setStatus(e.target.value)} className="mt-1 block h-10 w-full rounded-lg border border-[var(--border)] px-2 text-sm">
              {["pending_permission", "licensed", "public_domain", "own_content", "rejected"].map((x) => <option key={x} value={x}>{t(x.replace("_", " "))}</option>)}
            </select>
          </label>
          <label className="text-xs font-bold text-[var(--navy)]">{t("Written permission (who, date, reference)")}<input name="ref" defaultValue={s.permission_reference} maxLength={255} className="mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-2 text-sm" /></label>
          <button type="submit" disabled={busy} className="btn-primary min-h-0 px-4 py-2">{t("Save")}</button>
          <input type="hidden" name="notes" value={s.license_notes} />
        </form>
      ) : (
        <p className="text-xs font-semibold text-[var(--text-secondary)]">{t("Only an administrator can record licences.")}</p>
      )}
    </Card>
  )
}

function Suggestions() {
  const t = useT()
  const [rows, setRows] = useState<Suggestion[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const load = () => { api.reviewSuggestions().then(setRows).catch((e) => setError(errorText(e))) }
  useEffect(load, [])
  if (error) return <ErrorState message={error} />
  if (!rows) return <LoadingState />
  if (rows.length === 0) return <p className="font-semibold text-[var(--text-secondary)]">{t("No open suggestions.")}</p>
  async function handle(id: string, action: "accept" | "reject") {
    try {
      await api.handleSuggestion(id, action)
      setRows((r) => r?.filter((x) => x.id !== id) ?? r)
    } catch (e) {
      setError(errorText(e))
    }
  }
  return (
    <div className="space-y-3">
      {rows.map((s) => (
        <Card key={s.id} className="space-y-2">
          <p className="text-xs font-bold text-[var(--text-secondary)]">{s.entry_id ? t("Correction to an existing entry") : s.prompt_key ? t("Answer to a phrase request") : t("New entry")}{s.topic ? ` · ${t(TOPIC_NAMES[s.topic] ?? s.topic)}` : ""} · {new Date(s.created_at).toLocaleDateString()}</p>
          {s.current && <p className="font-ethiopic text-sm text-[var(--text-secondary)]">{t("Now:")} {s.current.siltigna_text} — {s.current.amharic_text}</p>}
          <p className="font-ethiopic font-bold text-[var(--navy)]">{t("Proposed:")} {[s.siltigna_text, s.amharic_text, s.english_text].filter(Boolean).join(" — ") || t("(comment only)")}</p>
          {s.comment && <p className="text-sm font-semibold text-[var(--text-secondary)]">“{s.comment}”</p>}
          <div className="flex gap-2">
            <button type="button" onClick={() => void handle(s.id, "accept")} className="btn-primary inline-flex min-h-0 items-center gap-1 px-4 py-2"><CheckCircle2 className="h-4 w-4" /> {t("Accept (goes to queue)")}</button>
            <button type="button" onClick={() => void handle(s.id, "reject")} className="btn-secondary inline-flex min-h-0 items-center gap-1 px-4 py-2"><XCircle className="h-4 w-4" /> {t("Reject")}</button>
          </div>
        </Card>
      ))}
    </div>
  )
}
