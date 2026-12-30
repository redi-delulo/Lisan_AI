"use client"

/**
 * Home, Learn, Ethio School and Find Tutors screens, laid out after the
 * supplied desktop/mobile designs (docs/design/). Only real data is shown:
 * the streak comes from GET /achievements/me, and
 * modules that are not built yet are clearly marked "Coming soon".
 */
import Link from "next/link"
import { ReactNode } from "react"
import {
  ArrowRight, Atom, BarChart3, BookOpen, Calculator, CheckCircle2, ClipboardCheck, Flame, Globe2, GraduationCap,
  Headphones, Landmark, Languages, Layers, Leaf, MessageCircle, Mic, Monitor, ShieldCheck, SpellCheck, Sparkles, School, Target, Trophy, Users,
} from "lucide-react"

import { useAchievements, WeekDots } from "@/components/achievements"
import { useAuth } from "@/components/auth-provider"
import { useT } from "@/components/i18n-provider"
import { api } from "@/lib/api"
import { Card, EmptyState, SoonBadge, TutorAvatar } from "@/components/shell"
import { cn } from "@/lib/utils"
import { ReviewDueLink } from "@/components/screens/reviews"

const languages = [
  { code: "en", name: "English", native: "English", text: "Speaking, grammar, reading & writing", tone: "bg-blue-50 text-blue-700", available: true },
  { code: "ar", name: "Arabic", native: "العربية", text: "Read, write & speak", tone: "bg-green-50 text-green-700", available: true, rtl: true },
  { code: "am", name: "Amharic", native: "አማርኛ", text: "Explanations in Amharic", tone: "bg-amber-50 text-amber-700", available: true },
  { code: "sil", name: "Siltigna", native: "ስልጥኛ", text: "Words & proverbs checked by native speakers", tone: "bg-violet-50 text-violet-700", available: true, href: "/siltigna" },
] as const

const subjects = [
  { name: "Mathematics", icon: Calculator },
  { name: "Science", icon: Atom },
  { name: "English", icon: BookOpen },
  { name: "Biology", icon: Leaf },
  { name: "Geography", icon: Globe2 },
  { name: "Civics", icon: Landmark },
  { name: "ICT", icon: Monitor },
]

const grades = Array.from({ length: 12 }, (_, i) => i + 1)

export function HomeScreen() {
  const { user } = useAuth()
  const t = useT()
  const firstName = user?.profile.full_name.split(" ")[0]

  return (
    <div className="grid gap-5 lg:grid-cols-[1fr_340px]">
      <div className="min-w-0 space-y-5">
        {/* Hero */}
        <section className="relative overflow-hidden rounded-[var(--radius-xl)] bg-gradient-to-br from-[var(--navy)] to-[var(--deep-navy)] p-5 text-white sm:p-8">
          <div className="relative z-10 max-w-xl">
            {firstName ? (
              <h1 className="text-3xl font-black leading-tight sm:text-4xl">
                {t("Welcome back,")} <span className="text-[var(--orange-light)]">{firstName}!</span>
              </h1>
            ) : (
              <h1 className="text-3xl font-black leading-tight sm:text-5xl">
                {t("Learn Languages. Excel in School.")} <span className="text-[var(--orange-light)]">{t("Achieve More with AI.")}</span>
              </h1>
            )}
            <p className="mt-3 max-w-md text-[15px] font-medium leading-6 text-white/85">
              {t("AI tutoring for English, Arabic and Amharic, with Ethiopian school subjects (Grades 1–12), human tutors and exam practice.")}
            </p>
            <div className="mt-5 flex flex-wrap gap-3">
              <Link href={user ? "/ai-tutor" : "/signup"} className="btn-primary inline-flex items-center gap-2 px-5">
                {user ? t("Start AI Tutor") : t("Start Learning Free")} <ArrowRight className="h-5 w-5 rtl:rotate-180" />
              </Link>
              {!user && <Link href="/about" className="inline-flex min-h-12 items-center rounded-xl border border-white/40 px-5 font-bold hover:bg-white/10">{t("How it works")}</Link>}
            </div>
          </div>
          <div aria-hidden className="pointer-events-none absolute -right-16 -top-16 h-64 w-64 rounded-full bg-[var(--orange)]/25 blur-2xl" />
          <div aria-hidden className="pointer-events-none absolute -bottom-20 right-24 h-56 w-56 rounded-full bg-[var(--green)]/20 blur-2xl" />
          <img src="/icons/logo-mark-320.webp" alt="" width={160} height={160} loading="lazy" className="pointer-events-none absolute bottom-4 right-6 hidden h-40 w-40 object-contain md:block" />
        </section>

        <Card className="lg:hidden">
          <ProgressNote signedIn={Boolean(user)} />
        </Card>

        {/* Languages */}
        <section>
          <SectionTitle title={t("Learn a Language")} href="/learn" linkLabel={t("See all")} />
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            {languages.map((lang) => {
              const body = (
                <Card className={cn("h-full p-4", !lang.available && "opacity-80")}>
                  <span className={cn("mb-2 inline-block rounded-lg px-2 py-1 text-lg font-black", lang.tone)} dir={"rtl" in lang ? "rtl" : undefined} lang={lang.code === "sil" ? "sgw" : lang.code}
                    // System fonts for these short names, so English readers do not download the Arabic and Ethiopic web fonts.
                    style={{ fontFamily: "system-ui, -apple-system, 'Segoe UI', Roboto, 'Noto Sans', sans-serif" }}>
                    {lang.native}
                  </span>
                  <h3 className="font-black text-[var(--navy)]">{t(lang.name)}</h3>
                  <p className="mt-1 text-xs font-semibold text-[var(--text-secondary)]">{t(lang.text)}</p>
                  {!lang.available && <div className="mt-2"><SoonBadge /></div>}
                </Card>
              )
              return lang.available ? (
                <Link key={lang.code} href={"href" in lang ? lang.href : `/ai-tutor?lang=${lang.code}`} className="block">{body}</Link>
              ) : (
                <div key={lang.code} aria-disabled>{body}</div>
              )
            })}
          </div>
        </section>

        {/* Ethiopian school */}
        <section className="grid gap-5 xl:grid-cols-[1.4fr_1fr]">
          <Card>
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div className="flex items-start gap-3">
                <GraduationCap className="h-9 w-9 shrink-0 text-[var(--navy)]" />
                <div>
                  <h2 className="text-xl font-black text-[var(--navy)]">{t("Ethiopian School Learning")}</h2>
                  <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("Study by grade, subject and textbook.")}</p>
                </div>
              </div>
              <span className="rounded-full bg-[var(--warning-bg)] px-3 py-1 text-sm font-black text-[var(--orange-text)]">{t("Grades 1–12")}</span>
            </div>
            <div className="mt-4 grid grid-cols-4 gap-2 sm:grid-cols-6">
              {grades.map((g) => (
                <Link key={g} href={`/school?grade=${g}`} className="rounded-lg border border-[var(--border)] bg-white py-2 text-center text-sm font-bold text-[var(--navy)] hover:border-[var(--orange)] hover:text-[var(--orange-text)]">
                  {t("Grade {n}", { n: g })}
                </Link>
              ))}
            </div>
          </Card>
          <Card>
            <h2 className="mb-3 text-lg font-black text-[var(--navy)]">{t("Popular Subjects")}</h2>
            <div className="grid grid-cols-3 gap-2">
              {subjects.slice(0, 6).map(({ name, icon: Icon }) => (
                <Link key={name} href="/school" className="grid place-items-center gap-1 rounded-lg border border-[var(--border)] p-3 text-center text-xs font-bold text-[var(--navy)] hover:border-[var(--orange)]">
                  <Icon className="h-6 w-6 text-[var(--orange)]" aria-hidden /> {t(name)}
                </Link>
              ))}
            </div>
          </Card>
        </section>

        {user?.permissions.includes("family:manage") && (
          <Link href="/family" className="flex items-center gap-3 rounded-[var(--radius-lg)] border border-[var(--border)] bg-white p-4 shadow-[var(--shadow-card)]">
            <Users className="h-8 w-8 shrink-0 text-[var(--orange)]" />
            <span className="min-w-0 flex-1">
              <span className="block font-black text-[var(--navy)]">{t("My Family")}</span>
              <span className="block text-sm font-semibold text-[var(--text-secondary)]">{t("Add children, set learning limits and see their practice.")}</span>
            </span>
            <ArrowRight className="h-5 w-5 shrink-0 text-[var(--orange)] rtl:rotate-180" />
          </Link>
        )}

        <Link href="/help" className="flex items-center gap-3 rounded-[var(--radius-lg)] border border-green-200 bg-[var(--success-bg)] p-4">
          <ShieldCheck className="h-8 w-8 shrink-0 text-[var(--green-dark)]" />
          <span className="min-w-0 flex-1">
            <span className="block font-black text-[var(--navy)]">{t("New here? Read the Student Help Center")}</span>
            <span className="block text-sm font-semibold text-[var(--text-secondary)]">{t("How to use the AI tutor, learn well and stay safe online.")}</span>
          </span>
          <ArrowRight className="h-5 w-5 shrink-0 text-[var(--green-dark)] rtl:rotate-180" />
        </Link>

        {/* Feature strip */}
        <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-5">
          <Feature icon={<Target />} title="Exam Preparation" text="Practice tests, mock exams and feedback." />
          <Link href="/competitions" className="block"><Feature icon={<Trophy />} title="Competitions" text="Math, science, English and coding challenges." /></Link>
          <Link href="/classes" className="block"><Feature icon={<School />} title="Classes" text="Join your teacher's class with a code and see your homework." /></Link>
          <Feature icon={<Users />} title="Parent Control" text="Add children, set limits and see their AI practice." />
          <Feature icon={<ClipboardCheck />} title="Textbooks & Practice" text="Licensed curriculum books with AI help, chapter by chapter." />
          <Feature icon={<BarChart3 />} title="Progress & Reports" text="Track learning, results and improvement." />
        </section>
      </div>

      {/* Right column */}
      <aside className="space-y-5">
        <Card className="hidden lg:block">
          <ProgressNote signedIn={Boolean(user)} />
        </Card>
        <Card className="bg-gradient-to-br from-white to-[var(--soft-blue)]">
          <div className="flex items-center gap-3">
            <TutorAvatar size="lg" />
            <div>
              <h2 className="text-lg font-black text-[var(--navy)]">{t("AI Tutor — Practice Now")}</h2>
              <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("Chat, get grammar feedback and learn at your own pace.")}</p>
            </div>
          </div>
          <Link href="/ai-tutor" className="btn-primary mt-4 flex w-full items-center justify-center gap-2">{t("Start AI Tutor")} <ArrowRight className="h-5 w-5 rtl:rotate-180" /></Link>
        </Card>
        <Card>
          <h2 className="text-lg font-black text-[var(--navy)]">{t("Human Tutors")}</h2>
          <ul className="mt-3 space-y-2 text-sm font-semibold text-[var(--navy)]">
            {["Verified tutors", "Flexible scheduling", "Parent approval for children"].map((item) => (
              <li key={item} className="flex items-center gap-2"><CheckCircle2 className="h-4 w-4 text-[var(--green)]" /> {t(item)}</li>
            ))}
          </ul>
          <Link href="/tutors" className="btn-secondary mt-4 flex w-full items-center justify-center">{t("Find a tutor")}</Link>
        </Card>
      </aside>
    </div>
  )
}

function ProgressNote({ signedIn }: { signedIn: boolean }) {
  const t = useT()
  return (
    <>
      <h2 className="flex items-center gap-2 text-lg font-black text-[var(--navy)]"><BarChart3 className="h-5 w-5 text-[var(--orange)]" /> {t("My Learning Progress")}</h2>
      {signedIn ? <HomeStreak /> : <p className="mt-2 text-sm font-semibold text-[var(--text-secondary)]">{t("Sign in to save your practice and follow your progress.")}</p>}
    </>
  )
}

function HomeStreak() {
  const { a, error } = useAchievements(() => api.myAchievements())
  const t = useT()
  if (error) return <p className="mt-2 text-sm font-semibold text-[var(--text-secondary)]">{error}</p>
  if (!a) return <p className="mt-2 text-sm font-semibold text-[var(--text-muted)]">{t("Loading…")}</p>
  const line = a.current_streak === 0 ? t("Learn today to start a streak.")
    : `${t("{n}-day streak.", { n: a.current_streak })} ${a.active_today ? t("You learned today.") : t("Learn today to keep it going.")}`
  return (
    <div className="mt-3 space-y-3">
      <p className="flex items-center gap-2 text-sm font-black text-[var(--navy)]"><Flame className={a.current_streak ? "h-5 w-5 text-[var(--orange)]" : "h-5 w-5 text-[var(--text-muted)]"} /> {line}</p>
      <WeekDots week={a.week} />
      <Link href="/progress" className="flex items-center gap-1 text-sm font-bold text-[var(--orange-text)]">{t("{earned} of {total} badges · See my progress", { earned: a.earned_count, total: a.badges.length })} <ArrowRight className="h-4 w-4 rtl:rotate-180" /></Link>
    </div>
  )
}

function SectionTitle({ title, href, linkLabel }: { title: string; href?: string; linkLabel?: string }) {
  return (
    <div className="mb-3 flex items-center justify-between">
      <h2 className="text-xl font-black text-[var(--navy)]">{title}</h2>
      {href && <Link href={href} className="flex items-center gap-1 text-sm font-bold text-[var(--orange-text)]">{linkLabel} <ArrowRight className="h-4 w-4 rtl:rotate-180" /></Link>}
    </div>
  )
}

function Feature({ icon, title, text, soon }: { icon: ReactNode; title: string; text: string; soon?: boolean }) {
  const t = useT()
  return (
    <Card className="flex items-start gap-3 p-4">
      <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-[var(--warning-bg)] text-[var(--orange-text)] [&>svg]:h-5 [&>svg]:w-5">{icon}</span>
      <div className="min-w-0">
        <h3 className="text-sm font-black text-[var(--navy)]">{t(title)}</h3>
        <p className="text-xs font-semibold text-[var(--text-secondary)]">{t(text)}</p>
        {soon && <div className="mt-1.5"><SoonBadge /></div>}
      </div>
    </Card>
  )
}

export function LearnScreen() {
  const t = useT()
  const items = [
    { title: "Conversation practice", icon: MessageCircle, text: "Chat with the AI tutor in English, Arabic or Amharic.", href: "/ai-tutor", available: true },
    { title: "Grammar feedback", icon: SpellCheck, text: "Get corrections, simple explanations and tips.", href: "/ai-tutor", available: true },
    { title: "Vocabulary builder", icon: BookOpen, text: "5 new words with meanings, examples and read-aloud.", href: "/practice?type=vocabulary", available: true, cta: "Practise words" },
    { title: "Word review", icon: Layers, text: "Words you saved come back just before you would forget them.", href: "/word-review", available: true, cta: "Review words" },
    { title: "Grammar quiz", icon: SpellCheck, text: "One question at a time, checked straight away.", href: "/practice?type=grammar", available: true, cta: "Start quiz" },
    { title: "Speaking practice", icon: Mic, text: "Talk to the AI tutor with your microphone instead of typing. (Pronunciation scoring is not available yet.)", href: "/ai-tutor", available: true, cta: "Start speaking" },
    { title: "Listening lab", icon: Headphones, text: "Your device reads a short story aloud; answer 3 questions.", href: "/practice?type=listening", available: true, cta: "Start listening" },
    { title: "Competitions", icon: Trophy, text: "Maths, science, English and coding challenges. One try, ranked results.", href: "/competitions", available: true, cta: "See competitions" },
    { title: "Siltigna words & proverbs", icon: Languages, text: "Checked words, proverbs and a quiz. Native speakers can suggest words.", href: "/siltigna", available: true, cta: "Open Siltigna" },
  ]
  return (
    <div>
      <h1 className="text-3xl font-black text-[var(--navy)]">{t("Learn")}</h1>
      <p className="mt-1 font-semibold text-[var(--text-secondary)]">{t("Choose how you want to practise today.")}</p>
      <div className="mt-3"><ReviewDueLink /></div>
      <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {items.map((item) => (
          <Card key={item.title} className="flex flex-col">
            <span className="grid h-12 w-12 place-items-center rounded-xl bg-[var(--soft-blue)] text-[var(--navy)]"><item.icon className="h-6 w-6" aria-hidden /></span>
            <div className="mt-3 flex items-center justify-between gap-2">
              <h2 className="text-lg font-black text-[var(--navy)]">{t(item.title)}</h2>
              {!item.available && <SoonBadge />}
            </div>
            <p className="mt-1 flex-1 text-sm font-semibold text-[var(--text-secondary)]">{t(item.text)}</p>
            {item.available && item.href ? (
              <Link href={item.href} className="btn-primary mt-4 flex items-center justify-center">{"cta" in item && item.cta ? t(item.cta) : t("Start with AI Tutor")}</Link>
            ) : (
              <button type="button" disabled className="btn-secondary mt-4">{t("Not available yet")}</button>
            )}
          </Card>
        ))}
      </div>
    </div>
  )
}

export function AboutScreen() {
  return (
    <Card className="mx-auto max-w-3xl">
      <img src="/icons/logo-mark-192.webp" alt="" width={80} height={80} loading="lazy" className="h-20 w-20 object-contain" />
      <h1 className="mt-5 text-3xl font-black text-[var(--navy)]">About Lisan AI Tutor</h1>
      <p className="mt-2 text-lg font-bold text-[var(--orange-text)]">Learn Smarter. Practice More. Achieve More.</p>
      <p className="mt-4 font-semibold leading-7 text-[var(--text-secondary)]">
        Lisan AI Tutor helps students learn English and Arabic, get explanations in Amharic, and — step by step — study Ethiopian
        school subjects from Grade 1 to 12, prepare for exams and learn with verified human tutors. Siltigna learning will open once
        its dictionary content is licensed and checked by native-speaker reviewers.
      </p>
      <p className="mt-4 font-semibold leading-7 text-[var(--text-secondary)]">
        The AI tutor can make mistakes. It is told never to invent translations or sources, and to say when it is unsure.
      </p>
      <p className="mt-6 text-sm font-semibold text-[var(--text-secondary)]"><Link href="/privacy" className="underline">Privacy policy</Link> · <Link href="/terms" className="underline">Terms of use</Link> · <Link href="/help" className="underline">Help</Link></p>
    </Card>
  )
}
