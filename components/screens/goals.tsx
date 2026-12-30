"use client"

/**
 * Weekly learning goal (with the monthly streak freeze) and the class weekly board.
 * Every number comes from the server, counted from real activity this week.
 */
import { useCallback, useEffect, useState } from "react"
import { Snowflake, Target, Trophy } from "lucide-react"

import { useT } from "@/components/i18n-provider"
import { Card, ErrorState, LoadingState, SuccessState } from "@/components/shell"
import { ApiError, ClassBoard, GoalKind, WeeklyGoal, api } from "@/lib/api"
import { cn } from "@/lib/utils"

const KINDS: Array<{ kind: GoalKind; label: string; low: number; high: number; start: number }> = [
  { kind: "days", label: "Days of learning", low: 1, high: 7, start: 4 },
  { kind: "words", label: "Words reviewed", low: 5, high: 500, start: 30 },
  { kind: "exercises", label: "Exercises done", low: 1, high: 100, start: 10 },
]

function Ring({ value, max }: { value: number; max: number }) {
  const r = 34
  const c = 2 * Math.PI * r
  const part = max > 0 ? Math.min(1, value / max) : 0
  return (
    <svg viewBox="0 0 80 80" className="h-20 w-20 shrink-0" aria-hidden="true">
      <circle cx="40" cy="40" r={r} fill="none" stroke="var(--border)" strokeWidth="8" />
      <circle cx="40" cy="40" r={r} fill="none" stroke={part >= 1 ? "var(--green-dark)" : "var(--orange-text)"} strokeWidth="8" strokeLinecap="round"
        strokeDasharray={`${c * part} ${c}`} transform="rotate(-90 40 40)" />
      <text x="40" y="45" textAnchor="middle" fontSize="16" fontWeight="900" fill="var(--navy)">{Math.round(part * 100)}%</text>
    </svg>
  )
}

export function goalLine(g: WeeklyGoal, t: (s: string, v?: Record<string, string | number>) => string): string {
  if (g.kind === "days") return t("{n} of {target} days this week", { n: g.progress, target: g.target })
  if (g.kind === "words") return t("{n} of {target} words reviewed this week", { n: g.progress, target: g.target })
  return t("{n} of {target} exercises this week", { n: g.progress, target: g.target })
}

/** The learner's own goal card (mode "me") or a parent's view of a child's goal (mode "child"). */
export function WeeklyGoalCard({ childId }: { childId?: string }) {
  const t = useT()
  const isChild = !!childId
  const [goal, setGoal] = useState<WeeklyGoal | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [msg, setMsg] = useState<string | null>(null)
  const [editing, setEditing] = useState(false)
  const [kind, setKind] = useState<GoalKind>("days")
  const [target, setTarget] = useState(4)
  const [busy, setBusy] = useState(false)

  const load = useCallback(async () => {
    try {
      const g = childId ? await api.childGoal(childId) : await api.myGoal()
      setGoal(g)
      if (g.kind) { setKind(g.kind); setTarget(g.target) }
    } catch (e) {
      setError(e instanceof ApiError ? e.message : t("Could not load the weekly goal."))
    }
  }, [childId, t])
  useEffect(() => { void load() }, [load])

  async function act(fn: () => Promise<WeeklyGoal | void>, done: string) {
    setBusy(true); setError(null); setMsg(null)
    try {
      const g = await fn()
      if (g) setGoal(g); else await load()
      setMsg(done); setEditing(false)
    } catch (e) {
      setError(e instanceof ApiError ? e.message : t("Could not save. Please try again."))
    } finally { setBusy(false) }
  }

  if (!goal && !error) return <LoadingState />
  const spec = KINDS.find((k) => k.kind === kind)!
  const save = () => act(() => (childId ? api.setChildGoal(childId, { kind, target }) : api.setMyGoal({ kind, target })), t("Goal saved."))

  return (
    <Card className="space-y-3" data-testid="weekly-goal">
      <h2 className="flex items-center gap-2 text-lg font-black text-[var(--navy)]"><Target className="h-5 w-5 text-[var(--orange)]" /> {t("Weekly goal")}</h2>
      {msg && <SuccessState message={msg} />}
      {error && <ErrorState message={error} />}
      {goal && goal.kind && !editing && (
        <div className="flex items-center gap-4">
          <Ring value={goal.progress} max={goal.target} />
          <div className="space-y-1">
            <p className="font-black text-[var(--navy)]" data-testid="goal-line">{goalLine(goal, t)}</p>
            <p className="text-sm font-semibold text-[var(--text-secondary)]">
              {goal.reached ? t("Goal reached this week. Well done!") : t("{n} days left this week (Monday to Sunday).", { n: goal.days_left })}
            </p>
            {goal.set_by_parent && !isChild && <p className="text-xs font-bold text-[var(--text-secondary)]">{t("Set by your parent.")}</p>}
          </div>
        </div>
      )}
      {goal && !goal.kind && !editing && (
        <p className="text-sm font-semibold text-[var(--text-secondary)]">{isChild ? t("No weekly goal yet. You can set one for your child.") : t("Set a small goal for each week. It helps you keep going.")}</p>
      )}
      {editing ? (
        <div className="space-y-3">
          <div className="flex flex-wrap gap-2" role="group" aria-label={t("Kind of goal")}>
            {KINDS.map((k) => (
              <button key={k.kind} type="button" aria-pressed={kind === k.kind} onClick={() => { setKind(k.kind); setTarget(k.start) }}
                className={cn("rounded-xl border px-3 py-2 text-sm font-bold", kind === k.kind ? "border-[var(--orange-text)] bg-[var(--orange-text)] text-white" : "border-[var(--border)] bg-white text-[var(--navy)]")}>{t(k.label)}</button>
            ))}
          </div>
          <label className="block text-sm font-bold text-[var(--navy)]">
            {t("Target each week ({low}–{high})", { low: spec.low, high: spec.high })}
            <input type="number" data-testid="goal-target" min={spec.low} max={spec.high} value={target} onChange={(e) => setTarget(Number(e.target.value))}
              className="mt-1 block w-32 rounded-xl border border-[var(--border)] px-3 py-2" />
          </label>
          <div className="flex flex-wrap gap-2">
            <button type="button" disabled={busy} onClick={() => void save()} className="rounded-xl bg-[var(--orange-text)] px-4 py-2 font-bold text-white disabled:opacity-60">{t("Save goal")}</button>
            <button type="button" onClick={() => setEditing(false)} className="rounded-xl border border-[var(--border)] px-4 py-2 font-bold text-[var(--navy)]">{t("Cancel")}</button>
          </div>
        </div>
      ) : (
        <div className="flex flex-wrap gap-2">
          <button type="button" onClick={() => setEditing(true)} className="rounded-xl border border-[var(--border)] px-4 py-2 text-sm font-bold text-[var(--navy)]">{goal?.kind ? t("Change goal") : t("Set a goal")}</button>
          {!isChild && goal?.kind && <button type="button" disabled={busy} onClick={() => void act(() => api.removeMyGoal(), t("Goal removed."))} className="rounded-xl px-4 py-2 text-sm font-bold text-[var(--text-secondary)]">{t("Remove goal")}</button>}
        </div>
      )}
      {!isChild && goal && (
        <div className="rounded-xl bg-[var(--soft-blue)] p-3 text-sm">
          <p className="flex items-center gap-2 font-black text-[var(--navy)]"><Snowflake className="h-4 w-4" /> {t("Streak freeze")}</p>
          <p className="mt-1 font-semibold text-[var(--text-secondary)]">
            {goal.freeze_used_this_month ? t("You used this month’s streak freeze. You get a new one next month.")
              : goal.freeze_available ? t("You missed yesterday. Use your streak freeze to keep your streak going.")
              : t("Once a month, you can cover one missed day so your streak keeps going.")}
          </p>
          {goal.freeze_available && (
            <button type="button" data-testid="use-freeze" disabled={busy} onClick={() => void act(() => api.useStreakFreeze(), t("Streak freeze used. Your streak keeps going."))}
              className="mt-2 rounded-xl bg-[var(--navy)] px-4 py-2 font-bold text-white disabled:opacity-60">{t("Use streak freeze")}</button>
          )}
        </div>
      )}
    </Card>
  )
}

/** Weekly class board: first names and points, for the teacher and the class's students. */
export function ClassBoardPanel({ classId }: { classId: string }) {
  const t = useT()
  const [board, setBoard] = useState<ClassBoard | null>(null)
  const [error, setError] = useState<string | null>(null)
  useEffect(() => {
    api.classBoard(classId).then(setBoard).catch((e) => setError(e instanceof ApiError ? e.message : t("Could not load the class board.")))
  }, [classId, t])
  if (error) return <ErrorState message={error} />
  if (!board) return <LoadingState />
  if (!board.on) return <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("The teacher has not turned on the class board.")}</p>
  return (
    <div className="space-y-2" data-testid="class-board">
      <p className="flex items-center gap-2 text-sm font-black text-[var(--navy)]"><Trophy className="h-4 w-4 text-[var(--orange)]" /> {t("This week’s class board")}</p>
      {board.rows.length === 0 ? <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("No one is on the board yet.")}</p> : (
        <ol className="space-y-1">
          {board.rows.map((r, i) => (
            <li key={i} className={cn("flex items-center justify-between rounded-xl border px-3 py-2 text-sm", r.me ? "border-[var(--orange-text)] bg-[var(--warning-bg)]" : "border-[var(--border)] bg-white")}>
              <span className="font-bold text-[var(--navy)]">{r.place}. {r.name}{r.me ? ` (${t("you")})` : ""}</span>
              <span className="font-black text-[var(--navy)]">{t("{n} points", { n: r.points })}</span>
            </li>
          ))}
        </ol>
      )}
      <p className="text-xs font-semibold text-[var(--text-secondary)]">{t("Points this week: 10 for each day of learning, 5 for each exercise, 1 for each word reviewed. Only first names are shown.")}</p>
    </div>
  )
}
