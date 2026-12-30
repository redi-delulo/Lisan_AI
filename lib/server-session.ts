// The website's server asks the backend who is signed in while it makes the page, so signed-in pages arrive
// ready instead of the browser asking after its scripts have loaded (about one round trip sooner; on slow mobile
// data that is 0.5–1 s). Server only: never import this from a client component.
import "server-only"

import { cookies, headers } from "next/headers"

import type { Me } from "@/lib/api"

const BACKEND = process.env.BACKEND_URL || "http://127.0.0.1:8000"
const SESSION_COOKIE = "lisan_session"
const TIMEOUT_MS = 2000

/** "user": signed in; "guest": checked, nobody signed in; "unknown": could not check (the browser checks again). */
export type ServerSession = { state: "user"; user: Me } | { state: "guest" } | { state: "unknown" }

export async function serverSession(): Promise<ServerSession> {
  const token = (await cookies()).get(SESSION_COOKIE)?.value
  if (!token) return { state: "guest" } // no sign-in cookie: nothing to ask
  if (!/^[A-Za-z0-9_\-.~]{16,512}$/.test(token)) return { state: "guest" }
  const incoming = await headers()
  const forward: Record<string, string> = { Cookie: `${SESSION_COOKIE}=${token}`, Accept: "application/json" }
  // Same as the /api proxy: the backend sees the visitor's address (TRUSTED_PROXY_HOPS decides what it trusts).
  const xff = incoming.get("x-forwarded-for")
  if (xff) forward["X-Forwarded-For"] = xff
  try {
    const r = await fetch(`${BACKEND}/api/v1/auth/me`, { headers: forward, cache: "no-store", signal: AbortSignal.timeout(TIMEOUT_MS) })
    if (r.status === 401) return { state: "guest" }
    if (!r.ok) return { state: "unknown" }
    const body = (await r.json()) as { user?: Me }
    return body.user ? { state: "user", user: body.user } : { state: "unknown" }
  } catch {
    return { state: "unknown" } // backend slow or down: the browser checks again, as before
  }
}
