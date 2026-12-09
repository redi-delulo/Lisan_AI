import type { Metadata, Viewport } from "next"

// Self-hosted fonts (no third-party font requests): Inter for Latin script,
// Noto Sans Ethiopic for Amharic/Siltigna and Noto Sans Arabic for Arabic.
import "@fontsource-variable/inter"
import "@fontsource/noto-sans-ethiopic/400.css"
import "@fontsource/noto-sans-ethiopic/700.css"
import "@fontsource/noto-sans-arabic/400.css"
import "@fontsource/noto-sans-arabic/700.css"
import "./globals.css"

import { AuthProvider } from "@/components/auth-provider"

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

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body className="antialiased">
        <AuthProvider>{children}</AuthProvider>
      </body>
    </html>
  )
}
