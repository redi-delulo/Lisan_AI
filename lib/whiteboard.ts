/**
 * The lesson whiteboard: a shared drawing board in the video room, sent over the room's data channel (LiveKit,
 * topic "lisan-board"), never saved. The same messages are used by the app (mobile/lib/whiteboard.dart).
 *
 * Positions are 0..1 of the board's width and height (the board is 4:3), so it looks the same on every screen.
 * Messages:
 *   {t:"item", item}              a finished stroke or text
 *   {t:"undo", id}                remove one of your own items
 *   {t:"clear"}                   the tutor clears the board
 *   {t:"state", items, last}      the tutor sends the board to someone who has just joined (in parts)
 */

export const BOARD_TOPIC = "lisan-board"
export const BOARD_COLORS = ["#1f2a44", "#f97316", "#16a34a", "#dc2626"] as const
export const MAX_TEXT = 200
const PART_BYTES = 12_000 // keep each data message well under LiveKit's limit
const MAX_ITEMS = 2_000

export type Stroke = { kind: "stroke"; id: string; by: string; color: string; width: number; erase?: boolean; pts: [number, number][] }
export type BoardText = { kind: "text"; id: string; by: string; color: string; x: number; y: number; text: string }
export type BoardItem = Stroke | BoardText
export type BoardMessage =
  | { t: "item"; item: BoardItem }
  | { t: "undo"; id: string }
  | { t: "clear" }
  | { t: "state"; items: BoardItem[]; last: boolean }

const clamp = (n: number) => Math.min(1, Math.max(0, Math.round(n * 1000) / 1000))

/** Fewer points for the same line: drop points closer than about 0.3% of the board to the last one kept. */
export function simplify(pts: [number, number][], minStep = 0.003): [number, number][] {
  const out: [number, number][] = []
  for (const [x, y] of pts) {
    const p: [number, number] = [clamp(x), clamp(y)]
    const last = out[out.length - 1]
    if (!last || Math.hypot(p[0] - last[0], p[1] - last[1]) >= minStep) out.push(p)
  }
  const end = pts[pts.length - 1]
  if (end && out.length > 1) out[out.length - 1] = [clamp(end[0]), clamp(end[1])]
  return out.slice(0, 600)
}

/** Check a message from someone else before using it. `from` is who sent it (their identity, e.g. "tutor:…"). */
export function readMessage(raw: unknown, from: string): BoardMessage | null {
  if (!raw || typeof raw !== "object") return null
  const m = raw as Record<string, unknown>
  const okItem = (i: unknown): BoardItem | null => {
    if (!i || typeof i !== "object") return null
    const it = i as Record<string, unknown>
    if (typeof it.id !== "string" || it.id.length > 40 || typeof it.color !== "string" || !(BOARD_COLORS as readonly string[]).includes(it.color)) return null
    if (it.kind === "stroke" && Array.isArray(it.pts) && it.pts.length >= 1 && it.pts.length <= 600 && typeof it.width === "number") {
      const pts = it.pts.filter((p): p is [number, number] => Array.isArray(p) && p.length === 2 && p.every((n) => typeof n === "number" && Number.isFinite(n))).map(([x, y]) => [clamp(x), clamp(y)] as [number, number])
      return { kind: "stroke", id: it.id, by: String(it.by ?? ""), color: it.color, width: Math.min(24, Math.max(1, it.width)), erase: it.erase === true, pts }
    }
    if (it.kind === "text" && typeof it.text === "string" && typeof it.x === "number" && typeof it.y === "number") {
      const text = it.text.slice(0, MAX_TEXT).trim()
      return text ? { kind: "text", id: it.id, by: String(it.by ?? ""), color: it.color, x: clamp(it.x), y: clamp(it.y), text } : null
    }
    return null
  }
  if (m.t === "item") { const item = okItem(m.item); return item ? { t: "item", item: { ...item, by: from } } : null }
  if (m.t === "undo" && typeof m.id === "string") return { t: "undo", id: m.id }
  if (m.t === "clear") return from.startsWith("tutor:") ? { t: "clear" } : null // only the tutor clears the board
  if (m.t === "state" && Array.isArray(m.items) && from.startsWith("tutor:")) {
    return { t: "state", items: m.items.map(okItem).filter((x): x is BoardItem => x !== null), last: m.last === true }
  }
  return null
}

/** The board after a message. `from` is the sender; you can only undo your own items. */
export function apply(items: BoardItem[], msg: BoardMessage, from: string): BoardItem[] {
  switch (msg.t) {
    case "item": return items.some((x) => x.id === msg.item.id) ? items : [...items, msg.item].slice(-MAX_ITEMS)
    case "undo": return items.filter((x) => !(x.id === msg.id && x.by === from))
    case "clear": return []
    case "state": {
      const have = new Set(items.map((x) => x.id))
      return [...items, ...msg.items.filter((x) => !have.has(x.id))].slice(-MAX_ITEMS)
    }
  }
}

/** The board in parts small enough for one data message each, for someone who has just joined. */
export function stateParts(items: BoardItem[]): BoardMessage[] {
  const parts: BoardMessage[] = []
  let part: BoardItem[] = [], size = 0
  for (const it of items) {
    const n = JSON.stringify(it).length
    if (part.length && size + n > PART_BYTES) { parts.push({ t: "state", items: part, last: false }); part = []; size = 0 }
    part.push(it); size += n
  }
  parts.push({ t: "state", items: part, last: true })
  return parts
}

export const newId = () => Math.random().toString(36).slice(2, 10) + Date.now().toString(36)

/** Draw the board on a canvas of any size. */
export function draw(ctx: CanvasRenderingContext2D, items: BoardItem[], w: number, h: number) {
  ctx.clearRect(0, 0, w, h)
  for (const it of items) {
    if (it.kind === "stroke") {
      ctx.save()
      ctx.globalCompositeOperation = it.erase ? "destination-out" : "source-over"
      ctx.strokeStyle = it.color
      ctx.lineWidth = (it.erase ? it.width * 4 : it.width) * (w / 800)
      ctx.lineCap = "round"; ctx.lineJoin = "round"
      ctx.beginPath()
      it.pts.forEach(([x, y], i) => (i ? ctx.lineTo(x * w, y * h) : ctx.moveTo(x * w, y * h)))
      if (it.pts.length === 1) ctx.lineTo(it.pts[0][0] * w + 0.1, it.pts[0][1] * h)
      ctx.stroke()
      ctx.restore()
    } else {
      ctx.fillStyle = it.color
      ctx.font = `700 ${Math.round(w / 32)}px system-ui, sans-serif`
      ctx.textBaseline = "top"
      ctx.direction = "inherit"
      it.text.split("\n").forEach((line, i) => ctx.fillText(line, it.x * w, it.y * h + i * (w / 26)))
    }
  }
}
