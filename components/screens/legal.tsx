"use client"

/**
 * Privacy policy and terms of use. DRAFTS written from what the software actually does.
 * They must be reviewed by a qualified lawyer (Ethiopian law and the app stores' rules) before launch.
 * Replace the [bracketed] placeholders, then remove the draft notice (LEGAL_REVIEWED below).
 */
import Link from "next/link"
import { ReactNode } from "react"

import { Card } from "@/components/shell"

const LEGAL_REVIEWED = false
const COMPANY = "MeliQ Tech"
const CONTACT = "support@meliqtech.com"
const UPDATED = "29 December 2026"

function Page({ title, children }: { title: string; children: ReactNode }) {
  return (
    <Card className="mx-auto max-w-3xl space-y-4">
      {!LEGAL_REVIEWED && (
        <p className="rounded-xl bg-[var(--warning-bg)] p-3 text-sm font-bold text-[var(--orange-text)]">
          Draft — this text has not yet been reviewed by a lawyer. It describes how Lisan actually works today.
        </p>
      )}
      <h1 className="text-3xl font-black text-[var(--navy)]">{title}</h1>
      <p className="text-sm font-semibold text-[var(--text-secondary)]">Last updated: {UPDATED}</p>
      <div className="space-y-4 text-[15px] font-medium leading-7 text-[var(--navy)] [&_h2]:mt-6 [&_h2]:text-xl [&_h2]:font-black [&_li]:ml-5 [&_li]:list-disc">{children}</div>
    </Card>
  )
}

export function PrivacyScreen() {
  return (
    <Page title="Privacy policy">
      <p>Lisan AI Tutor (“Lisan”, “we”) is run by {COMPANY}. This page explains what we collect, why, who we share it with, and the choices you have. We wrote it in simple words on purpose.</p>

      <h2>What we collect</h2>
      <ul>
        <li><strong>Account:</strong> name, email (or a username for children created by a parent), date of birth, role (student, parent, tutor), language and display settings, and an optional profile photo (stored as a small square copy with hidden details such as location removed; seen only by you, a linked parent and our support team). Passwords are stored only as a secure one-way hash.</li>
        <li><strong>Learning:</strong> your messages to the AI tutor and its answers, practice sets, questions you ask about textbook chapters, quiz and exam answers and scores.</li>
        <li><strong>Family:</strong> links between parents and children, and the limits a parent sets.</li>
        <li><strong>Tutors:</strong> profile, availability, days off (with an optional note only the tutor sees), an optional intro video (shown publicly on the tutor’s page only after our team approves it), and identity, qualification and police-clearance documents (seen only by our verification team).</li>
        <li><strong>Lessons and payments:</strong> lesson requests, times, notes, reviews, and the tutor’s report after a lesson (what was covered, homework, how it went), which the student and their parent or guardian see; ratings of lessons (on the tutor’s page with an adult student’s first name only; for a child’s lesson the parent rates it and no name is shown; the tutor may answer a rating once); lesson packages (how many lessons are left) and the tutors you saved; payment amounts and status. Card, bank and Telebirr details are entered on Chapa’s page — we never see or store them. Tutors’ payout account numbers are stored encrypted.</li>
        <li><strong>Messages with tutors:</strong> what you and a tutor write to each other on Lisan, and whether a conversation was closed or reported. Our team reads a conversation only when one side reports it, and each read is recorded. Children can’t send messages; a parent can write about their child.</li>
        <li><strong>Group lessons and calendar:</strong> the group lessons tutors offer and who took a seat (other students in the group see your first name only). If you turn on the calendar link, we keep a one-way code of it so your calendar app can read your confirmed lesson times and subjects; anyone with the link can read them too, so keep it private and turn it off or make a new one at any time.</li>
        <li><strong>Discount codes and invites:</strong> which code you used on a payment and how much it took off; your invite code, who signed up with it and whether they had a paid lesson (to give the reward codes).</li>
        <li><strong>Gifts:</strong> for a gift you buy, the amount, the receiver's name, their email if you give it (only to send them the code) and your message; for a gift you claim, what it paid for. If you delete your account, the receiver's email and the message are removed.</li>
        <li><strong>Waiting lists and disputes:</strong> which full group lessons you wait for; for a missed-lesson dispute, what the student and the tutor wrote and the video-room records (who was let in and when), seen by our finance staff.</li>
        <li><strong>Word review cards and monthly reports:</strong> the words you save for review and how well you knew them (only you see them); the monthly progress reports tutors write about you (you, a linked parent and that tutor see them). Data saver is a setting on your account; the download counter is kept only in your own browser or app.</li>
        <li><strong>Weekly goals, reading settings and the class board:</strong> your weekly goal (a parent can set a child's), the days you used a streak freeze, and your high contrast, easy reading and less motion settings. If your teacher turns on a class board, your first name and this week's points are shown to your classmates and teacher; you can take your name off at any time (for students under 18, only a parent or guardian can put it back).</li>
        <li><strong>Placement tests, class notes and quiz duels:</strong> the answers you give in a placement test and the grade it suggests (only you see them); notes your teacher posts to your class (your classmates and, for students under 18, their parents see them); and, in quiz duels your teacher turned on, your first name, score and time, shown to the classmate you played.</li>
        <li><strong>Lesson notes and certificates:</strong> a private note you keep on a lesson (only you see it; a parent's note on a child's lesson only that parent sees; tutors never see notes); and the certificates you earn, with your name as printed (a child's first name only) and a code. Anyone who has the code can check the certificate on Lisan and sees only the first name, what it was for and the date. If you delete your account, your notes and certificates are removed and the codes no longer check.</li>
        <li><strong>Tutor badges:</strong> for tutors, a qualification you upload is checked by our team and, once accepted, its title (not the file) is shown on your public page as a badge, with the years of teaching you give.</li>
        <li><strong>Homework from tutors:</strong> the homework a tutor sets, your answer and any file you add, and the tutor's mark and comment. Only you, your parent or guardian and the tutor see them.</li>
        <li><strong>Study plan:</strong> your exam name and date, subjects, time a day and study days. Your tasks are worked out from your practice results and are not stored.</li>
        <li><strong>Lesson files:</strong> worksheets and notes a tutor shares with a lesson. Only the student, their parent or guardian and the tutor (in a group lesson, everyone with a seat) can download them, until 30 days after the lesson.</li>
        <li><strong>Video lessons:</strong> who joined a lesson’s video room and when. Lessons are not recorded: we never store the sound, video, chat messages or anything said.</li>
        <li><strong>Safety and security:</strong> reports you send, and a security log of important actions (for example sign-ins) with the IP address.</li>
      </ul>

      <h2>Why we use it</h2>
      <ul>
        <li>To run the service: sign you in, give AI feedback, show textbooks, mark quizzes, arrange and pay for lessons.</li>
        <li>To keep children safe: parental approval, limits, background checks for tutors of under-18s, and moderation of reports.</li>
        <li>To prevent abuse and fraud, and to meet legal and accounting duties.</li>
        <li>To send emails you need (verification, lesson updates and reminders about an hour before a lesson, receipts) and, for parents, a weekly learning summary you can turn off.</li>
      </ul>
      <p>We do not sell your data, show advertising, or use advertising or analytics trackers.</p>

      <h2>Who we share it with</h2>
      <ul>
        <li><strong>AI providers</strong> (such as Google Gemini, Groq, OpenRouter or OpenAI, depending on what our administrators turn on) receive the text of your AI conversation to write the answer. We only send children’s conversations to providers whose terms allow use by young people.</li>
        <li><strong>Chapa</strong> processes payments. <strong>Resend</strong> sends our emails. <strong>Railway</strong> hosts our servers and database.</li>
        <li><strong>Tutors</strong> see a student’s first name, the lesson note and (for under-18s) that the student is a child. Parents see their linked children’s activity and results.</li>
        <li><strong>Class teachers</strong> see the names of students in their class and their results on that class’s homework. If the student (adults, when joining) or their parent or guardian (children, when allowing the class) agrees, the teacher also sees how many days the student studied and their practice in that class’s subject. Teachers never see what a student asked the AI, or anything from other classes.</li>
        <li><strong>Video lessons</strong> run on our own call server (MeliQ Tech, hosted on Oracle Cloud); if it is down, on LiveKit Cloud as a backup. Sound and video pass through the server live, protected in transit, and are not recorded. Only the tutor, the student and the student’s parent or guardian can join (in a group lesson: the tutor, the students with a seat and their parents), and only during the lesson time.</li>
        <li><strong>Phone notifications</strong> (only if you turn them on): Google Firebase receives a code for your phone and the notice title (for example “Lesson update”), never names or details.</li>
        <li><strong>Speaking and listening.</strong> When you tap the microphone, your browser or phone turns your voice into text using its own speech service (for example Google or Apple), under that company’s privacy terms. Lisan receives only the words, never the audio. Read-aloud uses your device’s own voices.</li>
        <li>Authorities, only when the law requires it.</li>
      </ul>

      <h2>Children</h2>
      <p>Children under 13 can only use Lisan through an account created by a parent or guardian. Students aged 13–17 need a parent or guardian to agree before using the AI tutor. For now the AI tutor, AI practice and “Ask AI” on textbook chapters are for adults only, because the AI service we use does not allow them for people under 18. Everything else, such as textbooks, exam practice and lessons with tutors, works for every age. Parents can see their child’s learning, set limits, approve tutor lessons, download data and delete the child’s account.</p>

      <h2>How long we keep it</h2>
      <p>We keep your data while your account is open. When you delete your account we remove your sign-in, name, chats, practice, results, tutor documents and settings straight away. We keep payment and payout records (without your name) for as long as accounting law requires, and security logs for a limited time.</p>

      <h2>Your choices</h2>
      <ul>
        <li><strong>Download your data</strong> and <strong>delete your account</strong> at any time: Profile → Your data (website) or Profile in the app.</li>
        <li>Correct your details on your Profile page.</li>
        <li>Turn off the weekly report email on your Profile page.</li>
        <li>Ask us anything about your data: {CONTACT}.</li>
      </ul>

      <h2>Security</h2>
      <p>We use encrypted connections, hashed passwords, 2-step verification for staff, encryption for sensitive secrets, and a security log. No system is perfect; if something goes wrong we will tell affected people as the law requires.</p>

      <h2>Changes</h2>
      <p>If we change this policy in an important way, we will tell you in the app or by email before the change applies.</p>
      <p>See also our <Link href="/terms" className="underline">terms of use</Link>.</p>
    </Page>
  )
}

export function TermsScreen() {
  return (
    <Page title="Terms of use">
      <p>These terms are an agreement between you and {COMPANY} for using Lisan AI Tutor on the web and in our apps.</p>

      <h2>Accounts</h2>
      <ul>
        <li>Give true information. Keep your password private; you are responsible for activity on your account.</li>
        <li>Under 13: a parent or guardian must create and manage the account. 13–17: a parent or guardian must agree. Parents and guardians are responsible for their children’s use.</li>
      </ul>

      <h2>The AI tutor</h2>
      <p>AI answers can be wrong. Textbook facts are shown separately from the AI’s own explanation; check important things with a teacher. Do not use Lisan for anything harmful, and do not share other people’s private information in chats. Daily AI limits depend on your plan.</p>

      <h2>Plans and payments</h2>
      <ul>
        <li>Paid plans last the number of days shown and do not renew automatically. Prices are in Ethiopian Birr and shown before you pay.</li>
        <li>Lessons are paid after the tutor accepts. Full refund if you cancel at least 24 hours before the lesson or if the tutor cancels; later cancellations are not refunded.</li>
        <li>Tutors receive 75% of the lesson price; Lisan keeps 25% for running the platform and payment costs.</li>
        <li>Group lessons are paid per seat, with the same refund rules. If the tutor cancels a group lesson, everyone who paid gets a full refund. Children’s groups are only for students under 18 and adults’ groups only for adults.</li>
        <li>Cancelling and moving lessons: you can cancel a paid lesson for a full refund until 24 hours before it starts; after that it isn't refunded. Until then a lesson can also be moved to another time (twice at most) if the other side agrees; the payment stays with it.</li>
        <li>Gifts: a gift lasts a year from payment and pays for lessons and packages only; it has no cash value and can't be swapped for money. If a lesson paid by a gift is refunded, the money goes back onto the gift. Ask support about an unused gift.</li>
        <li>Tutor promotions: a tutor can offer new students a discount on their first lesson or a 30-minute trial lesson. It is for a student's first lesson with that tutor only, and the tutor pays for it (their share comes from the lower price).</li>
        <li>Certificates show results on Lisan. They are not school or government qualifications. We may take back a certificate if a result turns out not to be real.</li>
        <li>A tutor can dispute a missed-lesson report within 72 hours; our finance staff decide from the video-room records, and the refund waits until then.</li>
        <li>If a tutor never joins a video lesson in Lisan, the student or parent can say so from 15 minutes after the start, and the lesson is refunded in full. Saying this when it isn't true is misuse of Lisan.</li>
        <li>Invite rewards: when a friend you invited has their first paid lesson, you both get a personal 10% lesson code, valid for 90 days. Codes have no cash value. We may stop rewards that are abused (for example fake accounts).</li>
        <li>Discount codes can be used once per person. For lessons, Lisan pays the discount from its share, so the tutor’s share does not change.</li>
        <li>Lesson packages are paid in advance. Lessons not booked yet can be refunded at any time; a lesson cancelled at least 24 hours before goes back into the package, a later cancellation uses it up.</li>
      </ul>

      <h2>Tutors</h2>
      <ul>
        <li>Video lessons may not be recorded, filmed or screenshotted by anyone without the agreement of everyone in the lesson (for a child, the parent or guardian). A parent or guardian may join their child’s lessons at any time.</li>
        <li>Tutors may not share or ask for phone numbers, emails, social media or links with students under 18; in their lessons the chat does not send them. Arrange everything through Lisan.</li>
        <li>Tutors must be 18+, pass identity checks, and — to teach under-18s — provide a police clearance. Tutors are independent and responsible for their lessons.</li>
        <li>Messages to tutors can’t contain links, phone numbers or email addresses. Tutors answer messages but can’t start a conversation.</li>
        <li>Keep all communication and payment on Lisan. Do not ask students for phone numbers, social media or payment outside Lisan. Breaking this can lead to suspension.</li>
      </ul>

      <h2>Content</h2>
      <p>Textbooks and dictionary data are shown only with the owner’s permission. Do not copy or redistribute them beyond what their licence allows. You keep rights to what you write; you allow us to use it to provide the service.</p>

      <h2>Safety and moderation</h2>
      <p>Report anything unsafe with the Report buttons. We may hide content, suspend accounts or cancel lessons to protect users, especially children.</p>

      <h2>Ending your account</h2>
      <p>You can delete your account at any time (Profile → Your data). We may suspend accounts that break these terms.</p>

      <h2>Liability and law</h2>
      <p>[To be completed by a lawyer: limitation of liability, governing law (Ethiopia), dispute resolution, consumer rights.]</p>

      <h2>Contact</h2>
      <p>{CONTACT}. See also our <Link href="/privacy" className="underline">privacy policy</Link>.</p>
    </Page>
  )
}
