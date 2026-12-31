// Lists every t("...") text used in components/ that has no Amharic or Arabic translation.
// Usage: node scripts/i18n-check.mjs   (exit code 1 when something is missing)
import { readFileSync, readdirSync, statSync } from "node:fs"
import { join } from "node:path"

const files = []
const walk = (d) => readdirSync(d).forEach((f) => { const p = join(d, f); statSync(p).isDirectory() ? walk(p) : p.endsWith(".tsx") && files.push(p) })
walk("components")
// Screens that are fully translated: plain English given to shared components (EmptyState title/text, ErrorState
// message, Field label/hint, ...) is translated inside those components, so it must be in the dictionary too.
const TRANSLATED = ["shell.tsx", "home.tsx", "auth.tsx", "chat.tsx", "practice.tsx", "school.tsx", "exams.tsx", "mic-button.tsx", "listen-button.tsx", "language-tutor.tsx", "tutors.tsx", "bookings.tsx", "family.tsx", "delete-account.tsx", "report-button.tsx", "achievements.tsx", "progress.tsx", "competitions.tsx", "siltigna.tsx", "help.tsx", "pricing.tsx", "reading-prefs.tsx", "security.tsx", "teach.tsx", "earnings.tsx", "review.tsx", "tutor-verification.tsx", "admin-console.tsx", "content.tsx", "exam-authoring.tsx", "finance.tsx", "admin-ai.tsx", "account.tsx", "notices.tsx", "pronunciation.tsx", "classes.tsx", "charts.tsx", "family-week.tsx", "admin-system.tsx", "offline.tsx", "class-report.tsx", "lesson.tsx", "lesson-whiteboard.tsx", "discount.tsx", "calendar-link.tsx", "groups.tsx", "tutor-groups.tsx", "messages.tsx", "reported-messages.tsx", "lesson-extras.tsx", "homework.tsx", "study-plan.tsx", "gifts.tsx", "disputes.tsx", "certificates.tsx", "reviews.tsx", "monthly-reports.tsx", "goals.tsx", "placement.tsx", "class-extras.tsx"]
const used = new Map()
for (const f of files) {
  const src = readFileSync(f, "utf8")
  for (const m of src.matchAll(/\b(?:t|tr)\(\s*"((?:[^"\\]|\\.)*)"/g)) used.set(JSON.parse(`"${m[1]}"`), f)
  if (TRANSLATED.some((n) => f.endsWith(n))) {
    for (const m of src.matchAll(/\b(?:title|text|message|label|hint|subtitle|placeholder)="([^"]*[A-Za-z][^"]*)"/g)) used.set(m[1], f)
    for (const m of src.matchAll(/\b(?:title|text|message)=\{[^}]*?\?\s*"([^"]+)"\s*:\s*"([^"]+)"/g)) { used.set(m[1], f); used.set(m[2], f) }
  }
}
const dictSrc = ["lib/i18n-stage1.ts", "lib/i18n-stage2.ts", "lib/i18n-stage3.ts", "lib/i18n-stage4.ts", "lib/i18n-stage5.ts", "lib/i18n-stage6.ts", "lib/i18n-stage7.ts", "lib/i18n-stage8.ts", "lib/i18n-stage9.ts", "lib/i18n-stage10.ts", "lib/i18n-stage11.ts"].map((p) => { try { return readFileSync(p, "utf8") } catch { return "" } }).join("\n")
const keysOf = (name) => {
  const set = new Set()
  for (const block of dictSrc.split(/\n(?:export )?const /).filter((b) => b.startsWith(name))) {
    for (const m of block.matchAll(/"((?:[^"\\]|\\.)*)":\s*\n?\s*"/g)) set.add(JSON.parse(`"${m[1]}"`))
  }
  return set
}
const am = new Set([...keysOf("am:"), ...keysOf("am2"), ...keysOf("am3"), ...keysOf("am4"), ...keysOf("am5"), ...keysOf("am6"), ...keysOf("am7"), ...keysOf("am8"), ...keysOf("am9"), ...keysOf("am10"), ...keysOf("am11")])
const ar = new Set([...keysOf("ar:"), ...keysOf("ar2"), ...keysOf("ar3"), ...keysOf("ar4"), ...keysOf("ar5"), ...keysOf("ar6"), ...keysOf("ar7"), ...keysOf("ar8"), ...keysOf("ar9"), ...keysOf("ar10"), ...keysOf("ar11")])
let missing = 0
for (const [text, file] of used) {
  const gaps = [!am.has(text) && "am", !ar.has(text) && "ar"].filter(Boolean)
  if (gaps.length) { missing++; console.log(`${gaps.join("+")}  ${JSON.stringify(text)}  (${file})`) }
}
console.log(`${used.size} texts used, ${missing} missing a translation`)

// The Help Center is kept as data in each language: every version must have the same sections, blocks and items.
const shape = (p) => readFileSync(p, "utf8").split(/\n\s*id: "/).slice(1).map((sec) =>
  sec.split('"')[0] + ":" + [...sec.matchAll(/type: "(\w+)"|^\s+"[^\n]*",?$|\{ q: /gm)].map((m) => m[1] ?? (m[0].includes("q:") ? "q" : "i")).join(""))
const helpEn = shape("lib/help-content.ts")
for (const lang of ["am", "ar"]) {
  const other = shape(`lib/help-content-${lang}.ts`)
  helpEn.forEach((sec, i) => { if (sec !== other[i]) { missing++; console.log(`help-${lang}: section ${i + 1} differs from English (${sec.split(":")[0]})`) } })
  if (other.length !== helpEn.length) { missing++; console.log(`help-${lang}: ${other.length} sections, English has ${helpEn.length}`) }
}
console.log(`Help Center: ${helpEn.length} sections checked in am and ar`)
process.exit(missing ? 1 : 0)
