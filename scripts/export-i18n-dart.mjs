// Builds mobile/lib/i18n_data.dart from the website dictionaries (lib/i18n*.ts), so the app and the
// website share one set of translations. Only texts the app uses (tr('...') in mobile/lib) are exported.
// Fails when the app uses a text with no Amharic or Arabic translation.
// Usage: node scripts/export-i18n-dart.mjs          (write the file)
//        node scripts/export-i18n-dart.mjs --check  (fail if the file is missing texts or out of date; used in CI)
import { readFileSync, readdirSync, statSync, writeFileSync, existsSync } from "node:fs"
import { join } from "node:path"

const CHECK = process.argv.includes("--check")
const OUT = "mobile/lib/i18n_data.dart"
const SOURCES = ["lib/i18n-stage1.ts", "lib/i18n-stage2.ts", "lib/i18n-stage3.ts", "lib/i18n-stage4.ts", "lib/i18n-stage5.ts", "lib/i18n-stage6.ts", "lib/i18n-stage7.ts", "lib/i18n-stage8.ts", "lib/i18n-stage9.ts", "lib/i18n-stage10.ts", "lib/i18n-stage11.ts", "lib/i18n-mobile.ts"]
const BLOCKS = { am: ["am:", "am2", "am3", "am4", "am5", "am6", "am7", "am8", "am9", "am10", "am11", "amM"], ar: ["ar:", "ar2", "ar3", "ar4", "ar5", "ar6", "ar7", "ar8", "ar9", "ar10", "ar11", "arM"] }

const src = SOURCES.filter(existsSync).map((p) => readFileSync(p, "utf8")).join("\n")
const blocks = src.split(/\n(?:export )?const /)
function dict(lang) {
  const out = {}
  for (const name of BLOCKS[lang]) {
    for (const block of blocks.filter((b) => b.startsWith(name))) {
      const body = block.slice(0, block.indexOf("\n}\n") === -1 ? undefined : block.indexOf("\n}\n"))
      for (const m of body.matchAll(/"((?:[^"\\]|\\.)*)":\s*\n?\s*"((?:[^"\\]|\\.)*)"/g)) out[JSON.parse(`"${m[1]}"`)] = JSON.parse(`"${m[2]}"`)
    }
  }
  return out
}
const dicts = { am: dict("am"), ar: dict("ar") }

// Texts the app uses.
const files = []
const walk = (d) => readdirSync(d).forEach((f) => { const p = join(d, f); statSync(p).isDirectory() ? walk(p) : p.endsWith(".dart") && !p.endsWith("i18n_data.dart") && files.push(p) })
walk("mobile/lib")
const undart = (s) => s.replace(/\\(.)/g, (_, c) => ({ n: "\n", t: "\t" })[c] ?? c)
const used = new Map()
let problems = 0
// Fully translated screens: the English given to the shared widgets that translate their own text
// (H, Muted, Pill, Empty, ErrorBox, toast in ui.dart) must be in the dictionary too.
const TRANSLATED = ["main.dart", "ui.dart", "i18n.dart", "screens/auth.dart", "screens/home.dart", "screens/learn.dart", "screens/report.dart", "screens/profile.dart", "language.dart", "screens/school.dart", "screens/exams.dart", "screens/tutors.dart", "screens/progress.dart", "screens/competitions.dart", "screens/siltigna.dart", "screens/listening.dart", "screens/notices.dart", "screens/classes.dart", "screens/family_week.dart", "screens/teach.dart", "screens/lesson_call.dart", "screens/teaching.dart", "screens/lesson_report.dart", "screens/lesson_rating.dart", "screens/tutor_ratings.dart", "screens/tutor_more.dart", "screens/groups_messages.dart", "screens/lesson_extras.dart", "screens/homework_plan.dart", "screens/badges_certs.dart", "screens/reviews_reports.dart", "screens/goals_access.dart", "screens/placement_duels.dart", "call_service.dart", "whiteboard.dart", "photo.dart", "pronunciation.dart"]
const STR = String.raw`(?:'((?:[^'\\]|\\.)*)'|"((?:[^"\\]|\\.)*)")`
const WIDGET_TEXT = [new RegExp(String.raw`\b(?:H|Muted|Pill|ErrorBox)\(\s*` + STR, "g"), new RegExp(String.raw`\bEmpty\(\s*` + STR + String.raw`\s*,\s*` + STR, "g"), new RegExp(String.raw`\btoast\(\s*\w+\s*,\s*` + STR, "g")]
for (const f of files) {
  const code = readFileSync(f, "utf8")
  for (const m of code.matchAll(/\btr\(\s*(?:'((?:[^'\\]|\\.)*)'|"((?:[^"\\]|\\.)*)")/g)) {
    const raw = m[1] ?? m[2]
    if (/(^|[^\\])\$/.test(raw)) { problems++; console.log(`uses $ inside tr() (use {name} instead): ${raw}  (${f})`); continue }
    used.set(undart(raw), f)
  }
  // Texts that come from the server in English, listed in a Dart `const i18nServerTexts = [...]`.
  for (const block of code.matchAll(/const i18nServerTexts = \[([\s\S]*?)\];/g))
    for (const m of block[1].matchAll(new RegExp(STR, "g"))) used.set(undart(m[1] ?? m[2]), f)
  if (TRANSLATED.some((n) => f.replaceAll("\\", "/").endsWith("/" + n))) {
    for (const re of WIDGET_TEXT) for (const m of code.matchAll(re)) {
      for (const raw of m.slice(1).filter((x) => x !== undefined)) {
        if (!/(^|[^\\])\$/.test(raw)) { used.set(undart(raw), f); continue }
        // An interpolated text: look at the whole literal; fine if only data and tr(...) parts are inside.
        const start = m.index + m[0].length - raw.length - 2
        if (/[A-Za-z]{2,}/.test(literalText(code, start))) { problems++; console.log(`English inside an interpolated text given to a translating widget (use tr('… {name}', {...})): ${raw.slice(0, 60)}  (${f})`) }
      }
    }
  }
}
// The text of the Dart string literal starting at `i` (a quote), without its ${...} parts.
function literalText(code, i) {
  const q = code[i]; let out = ""; i++
  while (i < code.length && code[i] !== q) {
    if (code[i] === "\\") { out += code[i + 1]; i += 2; continue }
    if (code[i] === "$" && code[i + 1] === "{") { let depth = 1; i += 2; while (i < code.length && depth) { if (code[i] === "{") depth++; else if (code[i] === "}") depth--; i++ } continue }
    if (code[i] === "$") { i++; while (/\w/.test(code[i])) i++; continue }
    out += code[i]; i++
  }
  return out
}
for (const [text, f] of used) {
  const gaps = ["am", "ar"].filter((l) => !(text in dicts[l]))
  if (gaps.length) { problems++; console.log(`${gaps.join("+")}  ${JSON.stringify(text)}  (${f})`) }
}

const dartStr = (s) => "'" + s.replace(/\\/g, "\\\\").replace(/'/g, "\\'").replace(/\$/g, "\\$").replace(/\n/g, "\\n") + "'"
const keys = [...used.keys()].sort()
const body = ["am", "ar"].map((l) => `  '${l}': {\n${keys.filter((k) => k in dicts[l]).map((k) => `    ${dartStr(k)}: ${dartStr(dicts[l][k])},`).join("\n")}\n  },`).join("\n")
const out = `// GENERATED by scripts/export-i18n-dart.mjs from the website dictionaries (lib/i18n*.ts). Do not edit.\n// ignore_for_file: lines_longer_than_80_chars\n\nconst Map<String, Map<String, String>> i18nData = {\n${body}\n};\n`

// Phone notification texts for the server (backend/app/services/push.py): notice titles and bodies, and the push body.
const PUSH_OUT = "backend/app/services/push_texts.json"
const noticeCode = readFileSync("mobile/lib/screens/notices.dart", "utf8").match(/const i18nServerTexts = \[([\s\S]*?)\];/)[1]
const pushTexts = [...[...noticeCode.matchAll(new RegExp(STR, "g"))].map((m) => undart(m[1] ?? m[2])), "Open Lisan to see it."].sort()
for (const t of pushTexts) for (const l of ["am", "ar"]) if (!(t in dicts[l])) { problems++; console.log(`${l}  ${JSON.stringify(t)}  (push texts)`) }
const pushOut = JSON.stringify(Object.fromEntries(["am", "ar"].map((l) => [l, Object.fromEntries(pushTexts.filter((t) => t in dicts[l]).map((t) => [t, dicts[l][t]]))])), null, 1) + "\n"

if (CHECK) {
  if ((existsSync(PUSH_OUT) ? readFileSync(PUSH_OUT, "utf8") : "") !== pushOut) { problems++; console.log(`${PUSH_OUT} is out of date: run node scripts/export-i18n-dart.mjs`) }
  const current = existsSync(OUT) ? readFileSync(OUT, "utf8") : ""
  if (current !== out) { problems++; console.log(`${OUT} is out of date: run node scripts/export-i18n-dart.mjs`) }
} else {
  writeFileSync(OUT, out)
  writeFileSync(PUSH_OUT, pushOut)
}
console.log(`${used.size} app texts, ${problems} problem(s)`)
process.exit(problems ? 1 : 0)
