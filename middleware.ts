import { NextRequest, NextResponse } from "next/server"

/**
 * Content Security Policy with a fresh random nonce for every page.
 *
 * Inline scripts run only if they carry this page's nonce (Next.js reads it from the request's CSP header and
 * adds it to its own tags), so an inline script injected through a bug cannot run. Script files load only from
 * this site ('self'): the app's own code chunks. ('strict-dynamic' is not used: it blocks some of Next.js's
 * lazily loaded chunks.)
 */
export function middleware(request: NextRequest) {
  const nonce = Buffer.from(crypto.randomUUID()).toString("base64")
  const dev = process.env.NODE_ENV !== "production"
  // Video lessons connect to the call servers (LiveKit) from the browser. CALLS_HOSTS lists their host names,
  // comma-separated, e.g. "call.example.com,*.livekit.cloud" (LiveKit Cloud uses regional sub-domains).
  // A full ws:// address (e.g. "ws://localhost:7880") is accepted for testing on your own computer.
  const calls = (process.env.CALLS_HOSTS || "").split(",").map((h) => h.trim()).flatMap((h) => {
    if (/^(\*\.)?[a-z0-9.-]+(:\d+)?$/i.test(h)) return [`wss://${h}`, `https://${h}`]
    const local = /^ws:\/\/((?:localhost|127\.0\.0\.1)(?::\d+)?)$/.exec(h)
    return local ? [`ws://${local[1]}`, `http://${local[1]}`] : []
  }).join(" ")
  const csp = [
    "default-src 'self'",
    `script-src 'self' 'nonce-${nonce}'${dev ? " 'unsafe-eval'" : ""}`,
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data: blob:",
    "font-src 'self' data:",
    `connect-src 'self'${calls ? " " + calls : ""}`,
    "media-src 'self' blob:",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
    ...(dev ? [] : ["upgrade-insecure-requests"]),
  ].join("; ")

  const requestHeaders = new Headers(request.headers)
  requestHeaders.set("x-nonce", nonce)
  requestHeaders.set("Content-Security-Policy", csp)
  const response = NextResponse.next({ request: { headers: requestHeaders } })
  response.headers.set("Content-Security-Policy", csp)
  return response
}

export const config = {
  // Pages only: not the API (the backend sets its own headers), built files or images.
  matcher: [{ source: "/((?!api/|_next/static|_next/image|favicon.ico|.*\\.(?:png|jpg|jpeg|svg|webp|ico|woff2?|ttf|txt|xml|json)$).*)" }],
}
