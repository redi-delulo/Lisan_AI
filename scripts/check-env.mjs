// Checks web-app configuration before `npm run dev` / `npm start`.
// AI provider keys now live only in the backend (backend/.env), never here.
import { existsSync, readFileSync } from 'node:fs'
import { resolve } from 'node:path'

const envPath = resolve(process.cwd(), '.env.local')
const fileValues = existsSync(envPath)
  ? Object.fromEntries(
      readFileSync(envPath, 'utf8')
        .split(/\r?\n/)
        .filter((line) => line.trim() && !line.trim().startsWith('#') && line.includes('='))
        .map((line) => {
          const i = line.indexOf('=')
          return [line.slice(0, i).trim(), line.slice(i + 1).trim().replace(/^['"]|['"]$/g, '')]
        }),
    )
  : {}

const backendUrl = fileValues.BACKEND_URL || process.env.BACKEND_URL || 'http://127.0.0.1:8000'
try {
  new URL(backendUrl)
} catch {
  console.error(`BACKEND_URL is not a valid URL: ${backendUrl}`)
  process.exit(1)
}

for (const legacy of ['GROQ_API_KEY', 'GEMINI_API_KEY', 'OPENAI_API_KEY', 'OPENROUTER_API_KEY']) {
  if (fileValues[legacy] || process.env[legacy]) {
    console.warn(`Note: ${legacy} is set for the web app but is no longer used here. Move it to the backend environment.`)
  }
}
console.log(`Environment check passed (API proxied to ${backendUrl})`)
