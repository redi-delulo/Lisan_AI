"use client"

/** "Report" link that opens a small form. Used on tutor profiles, reviews and AI answers. */
import { FormEvent, useState } from "react"
import { Flag } from "lucide-react"

import { api, ApiError, ModReport, ReportReason } from "@/lib/api"
import { cn } from "@/lib/utils"
import { useT } from "@/components/i18n-provider"

const REASONS: Array<[ReportReason, string]> = [
  ["unsafe", "Unsafe or makes me uncomfortable"],
  ["inappropriate", "Rude or inappropriate"],
  ["contact_outside", "Asked to talk or pay outside Lisan"],
  ["harassment", "Bullying or harassment"],
  ["wrong_information", "Wrong information"],
  ["spam", "Spam or advertising"],
  ["other", "Something else"],
]

export function ReportButton({ targetType, targetId, label = "Report", className }: { targetType: ModReport["target_type"]; targetId: string; label?: string; className?: string }) {
  const t = useT()
  const [open, setOpen] = useState(false)
  const [state, setState] = useState<"idle" | "sending" | "sent">("idle")
  const [error, setError] = useState<string | null>(null)

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const f = new FormData(event.currentTarget)
    setState("sending")
    setError(null)
    try {
      await api.reportContent({ target_type: targetType, target_id: targetId, reason: String(f.get("reason")) as ReportReason, details: String(f.get("details") || "") })
      setState("sent")
    } catch (e) {
      setError(e instanceof ApiError ? e.message : t("Could not send. Please try again."))
      setState("idle")
    }
  }

  if (state === "sent") return <span className="text-xs font-bold text-[var(--green-dark)]">{t("Thank you — our team will check this.")}</span>
  return (
    <>
      <button type="button" onClick={() => setOpen(true)} className={cn("inline-flex items-center gap-1 text-xs font-bold text-[var(--text-muted)] hover:text-[var(--error)]", className)}>
        <Flag className="h-3.5 w-3.5" /> {t(label)}
      </button>
      {open && (
        <div className="fixed inset-0 z-50 grid place-items-center bg-black/40 p-4" role="dialog" aria-modal="true" aria-label={t("Report")}>
          <form method="post" onSubmit={submit} className="w-full max-w-sm space-y-3 rounded-2xl bg-white p-5 shadow-xl">
            <h2 className="text-lg font-black text-[var(--navy)]">{t("What is wrong?")}</h2>
            <select name="reason" required className="h-10 w-full rounded-lg border border-[var(--border)] px-2 text-sm font-semibold">
              {REASONS.map(([k, l]) => <option key={k} value={k}>{t(l)}</option>)}
            </select>
            <textarea name="details" maxLength={2000} rows={3} dir="auto" placeholder={t("Tell us more (optional)")} className="w-full rounded-lg border border-[var(--border)] p-2 text-sm" />
            <p className="text-xs font-semibold text-[var(--text-secondary)]">{t("If you feel unsafe, also tell a parent, guardian or teacher.")}</p>
            {error && <p className="text-sm font-bold text-[var(--error)]">{error}</p>}
            <div className="flex justify-end gap-2">
              <button type="button" onClick={() => setOpen(false)} className="btn-secondary min-h-0 px-4 py-2 text-sm">{t("Cancel")}</button>
              <button type="submit" disabled={state === "sending"} className="btn-primary min-h-0 px-4 py-2 text-sm">{t("Send report")}</button>
            </div>
          </form>
        </div>
      )}
    </>
  )
}
