// Translation review: list every Amharic and Arabic text, and bring reviewers' corrections back.
//
//   node scripts/review-sheet.mjs export review.json     # every text in use: English, Amharic, Arabic, where used
//   node scripts/review-sheet.mjs import corrections.csv  # apply the "Amharic correction" / "Arabic correction" columns
//
// One row per English text. A correction is written to every place that text is translated (website and app
// dictionaries in lib/, and backend/app/i18n/server_texts.json), then run the usual exports:
//   node scripts/export-i18n-web.mjs && node scripts/export-i18n-dart.mjs
import { readFileSync, readdirSync, statSync, writeFileSync } from "node:fs"
import { join } from "node:path"

const DICTS = readdirSync("lib").filter((f) => /^i18n-(stage\d+|mobile)\.ts$/.test(f)).map((f) => join("lib", f))
  .concat(existsLib("lib/i18n.ts") ? ["lib/i18n.ts"] : [])
const SERVER = "backend/app/i18n/server_texts.json"
function existsLib(p) { try { return statSync(p).isFile() } catch { return false } }

// The dictionary blocks of a file: `const am...` / `const ar...` objects, with their text and position.
function blocks(src) {
  const out = []
  const re = /(?:^|\n)(?:export )?const ((am|ar)\w*)\s*(?::[^=]+)?=\s*\{/g
  let m
  while ((m = re.exec(src))) {
    const start = m.index + m[0].length
    let depth = 1, i = start, inStr = false
    for (; i < src.length && depth; i++) {
      const c = src[i]
      if (inStr) { if (c === "\\") i++; else if (c === '"') inStr = false }
      else if (c === '"') inStr = true
      else if (c === "{") depth++
      else if (c === "}") depth--
    }
    out.push({ name: m[1], lang: m[2], start, end: i - 1 })
  }
  return out
}
const PAIR = /"((?:[^"\\]|\\.)*)":\s*\n?\s*"((?:[^"\\]|\\.)*)"/g
const unq = (s) => JSON.parse(`"${s}"`)

function dictionaries() {
  const found = { am: new Map(), ar: new Map() }  // English -> translation (later files win, as in the app)
  for (const f of DICTS) {
    const src = readFileSync(f, "utf8")
    for (const b of blocks(src)) for (const m of src.slice(b.start, b.end).matchAll(PAIR)) found[b.lang].set(unq(m[1]), unq(m[2]))
  }
  return found
}

function webUsed() {
  const files = []
  const walk = (d) => readdirSync(d).forEach((f) => { const p = join(d, f); statSync(p).isDirectory() ? walk(p) : /\.tsx?$/.test(p) && files.push(p) })
  walk("components"); walk("app")
  const used = new Set()
  for (const f of files) {
    const src = readFileSync(f, "utf8")
    for (const m of src.matchAll(/\b(?:t|tr)\(\s*"((?:[^"\\]|\\.)*)"/g)) used.add(unq(m[1]))
    for (const m of src.matchAll(/\b(?:title|text|message|label|hint|subtitle|placeholder)="([^"]*[A-Za-z][^"]*)"/g)) used.add(m[1])
    for (const m of src.matchAll(/\b(?:title|text|message)=\{[^}]*?\?\s*"([^"]+)"\s*:\s*"([^"]+)"/g)) { used.add(m[1]); used.add(m[2]) }
  }
  return used
}

function appUsed() {
  // The app's generated dictionary holds exactly the texts the app uses.
  const src = readFileSync("mobile/lib/i18n_data.dart", "utf8")
  const am = src.slice(src.indexOf("'am': {") + 7, src.indexOf("'ar': {"))
  return new Set([...am.matchAll(/^\s*'((?:[^'\\]|\\.)*)':/gm)].map((m) => m[1].replace(/\\'/g, "'").replace(/\\\$/g, "$").replace(/\\\\/g, "\\").replace(/\\n/g, "\n")))
}

function exportRows(out) {
  const d = dictionaries()
  const server = JSON.parse(readFileSync(SERVER, "utf8"))
  const web = webUsed(), app = appUsed()
  const texts = new Set([...web, ...app, ...Object.keys(server.am)])
  const rows = []
  for (const en of texts) {
    const where = [web.has(en) && d.am.has(en) && "Website", app.has(en) && "App", en in server.am && "Server"].filter(Boolean)
    if (!where.length) continue
    const am = d.am.get(en) ?? server.am[en] ?? "", ar = d.ar.get(en) ?? server.ar[en] ?? ""
    const differs = en in server.am && d.am.has(en) && (server.am[en] !== d.am.get(en) || server.ar[en] !== d.ar.get(en))
    rows.push({ en, am, ar, where: where.join(", "), note: differs ? "The server has a different wording; a correction updates both." : "" })
  }
  rows.sort((a, b) => a.where.localeCompare(b.where) || a.en.localeCompare(b.en))
  writeFileSync(out, JSON.stringify(rows, null, 1))
  console.log(`${rows.length} texts → ${out}`)
}

// A small CSV reader (quotes, commas and new lines inside quotes).
function readCsv(text) {
  const rows = []; let row = [], cell = "", q = false
  for (let i = 0; i < text.length; i++) {
    const c = text[i]
    if (q) { if (c === '"' && text[i + 1] === '"') { cell += '"'; i++ } else if (c === '"') q = false; else cell += c }
    else if (c === '"') q = true
    else if (c === ",") { row.push(cell); cell = "" }
    else if (c === "\n" || c === "\r") { if (c === "\r" && text[i + 1] === "\n") i++; row.push(cell); rows.push(row); row = []; cell = "" }
    else cell += c
  }
  if (cell || row.length) { row.push(cell); rows.push(row) }
  return rows.filter((r) => r.some((x) => x.trim()))
}

const PLACE = (s) => [...s.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort().join(",")
const js = (s) => JSON.stringify(s)

function importCsv(file) {
  const [head, ...rows] = readCsv(readFileSync(file, "utf8").replace(/^\uFEFF/, ""))
  const col = (name) => head.findIndex((h) => h.trim().toLowerCase() === name.toLowerCase())
  const iEn = col("English"), fix = { am: col("Amharic correction"), ar: col("Arabic correction") }
  if (iEn < 0 || fix.am < 0 || fix.ar < 0) throw new Error('The file needs the columns "English", "Amharic correction" and "Arabic correction".')
  const changes = { am: new Map(), ar: new Map() }, problems = []
  const now = dictionaries(), server = JSON.parse(readFileSync(SERVER, "utf8"))
  for (const r of rows) {
    const en = (r[iEn] ?? "").trim()
    for (const lang of ["am", "ar"]) {
      const v = (r[fix[lang]] ?? "").trim()
      if (!en || !v) continue
      // Keep the {values}: the same as the English, or as the translation now (e.g. Arabic "one book" for "{n} book").
      const current = now[lang].get(en) ?? server[lang][en] ?? ""
      if (PLACE(v) !== PLACE(en) && PLACE(v) !== PLACE(current)) { problems.push(`${lang}: "${en}" — the correction must keep ${PLACE(en) ? "{" + PLACE(en).replaceAll(",", "}, {") + "}" : "no {values}"}`); continue }
      changes[lang].set(en, v)
    }
  }
  let written = 0
  for (const f of DICTS) {
    let src = readFileSync(f, "utf8")
    // Replace from the end so earlier positions stay right.
    const edits = []
    for (const b of blocks(src)) {
      const want = changes[b.lang]
      for (const m of src.slice(b.start, b.end).matchAll(PAIR)) {
        const en = unq(m[1])
        if (want.has(en) && unq(m[2]) !== want.get(en)) {
          const at = b.start + m.index
          edits.push([at, at + m[0].length, `${js(en)}: ${js(want.get(en))}`])
        }
      }
    }
    for (const [a, z, text] of edits.sort((x, y) => y[0] - x[0])) src = src.slice(0, a) + text + src.slice(z)
    if (edits.length) { writeFileSync(f, src); written += edits.length; console.log(`${f}: ${edits.length}`) }
  }
  let s = 0
  for (const lang of ["am", "ar"]) for (const [en, v] of changes[lang]) if (en in server[lang] && server[lang][en] !== v) { server[lang][en] = v; s++ }
  if (s) { writeFileSync(SERVER, JSON.stringify(server, null, 1)); console.log(`${SERVER}: ${s}`); written += s }
  for (const p of problems) console.log("NOT APPLIED " + p)
  console.log(`${written} translation(s) updated, ${problems.length} not applied. Now run: node scripts/export-i18n-web.mjs && node scripts/export-i18n-dart.mjs`)
  return problems.length ? 1 : 0
}

const [cmd, file] = process.argv.slice(2)
if (cmd === "export" && file) exportRows(file)
else if (cmd === "import" && file) process.exit(importCsv(file))
else { console.log("Usage: node scripts/review-sheet.mjs export review.json | import corrections.csv"); process.exit(2) }
