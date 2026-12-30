"use client"

/** The shared lesson whiteboard (see lib/whiteboard.ts). Drawn on a 4:3 canvas; nothing is saved. */
import { Eraser, PenLine, Trash2, Type, Undo2 } from "lucide-react"
import { useCallback, useEffect, useRef, useState } from "react"

import { useT } from "@/components/i18n-provider"
import { cn } from "@/lib/utils"
import { BOARD_COLORS, BoardItem, BoardMessage, MAX_TEXT, draw, newId, simplify } from "@/lib/whiteboard"

const COLOR_NAMES = ["Dark blue", "Orange", "Green", "Red"]
type Tool = "pen" | "eraser" | "text"

export function LessonWhiteboard({ items, me, isTutor, send, blockText }: {
  items: BoardItem[]
  me: string                                // my identity in the room
  isTutor: boolean
  send: (msg: BoardMessage) => void         // publishes to the room and applies it here
  blockText: (text: string) => string | null // a reason not to send this text (contact details with under-18s), or null
}) {
  const t = useT()
  const canvas = useRef<HTMLCanvasElement>(null)
  const drawing = useRef<[number, number][] | null>(null)
  const [tool, setTool] = useState<Tool>("pen")
  const [color, setColor] = useState<string>(BOARD_COLORS[0])
  const [text, setText] = useState("")
  const [note, setNote] = useState<string | null>(null)

  const paint = useCallback(() => {
    const c = canvas.current
    if (!c) return
    const r = c.getBoundingClientRect(), dpr = window.devicePixelRatio || 1
    if (c.width !== Math.round(r.width * dpr)) { c.width = Math.round(r.width * dpr); c.height = Math.round(r.width * 0.75 * dpr) }
    const ctx = c.getContext("2d")
    if (!ctx) return
    const live: BoardItem[] = drawing.current && drawing.current.length
      ? [{ kind: "stroke", id: "live", by: me, color, width: 3, erase: tool === "eraser", pts: drawing.current }] : []
    draw(ctx, [...items, ...live], c.width, c.height)
  }, [items, me, color, tool])

  useEffect(() => {
    paint()
    const c = canvas.current
    if (!c || typeof ResizeObserver === "undefined") return
    const ro = new ResizeObserver(() => paint())
    ro.observe(c)
    return () => ro.disconnect()
  }, [paint])

  const at = (e: React.PointerEvent<HTMLCanvasElement>): [number, number] => {
    const r = e.currentTarget.getBoundingClientRect()
    return [(e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height]
  }

  function down(e: React.PointerEvent<HTMLCanvasElement>) {
    if (tool === "text") {
      const value = text.trim().slice(0, MAX_TEXT)
      if (!value) { setNote("Type your text first, then tap the board where it goes."); return }
      const why = blockText(value)
      if (why) { setNote(why); return }
      const [x, y] = at(e)
      send({ t: "item", item: { kind: "text", id: newId(), by: me, color, x, y, text: value } })
      setText(""); setNote(null)
      return
    }
    e.currentTarget.setPointerCapture(e.pointerId)
    drawing.current = [at(e)]
    paint()
  }
  function move(e: React.PointerEvent<HTMLCanvasElement>) {
    if (!drawing.current) return
    drawing.current.push(at(e))
    paint()
  }
  function up() {
    const pts = drawing.current
    drawing.current = null
    if (!pts || !pts.length) return
    send({ t: "item", item: { kind: "stroke", id: newId(), by: me, color, width: 3, erase: tool === "eraser", pts: simplify(pts) } })
  }

  const mine = [...items].reverse().find((x) => x.by === me)
  const toolBtn = (id: Tool, label: string, icon: React.ReactNode) => (
    <button type="button" onClick={() => setTool(id)} aria-pressed={tool === id}
      className={cn("inline-flex items-center gap-1 rounded-lg border px-3 py-1.5 text-sm font-bold", tool === id ? "border-[var(--navy)] bg-[var(--soft-blue)] text-[var(--navy)]" : "border-[var(--border)] text-[var(--text-secondary)]")}>
      {icon} {t(label)}
    </button>
  )

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2" role="toolbar" aria-label={t("Whiteboard tools")}>
        {toolBtn("pen", "Pen", <PenLine className="h-4 w-4" />)}
        {toolBtn("eraser", "Eraser", <Eraser className="h-4 w-4" />)}
        {toolBtn("text", "Text", <Type className="h-4 w-4" />)}
        <span className="mx-1 flex gap-1" role="group" aria-label={t("Colour")}>
          {BOARD_COLORS.map((c, i) => (
            <button key={c} type="button" onClick={() => setColor(c)} aria-pressed={color === c} aria-label={t(COLOR_NAMES[i])} title={t(COLOR_NAMES[i])}
              className={cn("h-8 w-8 rounded-full border-2", color === c ? "border-[var(--navy)] ring-2 ring-[var(--orange)]" : "border-white")} style={{ backgroundColor: c }} />
          ))}
        </span>
        <button type="button" disabled={!mine} onClick={() => mine && send({ t: "undo", id: mine.id })} className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] px-3 py-1.5 text-sm font-bold text-[var(--text-secondary)] disabled:opacity-40">
          <Undo2 className="h-4 w-4 rtl:-scale-x-100" /> {t("Undo mine")}
        </button>
        {isTutor && (
          <button type="button" disabled={!items.length} onClick={() => send({ t: "clear" })} className="inline-flex items-center gap-1 rounded-lg border border-[var(--border)] px-3 py-1.5 text-sm font-bold text-[var(--error)] disabled:opacity-40">
            <Trash2 className="h-4 w-4" /> {t("Clear board")}
          </button>
        )}
      </div>
      {tool === "text" && (
        <input value={text} onChange={(e) => setText(e.target.value)} maxLength={MAX_TEXT} dir="auto" aria-label={t("Text for the board")}
          placeholder={t("Type, then tap the board where it goes")} className="h-10 w-full rounded-lg border border-[var(--border)] px-3 text-sm" />
      )}
      {note && <p className="text-sm font-bold text-[var(--error)]" role="alert">{t(note)}</p>}
      <canvas ref={canvas} onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerCancel={up}
        role="img" aria-label={t("Whiteboard: {n} items", { n: items.length })}
        className="aspect-[4/3] w-full touch-none rounded-xl border border-[var(--border)] bg-white" style={{ cursor: tool === "text" ? "text" : "crosshair" }} />
      <p className="text-xs font-semibold text-[var(--text-secondary)]">{t("The whiteboard is shared with everyone in the room and is not saved.")}</p>
    </div>
  )
}
