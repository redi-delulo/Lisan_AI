"use client"

/** Certificates (earned from real results), the public certificate check, and private lesson notes. */
import Link from "next/link"
import { useRouter, useSearchParams } from "next/navigation"
import { FormEvent, useEffect, useState } from "react"
import { Award, NotebookPen, Printer, SearchCheck, ShieldAlert, ShieldCheck } from "lucide-react"

import { useT } from "@/components/i18n-provider"
import { Card, EmptyState, ErrorState, LoadingState, SuccessState } from "@/components/shell"
import { api, ApiError, Booking, Certificate, CertificateCheck } from "@/lib/api"

function errorText(e: unknown) {
  return e instanceof ApiError ? e.message : "Something went wrong. Please try again."
}

function dateOf(iso: string) {
  return new Date(iso).toLocaleDateString(undefined, { day: "numeric", month: "long", year: "numeric" })
}

function useTitle() {
  const t = useT()
  return (c: Pick<Certificate, "kind" | "title" | "streak_days">) => (c.kind === "streak" && c.streak_days ? t("{n}-day learning streak", { n: c.streak_days }) : c.title)
}

function checkLink(code: string) {
  return typeof window === "undefined" ? `/verify?code=${code}` : `${window.location.origin}/verify?code=${encodeURIComponent(code)}`
}

/** A short list for the Profile page. */
export function CertificatesCard() {
  const t = useT()
  const title = useTitle()
  const [list, setList] = useState<Certificate[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => { api.myCertificates().then(setList).catch((e) => setError(errorText(e))) }, [])
  return (
    <Card className="space-y-2">
      <h2 className="flex items-center gap-2 text-lg font-black text-[var(--navy)]"><Award className="h-5 w-5 text-[var(--orange)]" /> {t("Certificates")}</h2>
      {error && <ErrorState message={error} />}
      {!list && !error && <LoadingState />}
      {list && list.length === 0 && <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("Pass a mock exam, or keep a 30-day learning streak, to earn a certificate.")}</p>}
      {list && list.length > 0 && (
        <ul className="space-y-1">
          {list.slice(0, 3).map((c) => <li key={c.code} className="text-sm font-bold text-[var(--navy)]">{title(c)} · <span className="text-[var(--text-secondary)]">{dateOf(c.issued_at)}</span></li>)}
        </ul>
      )}
      <Link href="/certificates" className="btn-secondary inline-flex min-h-0 items-center px-4 py-2 text-sm">{t("All certificates")}</Link>
    </Card>
  )
}

export function CertificatesScreen() {
  const t = useT()
  const title = useTitle()
  const params = useSearchParams()
  const router = useRouter()
  const code = params?.get("code") ?? ""
  const [list, setList] = useState<Certificate[] | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => { api.myCertificates().then(setList).catch((e) => setError(errorText(e))) }, [])
  const open = list?.find((c) => c.code === code)
  if (error) return <ErrorState message={error} />
  if (!list) return <LoadingState />
  if (open) {
    return (
      <div className="space-y-3">
        <div className="no-print flex flex-wrap gap-2">
          <button type="button" onClick={() => router.push("/certificates")} className="btn-secondary min-h-0 px-4 py-2 text-sm">{t("Back")}</button>
          <button type="button" onClick={() => window.print()} className="btn-primary inline-flex min-h-0 items-center gap-2 px-4 py-2 text-sm"><Printer className="h-4 w-4" /> {t("Print or save as PDF")}</button>
        </div>
        {open.revoked && <ErrorState message={t("This certificate was taken back by our team.")} />}
        <section data-testid="certificate" className="print-area mx-auto max-w-3xl rounded-3xl border-8 border-double border-[var(--orange)] bg-white p-8 text-center shadow-sm sm:p-12">
          <p className="text-sm font-black uppercase tracking-[0.3em] text-[var(--orange-text)]">Lisan AI Tutor</p>
          <h1 className="mt-4 text-3xl font-black text-[var(--navy)] sm:text-4xl">{t("Certificate of achievement")}</h1>
          <p className="mt-6 text-sm font-semibold text-[var(--text-secondary)]">{t("This certifies that")}</p>
          <p className="mt-2 text-3xl font-black text-[var(--navy)]" dir="auto">{open.holder_name}</p>
          <p className="mt-6 text-sm font-semibold text-[var(--text-secondary)]">{open.kind === "streak" ? t("kept learning every day for") : t("passed the mock exam")}</p>
          <p className="mt-2 text-2xl font-black text-[var(--navy)]" dir="auto">{title(open)}</p>
          {open.detail && <p className="mt-1 font-bold text-[var(--navy)]" dir="auto">{open.detail}</p>}
          <p className="mt-6 font-semibold text-[var(--navy)]">{dateOf(open.issued_at)}</p>
          <p className="mt-8 text-xs font-semibold text-[var(--text-secondary)]">{t("Check this certificate at {link}", { link: checkLink(open.code) })}</p>
          <p className="mt-1 font-mono text-sm font-black tracking-widest text-[var(--navy)]">{open.code}</p>
        </section>
      </div>
    )
  }
  return (
    <div className="space-y-4">
      <div>
        <h1 className="flex items-center gap-2 text-2xl font-black text-[var(--navy)]"><Award className="h-6 w-6 text-[var(--orange)]" /> {t("Certificates")}</h1>
        <p className="mt-1 text-sm font-semibold text-[var(--text-secondary)]">{t("Earned from real results: passing a mock exam, or a learning streak of 30, 100 or 365 days. Anyone you show a certificate to can check its code.")}</p>
      </div>
      {list.length === 0 && <EmptyState title={t("No certificates yet")} text={t("Pass a mock exam, or keep a 30-day learning streak, to earn a certificate.")} />}
      {list.map((c) => (
        <Card key={c.code} className="flex flex-wrap items-center justify-between gap-2 p-4">
          <div>
            <p className="font-black text-[var(--navy)]" dir="auto">{title(c)}</p>
            <p className="text-sm font-semibold text-[var(--text-secondary)]">{c.detail && <span dir="auto">{c.detail} · </span>}{dateOf(c.issued_at)} · <span className="font-mono">{c.code}</span>{c.revoked && ` · ${t("Taken back")}`}</p>
          </div>
          <Link href={`/certificates?code=${encodeURIComponent(c.code)}`} className="btn-secondary min-h-0 px-4 py-2 text-sm">{t("Open")}</Link>
        </Card>
      ))}
    </div>
  )
}

/** Public: check that a certificate is real. Shows the first name only. */
export function VerifyScreen() {
  const t = useT()
  const title = useTitle()
  const params = useSearchParams()
  const [code, setCode] = useState(params?.get("code") ?? "")
  const [res, setRes] = useState<CertificateCheck | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  async function check(c: string) {
    if (!c.trim()) return
    setBusy(true)
    setError(null)
    setRes(null)
    try { setRes(await api.checkCertificate(c.trim())) } catch (e) { setError(errorText(e)) } finally { setBusy(false) }
  }
  useEffect(() => { const c = params?.get("code"); if (c) void check(c) }, [params]) // eslint-disable-line react-hooks/exhaustive-deps
  function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    void check(code)
  }
  return (
    <div className="mx-auto max-w-xl space-y-4">
      <h1 className="flex items-center gap-2 text-2xl font-black text-[var(--navy)]"><SearchCheck className="h-6 w-6 text-[var(--orange)]" /> {t("Check a certificate")}</h1>
      <form method="post" onSubmit={submit} className="flex flex-wrap gap-2">
        <input name="certificate_code" value={code} onChange={(e) => setCode(e.target.value.toUpperCase())} maxLength={16} placeholder="ABCD-EFGH-JKLM" aria-label={t("Certificate code")} className="h-11 min-w-0 flex-1 rounded-lg border border-[var(--border)] px-3 font-mono text-sm font-bold" />
        <button type="submit" disabled={busy} className="btn-primary min-h-0 px-5 py-2.5">{t("Check")}</button>
      </form>
      {error && <ErrorState message={error} />}
      {res && (
        <Card className="space-y-1" data-testid="check-result">
          <p className={`flex items-center gap-2 font-black ${res.valid ? "text-[var(--green-dark)]" : "text-[var(--error)]"}`}>
            {res.valid ? <ShieldCheck className="h-5 w-5" /> : <ShieldAlert className="h-5 w-5" />} {res.valid ? t("This certificate is real.") : t("This certificate was taken back and is not valid.")}
          </p>
          <p className="font-bold text-[var(--navy)]" dir="auto">{res.first_name} · {title(res)}</p>
          {res.detail && <p className="text-sm font-semibold text-[var(--navy)]" dir="auto">{res.detail}</p>}
          <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("Given on {date}", { date: dateOf(res.issued_at) })}</p>
        </Card>
      )}
    </div>
  )
}

/** The student's or parent's own note on a lesson. The tutor never sees it. */
export function LessonNote({ b }: { b: Booking }) {
  const t = useT()
  const [open, setOpen] = useState(false)
  const [text, setText] = useState(b.my_note ?? "")
  const [saved, setSaved] = useState(b.my_note ?? "")
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  if (b.role === "tutor" || b.my_note === undefined) return null
  async function save(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    setMsg(null)
    try {
      const r = await api.saveLessonNote(b.id, text)
      setSaved(r.text)
      setText(r.text)
      setMsg(r.text ? t("Note saved.") : t("Note removed."))
      setOpen(false)
    } catch (err) { setError(errorText(err)) } finally { setBusy(false) }
  }
  if (!open) {
    return (
      <div className="space-y-1" data-testid="lesson-note">
        {saved && <p className="whitespace-pre-wrap rounded-lg border border-dashed border-[var(--border)] p-2 text-sm text-[var(--navy)]" dir="auto"><span className="font-black">{t("My note")}: </span>{saved}</p>}
        {msg && <SuccessState message={msg} />}
        <button type="button" onClick={() => setOpen(true)} className="inline-flex items-center gap-1.5 text-sm font-black text-[var(--navy)] underline"><NotebookPen className="h-4 w-4" /> {saved ? t("Edit my note") : t("Add a private note")}</button>
      </div>
    )
  }
  return (
    <form method="post" onSubmit={save} data-testid="lesson-note" className="space-y-2 rounded-xl border border-[var(--border)] p-3">
      <label className="block text-sm font-bold text-[var(--navy)]">{t("My note (only you can see it, not the tutor)")}
        <textarea name="lesson_note" value={text} onChange={(e) => setText(e.target.value)} maxLength={4000} rows={4} dir="auto" placeholder={t("What to ask, what you learned, what to practise…")} className="mt-1 w-full rounded-lg border border-[var(--border)] p-2 text-sm" />
      </label>
      {error && <ErrorState message={error} />}
      <div className="flex gap-2">
        <button type="submit" disabled={busy} className="btn-primary min-h-0 px-4 py-2 text-sm">{t("Save note")}</button>
        <button type="button" onClick={() => { setOpen(false); setText(saved) }} className="btn-secondary min-h-0 px-4 py-2 text-sm">{t("Cancel")}</button>
      </div>
    </form>
  )
}
