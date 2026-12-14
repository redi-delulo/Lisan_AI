// Lists every t("...") text used in components/ that has no Amharic or Arabic translation.
// Usage: node scripts/i18n-check.mjs   (exit code 1 when something is missing)
import { readFileSync, readdirSync, statSync } from "node:fs"
import { join } from "node:path"

const files = []
const walk = (d) => readdirSync(d).forEach((f) => { const p = join(d, f); statSync(p).isDirectory() ? walk(p) : p.endsWith(".tsx") && files.push(p) })
walk("components")
const used = new Map()
for (const f of files) {
  for (const m of readFileSync(f, "utf8").matchAll(/\bt\(\s*"((?:[^"\\]|\\.)*)"/g)) used.set(JSON.parse(`"${m[1]}"`), f)
}
const dictSrc = ["lib/i18n.ts", "lib/i18n-stage2.ts", "lib/i18n-stage3.ts"].map((p) => { try { return readFileSync(p, "utf8") } catch { return "" } }).join("\n")
const keysOf = (name) => {
  const set = new Set()
  for (const block of dictSrc.split(/\n(?:export )?const /).filter((b) => b.startsWith(name))) {
    for (const m of block.matchAll(/"((?:[^"\\]|\\.)*)":\s*\n?\s*"/g)) set.add(JSON.parse(`"${m[1]}"`))
  }
  return set
}
const am = new Set([...keysOf("am:"), ...keysOf("am2"), ...keysOf("am3")])
const ar = new Set([...keysOf("ar:"), ...keysOf("ar2"), ...keysOf("ar3")])
let missing = 0
for (const [text, file] of used) {
  const gaps = [!am.has(text) && "am", !ar.has(text) && "ar"].filter(Boolean)
  if (gaps.length) { missing++; console.log(`${gaps.join("+")}  ${JSON.stringify(text)}  (${file})`) }
}
console.log(`${used.size} texts used, ${missing} missing a translation`)
process.exit(missing ? 1 : 0)
