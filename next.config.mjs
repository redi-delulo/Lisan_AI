/** @type {import('next').NextConfig} */
const backendUrl = process.env.BACKEND_URL || 'http://127.0.0.1:8000'

const isProd = process.env.NODE_ENV === 'production'

// The Content Security Policy (with a fresh nonce per page) is set in middleware.ts.

const securityHeaders = [
  ...(isProd && process.env.DISABLE_HSTS !== '1' ? [{ key: 'Strict-Transport-Security', value: 'max-age=31536000; includeSubDomains' }] : []),
  { key: 'X-Content-Type-Options', value: 'nosniff' },
  { key: 'X-Frame-Options', value: 'DENY' },
  { key: 'Referrer-Policy', value: 'strict-origin-when-cross-origin' },
  { key: 'Permissions-Policy', value: 'camera=(), geolocation=(), microphone=(self)' },
]

const nextConfig = {
  poweredByHeader: false,
  async rewrites() {
    // The browser talks only to this origin; Next.js forwards API calls to the
    // FastAPI backend. Same-origin keeps session cookies first-party.
    return [{ source: '/api/v1/:path*', destination: `${backendUrl}/api/v1/:path*` }]
  },
  async headers() {
    return [{ source: '/:path*', headers: securityHeaders }]
  },
}

export default nextConfig
