// Help Center review: list every part of the Help Center articles in Amharic and Arabic, and bring corrections back.
//
//   node scripts/help-review.mjs export help-review.json   # one row per part: section, part, English, Amharic, Arabic
//   node scripts/help-review.mjs import corrections.csv     # columns "Part", "Amharic correction", "Arabic correction"
//   node scripts/help-review.mjs check                      # rebuilding the files from their data changes nothing
//
// The Amharic and Arabic files are rebuilt from their data in the same layout, so a correction changes only its line.
// Example sentences are practice sentences in the language being learned, the same in every version: not reviewed.
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs"
import { tmpdir } from "node:os"
import { join } from "node:path"
import { pathToFileURL } from "node:url"
import ts from "typescript"

const FILES = { en: "lib/help-content.ts", am: "lib/help-content-am.ts", ar: "lib/help-content-ar.ts" }
const NAMES = { en: "HELP_SECTIONS", am: "HELP_SECTIONS_AM", ar: "HELP_SECTIONS_AR" }

async function load(lang) {
  const out = ts.transpileModule(readFileSync(FILES[lang], "utf8"), { compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2022 } }).outputText
  const dir = mkdtempSync(join(tmpdir(), "help-")), file = join(dir, "help.mjs")
  writeFileSync(file, out)
  return (await import(pathToFileURL(file).href))[NAMES[lang]]
}

// Every reviewable text of one language, keyed by its place: "start · title", "start · steps 1 · item 3", ...
function parts(sections) {
  const out = new Map()
  for (const s of sections) {
    out.set(`${s.id} · title`, s.title)
    out.set(`${s.id} · summary`, s.summary)
    const count = {}
    for (const b of s.blocks) {
      const n = (count[b.type] = (count[b.type] ?? 0) + 1), at = `${s.id} · ${b.type} ${n}`
      if (b.type === "p" || b.type === "note") out.set(at, b.text)
      if (b.type === "example") out.set(`${at} · label`, b.label)
      if (b.type === "list" || b.type === "steps") b.items.forEach((t, i) => out.set(`${at} · item ${i + 1}`, t))
      if (b.type === "qa") b.items.forEach((x, i) => { out.set(`${at} · question ${i + 1}`, x.q); out.set(`${at} · answer ${i + 1}`, x.a) })
    }
  }
  return out
}

function setPart(sections, place, text) {
  const [id, block, field] = place.split(" · ")
  const s = sections.find((x) => x.id === id)
  if (!s) return false
  if (block === "title" || block === "summary") { s[block] = text; return true }
  const [type, nth] = block.split(" "), b = s.blocks.filter((x) => x.type === type)[Number(nth) - 1]
  if (!b) return false
  if (!field) { b.text = text; return true }
  const [what, k] = field.split(" "), i = Number(k) - 1
  if (what === "label") { b.label = text; return true }
  if (what === "item" && i < b.items.length) { b.items[i] = text; return true }
  if ((what === "question" || what === "answer") && i < b.items.length) { b.items[i][what === "question" ? "q" : "a"] = text; return true }
  return false
}

// The files' own layout.
const q = (s) => JSON.stringify(s)
function block(b) {
  if (b.type === "p") return `      { type: "p", text: ${q(b.text)} },`
  if (b.type === "note") return `      { type: "note", tone: ${q(b.tone)}, text: ${q(b.text)} },`
  if (b.type === "example") return `      { type: "example", label: ${q(b.label)}, text: ${q(b.text)}${b.dir ? `, dir: ${q(b.dir)}` : ""} },`
  const items = b.type === "qa" ? b.items.map((x) => `          { q: ${q(x.q)}, a: ${q(x.a)} },`) : b.items.map((t) => `          ${q(t)},`)
  return [`      {`, `        type: ${q(b.type)},`, `        items: [`, ...items, `        ],`, `      },`].join("\n")
}
function render(lang, sections) {
  const src = readFileSync(FILES[lang], "utf8")
  const head = src.slice(0, src.indexOf(`export const ${NAMES[lang]}`))
  const body = sections.map((s) => [`  {`, `    id: ${q(s.id)},`, `    title: ${q(s.title)},`, `    summary: ${q(s.summary)},`, `    blocks: [`, ...s.blocks.map(block), `    ],`, `  },`].join("\n")).join("\n")
  return `${head}export const ${NAMES[lang]}: HelpSection[] = [\n${body}\n]\n`
}

function readCsv(text) {
  const rows = []; let row = [], cell = "", inq = false
  for (let i = 0; i < text.length; i++) {
    const c = text[i]
    if (inq) { if (c === '"' && text[i + 1] === '"') { cell += '"'; i++ } else if (c === '"') inq = false; else cell += c }
    else if (c === '"') inq = true
    else if (c === ",") { row.push(cell); cell = "" }
    else if (c === "\n" || c === "\r") { if (c === "\r" && text[i + 1] === "\n") i++; row.push(cell); rows.push(row); row = []; cell = "" }
    else cell += c
  }
  if (cell || row.length) { row.push(cell); rows.push(row) }
  return rows.filter((r) => r.some((x) => x.trim()))
}

const [cmd, file] = process.argv.slice(2)
const data = { en: await load("en"), am: await load("am"), ar: await load("ar") }
if (cmd === "check") {
  let same = true
  for (const lang of ["am", "ar"]) if (render(lang, data[lang]) !== readFileSync(FILES[lang], "utf8")) { same = false; console.log(`${FILES[lang]}: rebuilding changes the file`) }
  console.log(same ? "Rebuilding the Help Center files from their data changes nothing." : "")
  process.exit(same ? 0 : 1)
} else if (cmd === "export" && file) {
  const en = parts(data.en), am = parts(data.am), ar = parts(data.ar)
  const rows = [...en].map(([place, text]) => ({ section: data.en.find((s) => s.id === place.split(" · ")[0]).title, place, en: text, am: am.get(place) ?? "", ar: ar.get(place) ?? "" }))
  writeFileSync(file, JSON.stringify(rows, null, 1))
  console.log(`${rows.length} parts → ${file}`)
} else if (cmd === "import" && file) {
  const [head, ...rows] = readCsv(readFileSync(file, "utf8").replace(/^\uFEFF/, ""))
  const col = (n) => head.findIndex((h) => h.trim().toLowerCase() === n.toLowerCase())
  const iPart = col("Part"), fix = { am: col("Amharic correction"), ar: col("Arabic correction") }
  if (iPart < 0 || fix.am < 0 || fix.ar < 0) { console.log('The file needs the columns "Part", "Amharic correction" and "Arabic correction".'); process.exit(2) }
  let done = 0, bad = 0
  for (const lang of ["am", "ar"]) {
    let changed = 0
    for (const r of rows) {
      const place = (r[iPart] ?? "").trim(), v = (r[fix[lang]] ?? "").trim()
      if (!place || !v) continue
      if (setPart(data[lang], place, v)) changed++
      else { bad++; console.log(`NOT APPLIED ${lang}: no part "${place}"`) }
    }
    if (changed) { writeFileSync(FILES[lang], render(lang, data[lang])); console.log(`${FILES[lang]}: ${changed}`) }
    done += changed
  }
  console.log(`${done} correction(s) applied, ${bad} not applied. Then run: node scripts/i18n-check.mjs`)
  process.exit(bad ? 1 : 0)
} else { console.log("Usage: node scripts/help-review.mjs export help-review.json | import corrections.csv | check"); process.exit(2) }
