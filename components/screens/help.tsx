"use client"

/** Student Help Center: how to use the app, learn well, and stay safe. */
import Link from "next/link"
import { AlertTriangle, ChevronRight, Info, ShieldCheck } from "lucide-react"

import { Card } from "@/components/shell"
import { useI18n } from "@/components/i18n-provider"
import { HELP_SECTIONS, HelpBlock, HelpSection } from "@/lib/help-content"
import { HELP_SECTIONS_AM } from "@/lib/help-content-am"
import { HELP_SECTIONS_AR } from "@/lib/help-content-ar"
import { cn } from "@/lib/utils"

const SECTIONS: Record<string, HelpSection[]> = { en: HELP_SECTIONS, am: HELP_SECTIONS_AM, ar: HELP_SECTIONS_AR }

export function HelpScreen() {
  const { locale, t } = useI18n()
  const sections = SECTIONS[locale] ?? HELP_SECTIONS
  return (
    <div className="mx-auto max-w-4xl">
      <header className="mb-5">
        <h1 className="text-3xl font-black text-[var(--navy)]">{t("Student Help Center")}</h1>
        <p className="mt-1 font-semibold text-[var(--text-secondary)]">{t("Everything you need to learn well and stay safe on Lisan AI Tutor.")}</p>
      </header>

      <nav aria-label={t("Help topics")} className="mb-6 grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
        {sections.map((s, i) => (
          <a key={s.id} href={`#${s.id}`} className="flex min-w-0 items-center gap-3 rounded-xl border border-[var(--border)] bg-white p-3 shadow-[var(--shadow-card)] hover:border-[var(--orange)]">
            <span className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-[var(--warning-bg)] text-sm font-black text-[var(--orange-dark)]">{i + 1}</span>
            <span className="min-w-0 flex-1">
              <span className="block text-sm font-black text-[var(--navy)]">{s.title}</span>
              <span className="block truncate text-xs font-semibold text-[var(--text-secondary)]">{s.summary}</span>
            </span>
            <ChevronRight className="h-4 w-4 shrink-0 text-[var(--text-muted)] rtl:rotate-180" />
          </a>
        ))}
      </nav>

      <div className="space-y-5">
        {sections.map((s, i) => (
          <Card key={s.id} className="scroll-mt-24">
            <section id={s.id} aria-labelledby={`${s.id}-title`}>
              <h2 id={`${s.id}-title`} className="text-xl font-black text-[var(--navy)]">{i + 1}. {s.title}</h2>
              <div className="mt-3 space-y-3 text-[15px] font-medium leading-7 text-[var(--navy)]">
                {s.blocks.map((b, j) => <Block key={j} block={b} />)}
              </div>
            </section>
          </Card>
        ))}
      </div>

      <div className="mt-6 flex flex-wrap gap-3">
        <Link href="/ai-tutor" className="btn-primary inline-flex items-center px-6">{t("Start practising")}</Link>
        <a href="#start" className="btn-secondary inline-flex items-center px-6">{t("Back to top")}</a>
      </div>
    </div>
  )
}

function Block({ block }: { block: HelpBlock }) {
  switch (block.type) {
    case "p":
      return <p>{block.text}</p>
    case "list":
      return <ul className="list-disc space-y-1 ps-6">{block.items.map((t) => <li key={t}>{t}</li>)}</ul>
    case "steps":
      return (
        <ol className="space-y-2">
          {block.items.map((t, i) => (
            <li key={t} className="flex gap-3">
              <span className="grid h-7 w-7 shrink-0 place-items-center rounded-full bg-[var(--navy)] text-sm font-black text-white">{i + 1}</span>
              <span className="pt-0.5">{t}</span>
            </li>
          ))}
        </ol>
      )
    case "example":
      return (
        <div className="rounded-xl bg-[var(--soft-blue)] px-4 py-2.5">
          <span className="block text-xs font-black uppercase tracking-wide text-[var(--text-secondary)]">{block.label}</span>
          <span className={cn("block font-bold", block.dir === "rtl" && "font-arabic")} dir={block.dir ?? "auto"}>{block.text}</span>
        </div>
      )
    case "note": {
      const Icon = block.tone === "safety" ? ShieldCheck : block.tone === "warning" ? AlertTriangle : Info
      return (
        <div className={cn(
          "flex gap-3 rounded-xl border p-3 text-sm font-bold",
          block.tone === "safety" && "border-green-200 bg-[var(--success-bg)] text-[var(--green-dark)]",
          block.tone === "warning" && "border-orange-200 bg-[var(--warning-bg)] text-[var(--orange-dark)]",
          block.tone === "info" && "border-blue-100 bg-[var(--soft-blue)] text-[var(--navy)]",
        )}>
          <Icon className="mt-0.5 h-5 w-5 shrink-0" aria-hidden />
          <p>{block.text}</p>
        </div>
      )
    }
    case "qa":
      return (
        <div className="divide-y divide-[var(--border)]">
          {block.items.map(({ q, a }) => (
            <details key={q} className="group py-3">
              <summary className="cursor-pointer list-none font-black marker:hidden">
                <span className="me-2 inline-block transition-transform group-open:rotate-90 rtl:-scale-x-100">›</span>{q}
              </summary>
              <p className="mt-2 ps-5 text-[var(--text-secondary)]">{a}</p>
            </details>
          ))}
        </div>
      )
  }
}

/** Short safety and tips card shown at the top of the chat until the student closes it. */
export const CHAT_TIPS = [
  "Write full sentences. The tutor corrects your mistakes.",
  "The AI can make mistakes. Check important answers with your teacher.",
  "Never write your address, phone number, password or other private information.",
  "Use the tutor to learn — not to copy homework or cheat in exams.",
]
