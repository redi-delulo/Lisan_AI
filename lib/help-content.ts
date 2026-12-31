/**
 * Student Help Center content, written in simple English for learners whose
 * first language is not English (master prompt rule 17).
 *
 * Kept as data. The Amharic and Arabic versions are in help-content-am.ts and help-content-ar.ts and must
 * have the same sections and blocks (checked by scripts/i18n-check.mjs). They still need a native-speaker review.
 */

export type HelpBlock =
  | { type: "p"; text: string }
  | { type: "list"; items: string[] }
  | { type: "steps"; items: string[] }
  | { type: "example"; label: string; text: string; dir?: "rtl" | "ltr" }
  | { type: "note"; tone: "info" | "warning" | "safety"; text: string }
  | { type: "qa"; items: Array<{ q: string; a: string }> }

export interface HelpSection {
  id: string
  title: string
  summary: string
  blocks: HelpBlock[]
}

export const HELP_SECTIONS: HelpSection[] = [
  {
    id: "start",
    title: "Getting started",
    summary: "Create your account and start practising in 3 minutes.",
    blocks: [
      {
        type: "steps",
        items: [
          "Tap Get Started and create your account. Use an email address you can open.",
          "Open the email from Lisan AI Tutor and tap the link to verify your account.",
          "Go to Chat (or AI Tutor on a computer).",
          "Choose the language you want to practise, the language for explanations, and your level.",
          "Write your first sentence and tap Send.",
        ],
      },
      { type: "p", text: "If you are under 18:" },
      {
        type: "list",
        items: [
          "Under 13: ask your parent or guardian to create your account from their Family page. You will sign in with a username they choose.",
          "13 to 17: you can create your account yourself, but you must give your parent or guardian's email. They get an email and must approve your account before you can use the AI tutor.",
          "Your parent or guardian can set limits (for example, how many AI messages per day and which hours) and can read your AI tutor conversations.",
        ],
      },
    ],
  },
  {
    id: "ai-tutor",
    title: "How to use the AI tutor",
    summary: "Write, read the feedback, try again.",
    blocks: [
      { type: "p", text: "The AI tutor is like a practice partner. You write a message. The tutor answers, corrects your mistakes and asks you a new question." },
      { type: "p", text: "When you make a mistake, you will see a feedback box:" },
      {
        type: "list",
        items: [
          "Correction — the right way to write your sentence.",
          "Explanation — why it was wrong, in simple words.",
          "Tip 💡 — one idea to help you remember.",
          "👉 Question — the tutor's next question for you. Answer it to keep practising.",
        ],
      },
      { type: "p", text: "Good things to write:" },
      { type: "example", label: "Practise a sentence", text: "I go to school every days." },
      { type: "example", label: "Ask about grammar", text: "When do I use \"a\" and when do I use \"an\"?" },
      { type: "example", label: "Learn new words", text: "Teach me 5 words about the market." },
      { type: "example", label: "Role-play", text: "Let's pretend I am buying a ticket at the bus station." },
      { type: "example", label: "Arabic practice", text: "كيف أقول \"Good morning\" بالعربية؟", dir: "rtl" },
      { type: "note", tone: "info", text: "Tip: choose \"Explain to me in Amharic\" when you start a new conversation if explanations in English are hard to follow." },
      { type: "p", text: "Tap 🔊 Listen to correction to hear the correct sentence. This uses your phone or computer's own voice. Some devices have no Amharic voice yet." },
      { type: "p", text: "More practice: open Learn → Vocabulary builder for 5 new words with examples, or Learn → Grammar quiz for quick questions that are checked straight away." },
    ],
  },
  {
    id: "learn-well",
    title: "How to learn well",
    summary: "Small practice every day works best.",
    blocks: [
      {
        type: "list",
        items: [
          "Practise a little every day. 15 minutes every day is better than 2 hours once a week.",
          "Write full sentences, not single words.",
          "After a correction, write the sentence again yourself, without copying.",
          "Read the corrected sentence out loud.",
          "Ask \"why?\" when you do not understand.",
          "Keep a notebook of new words and your common mistakes.",
          "Take breaks. Rest your eyes and move your body.",
        ],
      },
    ],
  },
  {
    id: "ai-mistakes",
    title: "The AI can make mistakes",
    summary: "Always think, and check important things.",
    blocks: [
      { type: "p", text: "The AI tutor is a computer program. It is helpful, but it is not always right." },
      {
        type: "list",
        items: [
          "If an answer looks wrong, ask the tutor again or check with your teacher.",
          "For school exams, always follow your teacher and your textbook.",
          "The tutor is told to say \"I am not sure\" when it does not know. It must not make up translations or sources.",
          "Siltigna: the tutor only uses Siltigna words that native-speaker reviewers have checked, and shows you where each word comes from. If a word is not checked yet, it will say it does not know.",
        ],
      },
      { type: "note", tone: "warning", text: "The AI tutor is for learning languages and school subjects. It cannot give medical, legal or money advice." },
    ],
  },
  {
    id: "safety",
    title: "Stay safe and private",
    summary: "Never share personal information in the chat.",
    blocks: [
      { type: "note", tone: "safety", text: "Do not write private information in the chat. Your messages are sent to an AI company's computers to create the answers, and they may be checked by people to keep the service safe." },
      { type: "p", text: "Never write:" },
      {
        type: "list",
        items: [
          "Your home address or your phone number",
          "Your password or any secret code",
          "Your full name together with your school name",
          "Photos or information about your family or friends",
          "Bank, mobile money or payment details",
        ],
      },
      { type: "p", text: "If something in the app makes you feel upset, scared or uncomfortable, stop and tell a parent, guardian or teacher you trust." },
      { type: "p", text: "Lisan AI Tutor staff will never ask for your password." },
    ],
  },
  {
    id: "honesty",
    title: "Use AI honestly",
    summary: "Use the tutor to learn, not to cheat.",
    blocks: [
      {
        type: "list",
        items: [
          "Do your homework yourself. Use the tutor to understand, not to copy answers.",
          "Never use the AI during a test or exam unless your teacher allows it.",
          "If you use ideas from the AI in schoolwork, tell your teacher.",
        ],
      },
      { type: "p", text: "There is a limit on how many messages you can send each minute and each day. This keeps the service fair and free for everyone. If you reach the limit, wait a little or come back tomorrow." },
    ],
  },
  {
    id: "account",
    title: "Your account",
    summary: "Keep your password safe.",
    blocks: [
      {
        type: "list",
        items: [
          "Use a password with at least 10 letters and numbers. Do not use the same password as other apps.",
          "Do not share your password, even with friends.",
          "On a shared phone or computer, tap Sign out when you finish (Profile → Sign out).",
          "Forgot your password? On the Sign In page, tap Forgot password? and we will email you a link.",
          "You can change your name, languages and level on your Profile page.",
          "Your AI tutor conversations are saved so you can continue later. Only you can see them.",
        ],
      },
    ],
  },
  {
    id: "coming",
    title: "What is ready and what is coming",
    summary: "Some parts of the app are still being built.",
    blocks: [
      { type: "p", text: "Ready now: AI tutor for English, Arabic and Amharic practice (explanations in English, Amharic or Arabic), speaking with the microphone, read-aloud, vocabulary builder, grammar quiz, listening practice (your device reads a short story aloud, then you answer questions), the Siltigna page (sounds and spelling guide; checked words and proverbs as they are licensed), and Ethio School (Grades 1–12): textbooks, lessons and \"Ask the AI\" for each chapter, chapter practice, timed exam practice, lessons with verified human tutors, progress reports, memberships, and parent accounts with parental controls. Books and words appear as soon as they are licensed and checked." },
      { type: "p", text: "In Ethio School, the AI shows what comes from your textbook (with the page number) separately from its own explanation. Always check with your teacher if something is unclear." },
      { type: "p", text: "Lisan also runs competitions in maths, science, English and coding (Learn → Competitions): register, take it once while it is open, and see ranked results after it ends. Children are never shown by name on results. Anything not ready yet is marked \"Coming soon\"." },
    ],
  },
  {
    id: "faq",
    title: "Questions and answers",
    summary: "Quick answers to common questions.",
    blocks: [
      {
        type: "qa",
        items: [
          { q: "Is Lisan AI Tutor free?", a: "Yes. You can practise with the AI tutor for free, with a daily limit. The Standard, Premium and Platinum plans give you more AI time each day (see Pricing). Ethio School, exam practice and the Siltigna dictionary are free for everyone." },
          { q: "Can I use Lisan in Amharic or Arabic?", a: "Yes. Tap the globe button at the top of the page and choose English, አማርኛ or العربية. A few pages are still being translated and show English for now." },
          { q: "I did not get the verification email.", a: "Check your spam or junk folder. On the Verify email page, tap Send a new link." },
          { q: "The tutor says it is \"not available right now\".", a: "The AI service is busy or not set up. Your message is not lost — it stays in the box. Wait a few minutes and tap Send again." },
          { q: "Can the tutor speak or listen?", a: "Yes. It can read corrections and words aloud (tap 🔊 Listen), and you can tap the microphone to speak instead of typing in English, Arabic or Amharic. Your words appear in the box so you can check them before sending. Your browser's speech service turns your voice into text; Lisan never receives the audio." },
          { q: "Can I write in Amharic or Arabic?", a: "Yes. You can write in English, Arabic or Amharic." },
          { q: "How do I book a human tutor?", a: "Open Find Tutors, choose a tutor, pick a lesson length and a free time, and send a request. Every tutor's identity is checked by our team. If you are under 18, only tutors with a background check are shown, and your parent or guardian approves the request first. After the tutor accepts, you pay securely with Chapa (Telebirr, bank or card) — for children, the parent pays. The lesson then happens in Lisan's own video room: from 10 minutes before the start, open Lessons (in the app: Profile → My lessons) and press Join video lesson." },
          { q: "How do video lessons work?", a: "Only the tutor, the student and the student's parent or guardian can join, and only from 10 minutes before the start until 10 minutes after the end. Press Join video lesson, choose whether your camera and microphone start on, and join. Lessons are never recorded. On slow internet, join with the camera off: the lesson works well with sound only. In the app you can switch to another app during a lesson: the sound keeps going (on Android a \"Lesson in progress\" notification shows)." },
          { q: "What can I do in a video lesson?", a: "Talk and see each other, write in the chat, and draw or write together on the Whiteboard (only the tutor can clear it). On a computer, the tutor and the student can press Share screen to show a page, a document or a whole screen; in the Android app you can share your phone's screen too. Chat messages and the whiteboard are not saved: they are gone when the lesson ends." },
          { q: "Can I book the same tutor every week?", a: "Yes. When you request a lesson, choose \"Every week for…\" (2 to 8 weeks). Each week is at the same day and time. The tutor (and for children, the parent first) can answer all the lessons at once. You pay for each lesson on its own after the tutor accepts it, and you can cancel any single lesson; the usual 24-hour refund rule applies to each one." },
          { q: "What is a lesson package?", a: "Some tutors offer 5 or 10 lessons at a discount. You pay once with Chapa, then book each lesson from the tutor's page by choosing \"From my package\": no more payments. A lesson cancelled at least 24 hours before goes back into the package. You can ask for a refund of the lessons you haven't booked at any time (Lessons → Refund unused lessons). Parents can buy a package for their child; the child then books from it, and the parent still approves each lesson." },
          { q: "Can I save tutors I like?", a: "Yes. Open a tutor and press Save. Find them again under Find Tutors → Saved tutors. When a saved tutor adds new free times, we send you one notice." },
          { q: "What are group lessons?", a: "A tutor teaches 2 to 6 students at the same time, for a lower price each. Find them under Find Tutors → Group lessons, or on a tutor's page. Join a seat, then pay in Lessons to keep it. Everyone meets in one video room and sees each other by first name only. Children's groups are only for students under 18, and a parent approves each seat and pays; adults' groups are only for adults. If the tutor cancels, everyone who paid gets a full refund." },
          { q: "Can I message a tutor before booking?", a: "Yes. Open the tutor's page and press Message. Answers arrive in Messages and as a notice. Links, phone numbers and email addresses can't be sent: book and pay only through Lisan. Students under 18 can't message tutors; a parent can write about a child instead. You can close a conversation or report it to our team." },
          { q: "How do I add lessons to my calendar?", a: "Open Lessons → Add lessons to your calendar and press Get my calendar link. Add it to Google Calendar, Apple Calendar or your phone; Outlook and others use the copied link. Confirmed lessons then appear and update by themselves every few hours. Keep the link private, and make a new one if someone else gets it. You can also add one lesson at a time with Add to my calendar." },
          { q: "How do discount codes work?", a: "If you have a code, press Have a discount code? next to Pay and type it. The new price shows before you go to Chapa. Each person can use a code once. Some codes are for lessons and packages, others for plans." },
          { q: "How do I invite a friend?", a: "Open Profile → Invite friends and share your link (adults only). When your friend signs up with it and has their first paid lesson, you both get a 10% code for a lesson or package, valid for 90 days. Only you can use your code; type it next to Pay." },
          { q: "Where are my lesson files?", a: "Worksheets and notes your tutor shares appear on the lesson in Lessons (for a child, in Family), from when the lesson is confirmed until 30 days after it. Tap a file to download it. Tutors can share PDF, Word, JPG or PNG files up to 10 MB, or a photo of a worksheet from the app." },
          { q: "Can a tutor add free times for just one day?", a: "Yes. On the Teach page (or in the app: Teaching → Time off), tutors add extra free times on a single day, on top of their weekly hours. Students see them with the other open times and book them the same way." },
          { q: "How does homework from a tutor work?", a: "After a confirmed lesson your tutor can set homework with a due date. It appears on the lesson in Lessons. Write your answer and, if you like, add a file or a photo, then tap Hand in. You can change it until the tutor marks it. Parents see their child's homework and marks in Family." },
          { q: "Can I move a lesson to another time?", a: "Yes, until the free cancellation time (24 hours before the lesson). Tap Move to another time on the lesson and choose one of the tutor's free times; the tutor accepts or keeps the old time. Tutors can ask too. A lesson can be moved twice, and the payment stays with it." },
          { q: "What if my tutor doesn't come?", a: "For a video lesson in Lisan, if the tutor never joins, tap The tutor didn't come on the lesson from 15 minutes after the start. The lesson is cancelled and you get your money back in full (a package lesson goes back into the package)." },
          { q: "How does the study plan work?", a: "Open Exams → My study plan, enter your exam date, subjects, time a day and study days. Each day Lisan picks practice from your own results: weak chapters first, then new ones, then reviews, and a mock exam each week near the exam. Turn on the reminder to be told each study day." },
          { q: "I'm a tutor and a student said I didn't come. What can I do?", a: "If you were in the lesson, open it in Lessons and tap I did come: dispute within 72 hours. Say what happened. The refund waits while our team checks the video-room records, then decides; both of you are told the reason." },
          { q: "A group lesson is full. Can I still get a seat?", a: "Yes: tap Join the waiting list. If someone cancels, the first person in line gets the seat automatically and we tell them; pay in Lessons (or the parent in Family) before the lesson to keep it. You can leave the list at any time." },
          { q: "How do gift lessons work?", a: "On Profile → Gifts, choose an amount, add the person's name (and email, if you want us to send the code) and pay with Chapa. They enter the code on their Profile; it then pays for lessons and packages with any tutor for a year. If they cancel in time, the gift money goes back onto the gift." },
          { q: "What do the badges on a tutor's page mean?", a: "They show only what our team checked, or what Lisan's own records show: ID checked, background checked (needed to teach under-18s), qualification checked (with what it is, such as a degree), and 50 or more lessons taught on Lisan. Years of teaching are what the tutor says; we show them as such." },
          { q: "Do some tutors give new students a lower price?", a: "Some do. A tutor can give new students a discount on their first lesson, or a 30-minute trial lesson at a low price or free. You see it on the tutor's card and page, and the lower price is already in your first booking. It is only for your first lesson with that tutor, not for packages or group lessons." },
          { q: "Can I keep my own notes on a lesson?", a: "Yes. On each lesson in Lessons, tap Add a private note. Only you can see it, not the tutor. A parent can keep their own note on a child's lesson. To remove a note, empty it and save." },
          { q: "How do I get a certificate?", a: "Pass a mock exam, or keep learning for 30, 100 or 365 days in a row. Your certificates are on Profile → Certificates; open one to print it or save it as a PDF. Each has a code: anyone can check it at the Check a certificate page, which shows only your first name." },
          { q: "How does Word review work?", a: "Save words with “Save for review” (in Learn → Vocabulary builder or the Siltigna dictionary), or add your own in Learn → Word review → My words. Each word comes back just before you would forget it. After you see the answer, tap Again, Hard, Good or Easy: the better you know it, the longer it waits (1 day, then 3, then longer)." },
          { q: "My internet is slow or expensive. Can Lisan use less data?", a: "Yes. Turn on Data saver in Profile. Video lessons then start with your camera off and show other people's cameras in low quality (a shared screen stays sharp), and videos download only when you press play. Profile also shows about how much this browser downloaded from Lisan this month. If your browser asks to save data, it is on until you choose." },
          { q: "What is a monthly tutor report?", a: "Once a month your tutor writes a short note about your progress and what to work on next, for each month you had finished lessons. You get a notice and read it in Lessons. For students under 18, the parent reads it in Family. Tutors write it on the Teach page (in the app: Teaching → Monthly reports)." },
          { q: "How do weekly goals and the streak freeze work?", a: "Open Profile → My progress and choose a weekly goal: days of learning, words reviewed, or exercises done. The week runs Monday to Sunday in your time zone, and the card shows how far you are. A parent can set a child's goal in Family → the child → Weekly report. Once a month, if you missed yesterday, you can use a streak freeze so your streak keeps going. The covered day does not count as a learning day." },
          { q: "How do I make Lisan easier to see and read?", a: "Open Profile → Reading. Turn on High contrast for darker text and borders, Easy reading for more space between lines, words and letters, or Less motion to stop moving effects. In the app, open Profile → Easier to see and read. Your choice is saved and applies on all your devices." },
          { q: "What is the class board?", a: "A teacher can turn on a weekly board for a class (it is off by default). It shows only first names and this week's points: 10 for each day of learning, 5 for each exercise, and 1 for each word reviewed. Students can take their name off the board in Classes. For students under 18, only the parent or guardian can put the name back, in Family → This week." },
          { q: "What is the placement test?", a: "A short test that suggests which grade to start a subject at. Open School → “Not sure which grade? Placement test”, choose the subject and the grade you are in now, and answer up to 12 checked questions. It moves up a grade when you get both questions right and down when you don't. Nobody else sees it, and it is only a suggestion: your teacher knows you best." },
          { q: "Can I practise without internet?", a: "Yes, in the app. In a chapter, tap “Save a practice set for offline”. Later, open School → Offline practice and answer without internet. When you are online, tap “Send my answers”: they are marked and you see the results. If you are still offline, your answers are kept and sent automatically when the internet is back. Answering counts as a learning day for your streak." },
          { q: "What are class notes?", a: "Short notes your teacher posts to the whole class, like “Bring your ruler tomorrow.” You see them in Classes and get a notice. For students under 18, the parent or guardian gets a notice too and sees the notes in My Family. Notes can't contain links, phone numbers or email addresses." },
          { q: "How do quiz duels work?", a: "If your teacher turns on duels for a class, you can challenge a classmate in Classes. You both answer the same 5 checked questions from the class's subject, each in your own time, within 48 hours. More right answers wins; if it's a tie, the faster one wins. After you both finish you see the right answers. Only first names are shown and there is no chat. The person challenged can say no." },
          { q: "How do I rate a tutor?", a: "After a lesson is marked completed, open it in Lessons and choose 1 to 5 stars, with a short comment if you like. You can rate a lesson for 30 days. For students under 18, the parent or guardian rates the lesson in Family → the child → Tutor lessons, and no child's name is ever shown on the tutor's page. The tutor can answer each rating once, under it." },
          { q: "Will I get a reminder before a lesson?", a: "Yes. About an hour before each confirmed lesson, the tutor and the student get a reminder in Lisan, by email and on their phone (if notifications are on). For students under 18, the parent or guardian gets it. Lessons that are not paid yet get no reminder." },
          { q: "Can I get my money back?", a: "Yes, in full if you cancel at least 24 hours before the lesson, or if the tutor cancels. If you cancel later, the tutor keeps the lesson fee. Refunds are sent by our finance team and you get an email with the reference." },
          { q: "How do tutors get paid?", a: "Tutors earn 75% of each paid lesson; Lisan keeps 25% for the platform and payment costs. After a lesson is marked completed, the tutor can request a payout to a bank account or Telebirr." },
          { q: "How do I stay safe with a tutor?", a: "Keep all lessons and messages on Lisan: book, pay and meet in Lisan's video room. Don't share your phone number, home address or social media, and never pay a tutor directly. In lessons with students under 18, links, phone numbers and email addresses can't be sent in the chat or on the whiteboard, and a parent or guardian can join at any time. If something feels wrong, leave the lesson, tell a parent, guardian or teacher, and contact Lisan support." },
          { q: "How do I download or delete my data?", a: "Open Profile → Your data. \"Download my data\" gives you a file with everything we keep about you. \"Delete my account\" removes your sign-in, name, chats, practice and results for good (payment records are kept without your name). Parents can delete a child's account in Family → child → Account. In the app: Profile → Delete my account." },
          { q: "How do quizzes and mock exams work?", a: "Open School → Exam practice. Teachers write every question and another teacher checks it before you see it. If an exam has a timer, it keeps running even if you close the page, and your answers save as you go. After you submit you see your score, the correct answers and short explanations. Chapter practice gives you up to 5 checked questions from one chapter." },
          { q: "Who can see my exam results?", a: "You, and a parent or guardian linked to your account. Teachers who write questions do not see your personal results." },
          { q: "Can I change the Amharic or Arabic font, or make text bigger?", a: "Yes. Open Profile → Reading. Choose an Amharic font (Noto Sans, Noto Serif, Abyssinica SIL or Menbere), an Arabic font (modern or traditional naskh) and the text size." },
          { q: "Who can see my conversations?", a: "You can. If you are under 18, your linked parent or guardian can also read them. Lisan staff do not read them. To create answers, your messages are sent to the AI service we use, so never write private information." },
          { q: "Why does the tutor say my parent turned it off, or that it is closed now?", a: "Your parent or guardian has set limits for your account, for example a daily message limit or learning hours. Talk to them if you think the limits should change." },
          { q: "I am a parent. How do I add my child?", a: "Create a Parent account, verify your email, then open Profile → My Family → Add a child. You choose your child's username and password." },
          { q: "What is 2-step verification?", a: "An extra lock for your account: after your password, you also type a code from an app on your phone. Parents should turn it on in Profile. Staff accounts must use it." },
        ],
      },
    ],
  },
]
