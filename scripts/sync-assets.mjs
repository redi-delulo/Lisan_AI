// Copies the brand asset pack from pub/ (the source of truth) into public/,
// which is the only folder Next.js serves statically. Runs before dev/build.
import { cpSync, existsSync, mkdirSync, readdirSync } from 'node:fs'
import { join, resolve } from 'node:path'

const root = process.cwd()
const source = resolve(root, 'pub')
const target = resolve(root, 'public')
const folders = ['logo', 'icons', 'illustrations', 'images']

if (!existsSync(source)) {
  console.error('Missing pub/ asset folder.')
  process.exit(1)
}
mkdirSync(target, { recursive: true })
let count = 0
for (const folder of folders) {
  const from = join(source, folder)
  if (!existsSync(from)) continue
  cpSync(from, join(target, folder), { recursive: true })
  count += readdirSync(from).length
}
console.log(`Synced ${count} asset files from pub/ to public/`)
