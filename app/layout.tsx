import type { Metadata, Viewport } from "next"

// Self-hosted fonts (no third-party font requests). Browsers download a font file only when text uses it.
// Inter, Noto Sans Ethiopic and Noto Sans Arabic: smaller builds (weights 400-900, split into core and extended
// letters), made by scripts/build_fonts.py. The optional reading styles load only when chosen (lib/reading-prefs.ts).
import "./fonts.css"
import "./globals.css"

import { cookies } from "next/headers"

import { AuthProvider } from "@/components/auth-provider"
import { I18nProvider } from "@/components/i18n-provider"
import { dirOf, isLocale, LOCALE_COOKIE } from "@/lib/i18n"
import { dictFor } from "@/lib/i18n-dicts"

export const metadata: Metadata = {
  title: "Lisan AI Tutor",
  description: "Learn Smarter. Practice More. Achieve More. AI tutoring for English, Arabic, Amharic and Ethiopian school subjects.",
  icons: { icon: [{ url: "/icons/favicon-32.png", sizes: "32x32", type: "image/png" }, { url: "/icons/favicon-64.png", sizes: "64x64", type: "image/png" }], apple: "/icons/favicon.png" },
}

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  viewportFit: "cover",
  themeColor: "#082B5F",
}

export default async function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  // The interface language is read on the server, so Arabic pages arrive right-to-left without a flash.
  const saved = (await cookies()).get(LOCALE_COOKIE)?.value
  const locale = isLocale(saved) ? saved : "en"
  return (
    <html lang={locale} dir={dirOf(locale)} data-ethiopic-font="sans" data-arabic-font="sans" data-text-size="normal">
      <body className="antialiased">
        <AuthProvider><I18nProvider initial={locale} dict={dictFor(locale)} chosen={isLocale(saved)}>{children}</I18nProvider></AuthProvider>
      </body>
    </html>
  )
}
