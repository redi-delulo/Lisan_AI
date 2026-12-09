"use client"

/** Reviewer workspace: licence status of sources, the entry review queue, and native-speaker suggestions. */
import { FormEvent, useCallback, useEffect, useState } from "react"
import { CheckCircle2, FileWarning, Lock, Pencil, ThumbsDown, XCircle } from "lucide-react"

import { useAuth } from "@/components/auth-provider"
import { useReauth } from "@/components/screens/family"
import { Card, EmptyState, ErrorState, LoadingState, SuccessState } from "@/components/shell"
import { api, ApiError, ContentSource, ReviewEntry, Suggestion } from "@/lib/api"
import { cn } from "@/lib/utils"

function errorText(e: unknown) {
  if (e instanceof ApiError) return e.mfaSetupRequired ? "Turn on 2-step verification on your Profile page first." : e.message
  return "Something went wrong."
}

const STATUS_STYLE: Record<string, string> = {
  unreviewed: "bg-[var(--soft-blue)] text-[var(--navy)]",
  approved: "bg-[var(--success-bg)] text-[var(--green-dark)]",
  needs_changes: "bg-[var(--warning-bg)] text-[var(--orange-dark)]",
  rejected: "bg-red-50 text-[var(--error)]",
  pending_permission: "bg-[var(--warning-bg)] text-[var(--orange-dark)]",
  licensed: "bg-[var(--success-bg)] text-[var(--green-dark)]",
  own_content: "bg-[var(--success-bg)] text-[var(--green-dark)]",
  public_domain: "bg-[var(--success-bg)] text-[var(--green-dark)]",
}

function Pill({ value }: { value: string }) {
  return <span className={cn("rounded-full px-2.5 py-1 text-xs font-bold", STATUS_STYLE[value] ?? "bg-[var(--soft-blue)]")}>{value.replace("_", " ")}</span>
}

export function ReviewScreen() {
  const { can } = useAuth()
  const [tab, setTab] = useState<"queue" | "sources" | "suggestions">("queue")
  if (!can("content:review")) return <EmptyState title="Reviewers only" text="This page is for curriculum and language reviewers." />
  return (
    <div className="space-y-5">
      <h1 className="text-3xl font-black text-[var(--navy)]">Siltigna content review</h1>
      <div className="flex flex-wrap gap-2" role="tablist">
        {([["queue", "Review queue"], ["suggestions", "Suggestions"], ["sources", "Sources & licences"]] as const).map(([k, l]) => (
          <button key={k} type="button" role="tab" aria-selected={tab === k} onClick={() => setTab(k)} className={cn("rounded-xl px-4 py-2 text-sm font-bold", tab === k ? "bg-[var(--navy)] text-white" : "border border-[var(--border)] bg-white text-[var(--navy)]")}>{l}</button>
        ))}
      </div>
      {tab === "queue" && <Queue />}
      {tab === "sources" && <Sources canLicense={can("content:license")} />}
      {tab === "suggestions" && <Suggestions />}
    </div>
  )
}

function Queue() {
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
        <label className="text-sm font-bold text-[var(--navy)]">Status
          <select value={status} onChange={(e) => setStatus(e.target.value)} className="mt-1 block h-10 rounded-lg border border-[var(--border)] px-2">
            {["unreviewed", "needs_changes", "approved", "rejected"].map((s) => <option key={s} value={s}>{s.replace("_", " ")}</option>)}
          </select>
        </label>
        <label className="text-sm font-bold text-[var(--navy)]">Type
          <select value={type} onChange={(e) => setType(e.target.value)} className="mt-1 block h-10 rounded-lg border border-[var(--border)] px-2">
            <option value="">All</option><option value="word">Words</option><option value="phrase">Phrases</option><option value="proverb">Proverbs</option>
          </select>
        </label>
        <form onSubmit={(e) => { e.preventDefault(); load(0) }} className="flex flex-1 gap-2">
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search" aria-label="Search entries" className="font-ethiopic h-10 min-w-0 flex-1 rounded-lg border border-[var(--border)] px-3" />
          <button type="submit" className="btn-secondary min-h-0 px-4">Go</button>
        </form>
      </Card>
      {error && <ErrorState message={error} />}
      {!data && !error && <LoadingState />}
      {data && data.items.length === 0 && <p className="font-semibold text-[var(--text-secondary)]">Nothing here. 🎉</p>}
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
          <button type="button" disabled={offset === 0} onClick={() => load(Math.max(0, offset - 20))} className="btn-secondary min-h-0 px-4 py-2">Previous</button>
          <span>{offset + 1}–{Math.min(offset + 20, data.total)} of {data.total.toLocaleString()}</span>
          <button type="button" disabled={offset + 20 >= data.total} onClick={() => load(offset + 20)} className="btn-secondary min-h-0 px-4 py-2">Next</button>
        </div>
      )}
    </div>
  )
}

function ReviewCard({ entry, onDone }: { entry: ReviewEntry; onDone: (e: ReviewEntry) => void }) {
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
    void act("edit", edits)
  }

  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2 text-xs font-bold text-[var(--text-secondary)]">
          <Pill value={entry.review_status} /> <span>{entry.entry_type}</span> <span>v{entry.version}</span> <span>{entry.source_ref}</span>
          {!["licensed", "own_content", "public_domain"].includes(entry.license_status) && <span className="inline-flex items-center gap-1 text-[var(--orange-dark)]"><Lock className="h-3 w-3" /> source not licensed — hidden from students</span>}
        </div>
      </div>
      {error && <ErrorState message={error} />}
      {editing ? (
        <form onSubmit={saveEdits} className="grid gap-2 sm:grid-cols-2">
          {([["siltigna_text", "Siltigna"], ["amharic_text", "Amharic"], ["english_text", "English (verified)"], ["part_of_speech", "Part of speech"], ["example_siltigna", "Example (Siltigna)"], ["example_amharic", "Example (Amharic)"], ["dialect", "Dialect / variant"]] as const).map(([k, l]) => (
            <label key={k} className="text-xs font-bold text-[var(--navy)]">{l}<input name={k} defaultValue={(entry[k] as string | null) ?? ""} className="font-ethiopic mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-2 text-sm" /></label>
          ))}
          <div className="flex gap-2 sm:col-span-2">
            <button type="submit" disabled={busy} className="btn-primary min-h-0 px-4 py-2">Save edit</button>
            <button type="button" onClick={() => setEditing(false)} className="btn-secondary min-h-0 px-4 py-2">Cancel</button>
          </div>
        </form>
      ) : (
        <div className="space-y-1">
          <p className="font-ethiopic text-xl font-black text-[var(--navy)]">{entry.siltigna_text}</p>
          <p className="font-ethiopic font-semibold text-[var(--text-secondary)]">አማርኛ: {entry.amharic_text}{entry.sense ? ` (sense ${entry.sense})` : ""}{entry.part_of_speech ? ` · ${entry.part_of_speech}` : ""}{entry.parent_headword ? ` · under ${entry.parent_headword}` : ""}</p>
          {entry.english_text && <p className="text-sm font-semibold">English: {entry.english_text}</p>}
          {entry.example_siltigna && <p className="font-ethiopic text-sm italic">“{entry.example_siltigna}” — {entry.example_amharic}</p>}
          {entry.note && <p className="font-ethiopic text-sm text-[var(--text-secondary)]">{entry.note}</p>}
          {entry.see_also && <p className="font-ethiopic text-xs text-[var(--text-secondary)]">See also: {entry.see_also}</p>}
        </div>
      )}
      {!editing && (
        <>
          <input value={comment} onChange={(e) => setComment(e.target.value)} maxLength={2000} placeholder="Comment (required to reject or request changes)" aria-label="Review comment" className="h-10 w-full rounded-lg border border-[var(--border)] px-3 text-sm" />
          <div className="flex flex-wrap gap-2">
            <button type="button" disabled={busy} onClick={() => void act("approve")} className="btn-primary inline-flex min-h-0 items-center gap-1 px-4 py-2"><CheckCircle2 className="h-4 w-4" /> Approve</button>
            <button type="button" disabled={busy} onClick={() => setEditing(true)} className="btn-secondary inline-flex min-h-0 items-center gap-1 px-4 py-2"><Pencil className="h-4 w-4" /> Edit</button>
            <button type="button" disabled={busy} onClick={() => void act("needs_changes")} className="btn-secondary inline-flex min-h-0 items-center gap-1 px-4 py-2"><FileWarning className="h-4 w-4" /> Needs changes</button>
            <button type="button" disabled={busy} onClick={() => void act("reject")} className="btn-secondary inline-flex min-h-0 items-center gap-1 px-4 py-2 text-[var(--error)]"><ThumbsDown className="h-4 w-4" /> Reject</button>
          </div>
        </>
      )}
    </Card>
  )
}

function Sources({ canLicense }: { canLicense: boolean }) {
  const [rows, setRows] = useState<ContentSource[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => { api.reviewSources().then(setRows).catch((e) => setError(errorText(e))) }, [])
  if (error) return <ErrorState message={error} />
  if (!rows) return <LoadingState />
  if (rows.length === 0) return <Card><EmptyState title="No sources imported" text="Run the importer on the server: python -m app.siltigna.importer lexicon <file.pdf>" /></Card>
  return <div className="space-y-4">{rows.map((s) => <SourceCard key={s.id} s={s} canLicense={canLicense} onSaved={(u) => setRows((r) => r?.map((x) => (x.id === u.id ? u : x)) ?? r)} />)}</div>
}

function SourceCard({ s, canLicense, onSaved }: { s: ContentSource; canLicense: boolean; onSaved: (s: ContentSource) => void }) {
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
        setMsg("Licence status saved.")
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
      <p className="text-sm font-semibold text-[var(--text-secondary)]">{s.author}{s.year ? `, ${s.year}` : ""} · {total.toLocaleString()} entries: {Object.entries(s.counts).map(([k, v]) => `${v.toLocaleString()} ${k.replace("_", " ")}`).join(", ")}</p>
      {s.license_notes && <p className="text-sm font-semibold text-[var(--navy)]">{s.license_notes}</p>}
      {s.permission_reference && <p className="text-sm font-semibold text-[var(--green-dark)]">Permission: {s.permission_reference}</p>}
      {msg && <SuccessState message={msg} />}
      {error && <ErrorState message={error} />}
      {canLicense ? (
        <form onSubmit={save} className="grid gap-2 sm:grid-cols-[180px_1fr_auto] sm:items-end">
          <label className="text-xs font-bold text-[var(--navy)]">Licence status
            <select value={status} onChange={(e) => setStatus(e.target.value)} className="mt-1 block h-10 w-full rounded-lg border border-[var(--border)] px-2 text-sm">
              {["pending_permission", "licensed", "public_domain", "own_content", "rejected"].map((x) => <option key={x} value={x}>{x.replace("_", " ")}</option>)}
            </select>
          </label>
          <label className="text-xs font-bold text-[var(--navy)]">Written permission (who, date, reference)<input name="ref" defaultValue={s.permission_reference} maxLength={255} className="mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-2 text-sm" /></label>
          <button type="submit" disabled={busy} className="btn-primary min-h-0 px-4 py-2">Save</button>
          <input type="hidden" name="notes" value={s.license_notes} />
        </form>
      ) : (
        <p className="text-xs font-semibold text-[var(--text-secondary)]">Only an administrator can record licences.</p>
      )}
    </Card>
  )
}

function Suggestions() {
  const [rows, setRows] = useState<Suggestion[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  const load = () => { api.reviewSuggestions().then(setRows).catch((e) => setError(errorText(e))) }
  useEffect(load, [])
  if (error) return <ErrorState message={error} />
  if (!rows) return <LoadingState />
  if (rows.length === 0) return <p className="font-semibold text-[var(--text-secondary)]">No open suggestions.</p>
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
          <p className="text-xs font-bold text-[var(--text-secondary)]">{s.entry_id ? "Correction to an existing entry" : "New entry"} · {new Date(s.created_at).toLocaleDateString()}</p>
          {s.current && <p className="font-ethiopic text-sm text-[var(--text-secondary)]">Now: {s.current.siltigna_text} — {s.current.amharic_text}</p>}
          <p className="font-ethiopic font-bold text-[var(--navy)]">Proposed: {[s.siltigna_text, s.amharic_text, s.english_text].filter(Boolean).join(" — ") || "(comment only)"}</p>
          {s.comment && <p className="text-sm font-semibold text-[var(--text-secondary)]">“{s.comment}”</p>}
          <div className="flex gap-2">
            <button type="button" onClick={() => void handle(s.id, "accept")} className="btn-primary inline-flex min-h-0 items-center gap-1 px-4 py-2"><CheckCircle2 className="h-4 w-4" /> Accept (goes to queue)</button>
            <button type="button" onClick={() => void handle(s.id, "reject")} className="btn-secondary inline-flex min-h-0 items-center gap-1 px-4 py-2"><XCircle className="h-4 w-4" /> Reject</button>
          </div>
        </Card>
      ))}
    </div>
  )
}
