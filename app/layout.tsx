import type { Metadata, Viewport } from "next"

// Self-hosted fonts (no third-party font requests). Browsers download a font file
// only when text actually uses it, so offering several styles costs nothing extra.
// Latin: Inter (variable). Ethiopic (Amharic, Siltigna): Noto Sans Ethiopic and
// Noto Serif Ethiopic (variable, all weights 100–900), Abyssinica SIL (traditional
// book style, by SIL) and Menbere (modern, 100–700). Arabic: Noto Sans Arabic and
// Noto Naskh Arabic (traditional naskh), both variable.
import "@fontsource-variable/inter"
import "@fontsource-variable/noto-sans-ethiopic"
import "@fontsource-variable/noto-serif-ethiopic"
import "@fontsource/abyssinica-sil"
import "@fontsource/menbere/300.css"
import "@fontsource/menbere/400.css"
import "@fontsource/menbere/500.css"
import "@fontsource/menbere/700.css"
import "@fontsource-variable/noto-sans-arabic"
import "@fontsource-variable/noto-naskh-arabic"
import "./globals.css"

import { cookies } from "next/headers"

import { AuthProvider } from "@/components/auth-provider"
import { I18nProvider } from "@/components/i18n-provider"
import { dirOf, isLocale, LOCALE_COOKIE } from "@/lib/i18n"
import { dictFor } from "@/lib/i18n-dicts"

export const metadata: Metadata = {
  title: "Lisan AI Tutor",
  description: "Learn Smarter. Practice More. Achieve More. AI tutoring for English, Arabic, Amharic and Ethiopian school subjects.",
  icons: { icon: "/icons/favicon.png" },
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
