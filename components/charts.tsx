"use client"

/**
 * Small charts for the admin overview. Built with plain HTML so they follow the page's fonts, languages and
 * right-to-left layout. Each chart has a hover/keyboard tooltip and a table view (the bars alone never carry the numbers).
 */
import { KeyboardEvent, useId, useState } from "react"
import { Table2 } from "lucide-react"

import { useI18n, useT } from "@/components/i18n-provider"
import { cn } from "@/lib/utils"

type Point = { date: string; value: number }

function useDay() {
  const { locale } = useI18n()
  return (iso: string, long = false) => new Intl.DateTimeFormat(locale, long ? { dateStyle: "medium", timeZone: "UTC" } : { day: "numeric", month: "short", timeZone: "UTC" }).format(new Date(`${iso}T00:00:00Z`))
}

/** One value per day as thin bars (one series: no legend). */
export function DailyBars({ title, points, format = (n) => n.toLocaleString(), total }: { title: string; points: Point[]; format?: (n: number) => string; total?: string }) {
  const t = useT()
  const day = useDay()
  const id = useId()
  const [active, setActive] = useState<number | null>(null)
  const [table, setTable] = useState(false)
  const max = Math.max(0, ...points.map((p) => p.value))
  const top = max === 0 ? 1 : max
  const shown = active ?? null

  function key(e: KeyboardEvent<HTMLDivElement>) {
    const rtl = document.dir === "rtl"
    const next = (d: number) => setActive((i) => Math.min(points.length - 1, Math.max(0, (i ?? points.length - 1) + d)))
    if (e.key === "ArrowRight") { e.preventDefault(); next(rtl ? -1 : 1) }
    else if (e.key === "ArrowLeft") { e.preventDefault(); next(rtl ? 1 : -1) }
    else if (e.key === "Home") { e.preventDefault(); setActive(0) }
    else if (e.key === "End") { e.preventDefault(); setActive(points.length - 1) }
    else if (e.key === "Escape") setActive(null)
  }

  const last = points[points.length - 1]
  const mid = points[Math.floor((points.length - 1) / 2)]
  return (
    <figure className="space-y-2 rounded-[var(--radius-lg)] border border-[var(--border)] bg-white p-4 shadow-[var(--shadow-card)]">
      <figcaption className="flex items-start justify-between gap-2">
        <span>
          <span className="block text-sm font-black text-[var(--navy)]">{title}</span>
          {total && <span className="block text-2xl font-black text-[var(--navy)]">{total}</span>}
        </span>
        <button type="button" onClick={() => setTable((v) => !v)} aria-pressed={table} className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] px-2 py-1 text-xs font-bold text-[var(--navy)]">
          <Table2 className="h-3.5 w-3.5" aria-hidden /> {table ? t("Chart") : t("Table")}
        </button>
      </figcaption>
      {table ? (
        <div className="relative max-h-56 overflow-y-auto" tabIndex={0} role="region" aria-label={title}>
          <table className="w-full text-sm">
            <thead><tr className="text-xs font-black text-[var(--text-secondary)]"><th scope="col" className="py-1 text-start">{t("Day")}</th><th scope="col" className="py-1 text-end">{t("Value")}</th></tr></thead>
            <tbody>{[...points].reverse().map((p) => <tr key={p.date} className="border-t border-[var(--border)]"><td className="py-1">{day(p.date, true)}</td><td className="py-1 text-end font-bold tabular-nums">{format(p.value)}</td></tr>)}</tbody>
          </table>
        </div>
      ) : (
        <>
          <div className="relative">
            {/* Value read-out: the hovered or focused day, otherwise the latest day. */}
            <div className="mb-1 flex h-5 items-end justify-between gap-2 text-xs font-bold text-[var(--text-secondary)]">
              <p aria-live="polite" id={`${id}-readout`}>
                {shown !== null ? `${day(points[shown].date, true)}: ${format(points[shown].value)}` : last ? t("Today: {value} · Highest: {max}", { value: format(last.value), max: format(max) }) : ""}
              </p>
              <span className="text-[10px]" aria-hidden>{format(max)}</span>
            </div>
            <div className="relative h-28 border-b border-[#c2c2c2]">
              <div className="pointer-events-none absolute inset-x-0 top-0 border-t border-[#e7e7e7]" aria-hidden />
              <div className="pointer-events-none absolute inset-x-0 top-1/2 border-t border-[#e7e7e7]" aria-hidden />
              <div
                role="img"
                tabIndex={0}
                aria-label={t("{title}: {n} days. Use the arrow keys to read each day, or open the table.", { title, n: points.length })}
                aria-describedby={`${id}-readout`}
                onKeyDown={key}
                onBlur={() => setActive(null)}
                onMouseLeave={() => setActive(null)}
                className="flex h-full items-end gap-[2px] rounded outline-offset-4"
              >
                {points.map((p, i) => (
                  <div key={p.date} onMouseEnter={() => setActive(i)} className="flex h-full flex-1 items-end" aria-hidden>
                    <div className={cn("mx-auto w-[70%] max-w-[14px] rounded-t-[4px] transition-opacity", p.value ? "bg-[var(--orange)]" : "bg-[#e7e7e7]", shown !== null && shown !== i && "opacity-40")}
                      style={{ height: p.value ? `${Math.max(4, (100 * p.value) / top)}%` : "2px" }} />
                  </div>
                ))}
              </div>
            </div>
          </div>
          <div className="flex justify-between text-[10px] font-bold text-[var(--text-secondary)]" aria-hidden>
            <span>{points[0] && day(points[0].date)}</span><span>{mid && day(mid.date)}</span><span>{last && day(last.date)}</span>
          </div>
        </>
      )}
    </figure>
  )
}

// --- Review progress: one 100% bar per kind of content, split by status -------------------------
export type ReviewRow = { key: string; label: string; approved: number; waiting: number; needs_changes: number; rejected: number }

const STATUS = [
  { k: "approved", label: "Approved", color: "#0aac23", mark: "✓" },
  { k: "waiting", label: "Waiting for review", color: "#9aa5b4", mark: "…" },
  { k: "needs_changes", label: "Needs changes", color: "#fbb315", mark: "!" },
  { k: "rejected", label: "Rejected or retired", color: "#dc3c3d", mark: "✕" },
] as const

export function ReviewProgress({ rows }: { rows: ReviewRow[] }) {
  const t = useT()
  const { locale } = useI18n()
  const [table, setTable] = useState(false)
  const n = (v: number) => v.toLocaleString(locale)
  return (
    <figure className="space-y-3 rounded-[var(--radius-lg)] border border-[var(--border)] bg-white p-4 shadow-[var(--shadow-card)]">
      <figcaption className="flex items-start justify-between gap-2">
        <span className="text-sm font-black text-[var(--navy)]">{t("Content review progress")}</span>
        <button type="button" onClick={() => setTable((v) => !v)} aria-pressed={table} className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] px-2 py-1 text-xs font-bold text-[var(--navy)]">
          <Table2 className="h-3.5 w-3.5" aria-hidden /> {table ? t("Chart") : t("Table")}
        </button>
      </figcaption>
      {table ? (
        <div className="relative overflow-x-auto" tabIndex={0} role="region" aria-label={t("Content review progress")}>
          <table className="w-full min-w-[28rem] text-sm">
            <thead><tr className="text-xs font-black text-[var(--text-secondary)]"><th scope="col" className="py-1 text-start">{t("Content")}</th>{STATUS.map((s) => <th key={s.k} scope="col" className="py-1 text-end">{t(s.label)}</th>)}</tr></thead>
            <tbody>{rows.map((r) => <tr key={r.key} className="border-t border-[var(--border)]"><th scope="row" className="py-1 text-start font-bold">{t(r.label)}</th>{STATUS.map((s) => <td key={s.k} className="py-1 text-end tabular-nums">{n(r[s.k])}</td>)}</tr>)}</tbody>
          </table>
        </div>
      ) : (
        <>
          <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs font-bold text-[var(--navy)]" aria-label={t("Legend")}>
            {STATUS.map((s) => (
              <li key={s.k} className="inline-flex items-center gap-1.5">
                <span className="grid h-3.5 w-3.5 place-items-center rounded-[3px] text-[9px] leading-none text-white" style={{ background: s.color, color: s.k === "needs_changes" ? "#0b0b0b" : "#ffffff" }} aria-hidden>{s.mark}</span>{t(s.label)}
              </li>
            ))}
          </ul>
          <ul className="space-y-3">
            {rows.map((r) => {
              const total = r.approved + r.waiting + r.needs_changes + r.rejected
              const summary = STATUS.map((s) => `${t(s.label)} ${n(r[s.k])}`).join(" · ")
              return (
                <li key={r.key}>
                  <div className="mb-1 flex justify-between gap-2 text-sm"><span className="font-bold text-[var(--navy)]">{t(r.label)}</span><span className="font-semibold tabular-nums text-[var(--text-secondary)]">{t("{n} total", { n: n(total) })}</span></div>
                  <div className="flex h-3 gap-[2px] overflow-hidden rounded-[4px] bg-[#e7e7e7]" role="img" aria-label={`${t(r.label)}: ${total ? summary : t("nothing yet")}`}>
                    {total > 0 && STATUS.map((s) => r[s.k] > 0 && (
                      <div key={s.k} title={`${t(s.label)}: ${n(r[s.k])}`} style={{ width: `${(100 * r[s.k]) / total}%`, background: s.color, minWidth: 3 }} />
                    ))}
                  </div>
                  <p className="mt-1 text-xs font-semibold text-[var(--text-secondary)]" aria-hidden>{total ? summary : t("nothing yet")}</p>
                </li>
              )
            })}
          </ul>
        </>
      )}
    </figure>
  )
}
