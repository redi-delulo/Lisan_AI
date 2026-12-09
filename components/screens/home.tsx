"use client"

/**
 * Home, Learn, Ethio School and Find Tutors screens, laid out after the
 * supplied desktop/mobile designs (docs/design/). Only real data is shown:
 * progress numbers appear once progress tracking exists (Phase 6), and
 * modules that are not built yet are clearly marked "Coming soon".
 */
import Link from "next/link"
import { useSearchParams } from "next/navigation"
import { ReactNode } from "react"
import {
  ArrowRight, Atom, BarChart3, BookOpen, Calculator, CheckCircle2, ClipboardCheck, Globe2, GraduationCap,
  Headphones, Landmark, Languages, Leaf, MessageCircle, Mic, Monitor, ShieldCheck, SpellCheck, Sparkles, Target, Trophy, Users,
} from "lucide-react"

import { useAuth } from "@/components/auth-provider"
import { Card, EmptyState, SoonBadge, TutorAvatar } from "@/components/shell"
import { cn } from "@/lib/utils"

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
  const firstName = user?.profile.full_name.split(" ")[0]

  return (
    <div className="grid gap-5 lg:grid-cols-[1fr_340px]">
      <div className="min-w-0 space-y-5">
        {/* Hero */}
        <section className="relative overflow-hidden rounded-[var(--radius-xl)] bg-gradient-to-br from-[var(--navy)] to-[var(--deep-navy)] p-5 text-white sm:p-8">
          <div className="relative z-10 max-w-xl">
            {firstName ? (
              <h1 className="text-3xl font-black leading-tight sm:text-4xl">
                Welcome back, <span className="text-[var(--orange-light)]">{firstName}!</span>
              </h1>
            ) : (
              <h1 className="text-3xl font-black leading-tight sm:text-5xl">
                Learn Languages. Excel in School. <span className="text-[var(--orange-light)]">Achieve More</span> with AI.
              </h1>
            )}
            <p className="mt-3 max-w-md text-[15px] font-medium leading-6 text-white/85">
              AI tutoring for English, Arabic and Amharic, with Ethiopian school subjects (Grades 1–12), live tutors and exam practice on the way.
            </p>
            <div className="mt-5 flex flex-wrap gap-3">
              <Link href={user ? "/ai-tutor" : "/signup"} className="btn-primary inline-flex items-center gap-2 px-5">
                {user ? "Start AI Tutor" : "Start Learning Free"} <ArrowRight className="h-5 w-5" />
              </Link>
              {!user && <Link href="/about" className="inline-flex min-h-12 items-center rounded-xl border border-white/40 px-5 font-bold hover:bg-white/10">How it works</Link>}
            </div>
          </div>
          <div aria-hidden className="pointer-events-none absolute -right-16 -top-16 h-64 w-64 rounded-full bg-[var(--orange)]/25 blur-2xl" />
          <div aria-hidden className="pointer-events-none absolute -bottom-20 right-24 h-56 w-56 rounded-full bg-[var(--green)]/20 blur-2xl" />
          <img src="/icons/favicon.png" alt="" className="pointer-events-none absolute bottom-4 right-6 hidden h-40 w-40 object-contain md:block" />
        </section>

        <Card className="lg:hidden">
          <ProgressNote signedIn={Boolean(user)} />
        </Card>

        {/* Languages */}
        <section>
          <SectionTitle title="Learn a Language" href="/learn" linkLabel="See all" />
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            {languages.map((lang) => {
              const body = (
                <Card className={cn("h-full p-4", !lang.available && "opacity-80")}>
                  <span className={cn("mb-2 inline-block rounded-lg px-2 py-1 text-lg font-black", lang.tone, "rtl" in lang && "font-arabic", lang.code === "am" || lang.code === "sil" ? "font-ethiopic" : "")} dir={"rtl" in lang ? "rtl" : undefined}>
                    {lang.native}
                  </span>
                  <h3 className="font-black text-[var(--navy)]">{lang.name}</h3>
                  <p className="mt-1 text-xs font-semibold text-[var(--text-secondary)]">{lang.text}</p>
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
                  <h2 className="text-xl font-black text-[var(--navy)]">Ethiopian School Learning</h2>
                  <p className="text-sm font-semibold text-[var(--text-secondary)]">Study by grade, subject and textbook.</p>
                </div>
              </div>
              <span className="rounded-full bg-[var(--warning-bg)] px-3 py-1 text-sm font-black text-[var(--orange-dark)]">Grades 1–12</span>
            </div>
            <div className="mt-4 grid grid-cols-4 gap-2 sm:grid-cols-6">
              {grades.map((g) => (
                <Link key={g} href={`/school?grade=${g}`} className="rounded-lg border border-[var(--border)] bg-white py-2 text-center text-sm font-bold text-[var(--navy)] hover:border-[var(--orange)] hover:text-[var(--orange-dark)]">
                  Grade {g}
                </Link>
              ))}
            </div>
          </Card>
          <Card>
            <h2 className="mb-3 text-lg font-black text-[var(--navy)]">Popular Subjects</h2>
            <div className="grid grid-cols-3 gap-2">
              {subjects.slice(0, 6).map(({ name, icon: Icon }) => (
                <Link key={name} href="/school" className="grid place-items-center gap-1 rounded-lg border border-[var(--border)] p-3 text-center text-xs font-bold text-[var(--navy)] hover:border-[var(--orange)]">
                  <Icon className="h-6 w-6 text-[var(--orange)]" aria-hidden /> {name}
                </Link>
              ))}
            </div>
          </Card>
        </section>

        {user?.permissions.includes("family:manage") && (
          <Link href="/family" className="flex items-center gap-3 rounded-[var(--radius-lg)] border border-[var(--border)] bg-white p-4 shadow-[var(--shadow-card)]">
            <Users className="h-8 w-8 shrink-0 text-[var(--orange)]" />
            <span className="min-w-0 flex-1">
              <span className="block font-black text-[var(--navy)]">My Family</span>
              <span className="block text-sm font-semibold text-[var(--text-secondary)]">Add children, set learning limits and see their practice.</span>
            </span>
            <ArrowRight className="h-5 w-5 shrink-0 text-[var(--orange)]" />
          </Link>
        )}

        <Link href="/help" className="flex items-center gap-3 rounded-[var(--radius-lg)] border border-green-200 bg-[var(--success-bg)] p-4">
          <ShieldCheck className="h-8 w-8 shrink-0 text-[var(--green-dark)]" />
          <span className="min-w-0 flex-1">
            <span className="block font-black text-[var(--navy)]">New here? Read the Student Help Center</span>
            <span className="block text-sm font-semibold text-[var(--text-secondary)]">How to use the AI tutor, learn well and stay safe online.</span>
          </span>
          <ArrowRight className="h-5 w-5 shrink-0 text-[var(--green-dark)]" />
        </Link>

        {/* Feature strip */}
        <section className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-5">
          <Feature icon={<Target />} title="Exam Preparation" text="Practice tests, mock exams and feedback." soon />
          <Feature icon={<Trophy />} title="International Competitions" text="Math, science, English and coding." soon />
          <Feature icon={<Users />} title="Parent Control" text="Add children, set limits and see their AI practice." />
          <Feature icon={<ClipboardCheck />} title="Textbooks & Practice" text="Licensed curriculum books with AI help." soon />
          <Feature icon={<BarChart3 />} title="Progress & Reports" text="Track learning, results and improvement." soon />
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
              <h2 className="text-lg font-black text-[var(--navy)]">AI Tutor — Practice Now</h2>
              <p className="text-sm font-semibold text-[var(--text-secondary)]">Chat, get grammar feedback and learn at your own pace.</p>
            </div>
          </div>
          <Link href="/ai-tutor" className="btn-primary mt-4 flex w-full items-center justify-center gap-2">Start AI Tutor <ArrowRight className="h-5 w-5" /></Link>
        </Card>
        <Card>
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-black text-[var(--navy)]">Live Tutors</h2>
            <SoonBadge />
          </div>
          <ul className="mt-3 space-y-2 text-sm font-semibold text-[var(--navy)]">
            {["Verified tutors", "Flexible scheduling", "Parent approval for children"].map((t) => (
              <li key={t} className="flex items-center gap-2"><CheckCircle2 className="h-4 w-4 text-[var(--green)]" /> {t}</li>
            ))}
          </ul>
          <Link href="/tutors" className="btn-secondary mt-4 flex w-full items-center justify-center">Learn more</Link>
        </Card>
      </aside>
    </div>
  )
}

function ProgressNote({ signedIn }: { signedIn: boolean }) {
  return (
    <>
      <h2 className="flex items-center gap-2 text-lg font-black text-[var(--navy)]"><BarChart3 className="h-5 w-5 text-[var(--orange)]" /> My Learning Progress</h2>
      <p className="mt-2 text-sm font-semibold text-[var(--text-secondary)]">
        {signedIn
          ? "Your lessons, streaks and points will appear here once lesson tracking opens. Your AI tutor conversations are already saved."
          : "Sign in to save your practice and follow your progress."}
      </p>
    </>
  )
}

function SectionTitle({ title, href, linkLabel }: { title: string; href?: string; linkLabel?: string }) {
  return (
    <div className="mb-3 flex items-center justify-between">
      <h2 className="text-xl font-black text-[var(--navy)]">{title}</h2>
      {href && <Link href={href} className="flex items-center gap-1 text-sm font-bold text-[var(--orange-dark)]">{linkLabel} <ArrowRight className="h-4 w-4" /></Link>}
    </div>
  )
}

function Feature({ icon, title, text, soon }: { icon: ReactNode; title: string; text: string; soon?: boolean }) {
  return (
    <Card className="flex items-start gap-3 p-4">
      <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-[var(--warning-bg)] text-[var(--orange-dark)] [&>svg]:h-5 [&>svg]:w-5">{icon}</span>
      <div className="min-w-0">
        <h3 className="text-sm font-black text-[var(--navy)]">{title}</h3>
        <p className="text-xs font-semibold text-[var(--text-secondary)]">{text}</p>
        {soon && <div className="mt-1.5"><SoonBadge /></div>}
      </div>
    </Card>
  )
}

export function LearnScreen() {
  const items = [
    { title: "Conversation practice", icon: MessageCircle, text: "Chat with the AI tutor in English, Arabic or Amharic.", href: "/ai-tutor", available: true },
    { title: "Grammar feedback", icon: SpellCheck, text: "Get corrections, simple explanations and tips.", href: "/ai-tutor", available: true },
    { title: "Vocabulary builder", icon: BookOpen, text: "5 new words with meanings, examples and read-aloud.", href: "/practice?type=vocabulary", available: true, cta: "Practise words" },
    { title: "Grammar quiz", icon: SpellCheck, text: "One question at a time, checked straight away.", href: "/practice?type=grammar", available: true, cta: "Start quiz" },
    { title: "Speaking & pronunciation", icon: Mic, text: "Speak and get feedback on your pronunciation.", available: false },
    { title: "Listening lab", icon: Headphones, text: "Listen and answer comprehension questions.", available: false },
    { title: "Siltigna words & proverbs", icon: Languages, text: "Checked words, proverbs and a quiz. Native speakers can suggest words.", href: "/siltigna", available: true, cta: "Open Siltigna" },
  ]
  return (
    <div>
      <h1 className="text-3xl font-black text-[var(--navy)]">Learn</h1>
      <p className="mt-1 font-semibold text-[var(--text-secondary)]">Choose how you want to practise today.</p>
      <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {items.map((item) => (
          <Card key={item.title} className="flex flex-col">
            <span className="grid h-12 w-12 place-items-center rounded-xl bg-[var(--soft-blue)] text-[var(--navy)]"><item.icon className="h-6 w-6" aria-hidden /></span>
            <div className="mt-3 flex items-center justify-between gap-2">
              <h2 className="text-lg font-black text-[var(--navy)]">{item.title}</h2>
              {!item.available && <SoonBadge />}
            </div>
            <p className="mt-1 flex-1 text-sm font-semibold text-[var(--text-secondary)]">{item.text}</p>
            {item.available && item.href ? (
              <Link href={item.href} className="btn-primary mt-4 flex items-center justify-center">{"cta" in item && item.cta ? item.cta : "Start with AI Tutor"}</Link>
            ) : (
              <button type="button" disabled className="btn-secondary mt-4">Not available yet</button>
            )}
          </Card>
        ))}
      </div>
    </div>
  )
}

export function SchoolScreen() {
  const params = useSearchParams()
  const grade = Number(params?.get("grade")) || null
  return (
    <div>
      <h1 className="text-3xl font-black text-[var(--navy)]">Ethio School</h1>
      <p className="mt-1 font-semibold text-[var(--text-secondary)]">Grades 1–12 by subject, textbook, unit and lesson.</p>
      <div className="mt-4 flex gap-2 overflow-x-auto pb-1">
        {grades.map((g) => (
          <Link key={g} href={`/school?grade=${g}`} className={cn("shrink-0 rounded-lg border px-3 py-2 text-sm font-bold", g === grade ? "border-[var(--orange)] bg-[var(--orange)] text-white" : "border-[var(--border)] bg-white text-[var(--navy)]")}>
            Grade {g}
          </Link>
        ))}
      </div>
      <Card className="mt-5">
        <EmptyState
          title={grade ? `Grade ${grade} lessons are being prepared` : "School lessons are being prepared"}
          text="We only publish textbooks and questions that are licensed and checked by curriculum reviewers. Until then, you can ask the AI tutor to explain a topic."
          action={<Link href="/ai-tutor" className="btn-primary inline-flex items-center px-6">Ask the AI Tutor</Link>}
        />
      </Card>
    </div>
  )
}

export function TutorsScreen() {
  return (
    <div>
      <h1 className="text-3xl font-black text-[var(--navy)]">Find Tutors</h1>
      <p className="mt-1 font-semibold text-[var(--text-secondary)]">1-on-1 lessons with verified, qualified teachers.</p>
      <Card className="mt-5">
        <EmptyState
          title="The tutor marketplace is opening soon"
          text="Every tutor will be identity- and qualification-checked before they appear here. Lessons for children will need parent approval."
          action={
            <div className="flex flex-wrap justify-center gap-3">
              <Link href="/ai-tutor" className="btn-primary inline-flex items-center px-6">Practise with AI now</Link>
              <span className="inline-flex items-center gap-2 text-sm font-bold text-[var(--green-dark)]"><ShieldCheck className="h-5 w-5" /> Safety first</span>
            </div>
          }
        />
      </Card>
    </div>
  )
}

export function PricingScreen() {
  const plans = [
    { name: "Free", text: "AI tutor practice with a daily limit.", cta: { href: "/signup", label: "Start Free" } },
    { name: "Individual Premium", text: "Higher AI limits, advanced practice and detailed reports." },
    { name: "Family", text: "Several children, parent controls and spending limits." },
    { name: "School / Organization", text: "Classes, teachers and school reports." },
  ]
  return (
    <div>
      <h1 className="text-3xl font-black text-[var(--navy)]">Pricing</h1>
      <p className="mt-1 font-semibold text-[var(--text-secondary)]">Paid plans and prices will be announced soon.</p>
      <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {plans.map((plan, i) => (
          <Card key={plan.name} className={cn("flex flex-col", i === 1 && "ring-2 ring-[var(--orange)]")}>
            <Sparkles className="h-7 w-7 text-[var(--orange)]" />
            <h2 className="mt-3 text-xl font-black text-[var(--navy)]">{plan.name}</h2>
            <p className="mt-2 flex-1 text-sm font-semibold text-[var(--text-secondary)]">{plan.text}</p>
            {plan.cta ? (
              <Link href={plan.cta.href} className="btn-primary mt-5 flex items-center justify-center">{plan.cta.label}</Link>
            ) : (
              <button type="button" disabled className="btn-secondary mt-5">Coming soon</button>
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
      <img src="/icons/favicon.png" alt="" className="h-20 w-20 object-contain" />
      <h1 className="mt-5 text-3xl font-black text-[var(--navy)]">About Lisan AI Tutor</h1>
      <p className="mt-2 text-lg font-bold text-[var(--orange-dark)]">Learn Smarter. Practice More. Achieve More.</p>
      <p className="mt-4 font-semibold leading-7 text-[var(--text-secondary)]">
        Lisan AI Tutor helps students learn English and Arabic, get explanations in Amharic, and — step by step — study Ethiopian
        school subjects from Grade 1 to 12, prepare for exams and learn with verified human tutors. Siltigna learning will open once
        its dictionary content is licensed and checked by native-speaker reviewers.
      </p>
      <p className="mt-4 font-semibold leading-7 text-[var(--text-secondary)]">
        The AI tutor can make mistakes. It is told never to invent translations or sources, and to say when it is unsure.
      </p>
    </Card>
  )
}
