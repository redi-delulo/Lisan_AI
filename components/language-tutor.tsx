"use client"
import type React from "react"

/**
 * Client-side screen router for the web app. Each URL maps to one screen;
 * unknown URLs get a real 404 (see app/[page]/page.tsx).
 */
import Link from "next/link"
import { ArrowRight, Bot, GraduationCap, Languages, ShieldCheck } from "lucide-react"

import { useAuth } from "@/components/auth-provider"
import { useT } from "@/components/i18n-provider"
import { AdminScreen, ProfileScreen } from "@/components/screens/account"
import {
  ChangePasswordScreen, ForgotPasswordScreen, ResetPasswordScreen, SignInScreen, SignUpScreen, VerifyEmailScreen,
} from "@/components/screens/auth"
import { ChatScreen } from "@/components/screens/chat"
import { FamilyInviteScreen, FamilyScreen } from "@/components/screens/family"
import { HelpScreen } from "@/components/screens/help"
import { PracticeScreen } from "@/components/screens/practice"
import { ReviewScreen } from "@/components/screens/review"
import { SiltignaScreen } from "@/components/screens/siltigna"
import { ContentScreen } from "@/components/screens/content"
import { ExamsScreen } from "@/components/screens/exams"
import { AboutScreen, HomeScreen, LearnScreen } from "@/components/screens/home"
import { PrivacyScreen, TermsScreen } from "@/components/screens/legal"
import { PricingScreen } from "@/components/screens/pricing"
import { ProgressScreen } from "@/components/screens/progress"
import { CompetitionsScreen } from "@/components/screens/competitions"
import { BookingsScreen } from "@/components/screens/bookings"
import { EarningsScreen } from "@/components/screens/earnings"
import { FinanceScreen } from "@/components/screens/finance"
import { TeachScreen } from "@/components/screens/teach"
import { TutorVerificationScreen } from "@/components/screens/tutor-verification"
import { TutorsScreen } from "@/components/screens/tutors"
import { SchoolScreen } from "@/components/screens/school"
import { AppLogo, Card, NavKey, RequireSignIn, Shell } from "@/components/shell"

type ScreenDef = { nav: NavKey; bare?: boolean; auth?: boolean; render: () => React.JSX.Element }

const SCREENS: Record<string, ScreenDef> = {
  "": { nav: "none", bare: true, render: () => <WelcomeScreen /> },
  home: { nav: "home", render: () => <HomeScreen /> },
  dashboard: { nav: "home", render: () => <HomeScreen /> },
  learn: { nav: "learn", render: () => <LearnScreen /> },
  school: { nav: "school", render: () => <SchoolScreen /> },
  exams: { nav: "school", auth: true, render: () => <ExamsScreen /> },
  bookings: { nav: "tutors", auth: true, render: () => <BookingsScreen /> },
  teach: { nav: "tutors", auth: true, render: () => <TeachScreen /> },
  "tutor-verification": { nav: "none", auth: true, render: () => <TutorVerificationScreen /> },
  earnings: { nav: "tutors", auth: true, render: () => <EarningsScreen /> },
  progress: { nav: "none", auth: true, render: () => <ProgressScreen /> },
  competitions: { nav: "learn", auth: true, render: () => <CompetitionsScreen /> },
  privacy: { nav: "none", render: () => <PrivacyScreen /> },
  terms: { nav: "none", render: () => <TermsScreen /> },
  finance: { nav: "none", auth: true, render: () => <FinanceScreen /> },
  "ai-tutor": { nav: "ai-tutor", auth: true, render: () => <ChatScreen /> },
  chat: { nav: "ai-tutor", auth: true, render: () => <ChatScreen /> },
  tutors: { nav: "tutors", render: () => <TutorsScreen /> },
  pricing: { nav: "pricing", render: () => <PricingScreen /> },
  about: { nav: "about", render: () => <AboutScreen /> },
  profile: { nav: "profile", auth: true, render: () => <ProfileScreen /> },
  help: { nav: "help", render: () => <HelpScreen /> },
  practice: { nav: "learn", auth: true, render: () => <PracticeScreen /> },
  siltigna: { nav: "learn", auth: true, render: () => <SiltignaScreen /> },
  review: { nav: "none", auth: true, render: () => <ReviewScreen /> },
  content: { nav: "none", auth: true, render: () => <ContentScreen /> },
  family: { nav: "profile", auth: true, render: () => <FamilyScreen /> },
  "family-invite": { nav: "none", render: () => <FamilyInviteScreen /> },
  admin: { nav: "none", auth: true, render: () => <AdminScreen /> },
  signin: { nav: "none", bare: true, render: () => <SignInScreen /> },
  signup: { nav: "none", bare: true, render: () => <SignUpScreen /> },
  "verify-email": { nav: "none", bare: true, render: () => <VerifyEmailScreen /> },
  "forgot-password": { nav: "none", bare: true, render: () => <ForgotPasswordScreen /> },
  "reset-password": { nav: "none", bare: true, render: () => <ResetPasswordScreen /> },
  "change-password": { nav: "none", bare: true, auth: true, render: () => <ChangePasswordScreen /> },
}

export function LanguageTutorComponent({ screen }: { screen: string }) {
  const def = SCREENS[screen] ?? SCREENS[""]
  const content = def.render()
  return (
    <Shell active={def.nav} bare={def.bare}>
      {def.auth ? <RequireSignIn next={`/${screen}`}>{content}</RequireSignIn> : content}
    </Shell>
  )
}

function WelcomeScreen() {
  const { user } = useAuth()
  const t = useT()
  return (
    <section className="mx-auto flex min-h-[calc(100vh-3rem)] max-w-3xl flex-col items-center justify-center gap-6 py-6 text-center">
      <AppLogo centered />
      <img src="/icons/favicon.png" alt="" className="h-36 w-36 object-contain" />
      <h1 className="text-4xl font-black leading-tight tracking-tight text-[var(--navy)] sm:text-5xl">
        {t("Learn Smarter.")} <span className="text-[var(--orange)]">{t("Practice More.")}</span> <span className="text-[var(--green-dark)]">{t("Achieve More.")}</span>
      </h1>
      <p className="max-w-xl font-semibold leading-7 text-[var(--text-secondary)]">
        {t("AI practice for English, Arabic and Amharic, plus Ethiopian school learning for Grades 1–12.")}
      </p>
      <div className="grid w-full gap-3 sm:grid-cols-3">
        <Mini icon={<Bot className="h-6 w-6" />} title={t("AI Tutor")} text={t("Practise anytime")} />
        <Mini icon={<GraduationCap className="h-6 w-6" />} title={t("Ethio School")} text={t("Grades 1–12")} />
        <Mini icon={<Languages className="h-6 w-6" />} title={t("Amharic help")} text={t("Explanations in Amharic")} />
      </div>
      <div className="grid w-full gap-3 sm:grid-cols-2">
        {user ? (
          <Link href="/home" className="btn-primary flex items-center justify-center gap-2 sm:col-span-2">{t("Continue learning")} <ArrowRight className="h-5 w-5 rtl:rotate-180" /></Link>
        ) : (
          <>
            <Link href="/signup" className="btn-primary flex items-center justify-center gap-2">{t("Get Started")} <ArrowRight className="h-5 w-5 rtl:rotate-180" /></Link>
            <Link href="/signin" className="btn-secondary flex items-center justify-center">{t("Sign In")}</Link>
          </>
        )}
      </div>
      <p className="flex flex-wrap items-center justify-center gap-2 text-sm font-bold text-[var(--navy)]"><ShieldCheck className="h-5 w-5 text-[var(--green)]" /> {t("No ads.")} <Link href="/help" className="text-[var(--orange-dark)] underline">{t("Read the Student Help Center")}</Link></p>
    </section>
  )
}

function Mini({ title, text, icon }: { title: string; text: string; icon: React.JSX.Element }) {
  return (
    <Card className="flex items-center gap-3 p-3 text-start">
      <span className="grid h-12 w-12 shrink-0 place-items-center rounded-xl bg-[var(--navy)] text-white">{icon}</span>
      <span>
        <strong className="block text-sm font-black text-[var(--navy)]">{title}</strong>
        <span className="text-xs font-semibold text-[var(--text-secondary)]">{text}</span>
      </span>
    </Card>
  )
}
