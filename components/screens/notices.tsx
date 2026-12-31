"use client"

/** Notices: lesson updates, payments, account changes and study reminders, newest first. */
import Link from "next/link"
import { useEffect, useState } from "react"
import { Bell, BookOpen, ClipboardCheck, CreditCard, Flame, MessageCircle, ShieldCheck } from "lucide-react"

import { Card, EmptyState, ErrorState, LoadingState } from "@/components/shell"
import { useI18n, useT } from "@/components/i18n-provider"
import { api, ApiError, Notice } from "@/lib/api"
import { cn } from "@/lib/utils"

/** The texts the server sends (see backend app/services/notices.py), listed so they are translated. */
export const NOTICE_TEXTS = (t: (s: string) => string) => [
  t("Please approve a tutor lesson"), t("{name} asked for a {subject} lesson on {when}. Open Family to approve or decline it."),
  t("New lesson request"), t("You have a new {subject} lesson request for {when}. Open Lessons to accept or decline it."),
  t("You have a new {subject} lesson request for {when}, approved by the student's guardian."),
  t("Your lesson was accepted"), t("Your {subject} lesson on {when} was accepted."),
  t("Your {subject} lesson on {when} was accepted. Please pay in Lessons to confirm it."),
  t("A tutor accepted your child's lesson"), t("The {subject} lesson on {when} was accepted."),
  t("Lesson report"), t("{tutor} wrote a report on your {subject} lesson on {when}."), t("{tutor} wrote a report on your child's {subject} lesson on {when}."),
  t("The {subject} lesson on {when} was accepted. Please pay in Family to confirm it."),
  t("Lesson update"), t("Your {subject} lesson request for {when} was declined by the tutor."), t("Your {subject} lesson on {when} was cancelled by the tutor."),
  t("A lesson was cancelled"), t("The {subject} lesson on {when} was cancelled by the student."),
  t("Lesson cancelled"), t("Your {subject} lesson on {when} was cancelled because the tutor is no longer available."),
  t("Your tutor application"), t("Your tutor profile is approved and now visible to students."), t("Your tutor application needs changes."), t("Your tutor profile was suspended."),
  t("Membership active"), t("Thank you! The {plan} plan is active until {date}. We received {amount}."),
  t("A lesson was paid"), t("The {subject} lesson on {when} is paid. Please add the meeting link in Lessons."),
  t("Payment received"), t("We received {amount} for the {subject} lesson on {when}. Thank you!"),
  t("Refund sent"), t("We refunded {amount} for a cancelled lesson. Reference: {reference}."),
  t("Your payout account changed"), t("Your payout account was set to {method} ending in {last4}. If this wasn't you, contact Lisan support now."),
  t("Payout sent"), t("We sent {amount} to your {method} account ending in {last4}. Reference: {reference}."),
  t("Payout not sent"), t("Your payout request of {amount} was not sent. The money is back in your available balance."),
  t("Please allow a class"), t("{name} wants to join the class “{class_name}” by {teacher}. Open Family to allow or decline it."),
  t("You joined a class"), t("You are now in the class “{class_name}” by {teacher}."),
  t("Class not allowed"), t("Your guardian did not allow the class “{class_name}”."),
  t("New homework"), t("{teacher} set “{title}” in {class_name}. Please finish it by {when}."), t("{teacher} set “{title}” in {class_name}."),
  t("Thank you for your Siltigna"), t("A reviewer accepted your Siltigna “{siltigna}”. Students will see it after the final check."),
  t("About your Siltigna suggestion"), t("A reviewer did not use your Siltigna “{siltigna}” this time."),
  t("New homework"),
  t("{tutor} set homework for your {subject} lesson: “{title}”. Hand it in by {when}."),
  t("{tutor} set homework for {name}'s {subject} lesson: “{title}”. It's due {when}."),
  t("Homework handed in"),
  t("{student} handed in “{title}”. Open Lessons to mark it."),
  t("Homework marked"),
  t("{tutor} marked your homework “{title}”."),
  t("{tutor} marked {name}'s homework “{title}”."),
  t("Request to move a lesson"),
  t("{who} asked to move the {subject} lesson to {when}. Open Lessons to accept or decline."),
  t("{who} asked to move {name}'s {subject} lesson to {when}. Open Family to accept or decline."),
  t("Lesson moved"),
  t("The {subject} lesson is now on {when}."),
  t("{name}'s {subject} lesson is now on {when}."),
  t("Lesson time not changed"),
  t("The request to move the {subject} lesson to {when} was declined. The lesson keeps its time."),
  t("The request to move {name}'s {subject} lesson to {when} was declined. The lesson keeps its time."),
  t("A lesson was marked as missed"),
  t("{student} said you didn't come to the {subject} lesson on {when}. The money goes back to the student. If this is wrong, contact support."),
  t("Your study plan for today"),
  t("{n} practice tasks are waiting. {days} days until {exam}."),
  t("The tutor says they came"),
  t("{tutor} says they came to the {subject} lesson on {when}. Our team checks the video-room records before the refund goes ahead."),
  t("{tutor} says they came to {name}'s {subject} lesson on {when}. Our team checks the video-room records before the refund goes ahead."),
  t("Missed lesson: refund confirmed"),
  t("We checked the {subject} lesson on {when}: the student gets the refund."),
  t("We checked the {subject} lesson on {when}: your refund goes ahead."),
  t("We checked {name}'s {subject} lesson on {when}: your refund goes ahead."),
  t("Missed lesson: you are paid"),
  t("We checked the {subject} lesson on {when}: it counts as taught and you are paid for it."),
  t("Missed lesson: no refund"),
  t("We checked the {subject} lesson on {when}: the tutor was there, so the lesson counts as taught and isn't refunded."),
  t("We checked {name}'s {subject} lesson on {when}: the tutor was there, so the lesson counts as taught and isn't refunded."),
  t("Your gift is ready"),
  t("Your {amount} Birr gift for {name} is paid. The gift code is {code}: send it to them, or we emailed it if you gave their email."),
  t("A seat opened for you"),
  t("A seat in “{title}” on {when} opened and it's yours. Pay in Lessons before the lesson to keep it."),
  t("A seat in “{title}” on {when} opened and it's yours. See it in Lessons."),
  t("A seat opened for your child"),
  t("A seat in “{title}” on {when} opened for {name}. Pay in Family before the lesson to keep it."),
  t("Homework due soon"),
  t("“{title}” from {tutor} is due {when}. Hand it in in Lessons."),
  t("{name}'s homework “{title}” from {tutor} is due {when} and isn't handed in yet."),
  t("Monthly report from your tutor"), t("{tutor} wrote your progress report for {month}. Open Lessons to read it."), t("Monthly report from the tutor"), t("{tutor} wrote {name}'s progress report for {month}. Open Family to read it."), t("Time for monthly reports"), t("Write the progress report for {n} student(s) you taught in {month}. They read it in Lisan."),
  t("Weekly goal reached!"), t("You reached your learning goal for this week. Well done!"), t("Your weekly goal"), t("You’re at {progress} of {target} this week. A little each day gets you there."),
  t("New class note"), t("{teacher} posted a note in “{class_name}”."), t("{teacher} posted a note in {name}’s class “{class_name}”."), t("Quiz duel"), t("{name} challenged you to a quiz duel in “{class_name}”. You have 48 hours to play."), t("Quiz duel finished"), t("Your quiz duel with {name} in “{class_name}” is finished. Open Classes to see who won."),
  t("Time to learn"), t("A few minutes today keeps your {streak}-day streak going."), t("A few minutes of learning today starts a new streak."),
  t("A thank-you gift"),
  t("Thanks for your first lesson! Your code {code} takes {n}% off a lesson or package until {date}."),
  t("Your friend joined"),
  t("{name} had their first lesson. Thank you for inviting them! Your code {code} takes {n}% off a lesson or package until {date}."),
  t("New lesson file"),
  t("{tutor} shared a file for your {subject} lesson on {when}."),
  t("{tutor} shared a file for your child's {subject} lesson on {when}."),
  t("Please approve a group lesson"),
  t("{name} wants to join the group lesson “{title}” on {when}. Open Family to approve or decline it."),
  t("A student joined your group lesson"),
  t("{name} joined your group lesson “{title}” on {when}. {taken} of {seats} seats are taken."),
  t("Please pay for a group lesson"),
  t("{name} has a seat in the group lesson “{title}” on {when}. Please pay in Family to keep the seat."),
  t("Group lesson cancelled"),
  t("The group lesson “{title}” on {when} was cancelled by the tutor. If you paid, you get a full refund."),
  t("Your child's group lesson “{title}” on {when} was cancelled by the tutor. If you paid, you get a full refund."),
  t("New message"),
  t("{name} sent you a message. Answer it in Messages."),
  t("{tutor} answered your message."),
  t("Your group lesson starts soon"),
  t("Your group lesson “{title}” starts at {when}."),
  t("Package paid"), t("We received {amount} for {n} {subject} lessons with {tutor}. Book them from the tutor's page."), t("A package was bought"), t("{name} bought {n} {subject} lessons with you. Their bookings from it need no payment."), t("New free times"), t("{tutor} added new free times. Book a lesson before they are taken."), t("Your intro video is live"), t("Our team approved your intro video. It now shows on your page."), t("About your intro video"), t("Our team could not approve your intro video. See the note and upload a new one."),
  t("Your lesson starts soon"), t("Your {subject} lesson with {tutor} starts at {when}."),
  t("Your child's lesson starts soon"), t("{name}'s {subject} lesson with {tutor} starts at {when}."),
  t("Your {subject} lesson with {student} starts at {when}."),
  t("The tutor answered your rating"), t("{tutor} answered your rating of the {subject} lesson on {when}."),
  t("{tutor} answered your rating of your child's {subject} lesson on {when}."),
  t("Please approve weekly tutor lessons"), t("{name} asked for {n} weekly {subject} lessons, starting {when}. Open Family to approve or decline them."),
  t("New weekly lesson request"), t("You have a new request for {n} weekly {subject} lessons, starting {when}. Open Lessons to accept or decline them."),
  t("You have a new request for {n} weekly {subject} lessons, starting {when}, approved by the student's guardian."),
  t("New rating"), t("You got {rating} out of 5 for the {subject} lesson on {when}."),
  t("Your weekly lessons were accepted"), t("{n} weekly {subject} lessons, starting {when}, were accepted."),
  t("{n} weekly {subject} lessons, starting {when}, were accepted. Pay for each lesson in Lessons to confirm it."),
  t("A tutor accepted your child's weekly lessons"),
  t("{n} weekly {subject} lessons, starting {when}, were accepted. Pay for each lesson in Family to confirm it."),
  t("Your request for {n} weekly {subject} lessons, starting {when}, was declined by the tutor."),
]

const ICONS = { lesson: BookOpen, payment: CreditCard, account: ShieldCheck, reminder: Flame, message: MessageCircle, homework: ClipboardCheck } as const

/** Fill a translated notice text: lesson times in the reader's own time zone and language. */
export function useNoticeText() {
  const { t, locale } = useI18n()
  return (text: string, params: Record<string, string>) => {
    const vars: Record<string, string> = { ...params }
    if (params.when) {
      const d = new Date(params.when)
      if (!Number.isNaN(d.getTime())) vars.when = new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeStyle: "short" }).format(d)
    }
    return t(text, vars)
  }
}

export function NoticesScreen() {
  const t = useT()
  const { locale } = useI18n()
  const fill = useNoticeText()
  const [items, setItems] = useState<Notice[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function load() {
    setError(null)
    try {
      const r = await api.notices()
      setItems(r.items)
      if (r.unread) {
        await api.readNotices()
        window.dispatchEvent(new Event("lisan:notices-read"))
      }
    } catch (e) {
      setError(e instanceof ApiError ? e.message : t("Could not load notices."))
    }
  }
  useEffect(() => { void load() }, []) // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="mx-auto max-w-3xl space-y-5">
      <header>
        <h1 className="flex items-center gap-2 text-3xl font-black text-[var(--navy)]"><Bell className="h-8 w-8 text-[var(--orange)]" /> {t("Notices")}</h1>
        <p className="mt-1 font-semibold text-[var(--text-secondary)]">{t("Lesson updates, payments and study reminders. Important ones are emailed too.")}</p>
      </header>
      {error && <ErrorState message={error} onRetry={() => void load()} />}
      {!items && !error && <LoadingState />}
      {items && items.length === 0 && <EmptyState title="No notices yet" text="Lesson updates, payments and study reminders show here." />}
      {items && items.length > 0 && (
        <ul className="space-y-3">
          {items.map((n) => {
            const Icon = ICONS[n.kind as keyof typeof ICONS] ?? Bell
            return (
              <li key={n.id}>
                <Card className={cn("flex gap-4", !n.read && "border-[var(--orange)]")}>
                  <span className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-[#FFF4E5] text-[var(--orange-text)]"><Icon className="h-5 w-5" aria-hidden /></span>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-baseline justify-between gap-2">
                      <h2 className="font-black text-[var(--navy)]">{fill(n.title, n.params)}{!n.read && <span className="ms-2 rounded-full bg-[var(--orange-text)] px-2 py-0.5 text-xs text-white">{t("New")}</span>}</h2>
                      <time dateTime={n.created_at} className="text-xs font-semibold text-[var(--text-muted)]">{new Intl.DateTimeFormat(locale, { dateStyle: "medium", timeStyle: "short" }).format(new Date(n.created_at))}</time>
                    </div>
                    <p className="mt-1 text-sm font-semibold text-[var(--text-secondary)]">{fill(n.body, n.params)}</p>
                    {n.note && <p className="mt-2 rounded-[var(--radius-md)] bg-[#F3F7FC] p-3 text-sm text-[var(--navy)]" dir="auto"><span className="font-bold">{t("Message:")}</span> {n.note}</p>}
                    {n.link && <Link href={`/${n.link}`} className="mt-3 inline-block text-sm font-black text-[var(--orange-text)] hover:underline">{t("Open")}</Link>}
                  </div>
                </Card>
              </li>
            )
          })}
        </ul>
      )}
    </div>
  )
}
