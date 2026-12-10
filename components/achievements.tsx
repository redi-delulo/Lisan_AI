"use client"

/** Learning streak and badges, from GET /achievements/me (or a child's, for parents). Counted from real activity only. */
import { useEffect, useState } from "react"
import { Award, BookOpen, Flame, GraduationCap, Languages, Lock, MessageCircle, Star, Target, Users } from "lucide-react"

import { Card, ErrorState, LoadingState } from "@/components/shell"
import { Achievements, ApiError, Badge } from "@/lib/api"
import { cn } from "@/lib/utils"

const ICONS: Record<string, typeof Award> = { chat: MessageCircle, practice: BookOpen, target: Target, exam: GraduationCap, star: Star, flame: Flame, tutor: Users, language: Languages }
const DAY = new Intl.DateTimeFormat(undefined, { weekday: "narrow" })
const EARNED = new Intl.DateTimeFormat(undefined, { day: "numeric", month: "short", year: "numeric" })

export function useAchievements(load: () => Promise<Achievements>) {
  const [a, setA] = useState<Achievements | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => { load().then(setA).catch((e) => setError(e instanceof ApiError ? e.message : "Could not load streak and badges.")) }, []) // eslint-disable-line react-hooks/exhaustive-deps
  return { a, error }
}

export function streakLine(a: Achievements, who: "you" | "child" = "you"): string {
  if (a.current_streak === 0) return who === "you" ? "Learn today to start a streak." : "No learning streak right now."
  const days = `${a.current_streak}-day streak`
  if (a.active_today) return `${days}. ${who === "you" ? "You learned today." : "Learned today."}`
  return who === "you" ? `${days}. Learn today to keep it going.` : `${days}. Not active yet today.`
}

/** Seven small circles, oldest first, today last. */
export function WeekDots({ week }: { week: boolean[] }) {
  const today = new Date()
  return (
    <ol className="flex gap-1.5" aria-label="Active days this week">
      {week.map((on, i) => {
        const d = new Date(today); d.setDate(today.getDate() - (6 - i))
        return (
          <li key={i} className="flex flex-col items-center gap-1">
            <span className={cn("grid h-7 w-7 place-items-center rounded-full border-2", on ? "border-[var(--orange)] bg-[var(--orange)] text-white" : "border-[var(--border)] bg-white", i === 6 && !on && "border-dashed border-[var(--orange)]")}
              aria-label={`${d.toDateString()}: ${on ? "active" : "not active"}`}>
              {on && <Flame className="h-3.5 w-3.5" />}
            </span>
            <span className="text-[10px] font-bold text-[var(--text-muted)]">{DAY.format(d)}</span>
          </li>
        )
      })}
    </ol>
  )
}

function BadgeTile({ b }: { b: Badge }) {
  const Icon = ICONS[b.icon] ?? Award
  const pct = Math.round((100 * b.progress) / b.target)
  return (
    <li className={cn("flex gap-3 rounded-2xl border p-3", b.earned ? "border-[var(--orange-light)] bg-[var(--warning-bg)]" : "border-[var(--border)] bg-white")}>
      <span className={cn("grid h-11 w-11 shrink-0 place-items-center rounded-xl", b.earned ? "bg-[var(--orange)] text-white" : "bg-[var(--soft-blue)] text-[var(--text-muted)]")}>
        {b.earned ? <Icon className="h-5 w-5" /> : <Lock className="h-4 w-4" />}
      </span>
      <div className="min-w-0 flex-1">
        <p className="text-sm font-black text-[var(--navy)]">{b.title}</p>
        <p className="text-xs font-semibold text-[var(--text-secondary)]">{b.description}</p>
        {b.earned && b.earned_at ? (
          <p className="mt-1 text-[11px] font-bold text-[var(--orange-dark)]">Earned {EARNED.format(new Date(b.earned_at))}</p>
        ) : b.target > 1 ? (
          <div className="mt-1.5">
            <div className="h-1.5 overflow-hidden rounded-full bg-[var(--soft-blue)]" role="progressbar" aria-valuemin={0} aria-valuemax={b.target} aria-valuenow={b.progress} aria-label={`${b.title} progress`}>
              <div className="h-full rounded-full bg-[var(--orange)]" style={{ width: `${pct}%` }} />
            </div>
            <p className="mt-0.5 text-[11px] font-bold text-[var(--text-muted)]">{b.progress} of {b.target}</p>
          </div>
        ) : null}
      </div>
    </li>
  )
}

export function AchievementsView({ load, who = "you" }: { load: () => Promise<Achievements>; who?: "you" | "child" }) {
  const { a, error } = useAchievements(load)
  if (error) return <ErrorState message={error} />
  if (!a) return <LoadingState label="Loading streak and badges…" />
  const earned = a.badges.filter((b) => b.earned)
  const next = a.badges.filter((b) => !b.earned)
  return (
    <div className="space-y-4">
      <Card className="flex flex-wrap items-center justify-between gap-4 p-5">
        <div className="flex items-center gap-3">
          <span className={cn("grid h-14 w-14 place-items-center rounded-2xl", a.current_streak ? "bg-[var(--orange)] text-white" : "bg-[var(--soft-blue)] text-[var(--text-muted)]")}><Flame className="h-7 w-7" /></span>
          <div>
            <p className="text-3xl font-black text-[var(--navy)]">{a.current_streak} <span className="text-base">day{a.current_streak === 1 ? "" : "s"}</span></p>
            <p className="text-sm font-bold text-[var(--text-secondary)]">{streakLine(a, who)}</p>
            <p className="text-xs font-semibold text-[var(--text-muted)]">Longest: {a.longest_streak} day{a.longest_streak === 1 ? "" : "s"}</p>
          </div>
        </div>
        <WeekDots week={a.week} />
      </Card>
      <section aria-label="Badges">
        <h2 className="mb-2 flex items-center gap-2 text-lg font-black text-[var(--navy)]"><Award className="h-5 w-5 text-[var(--orange)]" /> Badges · {a.earned_count} of {a.badges.length}</h2>
        <ul className="grid gap-2 sm:grid-cols-2">
          {[...earned, ...next].map((b) => <BadgeTile key={b.key} b={b} />)}
        </ul>
        <p className="mt-2 text-xs font-semibold text-[var(--text-muted)]">A learning day is any day with a tutor message, practice set, finished exam or tutor lesson, counted in the {a.time_zone} time zone. Badges stay once earned.</p>
      </section>
    </div>
  )
}
