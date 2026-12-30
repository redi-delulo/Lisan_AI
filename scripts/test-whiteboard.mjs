// Tests for the lesson whiteboard's messages (lib/whiteboard.ts): node scripts/test-whiteboard.mjs
import assert from "node:assert/strict"
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs"
import { tmpdir } from "node:os"
import { join } from "node:path"
import { pathToFileURL } from "node:url"
import ts from "typescript"

const js = ts.transpileModule(readFileSync("lib/whiteboard.ts", "utf8"), { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText
const file = join(mkdtempSync(join(tmpdir(), "wb-")), "wb.mjs")
writeFileSync(file, js)
const wb = await import(pathToFileURL(file).href)
let n = 0
const test = (name, fn) => { fn(); n++; console.log("ok " + name) }
const T = "tutor:u1", S = "student:u2"
const stroke = (id, by = "") => ({ kind: "stroke", id, by, color: "#1f2a44", width: 3, pts: [[0.1, 0.1], [0.5, 0.5]] })

test("simplify drops near points, keeps the end, stays on the board", () => {
  const pts = Array.from({ length: 100 }, (_, i) => [i / 1000, 0.2])
  const out = wb.simplify([...pts, [1.5, -0.2]])
  assert.ok(out.length < 40)
  assert.deepEqual(out[out.length - 1], [1, 0])
  assert.ok(out.every(([x, y]) => x >= 0 && x <= 1 && y >= 0 && y <= 1))
})
test("an item from someone is theirs, whatever 'by' it claims", () => {
  const m = wb.readMessage({ t: "item", item: stroke("a", T) }, S)
  assert.equal(m.item.by, S)
})
test("bad messages are refused", () => {
  assert.equal(wb.readMessage({ t: "item", item: { ...stroke("a"), color: "#123456" } }, S), null)       // not a board colour
  assert.equal(wb.readMessage({ t: "item", item: { ...stroke("a"), pts: Array(700).fill([0, 0]) } }, S), null)
  assert.equal(wb.readMessage({ t: "item", item: { kind: "text", id: "x", color: "#1f2a44", x: 0, y: 0, text: "  " } }, S), null)
  assert.equal(wb.readMessage("nonsense", S), null)
  assert.equal(wb.readMessage({ t: "item", item: { kind: "text", id: "x", color: "#1f2a44", x: 0, y: 0, text: "a".repeat(500) } }, S).item.text.length, 200)
})
test("only the tutor clears the board or sends it to newcomers", () => {
  assert.equal(wb.readMessage({ t: "clear" }, S), null)
  assert.deepEqual(wb.readMessage({ t: "clear" }, T), { t: "clear" })
  assert.equal(wb.readMessage({ t: "state", items: [], last: true }, "guardian:u3"), null)
  assert.equal(wb.readMessage({ t: "state", items: [stroke("a")], last: true }, T).items.length, 1)
})
test("undo removes only your own item", () => {
  let items = [{ ...stroke("a"), by: T }, { ...stroke("b"), by: S }]
  items = wb.apply(items, { t: "undo", id: "a" }, S)
  assert.equal(items.length, 2)
  items = wb.apply(items, { t: "undo", id: "b" }, S)
  assert.deepEqual(items.map((x) => x.id), ["a"])
})
test("items are not added twice; state fills in what is missing", () => {
  let items = wb.apply([], { t: "item", item: { ...stroke("a"), by: S } }, S)
  items = wb.apply(items, { t: "item", item: { ...stroke("a"), by: S } }, S)
  assert.equal(items.length, 1)
  items = wb.apply(items, { t: "state", items: [stroke("a"), stroke("b")], last: true }, T)
  assert.deepEqual(items.map((x) => x.id), ["a", "b"])
  assert.deepEqual(wb.apply(items, { t: "clear" }, T), [])
})
test("a big board is sent in parts that each fit in a data message", () => {
  const many = Array.from({ length: 300 }, (_, i) => ({ ...stroke("s" + i), pts: Array.from({ length: 100 }, (_, k) => [k / 100, 0.5]) }))
  const parts = wb.stateParts(many)
  assert.ok(parts.length > 1 && parts.every((p) => JSON.stringify(p).length < 15_000))
  assert.equal(parts.flatMap((p) => p.items).length, 300)
  assert.deepEqual(parts.map((p) => p.last), [...Array(parts.length - 1).fill(false), true])
  assert.deepEqual(wb.stateParts([]), [{ t: "state", items: [], last: true }])
})
console.log(`${n} whiteboard tests passed`)
