"use client"
import type React from "react"
import { startUsageCounter } from "@/lib/data-saver"

/**
 * Client-side screen router for the web app. Each URL maps to one screen;
 * unknown URLs get a real 404 (see app/[page]/page.tsx).
 */
import dynamic from "next/dynamic"
import { useEffect } from "react"
import Link from "next/link"
import { ArrowRight, Bot, GraduationCap, Languages, ShieldCheck } from "lucide-react"

import { useAuth } from "@/components/auth-provider"
import { useT } from "@/components/i18n-provider"
import { AppLogo, Card, LoadingState, NavKey, RequireSignIn, Shell } from "@/components/shell"

// Sign-in and sign-up load with the page, so what someone types while the page starts is never lost.
import {
  ChangePasswordScreen, ForgotPasswordScreen, ResetPasswordScreen, SignInScreen, SignUpScreen, VerifyEmailScreen,
} from "@/components/screens/auth"

// Every other screen is its own chunk, so a phone downloads only the code for the page it opens.
// Each screen's code, by file. Started as soon as a page opens (see below), at the same time as the sign-in check.
const LOAD = {
  account: () => import("@/components/screens/account"),
  bookings: () => import("@/components/screens/bookings"),
  chat: () => import("@/components/screens/chat"),
  classes: () => import("@/components/screens/classes"),
  competitions: () => import("@/components/screens/competitions"),
  content: () => import("@/components/screens/content"),
  earnings: () => import("@/components/screens/earnings"),
  study_plan: () => import("@/components/screens/study-plan"),
  certificates: () => import("@/components/screens/certificates"),
  reviews: () => import("@/components/screens/reviews"),
  placement: () => import("@/components/screens/placement"),
  exams: () => import("@/components/screens/exams"),
  family: () => import("@/components/screens/family"),
  finance: () => import("@/components/screens/finance"),
  help: () => import("@/components/screens/help"),
  home: () => import("@/components/screens/home"),
  legal: () => import("@/components/screens/legal"),
  lesson: () => import("@/components/screens/lesson"),
  messages: () => import("@/components/screens/messages"),
  notices: () => import("@/components/screens/notices"),
  practice: () => import("@/components/screens/practice"),
  pricing: () => import("@/components/screens/pricing"),
  progress: () => import("@/components/screens/progress"),
  review: () => import("@/components/screens/review"),
  school: () => import("@/components/screens/school"),
  siltigna: () => import("@/components/screens/siltigna"),
  teach: () => import("@/components/screens/teach"),
  tutor_verification: () => import("@/components/screens/tutor-verification"),
  tutors: () => import("@/components/screens/tutors"),
} as const

const AdminScreen = dynamic(() => LOAD.account().then((m) => m.AdminScreen), { loading: () => <LoadingState /> })
const ProfileScreen = dynamic(() => LOAD.account().then((m) => m.ProfileScreen), { loading: () => <LoadingState /> })
const ChatScreen = dynamic(() => LOAD.chat().then((m) => m.ChatScreen), { loading: () => <LoadingState /> })
const FamilyInviteScreen = dynamic(() => LOAD.family().then((m) => m.FamilyInviteScreen), { loading: () => <LoadingState /> })
const FamilyScreen = dynamic(() => LOAD.family().then((m) => m.FamilyScreen), { loading: () => <LoadingState /> })
const HelpScreen = dynamic(() => LOAD.help().then((m) => m.HelpScreen), { loading: () => <LoadingState /> })
const PracticeScreen = dynamic(() => LOAD.practice().then((m) => m.PracticeScreen), { loading: () => <LoadingState /> })
const ReviewScreen = dynamic(() => LOAD.review().then((m) => m.ReviewScreen), { loading: () => <LoadingState /> })
const SiltignaScreen = dynamic(() => LOAD.siltigna().then((m) => m.SiltignaScreen), { loading: () => <LoadingState /> })
const ContentScreen = dynamic(() => LOAD.content().then((m) => m.ContentScreen), { loading: () => <LoadingState /> })
const ExamsScreen = dynamic(() => LOAD.exams().then((m) => m.ExamsScreen), { loading: () => <LoadingState /> })
const AboutScreen = dynamic(() => LOAD.home().then((m) => m.AboutScreen), { loading: () => <LoadingState /> })
const HomeScreen = dynamic(() => LOAD.home().then((m) => m.HomeScreen), { loading: () => <LoadingState /> })
const LearnScreen = dynamic(() => LOAD.home().then((m) => m.LearnScreen), { loading: () => <LoadingState /> })
const PrivacyScreen = dynamic(() => LOAD.legal().then((m) => m.PrivacyScreen), { loading: () => <LoadingState /> })
const TermsScreen = dynamic(() => LOAD.legal().then((m) => m.TermsScreen), { loading: () => <LoadingState /> })
const PricingScreen = dynamic(() => LOAD.pricing().then((m) => m.PricingScreen), { loading: () => <LoadingState /> })
const ClassesScreen = dynamic(() => LOAD.classes().then((m) => m.ClassesScreen), { loading: () => <LoadingState /> })
const NoticesScreen = dynamic(() => LOAD.notices().then((m) => m.NoticesScreen), { loading: () => <LoadingState /> })
const ProgressScreen = dynamic(() => LOAD.progress().then((m) => m.ProgressScreen), { loading: () => <LoadingState /> })
const CompetitionsScreen = dynamic(() => LOAD.competitions().then((m) => m.CompetitionsScreen), { loading: () => <LoadingState /> })
const LessonScreen = dynamic(() => LOAD.lesson().then((m) => m.LessonScreen), { loading: () => <LoadingState /> })
const MessagesScreen = dynamic(() => LOAD.messages().then((m) => m.MessagesScreen), { loading: () => <LoadingState /> })
const BookingsScreen = dynamic(() => LOAD.bookings().then((m) => m.BookingsScreen), { loading: () => <LoadingState /> })
const EarningsScreen = dynamic(() => LOAD.earnings().then((m) => m.EarningsScreen), { loading: () => <LoadingState /> })
const PlacementScreen = dynamic(() => LOAD.placement().then((m) => m.PlacementScreen), { loading: () => <LoadingState /> })
const WordReviewScreen = dynamic(() => LOAD.reviews().then((m) => m.WordReviewScreen), { loading: () => <LoadingState /> })
const CertificatesScreen = dynamic(() => LOAD.certificates().then((m) => m.CertificatesScreen), { loading: () => <LoadingState /> })
const VerifyScreen = dynamic(() => LOAD.certificates().then((m) => m.VerifyScreen), { loading: () => <LoadingState /> })
const StudyPlanScreen = dynamic(() => LOAD.study_plan().then((m) => m.StudyPlanScreen), { loading: () => <LoadingState /> })
const FinanceScreen = dynamic(() => LOAD.finance().then((m) => m.FinanceScreen), { loading: () => <LoadingState /> })
const TeachScreen = dynamic(() => LOAD.teach().then((m) => m.TeachScreen), { loading: () => <LoadingState /> })
const TutorVerificationScreen = dynamic(() => LOAD.tutor_verification().then((m) => m.TutorVerificationScreen), { loading: () => <LoadingState /> })
const TutorsScreen = dynamic(() => LOAD.tutors().then((m) => m.TutorsScreen), { loading: () => <LoadingState /> })
const SchoolScreen = dynamic(() => LOAD.school().then((m) => m.SchoolScreen), { loading: () => <LoadingState /> })

type ScreenDef = { nav: NavKey; bare?: boolean; auth?: boolean; load?: () => Promise<unknown>; render: () => React.JSX.Element }

const SCREENS: Record<string, ScreenDef> = {
  "": { nav: "none", bare: true, render: () => <WelcomeScreen /> },
  home: { nav: "home", load: LOAD.home, render: () => <HomeScreen /> },
  dashboard: { nav: "home", load: LOAD.home, render: () => <HomeScreen /> },
  learn: { nav: "learn", load: LOAD.home, render: () => <LearnScreen /> },
  school: { nav: "school", load: LOAD.school, render: () => <SchoolScreen /> },
  exams: { nav: "school", auth: true, load: LOAD.exams, render: () => <ExamsScreen /> },
  bookings: { nav: "tutors", auth: true, load: LOAD.bookings, render: () => <BookingsScreen /> },
  messages: { nav: "tutors", auth: true, load: LOAD.messages, render: () => <MessagesScreen /> },
  lesson: { nav: "tutors", auth: true, load: LOAD.lesson, render: () => <LessonScreen /> },
  teach: { nav: "tutors", auth: true, load: LOAD.teach, render: () => <TeachScreen /> },
  "tutor-verification": { nav: "none", auth: true, load: LOAD.tutor_verification, render: () => <TutorVerificationScreen /> },
  earnings: { nav: "tutors", auth: true, load: LOAD.earnings, render: () => <EarningsScreen /> },
  progress: { nav: "none", auth: true, load: LOAD.progress, render: () => <ProgressScreen /> },
  "study-plan": { nav: "school", auth: true, load: LOAD.study_plan, render: () => <StudyPlanScreen /> },
  "word-review": { nav: "learn", auth: true, load: LOAD.reviews, render: () => <WordReviewScreen /> },
  placement: { nav: "school", auth: true, load: LOAD.placement, render: () => <PlacementScreen /> },
  certificates: { nav: "school", auth: true, load: LOAD.certificates, render: () => <CertificatesScreen /> },
  verify: { nav: "none", load: LOAD.certificates, render: () => <VerifyScreen /> },
  notices: { nav: "none", auth: true, load: LOAD.notices, render: () => <NoticesScreen /> },
  classes: { nav: "none", auth: true, load: LOAD.classes, render: () => <ClassesScreen /> },
  competitions: { nav: "learn", auth: true, load: LOAD.competitions, render: () => <CompetitionsScreen /> },
  privacy: { nav: "none", load: LOAD.legal, render: () => <PrivacyScreen /> },
  terms: { nav: "none", load: LOAD.legal, render: () => <TermsScreen /> },
  finance: { nav: "none", auth: true, load: LOAD.finance, render: () => <FinanceScreen /> },
  "ai-tutor": { nav: "ai-tutor", auth: true, load: LOAD.chat, render: () => <ChatScreen /> },
  chat: { nav: "ai-tutor", auth: true, load: LOAD.chat, render: () => <ChatScreen /> },
  tutors: { nav: "tutors", load: LOAD.tutors, render: () => <TutorsScreen /> },
  pricing: { nav: "pricing", load: LOAD.pricing, render: () => <PricingScreen /> },
  about: { nav: "about", load: LOAD.home, render: () => <AboutScreen /> },
  profile: { nav: "profile", auth: true, load: LOAD.account, render: () => <ProfileScreen /> },
  help: { nav: "help", load: LOAD.help, render: () => <HelpScreen /> },
  practice: { nav: "learn", auth: true, load: LOAD.practice, render: () => <PracticeScreen /> },
  siltigna: { nav: "learn", auth: true, load: LOAD.siltigna, render: () => <SiltignaScreen /> },
  review: { nav: "none", auth: true, load: LOAD.review, render: () => <ReviewScreen /> },
  content: { nav: "none", auth: true, load: LOAD.content, render: () => <ContentScreen /> },
  family: { nav: "profile", auth: true, load: LOAD.family, render: () => <FamilyScreen /> },
  "family-invite": { nav: "none", load: LOAD.family, render: () => <FamilyInviteScreen /> },
  admin: { nav: "none", auth: true, load: LOAD.account, render: () => <AdminScreen /> },
  signin: { nav: "none", bare: true, render: () => <SignInScreen /> },
  signup: { nav: "none", bare: true, render: () => <SignUpScreen /> },
  "verify-email": { nav: "none", bare: true, render: () => <VerifyEmailScreen /> },
  "forgot-password": { nav: "none", bare: true, render: () => <ForgotPasswordScreen /> },
  "reset-password": { nav: "none", bare: true, render: () => <ResetPasswordScreen /> },
  "change-password": { nav: "none", bare: true, auth: true, render: () => <ChangePasswordScreen /> },
}

export function LanguageTutorComponent({ screen }: { screen: string }) {
  const def = SCREENS[screen] ?? SCREENS[""]
  // Start this screen's code now; otherwise a signed-in page waits for the sign-in check first (slow networks).
  useEffect(() => { void def.load?.().catch(() => {}) }, [def])
  useEffect(() => { startUsageCounter() }, [])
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
      <img src="/icons/logo-mark-320.webp" alt="" width={144} height={144} className="h-36 w-36 object-contain" />
      <h1 className="text-4xl font-black leading-tight tracking-tight text-[var(--navy)] sm:text-5xl">
        {t("Learn Smarter.")} <span className="text-[var(--orange-text)]">{t("Practice More.")}</span> <span className="text-[var(--green-dark)]">{t("Achieve More.")}</span>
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
      <p className="flex flex-wrap items-center justify-center gap-2 text-sm font-bold text-[var(--navy)]"><ShieldCheck className="h-5 w-5 text-[var(--green)]" /> {t("No ads.")} <Link href="/help" className="text-[var(--orange-text)] underline">{t("Read the Student Help Center")}</Link></p>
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
