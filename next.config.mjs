/** @type {import('next').NextConfig} */
const backendUrl = process.env.BACKEND_URL || 'http://127.0.0.1:8000'

const isProd = process.env.NODE_ENV === 'production'

// The Content Security Policy (with a fresh nonce per page) is set in middleware.ts.

const securityHeaders = [
  ...(isProd && process.env.DISABLE_HSTS !== '1' ? [{ key: 'Strict-Transport-Security', value: 'max-age=31536000; includeSubDomains' }] : []),
  { key: 'X-Content-Type-Options', value: 'nosniff' },
  { key: 'X-Frame-Options', value: 'DENY' },
  { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
  { key: 'Permissions-Policy', value: 'camera=(self), geolocation=(), microphone=(self)' },
]

const nextConfig = {
  poweredByHeader: false,
  async rewrites() {
    // The browser talks only to this origin; Next.js forwards API calls to the
    // FastAPI backend. Same-origin keeps session cookies first-party.
    return [{ source: '/api/v1/:path*', destination: `${backendUrl}/api/v1/:path*` }]
  },
  async headers() {
    return [
      { source: '/:path*', headers: securityHeaders },
      // Dictionaries have a content hash in their names (scripts/export-i18n-web.mjs): keep them for a year.
      { source: '/i18n/:file*', headers: [{ key: 'Cache-Control', value: 'public, max-age=31536000, immutable' }] },
      // Pictures change rarely: keep them a week, then check again in the background.
      ...['icons', 'illustrations', 'images', 'logo'].map((dir) => ({
        source: `/${dir}/:file*`, headers: [{ key: 'Cache-Control', value: 'public, max-age=604800, stale-while-revalidate=86400' }],
      })),
    ]
  },
}

export default nextConfig
