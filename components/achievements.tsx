"use client"

/** Learning streak and badges, from GET /achievements/me (or a child's, for parents). Counted from real activity only. */
import { useEffect, useState } from "react"
import { Award, BookOpen, Flame, GraduationCap, Languages, Lock, MessageCircle, Star, Target, Users } from "lucide-react"

import { useI18n } from "@/components/i18n-provider"
import { Card, ErrorState, LoadingState } from "@/components/shell"
import { Achievements, ApiError, Badge } from "@/lib/api"
import { cn } from "@/lib/utils"

const ICONS: Record<string, typeof Award> = { chat: MessageCircle, practice: BookOpen, target: Target, exam: GraduationCap, star: Star, flame: Flame, tutor: Users, language: Languages }

export function useAchievements(load: () => Promise<Achievements>) {
  const [a, setA] = useState<Achievements | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => { load().then(setA).catch((e) => setError(e instanceof ApiError ? e.message : "Could not load streak and badges.")) }, []) // eslint-disable-line react-hooks/exhaustive-deps
  return { a, error }
}

export function streakLine(a: Achievements, who: "you" | "child", t: (s: string, v?: Record<string, string | number>) => string): string {
  if (a.current_streak === 0) return who === "you" ? t("Learn today to start a streak.") : t("No learning streak right now.")
  const days = t("{n}-day streak.", { n: a.current_streak })
  if (a.active_today) return `${days} ${who === "you" ? t("You learned today.") : t("Learned today.")}`
  return `${days} ${who === "you" ? t("Learn today to keep it going.") : t("Not active yet today.")}`
}

/** Seven small circles, oldest first, today last. */
export function WeekDots({ week }: { week: boolean[] }) {
  const { locale, t } = useI18n()
  const today = new Date()
  return (
    <ol className="flex gap-1.5" aria-label={t("Active days this week")}>
      {week.map((on, i) => {
        const d = new Date(today); d.setDate(today.getDate() - (6 - i))
        return (
          <li key={i} className="flex flex-col items-center gap-1">
            <span className={cn("grid h-7 w-7 place-items-center rounded-full border-2", on ? "border-[var(--orange-text)] bg-[var(--orange-text)] text-white" : "border-[var(--border)] bg-white", i === 6 && !on && "border-dashed border-[var(--orange)]")}
              role="img" aria-label={`${d.toLocaleDateString(locale)}: ${on ? t("active") : t("not active")}`}>
              {on && <Flame className="h-3.5 w-3.5" />}
            </span>
            <span className="text-[10px] font-bold text-[var(--text-muted)]">{new Intl.DateTimeFormat(locale, { weekday: "narrow" }).format(d)}</span>
          </li>
        )
      })}
    </ol>
  )
}

function BadgeTile({ b }: { b: Badge }) {
  const { locale, t } = useI18n()
  const Icon = ICONS[b.icon] ?? Award
  const pct = Math.round((100 * b.progress) / b.target)
  return (
    <li className={cn("flex gap-3 rounded-2xl border p-3", b.earned ? "border-[var(--orange-light)] bg-[var(--warning-bg)]" : "border-[var(--border)] bg-white")}>
      <span className={cn("grid h-11 w-11 shrink-0 place-items-center rounded-xl", b.earned ? "bg-[var(--orange-text)] text-white" : "bg-[var(--soft-blue)] text-[var(--text-muted)]")}>
        {b.earned ? <Icon className="h-5 w-5" /> : <Lock className="h-4 w-4" />}
      </span>
      <div className="min-w-0 flex-1">
        <p className="text-sm font-black text-[var(--navy)]">{t(b.title)}</p>
        <p className="text-xs font-semibold text-[var(--text-secondary)]">{t(b.description)}</p>
        {b.earned && b.earned_at ? (
          <p className="mt-1 text-[11px] font-bold text-[var(--orange-text)]">{t("Earned {date}", { date: new Intl.DateTimeFormat(locale, { day: "numeric", month: "short", year: "numeric" }).format(new Date(b.earned_at)) })}</p>
        ) : b.target > 1 ? (
          <div className="mt-1.5">
            <div className="h-1.5 overflow-hidden rounded-full bg-[var(--soft-blue)]" role="progressbar" aria-valuemin={0} aria-valuemax={b.target} aria-valuenow={b.progress} aria-label={t("{name} progress", { name: t(b.title) })}>
              <div className="h-full rounded-full bg-[var(--orange)]" style={{ width: `${pct}%` }} />
            </div>
            <p className="mt-0.5 text-[11px] font-bold text-[var(--text-muted)]">{t("{n} of {total}", { n: b.progress, total: b.target })}</p>
          </div>
        ) : null}
      </div>
    </li>
  )
}

export function AchievementsView({ load, who = "you" }: { load: () => Promise<Achievements>; who?: "you" | "child" }) {
  const { locale, t } = useI18n()
  const { a, error } = useAchievements(load)
  if (error) return <ErrorState message={error} />
  if (!a) return <LoadingState label="Loading streak and badges…" />
  const earned = a.badges.filter((b) => b.earned)
  const next = a.badges.filter((b) => !b.earned)
  return (
    <div className="space-y-4">
      <Card className="flex flex-wrap items-center justify-between gap-4 p-5">
        <div className="flex items-center gap-3">
          <span className={cn("grid h-14 w-14 place-items-center rounded-2xl", a.current_streak ? "bg-[var(--orange-text)] text-white" : "bg-[var(--soft-blue)] text-[var(--text-muted)]")}><Flame className="h-7 w-7" /></span>
          <div>
            <p className="text-3xl font-black text-[var(--navy)]">{a.current_streak} <span className="text-base">{a.current_streak === 1 ? t("day") : t("days")}</span></p>
            <p className="text-sm font-bold text-[var(--text-secondary)]">{streakLine(a, who, t)}</p>
            <p className="text-xs font-semibold text-[var(--text-muted)]">{t("Longest: {n} days", { n: a.longest_streak })}</p>
          </div>
        </div>
        <WeekDots week={a.week} />
      </Card>
      <section aria-label="Badges">
        <h2 className="mb-2 flex items-center gap-2 text-lg font-black text-[var(--navy)]"><Award className="h-5 w-5 text-[var(--orange)]" /> {t("Badges · {n} of {total}", { n: a.earned_count, total: a.badges.length })}</h2>
        <ul className="grid gap-2 sm:grid-cols-2">
          {[...earned, ...next].map((b) => <BadgeTile key={b.key} b={b} />)}
        </ul>
        <p className="mt-2 text-xs font-semibold text-[var(--text-muted)]">{t("A learning day is any day with a tutor message, practice set, finished exam or tutor lesson, counted in the {tz} time zone. Badges stay once earned.", { tz: a.time_zone })}</p>
      </section>
    </div>
  )
}
