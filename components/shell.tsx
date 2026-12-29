"use client"

/**
 * Shared layout pieces: logo, desktop navbar, mobile bottom navigation, cards
 * and the loading / empty / error / unavailable states every page uses.
 */
import Link from "next/link"
import { useRouter } from "next/navigation"
import { ReactNode, useEffect, useState } from "react"
import { AlertCircle, ArrowLeft, Bell, BookOpen, Bot, CircleHelp, GraduationCap, Home, Inbox, Loader2, MessageCircle, User } from "lucide-react"

import { useAuth } from "@/components/auth-provider"
import { OfflineBanner } from "@/components/offline"
import { useI18n, useT } from "@/components/i18n-provider"
import { LanguageSwitcher } from "@/components/language-switcher"
import { MfaCodeForm } from "@/components/mfa-code-form"
import { api } from "@/lib/api"
import { cn } from "@/lib/utils"

/**
 * Asset paths (copied from pub/ at build time). Note: the illustration PNGs in
 * pub/illustrations have placeholder titles baked into the artwork, so screens
 * use icons instead until final illustrations are supplied (see docs/REPOSITORY_AUDIT.md).
 */
export const assets = {
  // The full logo lockup (logo/lisan-ai-logo.png) has broken Ethiopic glyphs, so the icon mark is used.
  logoMark: "/icons/logo-mark-96.webp",
  logo: "/logo/lisan-ai-logo.png",
  hero: "/images/lisan-saas-hero.webp",
  aiChat: "/illustrations/ai-chat-graphic.webp",
  robot: "/illustrations/ai-robot-tutor.webp",
  speaking: "/illustrations/speaking-coach.webp",
  grammar: "/illustrations/grammar-coach.webp",
  vocabulary: "/illustrations/vocabulary-builder.webp",
  listening: "/illustrations/listening-lab.webp",
  conversation: "/illustrations/english-conversation.webp",
  progress: "/illustrations/progress-achievement.webp",
  analytics: "/illustrations/dashboard-analytics.webp",
  empty: "/illustrations/empty-state.webp",
  premium: "/illustrations/premium-upgrade.webp",
  badgeGrammar: "/icons/badge-grammar.webp",
  badgeSpeaking: "/icons/badge-speaking.webp",
  badgeStreak: "/icons/badge-streak.webp",
  badgePremium: "/icons/badge-premium.webp",
}

export type NavKey = "home" | "learn" | "ai-tutor" | "school" | "tutors" | "pricing" | "about" | "profile" | "help" | "none"

const desktopNav: Array<{ key: NavKey; href: string; label: string }> = [
  { key: "home", href: "/home", label: "Home" },
  { key: "learn", href: "/learn", label: "Learn" },
  { key: "ai-tutor", href: "/ai-tutor", label: "AI Tutor" },
  { key: "school", href: "/school", label: "Ethio School" },
  { key: "tutors", href: "/tutors", label: "Find Tutors" },
  { key: "pricing", href: "/pricing", label: "Pricing" },
  { key: "about", href: "/about", label: "About" },
]

const mobileNav: Array<{ key: NavKey; href: string; label: string; icon: typeof Home }> = [
  { key: "home", href: "/home", label: "Home", icon: Home },
  { key: "learn", href: "/learn", label: "Learn", icon: BookOpen },
  { key: "school", href: "/school", label: "School", icon: GraduationCap },
  { key: "ai-tutor", href: "/ai-tutor", label: "Chat", icon: MessageCircle },
  { key: "profile", href: "/profile", label: "Profile", icon: User },
]

export function AppLogo({ centered = false, light = false, compact = false, wideOnly = false }: { centered?: boolean; light?: boolean; compact?: boolean; wideOnly?: boolean }) {
  const { locale, t } = useI18n()
  return (
    <Link href="/home" className={cn("flex min-w-0 items-center gap-3", centered && "justify-center")}>
      <span className="sr-only">{t("Lisan AI Tutor home")}</span>
      <img src={assets.logoMark} alt="" className={cn("shrink-0 object-contain", compact ? "h-10 w-10" : "h-12 w-12")} />
      {/* wideOnly: the name shows only on wide screens, so the menu has room for long Amharic and Arabic labels. */}
      <span aria-hidden className={cn("min-w-0 leading-none", wideOnly && (locale === "en" ? "hidden xl:block" : "hidden"))}>
        <span className={cn("block truncate font-black tracking-tight", compact ? "text-xl" : "text-2xl", light ? "text-white" : "text-[var(--navy)]")}>
          Lisan <span className={light ? "text-[var(--orange)]" : "text-[var(--orange-text)]"}>AI</span> Tutor
        </span>
        {/* System fonts here: this small line is on every page and should not make English readers download the Arabic and Ethiopic web fonts (about 350 KB). */}
        <span className={cn("mt-1 block truncate text-xs font-semibold", light ? "text-white/80" : "text-[var(--green-dark)]")} style={{ fontFamily: "system-ui, -apple-system, 'Segoe UI', Roboto, 'Noto Sans', sans-serif" }}>
          English | <span lang="ar">العربية</span> | <span lang="am">አማርኛ | ስልጥኛ</span>
        </span>
      </span>
    </Link>
  )
}

function initials(name: string) {
  return name.split(/\s+/).filter(Boolean).slice(0, 2).map((p) => p[0]?.toUpperCase()).join("") || "?"
}

export function Avatar({ name, size = "md", photoUrl }: { name: string; size?: "sm" | "md" | "lg"; photoUrl?: string | null }) {
  if (photoUrl) {
    return (
      // eslint-disable-next-line @next/next/no-img-element -- private, signed-in image served by our API
      <img src={photoUrl} alt="" aria-hidden className={cn("shrink-0 rounded-full object-cover", size === "sm" && "h-9 w-9", size === "md" && "h-11 w-11", size === "lg" && "h-24 w-24")} />
    )
  }
  return (
    <span
      aria-hidden
      className={cn(
        "grid shrink-0 place-items-center rounded-full bg-[var(--orange-text)] font-black text-white",
        size === "sm" && "h-9 w-9 text-sm",
        size === "md" && "h-11 w-11 text-base",
        size === "lg" && "h-24 w-24 text-3xl",
      )}
    >
      {initials(name)}
    </span>
  )
}

function DesktopNavbar({ active }: { active: NavKey }) {
  const { user, loading } = useAuth()
  const t = useT()
  return (
    <nav className="sticky top-0 z-40 hidden bg-[var(--navy)] text-white shadow-md lg:block" aria-label={t("Main navigation")}>
      <div className="mx-auto flex h-[72px] max-w-7xl items-center justify-between gap-3 px-4 xl:gap-6 xl:px-6">
        <AppLogo light compact wideOnly />
        <div className="flex items-center gap-1">
          {desktopNav.map((item) => (
            <Link
              key={item.key}
              href={item.href}
              aria-current={active === item.key ? "page" : undefined}
              className={cn(
                "whitespace-nowrap rounded-full px-3 py-2 text-sm font-bold transition-colors xl:px-4",
                active === item.key ? "bg-gradient-to-br from-[var(--orange-light)] to-[var(--orange-dark)] text-white" : "text-white/90 hover:bg-white/10",
              )}
            >
              {t(item.label)}
            </Link>
          ))}
        </div>
        <div className="flex min-w-[150px] shrink-0 items-center justify-end gap-2 xl:gap-3">
          {/* Full picker on wide screens; a globe button where the menu is tight (long Amharic/Arabic labels). */}
          <LanguageSwitcher light className="hidden xl:inline-flex" />
          <LanguageSwitcher light compact className="xl:hidden" />
          <Link href="/help" aria-label={t("Student Help Center")} title={t("Help")} className={cn("grid h-10 w-10 place-items-center rounded-full hover:bg-white/10", active === "help" && "bg-white/15")}>
            <CircleHelp className="h-6 w-6" />
          </Link>
          {user && <NoticeBell light />}
          {loading ? (
            <Loader2 className="h-5 w-5 animate-spin text-white/70" aria-label={t("Loading...")} />
          ) : user ? (
            <Link href="/profile" className="flex items-center gap-3 rounded-full py-1 ps-1 pe-3 hover:bg-white/10">
              <Avatar name={user.profile.full_name} photoUrl={user.profile.photo_url} />
              <span className="hidden leading-tight xl:block">
                <span className="block max-w-[140px] truncate text-sm font-bold">{user.profile.full_name}</span>
                <span className="block text-xs text-white/70">{t(roleLabel(user.roles))}</span>
              </span>
            </Link>
          ) : (
            <>
              <Link href="/signin" className="whitespace-nowrap text-sm font-bold text-white hover:underline">{t("Login")}</Link>
              <Link href="/signup" className="btn-primary inline-flex h-10 min-h-0 items-center whitespace-nowrap px-4 text-sm">{t("Sign Up")}</Link>
            </>
          )}
        </div>
      </div>
    </nav>
  )
}

/** One unread-count request shared by both bells (phone and desktop headers), at most one every few seconds.
 * Asks for a single notice: the answer carries the unread count, which is all the bell needs. */
let unreadCheck: { at: number; promise: Promise<number> } | null = null
function checkUnread(): Promise<number> {
  if (unreadCheck && Date.now() - unreadCheck.at < 5000) return unreadCheck.promise
  const promise = api.notices(1).then((r) => r.unread)
  unreadCheck = { at: Date.now(), promise }
  promise.catch(() => { unreadCheck = null })
  return promise
}

/** The bell: unread notices. Checks on each page and every two minutes while the tab is open. */
function NoticeBell({ light = false }: { light?: boolean }) {
  const t = useT()
  const [unread, setUnread] = useState(0)
  useEffect(() => {
    let alive = true
    const check = () => { if (document.visibilityState === "visible") checkUnread().then((n) => alive && setUnread(n)).catch(() => {}) }
    const read = () => { unreadCheck = null; setUnread(0) }
    check()
    const id = window.setInterval(check, 120_000)
    window.addEventListener("lisan:notices-read", read)
    return () => { alive = false; window.clearInterval(id); window.removeEventListener("lisan:notices-read", read) }
  }, [])
  const label = unread ? t("Notices, {count} new", { count: unread }) : t("Notices")
  return (
    <Link href="/notices" aria-label={label} title={label} data-testid="notice-bell"
      className={cn("relative grid h-10 w-10 place-items-center rounded-full", light ? "hover:bg-white/10" : "h-11 w-11 text-[var(--navy)]")}>
      <Bell className="h-6 w-6" aria-hidden />
      {unread > 0 && <span className="absolute -end-0.5 -top-0.5 grid h-5 min-w-5 place-items-center rounded-full bg-[var(--error)] px-1 text-[11px] font-black text-white" aria-hidden>{unread > 9 ? "9+" : unread}</span>}
    </Link>
  )
}

export function roleLabel(roles: string[]): string {
  const order: Array<[string, string]> = [
    ["super_admin", "Super Admin"], ["platform_admin", "Admin"], ["finance_admin", "Finance"], ["support_agent", "Support"],
    ["curriculum_reviewer", "Reviewer"], ["content_contributor", "Contributor"], ["school_teacher", "Teacher"], ["teacher", "Teacher"],
    ["parent", "Parent"], ["student", "Student"],
  ]
  return order.find(([key]) => roles.includes(key))?.[1] ?? "Member"
}

function BottomNav({ active }: { active: NavKey }) {
  const t = useT()
  return (
    <nav className="pb-safe fixed inset-x-0 bottom-0 z-40 border-t border-[var(--border)] bg-white/95 px-2 pt-1.5 shadow-[0_-8px_24px_rgba(8,43,95,0.08)] backdrop-blur lg:hidden" aria-label={t("Mobile navigation")}>
      <div className="mx-auto grid max-w-md grid-cols-5">
        {mobileNav.map((item) => {
          const Icon = item.icon
          const on = active === item.key
          return (
            <Link key={item.key} href={item.href} aria-current={on ? "page" : undefined} className={cn("grid min-h-14 place-items-center gap-0.5 rounded-xl text-[12px] font-bold", on ? "text-[var(--orange-text)]" : "text-[var(--text-secondary)]")}>
              <Icon className="h-6 w-6" aria-hidden />
              <span>{t(item.label)}</span>
              <span className={cn("h-1 w-8 rounded-full", on ? "bg-[var(--orange)]" : "bg-transparent")} />
            </Link>
          )
        })}
      </div>
    </nav>
  )
}

function MobileTopBar() {
  const { user } = useAuth()
  const t = useT()
  return (
    <header className="mb-4 flex items-center justify-between gap-3 lg:hidden">
      <AppLogo compact />
      <div className="flex items-center gap-1">
        <LanguageSwitcher compact />
        <Link href="/help" aria-label={t("Student Help Center")} className="grid h-11 w-11 place-items-center rounded-full text-[var(--navy)]"><CircleHelp className="h-6 w-6" /></Link>
        {user && <NoticeBell />}
        {user ? (
          <Link href="/profile"><Avatar name={user.profile.full_name} photoUrl={user.profile.photo_url} /><span className="sr-only">{t("Open profile")}</span></Link>
        ) : (
          <Link href="/signin" className="text-sm font-bold text-[var(--navy)]">{t("Login")}</Link>
        )}
      </div>
    </header>
  )
}

export function Shell({ active, children, bare = false }: { active: NavKey; children: ReactNode; bare?: boolean }) {
  const t = useT()
  return (
    <div className="min-h-screen overflow-x-hidden bg-[var(--page-bg)] text-[var(--text-main)]">
      {/* Keyboard and screen-reader users can jump past the menu. Visible only when focused. */}
      <a href="#main" className="sr-only z-50 rounded-lg bg-white px-4 py-2 font-bold text-[var(--navy)] focus:not-sr-only focus:fixed focus:start-3 focus:top-3">{t("Skip to main content")}</a>
      <OfflineBanner />
      {!bare && <DesktopNavbar active={active} />}
      <main id="main" tabIndex={-1} className={cn("mx-auto w-full max-w-7xl px-4 pt-4 sm:px-6 lg:px-6 lg:pt-6", bare ? "pb-10" : "pb-28 lg:pb-12")}>
        {!bare && <MobileTopBar />}
        {children}
      </main>
      {!bare && <BottomNav active={active} />}
    </div>
  )
}

export function Card({ children, className, ...rest }: { children: ReactNode; className?: string } & Omit<React.HTMLAttributes<HTMLDivElement>, "className" | "children">) {
  return <div {...rest} className={cn("rounded-[var(--radius-lg)] border border-[var(--border)] bg-white p-5 shadow-[var(--shadow-card)]", className)}>{children}</div>
}

export function PageHeader({ title, subtitle, right }: { title: string; subtitle?: string; right?: ReactNode }) {
  const router = useRouter()
  const t = useT()
  return (
    <header className="mb-5 flex items-center justify-between gap-3">
      <button type="button" onClick={() => router.back()} className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-white text-[var(--navy)] shadow-[var(--shadow-card)]" aria-label={t("Go back")}>
        <ArrowLeft className="h-5 w-5 rtl:rotate-180" />
      </button>
      <div className="min-w-0 flex-1 text-center">
        <h1 className="truncate text-2xl font-black text-[var(--navy)]">{title}</h1>
        {subtitle && <p className="text-sm font-semibold text-[var(--text-secondary)]">{subtitle}</p>}
      </div>
      <div className="grid h-11 w-11 shrink-0 place-items-center">{right}</div>
    </header>
  )
}

export function LoadingState({ label = "Loading..." }: { label?: string }) {
  const t = useT()
  return (
    <div role="status" className="flex items-center justify-center gap-3 py-16 font-bold text-[var(--text-secondary)]">
      <Loader2 className="h-6 w-6 animate-spin text-[var(--orange)]" /> {t(label)}
    </div>
  )
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  const t = useT()
  return (
    <div role="alert" className="flex items-start gap-3 rounded-[var(--radius-md)] border border-red-200 bg-red-50 p-4 text-sm font-bold text-[var(--error)]">
      <AlertCircle className="mt-0.5 h-5 w-5 shrink-0" />
      <span className="flex-1">{t(message)}</span>
      {onRetry && <button type="button" onClick={onRetry} className="underline">{t("Try again")}</button>}
    </div>
  )
}

export function SuccessState({ message }: { message: string }) {
  const t = useT()
  return <div role="status" className="rounded-[var(--radius-md)] border border-green-200 bg-[var(--success-bg)] p-4 text-sm font-bold text-[var(--green-dark)]">{t(message)}</div>
}

export function EmptyState({ title, text, action }: { title: string; text: string; action?: ReactNode }) {
  const t = useT()
  return (
    <div className="mx-auto max-w-md py-10 text-center">
      <span className="mx-auto grid h-20 w-20 place-items-center rounded-2xl bg-[var(--soft-blue)] text-[var(--navy)]"><Inbox className="h-10 w-10" aria-hidden /></span>
      <h2 className="mt-4 text-xl font-black text-[var(--navy)]">{t(title)}</h2>
      <p className="mt-2 font-semibold text-[var(--text-secondary)]">{t(text)}</p>
      {action && <div className="mt-5">{action}</div>}
    </div>
  )
}

/** A clearly marked feature that is not built yet (master prompt rule 16). */
export function SoonBadge() {
  const t = useT()
  return <span className="inline-block whitespace-nowrap rounded-full bg-[var(--warning-bg)] px-2.5 py-1 text-xs font-black text-[var(--orange-text)]">{t("Coming soon")}</span>
}

export function RequireSignIn({ children, next }: { children: ReactNode; next: string }) {
  const { user, loading, offline, refresh } = useAuth()
  const t = useT()
  if (loading) return <LoadingState />
  if (offline) return <ErrorState message={t("Cannot reach the server right now.")} onRetry={() => void refresh()} />
  if (!user) {
    return (
      <EmptyState
        title={t("Please sign in")}
        text={t("Sign in or create a free account to continue.")}
        action={
          <div className="flex justify-center gap-3">
            <Link href={`/signin?next=${encodeURIComponent(next)}`} className="btn-primary inline-flex items-center px-6">{t("Sign In")}</Link>
            <Link href="/signup" className="btn-secondary inline-flex items-center px-6">{t("Create Account")}</Link>
          </div>
        }
      />
    )
  }
  if (user.mfa_pending) return <MfaCodeForm />
  return <>{children}</>
}

/** The AI tutor's avatar (brand navy circle with a robot icon). */
export function TutorAvatar({ size = "md" }: { size?: "sm" | "md" | "lg" }) {
  return (
    <span aria-hidden className={cn("grid shrink-0 place-items-center rounded-full bg-[var(--navy)] text-white", size === "sm" && "h-9 w-9", size === "md" && "h-14 w-14", size === "lg" && "h-16 w-16")}>
      <Bot className={cn(size === "sm" ? "h-5 w-5" : "h-8 w-8")} />
    </span>
  )
}
