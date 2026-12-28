/* Lisan offline helper (service worker). Registered by components/offline.tsx in production builds.
 *
 * What it keeps, so learning still works without internet (the same rules as the phone app, mobile/lib/offline.dart):
 * - Site files (scripts, styles, fonts, pictures, dictionaries): kept after the first download. Their names change
 *   when they change, so a kept copy is never out of date.
 * - Learning pages (home, school, learn, Siltigna, progress) and learning data (textbooks, chapters, Siltigna
 *   cards, reports, achievements): every successful answer is kept; the kept copy is used ONLY when the network
 *   fails. Answers served this way carry "X-Lisan-Offline: 1", so the page can say it is showing a saved copy.
 * - Chapters saved with "Save for offline" are pinned: kept even when the store is tidied.
 * Never kept: payments, messages, tutors, admin, AI answers, anything that is not a GET, and anything when nobody
 * is signed in on this device or the person is not known to this helper yet.
 * Pages and data belong to one person: they are deleted when that person signs out or someone else signs in
 * (the page tells this helper who is signed in).
 */
const STATIC = "lisan-static-v1"
const PAGES = "lisan-pages-v1"
const DATA = "lisan-data-v1"
const PINNED = "lisan-pinned-v1"
const META = "lisan-meta-v1"
const OFFLINE_PAGE = "/offline.html"
const LIMITS = { [STATIC]: 300, [PAGES]: 40, [DATA]: 150 }
const NETWORK_WAIT_MS = 10000

const STATIC_PATH = /^\/(_next\/static\/|i18n\/|icons\/|illustrations\/|images\/|logo\/)/
const LEARNING_PAGE = /^\/(home|learn|school|siltigna|progress)?$/
const LEARNING_DATA = [
  /^\/api\/v1\/school\/grades$/,
  /^\/api\/v1\/school\/grades\/\d+\/subjects$/,
  /^\/api\/v1\/school\/textbooks\/[\w-]+$/,
  /^\/api\/v1\/school\/chapters\/[\w-]+$/,
  /^\/api\/v1\/siltigna\/(guide|flashcards|proverbs|status|topics)$/,
  /^\/api\/v1\/reports\/me$/,
  /^\/api\/v1\/achievements\/me$/,
  /^\/api\/v1\/membership\/me$/,
  /^\/api\/v1\/competitions$/,
]
const isLearningData = (path) => LEARNING_DATA.some((r) => r.test(path))

let owner = null // id of the person signed in on this device, as told by the page
const ownerReady = caches.open(META).then((c) => c.match("/owner")).then((r) => (r ? r.text() : null)).then((v) => { owner = v || null })

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(STATIC).then((c) => c.add(new Request(OFFLINE_PAGE, { cache: "reload" }))).then(() => self.skipWaiting()))
})

self.addEventListener("activate", (event) => {
  const keep = new Set([STATIC, PAGES, DATA, PINNED, META])
  event.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k.startsWith("lisan-") && !keep.has(k)).map((k) => caches.delete(k)))).then(() => self.clients.claim()))
})

async function forgetPerson() {
  await Promise.all([PAGES, DATA, PINNED].map((k) => caches.delete(k)))
}

async function setOwner(id) {
  await ownerReady
  if (id === owner) return
  if (owner !== null || id === null) await forgetPerson() // another person, or signed out: nothing of theirs stays
  owner = id
  const meta = await caches.open(META)
  if (id) await meta.put("/owner", new Response(id))
  else await meta.delete("/owner")
}

self.addEventListener("message", (event) => {
  const msg = event.data || {}
  if (msg.type === "owner") event.waitUntil(setOwner(typeof msg.id === "string" ? msg.id : null))
  if (msg.type === "pin" && Array.isArray(msg.urls)) event.waitUntil(pin(msg.urls, msg.reply))
  if (msg.type === "unpin" && Array.isArray(msg.urls)) event.waitUntil(caches.open(PINNED).then((c) => Promise.all(msg.urls.map((u) => c.delete(u)))))
})

/** Save the given learning URLs now, for good (until sign-out). Replies {ok, saved} on the port. */
async function pin(urls, port) {
  await ownerReady
  let saved = 0
  if (owner) {
    const cache = await caches.open(PINNED)
    for (const u of urls) {
      const url = new URL(u, self.location.origin)
      if (url.origin !== self.location.origin || !(isLearningData(url.pathname) || LEARNING_PAGE.test(url.pathname))) continue
      try {
        const res = await fetch(url, { credentials: "same-origin" })
        if (res.ok) { await cache.put(url.pathname + url.search, res); saved++ }
      } catch { /* offline: the page says it could not save */ }
    }
  }
  if (port && port.postMessage) port.postMessage({ ok: saved === urls.length, saved })
}

async function trim(name) {
  const limit = LIMITS[name]
  const cache = await caches.open(name)
  const keys = await cache.keys()
  for (let i = 0; i < keys.length - limit; i++) await cache.delete(keys[i]) // oldest first
}

function withTimeout(promise, ms) {
  return new Promise((resolve, reject) => {
    const t = setTimeout(() => reject(new Error("timeout")), ms)
    promise.then((v) => { clearTimeout(t); resolve(v) }, (e) => { clearTimeout(t); reject(e) })
  })
}

const offlineCopy = (res) => {
  const headers = new Headers(res.headers)
  headers.set("X-Lisan-Offline", "1")
  return new Response(res.body, { status: res.status, statusText: res.statusText, headers })
}

async function fromSaved(key) {
  for (const name of [PINNED, DATA, PAGES]) {
    const hit = await (await caches.open(name)).match(key)
    if (hit) return hit
  }
  return null
}

async function learning(request, cacheName, fallbackPage) {
  await ownerReady
  const url = new URL(request.url)
  const key = url.pathname + url.search
  try {
    const res = await withTimeout(fetch(request), NETWORK_WAIT_MS)
    if (res.status >= 502 && res.status <= 504) throw new Error("server unreachable")
    // Keep only successful, personal-to-this-owner answers, and only while someone is known to be signed in.
    if (res.ok && owner) {
      const copy = res.clone()
      caches.open(cacheName).then((c) => c.put(key, copy)).then(() => trim(cacheName))
    }
    return res
  } catch {
    const saved = owner ? await fromSaved(key) : null
    if (saved) return offlineCopy(saved)
    if (fallbackPage) return (await caches.match(OFFLINE_PAGE)) || Response.error()
    return new Response(JSON.stringify({ detail: "You are offline and this has not been saved on this device." }), {
      status: 503, headers: { "Content-Type": "application/json", "X-Lisan-Offline": "1" },
    })
  }
}

async function staticFile(request) {
  const cache = await caches.open(STATIC)
  const hit = await cache.match(request)
  if (hit) return hit
  const res = await fetch(request)
  if (res.ok) cache.put(request, res.clone()).then(() => trim(STATIC))
  return res
}

self.addEventListener("fetch", (event) => {
  const request = event.request
  if (request.method !== "GET") return
  const url = new URL(request.url)
  if (url.origin !== self.location.origin) return
  if (request.mode === "navigate") {
    if (LEARNING_PAGE.test(url.pathname)) event.respondWith(learning(request, PAGES, true))
    else event.respondWith(fetch(request).catch(async () => (await caches.match(OFFLINE_PAGE)) || Response.error()))
    return
  }
  if (STATIC_PATH.test(url.pathname)) { event.respondWith(staticFile(request)); return }
  if (isLearningData(url.pathname)) { event.respondWith(learning(request, DATA, false)); return }
  // Everything else goes to the network as usual and is never kept.
})
