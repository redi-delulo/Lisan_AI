"use client"

/** Confirm-and-delete dialog: password + typing DELETE. Used for your own account and a child's. */
import { FormEvent, useState } from "react"
import { Trash2 } from "lucide-react"

import { ApiError } from "@/lib/api"
import { useT } from "@/components/i18n-provider"

export function DeleteAccountDialog({ title, explain, onDelete, onClose }: { title: string; explain: string[]; onDelete: (password: string) => Promise<void>; onClose: () => void }) {
  const t = useT()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [typed, setTyped] = useState("")

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setError(null)
    try {
      await onDelete(String(new FormData(event.currentTarget).get("password")))
    } catch (e) {
      setError(e instanceof ApiError ? e.message : t("Could not delete. Please try again."))
      setBusy(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 grid place-items-center bg-black/40 p-4" role="dialog" aria-modal="true" aria-label={t(title)}>
      <form method="post" onSubmit={submit} className="w-full max-w-md space-y-3 rounded-2xl bg-white p-5 shadow-xl">
        <h2 className="flex items-center gap-2 text-xl font-black text-[var(--error)]"><Trash2 className="h-6 w-6" /> {t(title)}</h2>
        <ul className="list-disc space-y-1 ps-5 text-sm font-semibold text-[var(--navy)]">{explain.map((x) => <li key={x}>{t(x)}</li>)}</ul>
        <label className="block text-sm font-bold text-[var(--navy)]">{t("Your password")}<input name="password" type="password" required autoComplete="current-password" className="mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-3" /></label>
        <label className="block text-sm font-bold text-[var(--navy)]">{t("Type DELETE to confirm")}<input value={typed} onChange={(e) => setTyped(e.target.value)} autoComplete="off" className="mt-1 h-10 w-full rounded-lg border border-[var(--border)] px-3" /></label>
        {error && <p className="text-sm font-bold text-[var(--error)]">{error}</p>}
        <div className="flex justify-end gap-2">
          <button type="button" onClick={onClose} className="btn-secondary min-h-0 px-4 py-2 text-sm">{t("Cancel")}</button>
          <button type="submit" disabled={busy || typed !== "DELETE"} className="min-h-0 rounded-xl bg-[var(--error)] px-4 py-2 text-sm font-bold text-white disabled:opacity-50">{t("Delete forever")}</button>
        </div>
      </form>
    </div>
  )
}

export const DELETE_EXPLAIN = [
  "Your name, email, sign-in and settings are removed. You are signed out everywhere.",
  "Your AI chats, practice, quiz results and learning reports are deleted.",
  "Tutors: your profile and identity documents are deleted.",
  "Payment records are kept without your name, because the law requires financial records.",
  "This cannot be undone. Download your data first if you want a copy.",
]
