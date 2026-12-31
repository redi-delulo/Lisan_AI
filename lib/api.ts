/**
 * Small typed client for the Lisan backend (/api/v1, proxied by Next.js).
 *
 * - Session: HTTP-only cookie set by the backend (never readable here).
 * - CSRF: the backend also sets a readable `lisan_csrf` cookie; every
 *   state-changing request echoes it in the X-CSRF-Token header.
 */

export type LanguageCode = "en" | "ar" | "am" | "sil"
export type Level = "beginner" | "intermediate" | "advanced"

export interface Profile {
  full_name: string
  preferred_language: string
  learning_language: string | null
  proficiency_level: string | null
  country: string | null
  time_zone: string
  photo_url?: string | null
  ethiopic_font: EthiopicFont
  arabic_font: ArabicFont
  text_size: TextSize
  high_contrast?: boolean
  easy_reading?: boolean
  reduce_motion?: boolean
  weekly_report_email?: boolean
  study_reminder?: boolean
  study_reminder_hour?: number
  study_reminder_email?: boolean
  data_saver?: boolean | null
}

export type GoalKind = "days" | "words" | "exercises"
export type WeeklyGoal = { kind: GoalKind | null; target: number; progress: number; reached: boolean; week_start: string; days_left: number; set_by_parent: boolean; freeze_available: boolean; freeze_used_this_month: boolean; current_streak: number }
export type ClassBoard = { on: boolean; week_start?: string; rows: Array<{ place: number; name: string; me: boolean; points: number; days: number; exercises: number; words: number }>; my_place?: number | null }
export type PlacementTest = { id: string; subject_id: string; subject: string; status: "in_progress" | "done"; answered: number; max_questions: number; start_grade: number; started_at: string; question: AttemptQuestion | null; result_grade?: number; finished_at?: string | null; grades?: Array<{ grade: number; passed: boolean }> }
export type ClassNote = { id: string; text: string; author: string; created_at: string }
export type DuelCard = { id: string; class_id: string; class_name: string; status: "open" | "done" | "declined" | "expired"; i_challenged: boolean; other: string; questions: number; expires_at: string; created_at: string; my_state: "not_started" | "playing" | "done"; other_done: boolean; my_score: number | null; other_score?: number | null; my_seconds?: number | null; other_seconds?: number | null; result?: "win" | "loss" | "tie" | null; review?: AttemptQuestion[] }
export type ReviewCard = { id: string; language: string; source: "vocabulary" | "siltigna" | "own"; front: string; back: string; example: string; due_at: string; interval_days: number; reps: number; lapses: number; learned: boolean; has_audio: boolean }
export type ReviewGrade = "again" | "hard" | "good" | "easy"
export type ReviewCardIn = { source: "vocabulary"; item_id: string; word: string } | { source: "siltigna"; entry_id: string } | { source: "own"; language: string; front: string; back: string; example?: string }
export type MonthlyReport = { id: string; month: string; lessons: number; progress: string; next_steps: string; tutor_name: string; student_name: string; updated_at: string }
export type StudentMonth = { student_id: string; student_name: string; lessons: number; report: MonthlyReport | null }

export interface Notice {
  id: string
  kind: "lesson" | "payment" | "account" | "reminder" | string
  key: string
  title: string
  body: string
  params: Record<string, string>
  note: string | null
  link: string | null
  created_at: string
  read: boolean
}

export type EthiopicFont = "sans" | "serif" | "abyssinica" | "menbere"
export type ArabicFont = "sans" | "naskh"
export type TextSize = "normal" | "large" | "xlarge"

export interface Me {
  id: string
  email: string | null
  username: string | null
  email_verified: boolean
  is_minor: boolean
  guardian_status: "none" | "pending" | "active"
  mfa_enabled: boolean
  mfa_pending: boolean
  roles: string[]
  permissions: string[]
  profile: Profile
}

export interface SessionResponse {
  user: Me
  csrf_token: string
}

export interface Conversation {
  id: string
  title: string
  learning_language: LanguageCode
  explanation_language: LanguageCode
  level: Level
  created_at: string
  updated_at: string
}

export interface TutorSource { label: string; entry_id: string; siltigna: string; amharic: string; source_ref: string }

export interface TutorFeedback {
  sources?: TutorSource[]
  correction?: string | null
  explanation?: string | null
  tip?: string | null
  follow_up_question?: string | null
  language?: string | null
  feedback_type?: string
}

export interface ChatMessage {
  id: string
  role: "user" | "assistant"
  content: string
  feedback: TutorFeedback | null
  created_at: string
}

export interface ParentControls {
  ai_chat_enabled: boolean
  daily_ai_messages: number
  allowed_start: string | null
  allowed_end: string | null
  require_tutor_approval: boolean
  require_booking_approval: boolean
}

export interface Child {
  id: string
  full_name: string
  username: string | null
  email: string | null
  age: number
  grade_level: number | null
  link_status: string
  consent_method: "parent_created" | "guardian_invite"
  controls: ParentControls
  ai_messages_last_7_days: number
  conversations: number
  photo_url?: string | null
}

export interface AIProvider {
  key: string
  enabled: boolean
  priority: number
  key_configured: boolean
  model_chat: string | null
  model_practice: string | null
  effective_model_chat: string | null
  effective_model_practice: string | null
  env_default_model: string | null
  allow_minor_users: boolean
  minors_forbidden_by_terms: boolean
  daily_request_limit: number | null
  monthly_token_budget: number | null
  input_cost_per_mtok: string
  output_cost_per_mtok: string
  notes: string
  requests_today: number
  tokens_this_month: number
  over_budget: boolean
  usable: boolean
}

export interface UsageReport {
  days: number
  rows: Array<{ provider: string; model: string; workload: string; requests: number; errors: number; input_tokens: number; output_tokens: number; avg_latency_ms: number; cost_estimate_usd: string }>
  error_codes: Record<string, number>
  total_requests: number
  total_cost_estimate_usd: string
}

export interface VocabWord { word: string; meaning: string; example: string; part_of_speech?: string | null }

export interface PhraseRequest {
  key: string
  topic: string
  english: string
  amharic: string
  status: "needed" | "waiting" | "done"
  answered_by_me: boolean
}

export interface SiltignaEntry {
  id: string
  entry_type: "word" | "phrase" | "proverb"
  siltigna_text: string
  amharic_text: string
  english_text: string | null
  part_of_speech: string | null
  sense: number | null
  parent_headword: string | null
  example_amharic: string | null
  example_siltigna: string | null
  note: string | null
  dialect: string | null
  topic?: string | null
  has_audio?: boolean
  source_title: string
  source_ref: string
}

export interface ReviewEntry extends SiltignaEntry {
  review_status: "unreviewed" | "approved" | "needs_changes" | "rejected"
  version: number
  license_status: string
  see_also: string | null
}

export interface ContentSource {
  id: string
  key: string
  title: string
  author: string
  year: number | null
  kind: string
  license_status: string
  license_notes: string
  permission_reference: string
  counts: Record<string, number>
}

export interface Suggestion {
  id: string
  entry_id: string | null
  current: ReviewEntry | null
  siltigna_text: string | null
  amharic_text: string | null
  english_text: string | null
  comment: string
  prompt_key?: string | null
  topic?: string | null
  status: string
  created_at: string
}

// --- Classes ---
export type GsLabel = { id: string; grade: number; subject: string } | null
export interface ClassCard { id: string; name: string; status: "active" | "archived"; join_code: string; grade_subject: GsLabel; students: number; waiting: number; homework: number; created_at: string; leaderboard_on?: boolean; duels_on?: boolean }
export interface HomeworkBase { id: string; title: string; kind: "assessment" | "chapter_practice"; assessment_id: string | null; chapter_id: string | null; instructions: string; due_at: string | null; created_at: string }
export interface HomeworkResult { status: "not_started" | "done"; best_percent: number | null; submitted_at: string | null; late: boolean; tries?: number }
export type HomeworkItem = HomeworkBase & HomeworkResult
export interface ClassDetail extends ClassCard {
  students_list: Array<{ student_id: string; name: string; status: "active" | "pending_guardian"; joined_at: string; results?: Record<string, HomeworkResult> }>
  homework_list: HomeworkBase[]
}
export interface MyClasses {
  classes: Array<{ id: string; name: string; teacher: string; grade_subject: GsLabel; homework: HomeworkItem[]; membership_id: string; shares_week: boolean; can_share: boolean; can_stop: boolean; leaderboard_on?: boolean; on_board?: boolean; can_show_on_board?: boolean; duels_on?: boolean; announcements?: ClassNote[] }>
  waiting_for_guardian: Array<{ id: string; name: string; teacher: string; grade_subject: GsLabel }>
}
export interface ClassReport {
  class_id: string; name: string; generated_at: string; period_days: number; low_score: number
  summary: { students: number; homework_set: number; completion_percent: number | null; average_percent: number | null; needs_help: number; active_this_week: number; sharing_week: number }
  students: Array<{ student_id: string; name: string; needs_help: Array<"missing" | "low" | "inactive">; homework_done: number; homework_missing: number; homework_late: number; homework_average_percent: number | null; shares_week: boolean; days_active_7: number | null; last_active: string | null; subject_practice_7: number | null; subject_average_7: number | null }>
  homework: Array<{ id: string; title: string; due_at: string | null; done: number; missing: number; late: number; average_percent: number | null }>
}
export interface SystemCheck { level: "FAIL" | "WARN" | "PASS"; name: string; text: string; params: Record<string, string> }
export interface SystemStatus {
  stage: "staging" | "production"; checked_at: string; database_version: string | null; code_version: string
  summary: Record<"FAIL" | "WARN" | "PASS", number>; checks: SystemCheck[]
  jobs: { name: string; state: string; last_run: string | null; last_success: string | null; sent: number | null; error: string | null }[]
}
export interface WeekNumbers { days_active: number; ai_messages: number; practice_sets: number; exams_finished: number; exam_average_percent: number | null; lessons_completed: number }
export type TimeOff = { id: string; first_day: string; last_day: string; note: string; waiting_requests: number; confirmed_lessons: number }
export type LessonPackage = { id: string; tutor_id: string; tutor_name: string; student_name: string; for_child: boolean; size: number; duration_minutes: number; subject: string; discount_percent: number; price_amount: number; currency: string; status: "awaiting_payment" | "active" | "refund_pending" | "refunded" | "cancelled"; used: number; left: number; refunded_lessons: number; can_pay: boolean; can_refund: boolean; mine: boolean; created_at: string }
export type SeriesResult = { done: number; left: number; message: string }
export type WeekTutorLesson = { id: string; subject: string; start_at: string; duration_minutes: number; status: "accepted" | "completed"; tutor_name: string; report: { covered: string; homework: string; how_it_went: HowItWent | null } | null; rating: number | null; can_rate: boolean }
export interface FamilyWeekChild {
  id: string; name: string; period_start: string; period_end: string
  this_week: WeekNumbers; last_week: WeekNumbers
  activity: { date: string; ai_messages: number; practice_sets: number; exams: number }[]
  streak: number; active_today: boolean; strongest: string | null; needs_practice: string | null
  homework: { class_name: string; title: string; due_at: string | null; status: string; best_percent: number | null; late: boolean }[]
  waiting: { class_requests: number; lesson_approvals: number }
  tutor_lessons: WeekTutorLesson[]
  tutor_homework?: WeekHomework[]
}
export interface GuardianClassRequest { membership_id: string; child: string; class_name: string; teacher: string; grade_subject: GsLabel; asked_at: string }

// --- School ---
export interface SchoolSubject { id: string; key: string; name: string; name_am: string }
export interface CurriculumTree {
  curricula: Array<{ id: string; key: string; name: string; version_label: string; region: string | null; is_active: boolean
    grades: Array<{ id: string; number: number; name: string; subjects: Array<{ grade_subject_id: string; subject: SchoolSubject }> }> }>
  subjects: SchoolSubject[]
}
export interface TextbookVersionInfo { id: string; version_number: number; status: string; page_count: number | null; error: string | null; file_name: string; scan_status: string; chapters: number; approved_chapters: number }
export interface TextbookInfo { id: string; grade_subject_id: string; grade: number; subject: string; title: string; language: string; source_id: string; source_title: string; license_status: string; allow_student_download: boolean; versions: TextbookVersionInfo[] }
export interface ChapterInfo { id: string; number: number; title: string; start_page: number | null; end_page: number | null; review_status: string; passages: number; preview: string }
export interface LessonInfo { id: string; chapter_id: string; number: number; title: string; objectives: string; body: string; review_status: string; review_comment: string; version: number; created_by: string | null }
export interface SchoolChapter {
  id: string; number: number; title: string; textbook_id: string; textbook_title: string; start_page: number | null; end_page: number | null
  lessons: Array<{ id: string; number: number; title: string; objectives: string; body: string }>
  passages: Array<{ page: number | null; text: string }>; total_passages: number
}
export interface SchoolBook { id: string; title: string; grade: number; subject: string; language: string; source: string; can_download: boolean
  chapters: Array<{ id: string; number: number; title: string; start_page: number | null; end_page: number | null; lessons: Array<{ id: string; number: number; title: string }> }> }
export interface SchoolAnswer { answer: string; from_textbook: Array<{ text: string; source: string; label: string }>; explanation: string | null; follow_up_question: string | null; covered_by_textbook: boolean; conversation_id: string }

export interface AdminUser {
  id: string
  email: string | null
  full_name: string
  is_active: boolean
  email_verified: boolean
  roles: string[]
  created_at: string
}

export interface AuditEntry {
  id: string
  actor_user_id: string | null
  action: string
  target_type: string | null
  target_id: string | null
  details: Record<string, unknown>
  created_at: string
}

export interface Page<T> {
  total: number
  items: T[]
}

export class ApiError extends Error {
  constructor(public status: number, message: string, public reauthRequired = false, public mfaSetupRequired = false) {
    super(message)
  }
}

const BASE = "/api/v1"

function readCookie(name: string): string | null {
  if (typeof document === "undefined") return null
  const match = document.cookie.split("; ").find((row) => row.startsWith(`${name}=`))
  return match ? decodeURIComponent(match.split("=")[1]) : null
}

// --- Exams (Phase 6) ---
export type QuestionKind = "single_choice" | "true_false" | "short_answer"
export type ExamResponse = { index?: number; value?: boolean; text?: string }
export type ExamCard = { id: string; title: string; kind: "quiz" | "mock_exam"; grade: number; subject: string; instructions: string; questions: number; max_score: number; time_limit_minutes: number | null; pass_percent: number; best_percent: number | null; attempts: number; in_progress_attempt_id: string | null }
export type AttemptQuestion = { id: string; kind: QuestionKind; stem: string; options: string[]; language: string; points: number; response: ExamResponse | null; is_correct?: boolean; points_awarded?: number; correct_answer?: string; explanation?: string; source_page?: number | null }
export type AttemptView = { id: string; mode: "assessment" | "chapter_practice"; title: string; status: "in_progress" | "submitted" | "expired"; started_at: string; due_at: string | null; server_now: string; submitted_at: string | null; score: number | null; max_score: number; percent: number | null; passed: boolean | null; questions: AttemptQuestion[] }
export type AttemptSummary = { id: string; mode: string; title: string; grade: number; subject: string; status: string; started_at: string; submitted_at: string | null; score: number | null; max_score: number; percent: number | null }
export type ExamProgress = { attempts: number; questions_answered: number; correct: number; subjects: Array<{ grade: number; subject: string; attempts: number; answered: number; correct: number; average_percent: number | null; last_percent: number | null }> }
export type QuestionInfo = { id: string; grade_subject_id: string; grade_subject: string; chapter_id: string | null; chapter_title: string | null; kind: QuestionKind; language: string; stem: string; options: string[]; answer: { index?: number; value?: boolean; accepted?: string[] }; explanation: string; difficulty: "easy" | "medium" | "hard"; origin: "teacher" | "ai_draft"; source_page: number | null; review_status: string; review_comment: string; created_by: string | null; locked: boolean; updated_at: string }
export type QuestionInput = { grade_subject_id: string; chapter_id?: string | null; kind: QuestionKind; language: string; stem: string; options: string[]; answer: QuestionInfo["answer"]; explanation: string; difficulty: QuestionInfo["difficulty"] }
export type AssessmentInfo = { id: string; grade_subject_id: string; grade_subject: string; title: string; kind: "quiz" | "mock_exam" | "competition"; instructions: string; time_limit_minutes: number | null; pass_percent: number; show_answers_after: boolean; status: "draft" | "published" | "archived"; created_by: string | null; published_at: string | null; items: Array<{ question_id: string; points: number; stem: string; kind: string; review_status: string }>; max_score: number }
export type AssessmentInput = { grade_subject_id: string; title: string; kind: "quiz" | "mock_exam" | "competition"; instructions: string; time_limit_minutes: number | null; pass_percent: number; show_answers_after: boolean }

// --- Marketplace (Phase 7) ---
export type Slot = { weekday: number; start_minute: number; end_minute: number }
export type TutorDocument = { id: string; kind: "id_document" | "qualification" | "background_check"; title: string; file_name: string; status: "pending" | "accepted" | "rejected"; created_at: string }
export type MyTutor = { id: string; status: "draft" | "submitted" | "approved" | "rejected" | "suspended"; headline: string; bio: string; subjects: string[]; languages: string[]; grades: number[]; hourly_rate: number; currency: string; time_zone: string; date_of_birth: string | null; wants_to_teach_minors: boolean; minors_cleared: boolean; review_comment: string; documents: TutorDocument[]; availability: Slot[]; package_discount: number; video_status: "none" | "pending" | "approved" | "rejected"; video_note: string; years_experience: number; promo_kind: "none" | "first_discount" | "trial"; promo_percent: number; trial_price: number; badges: TutorBadge[] }
export type TutorInput = { headline: string; bio: string; subjects: string[]; languages: string[]; grades: number[]; hourly_rate: number; time_zone: string; date_of_birth: string; wants_to_teach_minors: boolean; years_experience?: number }
export type TutorCard = { id: string; name: string; headline: string; bio: string; subjects: string[]; languages: string[]; grades: number[]; hourly_rate: number; currency: string; time_zone: string; teaches_minors: boolean; rating: number | null; reviews: number; lessons_completed: number; next_open: string | null; package_discount: number; has_video: boolean; favourite: boolean; badges: TutorBadge[]; years_experience: number; promo: TutorPromo | null }
export type TutorBadge = { key: "id_checked" | "background_checked" | "qualification" | "lessons_taught"; label: string; detail: string }
export type TutorPromo = { kind: "first_discount"; percent: number } | { kind: "trial"; minutes: number; price: number }
export type Certificate = { code: string; kind: "mock_exam" | "streak"; title: string; detail: string; holder_name: string; issued_at: string; revoked: boolean; streak_days: number | null }
export type CertificateCheck = { valid: boolean; first_name: string; kind: "mock_exam" | "streak"; title: string; detail: string; issued_at: string; streak_days: number | null }
export type TutorReview = { id: string; rating: number; comment: string; student: string; by_parent: boolean; created_at: string; reply: string | null; reply_at: string | null }
export type TutorDetail = TutorCard & { recent_reviews: TutorReview[] }
export type TutorSort = "recommended" | "rating" | "price_low" | "price_high"
export type MyReview = TutorReview & { subject: string; lesson_at: string; hidden: boolean; can_reply: boolean }
export type AdminReview = TutorReview & { tutor_id: string; tutor_name: string; hidden: boolean; reports: number }
export type LessonDisputeInfo = { status: "can_dispute" | "open" | "refunded" | "tutor_paid"; until?: string; created_at?: string; decision_note?: string }
export type Dispute = { id: string; booking_id: string; status: "open" | "refunded" | "tutor_paid"; subject: string; start_at: string; end_at: string; tutor_name: string; student_name: string; student_note: string; tutor_note: string; reported_at: string | null; created_at: string; decision_note: string; decided_at: string | null; payment_status: string; amount_cents: number; joins: { role: string; joined_at: string; server: string }[] }
export type Gift = { id: string; code: string | null; amount_cents: number; balance_cents: number | null; recipient_name: string; message: string; status: "awaiting_payment" | "active" | "cancelled" | "expired"; claimed: boolean; expires_at: string | null; created_at: string }
export type MyGifts = { bought: Gift[]; mine: Gift[]; balance_cents: number }
export type WeekHomework = { id: string; title: string; subject: string; tutor_name: string; due_at: string; handed_in: boolean; late: boolean; score: number | null; marked: boolean; overdue: boolean }
export type LessonMove = { id: string; start_at: string; end_at: string; note: string; by_me: boolean; proposed_by: "student" | "tutor" }
export type TutorHomeworkSubmission = { id: string; student_name: string; text: string; file_name: string | null; submitted_at: string; late: boolean; score: number | null; feedback: string; marked_at: string | null }
export type TutorHomework = { id: string; title: string; instructions: string; due_at: string; created_at: string; subject: string; tutor_name: string; lesson_start: string | null; booking_id: string | null; for_group: boolean; overdue: boolean; can_submit: boolean; mine: TutorHomeworkSubmission | null; submissions: TutorHomeworkSubmission[]; seats: number }
export type EarningMonth = { month: string; lessons: number; paid_cents: number; platform_fee_cents: number; earned_cents: number; upcoming_cents: number; paid_out_cents: number }
export type EarningMonths = { currency: string; months: EarningMonth[]; years: number[] }
export type PlanTask = { kind: "practice" | "mock"; id: string; title: string; subject: string; grade: number; reason?: "new" | "weak" | "review" | "mock"; last_percent?: number | null; percent?: number | null; done: boolean }
export type PlanDay = { date: string; study_day: boolean; planned: number; done: number }
export type PlanOption = { grade_subject_id: string; grade: number; subject: string; chapters: number; mock_exams: number }
export type StudyPlanView = {
  plan: null | { exam_name: string; exam_date: string; grade_subject_ids: string[]; subjects: { grade_subject_id: string; grade: number; subject: string }[]; minutes_per_day: number; days: string; tasks_per_day: number; created_at: string }
  reminder: { on: boolean; hour: number }
  today?: string; tasks?: PlanTask[]; pending?: number; study_day?: boolean; week?: PlanDay[]; days_left?: number; no_material?: boolean; practised_chapters?: number; chapters?: number
}
export type ChildPlan = { exam_name: string; exam_date: string; days_left: number; planned: number; done: number }
export type Booking = { id: string; role: "student" | "tutor" | "guardian"; status: "pending_guardian" | "requested" | "accepted" | "declined" | "cancelled" | "completed" | "expired"; status_reason: string; start_at: string; end_at: string; duration_minutes: number; subject: string; note: string; price_amount: number; currency: string; payment_status: "not_required" | "awaiting_payment" | "paid" | "refund_pending" | "refunded" | "not_refunded" | "returned"; can_pay: boolean; meeting_url: string | null; tutor_id: string; tutor_name: string; student_name: string; student_is_minor: boolean; needs_guardian: boolean; can_review: boolean; my_review: { rating: number; comment: string } | null; calls_available: boolean; call_opens_at: string; call_closes_at: string; joined: { tutor: boolean; student: boolean }; report: LessonReport | null; can_report: boolean; series_id: string | null; series_index: number; series_size: number; series_waiting: number; package_id: string | null; on_time_off: boolean; group_id: string | null; group_title: string | null; group_seats: number; group_taken: number; files: LessonFileInfo[]; free_cancel_until: string | null; can_move: boolean; moves_left: number; move: LessonMove | null; can_report_no_show: boolean; dispute: LessonDisputeInfo | null; promo: "first_discount" | "trial" | null; my_note: string | null }
export type HowItWent = "needs_practice" | "doing_well" | "excellent"
export type LessonReport = { covered: string; homework: string; how_it_went: HowItWent | null; updated_at: string }
export type CallInfo = { url: string; token: string; room: string; expires_at: string; role: "student" | "tutor" | "guardian"; server: "primary" | "backup"; has_backup: boolean; subject: string; tutor_name: string; student_name: string }
export type AdminTutor = MyTutor & { user_id: string; name: string; email: string | null; submitted_at: string | null }

// --- Payments (Phase 8) ---
export type PaymentsConfig = { enabled: boolean; provider: string | null; platform_fee_percent: number; full_refund_hours: number; min_payout_birr: number }
export type PaymentInfo = { id: string; purpose: "lesson" | "membership" | "package" | "gift"; gift_cents?: number; booking_id: string | null; subscription_id: string | null; status: "initiated" | "paid" | "failed" | "refund_pending" | "refunded"; amount_cents: number; discount_cents: number; currency: string; checkout_url: string | null; failure_reason: string; created_at: string }
export type Payout = { id: string; amount_cents: number; currency: string; status: "requested" | "paid" | "rejected"; method: string; bank_name: string; account_name: string; account_last4: string; reference: string | null; note: string; created_at: string; processed_at: string | null; tutor_name: string | null }
export type Earnings = { currency: string; platform_fee_percent: number; pending_cents: number; available_cents: number; requested_cents: number; paid_out_cents: number; min_payout_cents: number; account: { method: string; bank_name: string; account_name: string; account_last4: string } | null; lines: Array<{ booking_id: string; subject: string; start_at: string; booking_status: string; amount_cents: number; platform_fee_cents: number; tutor_amount_cents: number }>; payouts: Payout[] }
export type FinancePayment = PaymentInfo & { payer_name: string; tutor_name: string; subject: string; lesson_at: string; platform_fee_cents: number; tutor_amount_cents: number; provider_reference: string | null; refund_reason: string; refund_reference: string | null; paid_at: string | null; refund_cents?: number | null; discount_code?: string | null; disputed?: boolean }
export type FinanceSummary = { currency: string; gross_received_cents: number; platform_fees_cents: number; tutor_share_cents: number; refunds_pending_cents: number; refunded_cents: number; payouts_requested_cents: number; payouts_paid_cents: number; membership_revenue_cents: number; discounts_given_cents: number; refunds_waiting: number; payouts_waiting: number }

// --- Group lessons, messages, calendar, discount codes (rc47) ---
export type GroupCard = { id: string; tutor_id: string; tutor_name: string; title: string; description: string; subject: string; start_at: string; end_at: string; duration_minutes: number; seats: number; seats_left: number; price_amount: number; currency: string; full_price: number; audience: "adults" | "children"; status: "open" | "cancelled" | "completed"; my_booking_id: string | null; waiting?: number; my_waitlist_place?: number | null }
export type GroupSeat = { booking_id: string; name: string; is_minor: boolean; status: string; payment_status: string }
export type MyGroup = GroupCard & { status_reason: string; students: GroupSeat[]; room_booking_id: string | null; can_cancel: boolean; can_complete: boolean; can_report: boolean; report: LessonReport | null }
export type GroupIn = { start_at: string; duration_minutes: number; subject: string; title: string; description: string; seats: number; price_amount: number; audience: "adults" | "children" }
export type MessageThread = { id: string; role: "user" | "tutor"; tutor_id: string; tutor_name: string; other_name: string; child_name: string | null; last_message: string; last_message_at: string; last_from_me: boolean; unread: number; blocked: boolean; blocked_by_me: boolean; reported: boolean; can_send: boolean }
export type TutorChatMessage = { id: string; mine: boolean; sender: "user" | "tutor"; body: string; created_at: string }
export type TutorThreadDetail = MessageThread & { messages: TutorChatMessage[] }
export type AdminThread = MessageThread & { user_name: string; reported_by: string | null; report_reason: string; reported_at: string | null }
export type CalendarFeed = { active: boolean; created_at: string | null; last_used_at: string | null }
export type NewCalendarFeed = CalendarFeed & { url: string; webcal_url: string; google_url: string }
export type DiscountCode = { id: string; code: string; percent: number; applies_to: "lessons" | "membership" | "all"; max_uses: number | null; uses: number; discount_given_cents: number; starts_at: string | null; ends_at: string | null; active: boolean; note: string; created_at: string }

// --- Extra free times, lesson files, referrals (rc48) ---
export type ExtraTime = { id: string; start_at: string; end_at: string; booked: number }
export type LessonFileInfo = { id: string; name: string; size_bytes: number; content_type: string; created_at: string; for_group: boolean; can_delete: boolean }
export type RewardCode = { code: string; percent: number; ends_at: string | null; used: boolean; expired: boolean }
export type MyReferrals = { code: string; link: string; invited: number; rewarded: number; reward_percent: number; rewards: RewardCode[] }

// --- Membership (Phase 8b) ---
export type Plan = { key: string; name: string; price_birr: number; period_days: number; ai_uses_per_day: number; description: string; features: string[]; active: boolean }
export type MemberStatus = { user_id: string; name: string; plan_key: string; plan_name: string; ends_at: string | null; ai_limit_today: number; ai_used_today: number }
export type MyMembership = { me: MemberStatus; children: MemberStatus[]; can_buy_for_self: boolean; history: Array<{ plan_name: string; for: string; starts_at: string | null; ends_at: string | null }> }

// --- Reports & moderation (Phase 9) ---
export type ListeningExercise = { id: string; title: string; passage: string; questions: Array<{ question: string; options: string[] }>; ai_generated: boolean }
export type ListeningResultOut = { score: number; total: number; passage: string; results: Array<{ question: string; choice: string; correct: boolean; answer: string; explanation: string }> }
export type CompetitionPhase = "upcoming" | "open" | "closed" | "cancelled" | "draft"
export type Competition = { id: string; title: string; category: "math" | "science" | "english" | "coding" | "other"; description: string; rules: string; grade_min: number; grade_max: number; starts_at: string; ends_at: string; phase: CompetitionPhase; status: string; questions: number; max_score: number; time_limit_minutes: number | null; entrants: number; results_published: boolean; registered: boolean; show_name: boolean; my_attempt_id: string | null; my_attempt_status: string | null }
export type CompetitionInput = { title: string; category: Competition["category"]; description: string; rules: string; grade_min: number; grade_max: number; assessment_id: string; starts_at: string; ends_at: string }
export type CompetitionRow = { rank: number; name: string; score: number; max_score: number; percent: number; minutes: number; is_me: boolean }
export type CompetitionResults = { competition: Competition; participants: number; rows: CompetitionRow[]; my_row: CompetitionRow | null }
export type Badge = { key: string; title: string; description: string; icon: string; target: number; progress: number; earned: boolean; earned_at: string | null }
export type Achievements = { time_zone: string; current_streak: number; longest_streak: number; active_today: boolean; last_active_day: string | null; week: boolean[]; badges: Badge[]; earned_count: number }
export type LearnerReport = { user_id: string; name: string; days: number; period_start: string; period_end: string; days_active: number; ai_messages: number; practice_sets: number; practice_checked: number; practice_correct: number; exams_finished: number; exam_average_percent: number | null; subjects: Array<{ subject: string; grade: number; attempts: number; average_percent: number }>; strongest: string | null; needs_practice: string | null; lessons_completed: number; activity: Array<{ date: string; ai_messages: number; practice_sets: number; exams: number }> }
export type ReportReason = "unsafe" | "inappropriate" | "wrong_information" | "harassment" | "spam" | "contact_outside" | "other"
export type ModReport = { id: string; target_type: "tutor" | "review" | "ai_message"; target_id: string; reason: ReportReason; details: string; status: string; resolution_note: string; created_at: string; resolved_at: string | null; reporter: string; reporter_is_minor: boolean; target_summary: string; tutor_id: string | null; review_hidden: boolean | null }
export type Overview = { days: number; users_total: number; users_by_role: Record<string, number>; new_users: number; new_users_by_day: Array<{ date: string; value: number }>; active_learners: number; ai_messages: number; practice_sets: number; ai_cost_usd: number; exams_finished: number; exam_average_percent: number | null; textbooks_published: number; lessons_approved: number; questions_approved: number; exams_published: number; tutors_live: number; tutor_applications_waiting: number; bookings_requested: number; lessons_completed: number; average_tutor_rating: number | null; open_reports: number; money: null | { received_cents: number; lesson_fees_cents: number; membership_cents: number; active_subscriptions: Record<string, number>; payouts_waiting: number; refunds_waiting: number }
  active_learners_by_day: Array<{ date: string; value: number }>; ai_messages_by_day: Array<{ date: string; value: number }>; ai_cost_by_day: Array<{ date: string; value: number }>
  payments_by_day: Array<{ date: string; value: number }> | null
  review_progress: Array<{ key: string; approved: number; waiting: number; needs_changes: number; rejected: number }>; classes_active: number; homework_set: number }

export type SiltignaGuide = { facts: string[]; vowel_orders: Array<{ order: string; example_letter: string; reads_as: string; examples: string[][] }>; attribution: { text: string; url: string; license: string } }

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" }
  const isForm = typeof FormData !== "undefined" && body instanceof FormData
  if (body !== undefined && !isForm) headers["Content-Type"] = "application/json"
  if (method !== "GET") {
    const csrf = readCookie("lisan_csrf")
    if (csrf) headers["X-CSRF-Token"] = csrf
  }

  let response: Response
  try {
    response = await fetch(`${BASE}${path}`, {
      method,
      headers,
      credentials: "same-origin",
      body: body === undefined ? undefined : isForm ? (body as FormData) : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, "Cannot reach the server. Please check your internet connection.")
  }

  // Answered by the offline helper (public/sw.js) from a copy saved on this device.
  if (response.headers.get("x-lisan-offline") === "1" && typeof window !== "undefined") window.dispatchEvent(new Event("lisan:saved-copy"))
  if (response.status === 204) return undefined as T
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = data && typeof data.detail === "string" ? data.detail : "Something went wrong. Please try again."
    throw new ApiError(response.status, detail, response.headers.get("x-reauth-required") === "1", response.headers.get("x-mfa-setup-required") === "1")
  }
  return data as T
}

export const api = {
  // Auth
  me: () => request<SessionResponse>("GET", "/auth/me"),
  signup: (body: {
    full_name: string
    email: string
    password: string
    role: "student" | "parent"
    date_of_birth: string
    guardian_email?: string | null
    grade_level?: number | null
    preferred_language: LanguageCode
    learning_language: LanguageCode | null
    time_zone: string
    ref?: string | null
  }) => request<SessionResponse>("POST", "/auth/signup", body),
  login: (login: string, password: string) => request<SessionResponse>("POST", "/auth/login", { login, password, client: "web" }),
  reauth: (password: string) => request<void>("POST", "/auth/reauth", { password }),
  mfaSetup: () => request<{ secret: string; otpauth_uri: string; qr_svg_data_uri: string }>("POST", "/auth/mfa/setup"),
  mfaEnable: (code: string) => request<{ recovery_codes: string[] }>("POST", "/auth/mfa/enable", { code }),
  mfaVerify: (code: string) => request<SessionResponse>("POST", "/auth/mfa/verify", { code }),
  mfaDisable: (password: string, code: string) => request<void>("POST", "/auth/mfa/disable", { password, code }),
  logout: () => request<void>("POST", "/auth/logout"),
  verifyEmail: (token: string) => request<void>("POST", "/auth/verify-email", { token }),
  resendVerification: () => request<void>("POST", "/auth/resend-verification"),
  forgotPassword: (email: string) => request<{ message: string }>("POST", "/auth/forgot-password", { email }),
  resetPassword: (token: string, new_password: string) => request<void>("POST", "/auth/reset-password", { token, new_password }),
  changePassword: (current_password: string, new_password: string) =>
    request<void>("POST", "/auth/change-password", { current_password, new_password }),

  // Account
  updateProfile: (body: Partial<Omit<Profile, "learning_language" | "preferred_language" | "proficiency_level">> & { learning_language?: string; preferred_language?: string; proficiency_level?: string }) =>
    request<Me>("PATCH", "/me/profile", body),

  // AI tutor
  aiStatus: () => request<{ available: boolean }>("GET", "/ai/status"),
  conversations: () => request<Conversation[]>("GET", "/ai/conversations"),
  createConversation: (body: { learning_language: LanguageCode; explanation_language: LanguageCode; level: Level }) =>
    request<Conversation>("POST", "/ai/conversations", body),
  messages: (conversationId: string) => request<ChatMessage[]>("GET", `/ai/conversations/${encodeURIComponent(conversationId)}/messages`),
  sendMessage: (conversationId: string, content: string) =>
    request<ChatMessage[]>("POST", `/ai/conversations/${encodeURIComponent(conversationId)}/messages`, { content }),

  // Family
  children: () => request<Child[]>("GET", "/family/children"),
  createChild: (body: { full_name: string; username: string; password: string; date_of_birth: string; grade_level: number | null; preferred_language: LanguageCode; learning_language: LanguageCode }) =>
    request<Child>("POST", "/family/children", body),
  acceptInvite: (token: string) => request<Child>("POST", "/family/invites/accept", { token }),
  updateControls: (childId: string, body: Partial<ParentControls> & { clear_hours?: boolean }) =>
    request<ParentControls>("PATCH", `/family/children/${encodeURIComponent(childId)}/controls`, body),
  resetChildPassword: (childId: string, new_password: string) =>
    request<void>("POST", `/family/children/${encodeURIComponent(childId)}/password`, { new_password }),
  unlinkChild: (childId: string) => request<void>("POST", `/family/children/${encodeURIComponent(childId)}/unlink`),
  childConversations: (childId: string) => request<Conversation[]>("GET", `/family/children/${encodeURIComponent(childId)}/conversations`),
  childMessages: (childId: string, convId: string) =>
    request<ChatMessage[]>("GET", `/family/children/${encodeURIComponent(childId)}/conversations/${encodeURIComponent(convId)}/messages`),
  sendGuardianInvite: (guardian_email: string) => request<{ message: string }>("POST", "/family/guardian-invite", { guardian_email }),

  // Practice
  practiceVocabulary: (body: { language: LanguageCode; explanation_language: LanguageCode; level: Level; topic?: string }) =>
    request<{ id: string; words: VocabWord[]; ai_generated: boolean }>("POST", "/ai/practice/vocabulary", body),
  reviewSummary: () => request<{ due: number; total: number; learned: number }>("GET", "/reviews/summary"),
  reviewDue: (limit = 20) => request<ReviewCard[]>("GET", `/reviews/due?limit=${limit}`),
  reviewCards: (q = "", offset = 0) => request<ReviewCard[]>("GET", `/reviews/cards?q=${encodeURIComponent(q)}&offset=${offset}`),
  saveReviewCard: (body: ReviewCardIn) => request<ReviewCard>("POST", "/reviews/cards", body),
  removeReviewCard: (id: string) => request<void>("DELETE", `/reviews/cards/${encodeURIComponent(id)}`),
  gradeReviewCard: (id: string, grade: ReviewGrade) => request<ReviewCard>("POST", `/reviews/cards/${encodeURIComponent(id)}/grade`, { grade }),
  tutorMonthlyStudents: (month?: string) => request<StudentMonth[]>("GET", `/tutors/me/monthly-reports${month ? `?month=${month}` : ""}`),
  writeMonthlyReport: (body: { student_id: string; month: string; progress: string; next_steps: string }) => request<MonthlyReport>("PUT", "/tutors/me/monthly-reports", body),
  myMonthlyReports: () => request<MonthlyReport[]>("GET", "/bookings/monthly-reports"),
  childMonthlyReports: (childId: string) => request<MonthlyReport[]>("GET", `/family/children/${encodeURIComponent(childId)}/monthly-reports`),
  practiceGrammar: (body: { language: LanguageCode; explanation_language: LanguageCode; level: Level; topic?: string }) =>
    request<{ id: string; question: string; options: string[]; topic: string | null; ai_generated: boolean }>("POST", "/ai/practice/grammar", body),
  practiceListening: (body: { language: LanguageCode; explanation_language: LanguageCode; level: Level; topic?: string }) =>
    request<ListeningExercise>("POST", "/ai/practice/listening", body),
  answerListening: (id: string, choices: string[]) =>
    request<ListeningResultOut>("POST", `/ai/practice/${encodeURIComponent(id)}/listening-answer`, { choices }),
  answerPractice: (id: string, choice: string) =>
    request<{ correct: boolean; answer: string; explanation: string }>("POST", `/ai/practice/${encodeURIComponent(id)}/answer`, { choice }),
  practiceSummary: () => request<{ grammar_answered: number; grammar_correct: number; vocabulary_sets: number; listening_done: number; listening_questions_correct: number }>("GET", "/ai/practice/summary"),

  // Siltigna
  siltignaStatus: () => request<{ published_entries: number; published_words: number; published_proverbs: number; tutoring_available: boolean }>("GET", "/siltigna/status"),
  siltignaSearch: (q: string) => request<SiltignaEntry[]>("GET", `/siltigna/search?q=${encodeURIComponent(q)}`),
  siltignaFlashcards: (count = 10, topic?: string) =>
    request<SiltignaEntry[]>("GET", `/siltigna/flashcards?count=${count}${topic ? `&topic=${encodeURIComponent(topic)}` : ""}`),
  siltignaAudioUrl: (id: string) => `${BASE}/siltigna/entries/${encodeURIComponent(id)}/audio`,
  recordSiltignaAudio: (id: string, blob: Blob, name: string) => { const f = new FormData(); f.append("file", blob, name); return request<ReviewEntry>("PUT", `/siltigna/review/entries/${encodeURIComponent(id)}/audio`, f) },
  removeSiltignaAudio: (id: string) => request<ReviewEntry>("DELETE", `/siltigna/review/entries/${encodeURIComponent(id)}/audio`),
  siltignaTopics: () => request<Array<{ topic: string; count: number }>>("GET", "/siltigna/topics"),
  siltignaPrompts: () => request<{ topics: string[]; items: PhraseRequest[] }>("GET", "/siltigna/prompts"),
  siltignaProverbs: (count = 5) => request<SiltignaEntry[]>("GET", `/siltigna/proverbs?count=${count}`),
  siltignaQuiz: (count = 5) => request<Array<{ entry_id: string; siltigna_text: string; options: string[] }>>("GET", `/siltigna/quiz?count=${count}`),
  siltignaQuizCheck: (entry_id: string, choice: string) => request<{ correct: boolean; answer: string }>("POST", "/siltigna/quiz/check", { entry_id, choice }),
  siltignaSuggest: (body: { entry_id?: string; prompt_key?: string; siltigna_text?: string; amharic_text?: string; english_text?: string; comment: string; agree_to_license: boolean }) =>
    request<{ id: string; message: string }>("POST", "/siltigna/suggestions", body),
  reviewSources: () => request<ContentSource[]>("GET", "/siltigna/review/sources"),
  recordLicense: (id: string, body: { license_status: string; permission_reference: string; license_notes?: string }) =>
    request<ContentSource>("PATCH", `/siltigna/review/sources/${encodeURIComponent(id)}/license`, body),
  reviewEntries: (params: { status?: string; source_id?: string; q?: string; entry_type?: string; offset?: number }) => {
    const qs = new URLSearchParams(Object.entries({ limit: "20", ...params }).filter(([, v]) => v !== undefined && v !== "").map(([k, v]) => [k, String(v)]))
    return request<{ total: number; items: ReviewEntry[] }>("GET", `/siltigna/review/entries?${qs}`)
  },
  reviewEntry: (id: string, body: { action: string; comment?: string; edits?: Record<string, string | null> }) =>
    request<ReviewEntry>("POST", `/siltigna/review/entries/${encodeURIComponent(id)}`, body),
  reviewSuggestions: () => request<Suggestion[]>("GET", "/siltigna/review/suggestions"),
  handleSuggestion: (id: string, action: "accept" | "reject", comment = "") =>
    request<{ status: string; entry_id: string | null }>("POST", `/siltigna/review/suggestions/${encodeURIComponent(id)}`, { action, comment }),

  // School (students)
  schoolGrades: () => request<Array<{ number: number; name: string; subjects: number; textbooks: number }>>("GET", "/school/grades"),
  schoolGradeSubjects: (n: number) => request<Array<{ subject_key: string; subject: string; subject_am: string; textbooks: Array<{ id: string; title: string; language: string }> }>>("GET", `/school/grades/${n}/subjects`),
  schoolBook: (id: string) => request<SchoolBook>("GET", `/school/textbooks/${encodeURIComponent(id)}`),
  offlineDays: (days: string[]) => request<{ recorded: number; ignored: number }>("POST", "/activity/offline-days", { days }),
  schoolChapter: (id: string, offset = 0) => request<SchoolChapter>("GET", `/school/chapters/${encodeURIComponent(id)}?offset=${offset}&limit=10`),
  schoolAsk: (id: string, question: string, explanation_language: LanguageCode) => request<SchoolAnswer>("POST", `/school/chapters/${encodeURIComponent(id)}/ask`, { question, explanation_language }),

  // Content workspace
  curriculum: () => request<CurriculumTree>("GET", "/content/curriculum"),
  assignSubject: (gradeId: string, subject_id: string) => request<{ grade_subject_id: string }>("POST", `/content/grades/${encodeURIComponent(gradeId)}/subjects`, { subject_id }),
  unassignSubject: (gsId: string) => request<void>("DELETE", `/content/grade-subjects/${encodeURIComponent(gsId)}`),
  textbooks: () => request<TextbookInfo[]>("GET", "/content/textbooks"),
  createTextbook: (body: { grade_subject_id: string; title: string; language: string; source: { title: string; author?: string; publisher?: string; year?: number | null }; allow_student_download: boolean }) =>
    request<TextbookInfo>("POST", "/content/textbooks", body),
  uploadVersion: (textbookId: string, file: File) => { const f = new FormData(); f.append("file", file); return request<TextbookVersionInfo>("POST", `/content/textbooks/${encodeURIComponent(textbookId)}/versions`, f) },
  versionDetail: (id: string) => request<{ version: TextbookVersionInfo; textbook: TextbookInfo; chapters: ChapterInfo[] }>("GET", `/content/versions/${encodeURIComponent(id)}`),
  updateChapter: (id: string, body: Partial<Pick<ChapterInfo, "number" | "title" | "start_page" | "end_page" | "review_status">>) => request<ChapterInfo>("PATCH", `/content/chapters/${encodeURIComponent(id)}`, body),
  addChapter: (versionId: string, body: { number: number; title: string; start_page?: number | null; end_page?: number | null }) => request<ChapterInfo>("POST", `/content/versions/${encodeURIComponent(versionId)}/chapters`, body),
  publishVersion: (id: string) => request<TextbookVersionInfo>("POST", `/content/versions/${encodeURIComponent(id)}/publish`),
  rejectVersion: (id: string, comment: string) => request<TextbookVersionInfo>("POST", `/content/versions/${encodeURIComponent(id)}/reject`, { comment }),
  chapterLessons: (chapterId: string) => request<LessonInfo[]>("GET", `/content/chapters/${encodeURIComponent(chapterId)}/lessons`),
  createLesson: (chapterId: string, body: { title: string; objectives: string; body: string }) => request<LessonInfo>("POST", `/content/chapters/${encodeURIComponent(chapterId)}/lessons`, body),
  submitLesson: (id: string) => request<LessonInfo>("POST", `/content/lessons/${encodeURIComponent(id)}/submit`),
  reviewLesson: (id: string, action: "approve" | "needs_changes", comment = "") => request<LessonInfo>("POST", `/content/lessons/${encodeURIComponent(id)}/review`, { action, comment }),

  // Exams (student)
  examList: (grade?: number) => request<ExamCard[]>("GET", `/exams/assessments${grade ? `?grade=${grade}` : ""}`),
  examStart: (id: string) => request<AttemptView>("POST", `/exams/assessments/${encodeURIComponent(id)}/attempts`),
  chapterPractice: (chapterId: string) => request<AttemptView>("POST", `/exams/chapters/${encodeURIComponent(chapterId)}/practice`),
  practiceAvailable: (chapterId: string) => request<{ questions: number }>("GET", `/exams/chapters/${encodeURIComponent(chapterId)}/practice-available`),
  attempt: (id: string) => request<AttemptView>("GET", `/exams/attempts/${encodeURIComponent(id)}`),
  saveAnswer: (attemptId: string, questionId: string, r: ExamResponse) => request<void>("PUT", `/exams/attempts/${encodeURIComponent(attemptId)}/answers/${encodeURIComponent(questionId)}`, r),
  submitAttempt: (id: string) => request<AttemptView>("POST", `/exams/attempts/${encodeURIComponent(id)}/submit`),
  myAttempts: () => request<AttemptSummary[]>("GET", "/exams/attempts"),
  examProgress: () => request<ExamProgress>("GET", "/exams/progress"),
  childExams: (childId: string) => request<{ progress: ExamProgress; attempts: AttemptSummary[]; plan?: ChildPlan | null }>("GET", `/family/children/${encodeURIComponent(childId)}/exams`),

  // Exams (content team)
  questions: (params: { grade_subject_id?: string; chapter_id?: string; review_status?: string } = {}) => {
    const q = new URLSearchParams(Object.entries(params).filter(([, v]) => v) as [string, string][]).toString()
    return request<QuestionInfo[]>("GET", `/content/questions${q ? `?${q}` : ""}`)
  },
  createQuestion: (body: QuestionInput) => request<QuestionInfo>("POST", "/content/questions", body),
  editQuestion: (id: string, body: QuestionInput) => request<QuestionInfo>("PATCH", `/content/questions/${encodeURIComponent(id)}`, body),
  submitQuestion: (id: string) => request<QuestionInfo>("POST", `/content/questions/${encodeURIComponent(id)}/submit`),
  reviewQuestion: (id: string, decision: "approve" | "needs_changes", comment = "") => request<QuestionInfo>("POST", `/content/questions/${encodeURIComponent(id)}/review`, { decision, comment }),
  retireQuestion: (id: string) => request<QuestionInfo>("POST", `/content/questions/${encodeURIComponent(id)}/retire`),
  draftQuestions: (chapterId: string, body: { count: number; kinds: QuestionKind[]; difficulty: QuestionInfo["difficulty"] }) =>
    request<{ created: QuestionInfo[]; rejected: number }>("POST", `/content/chapters/${encodeURIComponent(chapterId)}/draft-questions`, body),
  assessments: () => request<AssessmentInfo[]>("GET", "/content/assessments"),
  createAssessment: (body: AssessmentInput) => request<AssessmentInfo>("POST", "/content/assessments", body),
  editAssessment: (id: string, body: AssessmentInput) => request<AssessmentInfo>("PATCH", `/content/assessments/${encodeURIComponent(id)}`, body),
  setAssessmentQuestions: (id: string, items: Array<{ question_id: string; points: number }>) => request<AssessmentInfo>("PUT", `/content/assessments/${encodeURIComponent(id)}/questions`, items),
  publishAssessment: (id: string) => request<AssessmentInfo>("POST", `/content/assessments/${encodeURIComponent(id)}/publish`),
  archiveAssessment: (id: string) => request<AssessmentInfo>("POST", `/content/assessments/${encodeURIComponent(id)}/archive`),

  // Marketplace
  tutors: (f: { subject?: string; language?: string; grade?: number; max_rate?: number; min_rating?: number; free_week?: boolean; sort?: TutorSort } = {}) => {
    const q = new URLSearchParams(Object.entries(f).filter(([, v]) => v !== undefined && v !== "" && v !== 0 && v !== false).map(([k, v]) => [k, String(v)])).toString()
    return request<TutorCard[]>("GET", `/tutors${q ? `?${q}` : ""}`)
  },
  tutor: (id: string) => request<TutorDetail>("GET", `/tutors/${encodeURIComponent(id)}`),
  tutorOpenTimes: (id: string, duration: number) => request<string[]>("GET", `/tutors/${encodeURIComponent(id)}/open-times?duration=${duration}&days=14`),
  myTutor: () => request<MyTutor | null>("GET", "/tutors/me"),
  saveMyTutor: (body: TutorInput) => request<MyTutor>("PUT", "/tutors/me", body),
  uploadTutorDocument: (kind: TutorDocument["kind"], file: File, title = "") => { const f = new FormData(); f.append("kind", kind); f.append("file", file); if (title) f.append("title", title); return request<TutorDocument>("POST", "/tutors/me/documents", f) },
  setAvailability: (slots: Slot[]) => request<MyTutor>("PUT", "/tutors/me/availability", slots),
  submitTutor: () => request<MyTutor>("POST", "/tutors/me/submit"),
  bookings: () => request<Booking[]>("GET", "/bookings"),
  createBooking: (body: { tutor_id: string; start_at: string; duration_minutes: number; subject: string; note: string; weeks?: number; package_id?: string }) => request<Booking>("POST", "/bookings", body),
  acceptBooking: (id: string) => request<Booking>("POST", `/bookings/${encodeURIComponent(id)}/accept`),
  declineBooking: (id: string, reason: string) => request<Booking>("POST", `/bookings/${encodeURIComponent(id)}/decline`, { reason }),
  acceptSeries: (id: string) => request<SeriesResult>("POST", `/bookings/${encodeURIComponent(id)}/accept-series`),
  declineSeries: (id: string, reason: string) => request<SeriesResult>("POST", `/bookings/${encodeURIComponent(id)}/decline-series`, { reason }),
  joinCall: (id: string, backup = false) => request<CallInfo>("POST", `/bookings/${encodeURIComponent(id)}/call`, { backup }),
  cancelBooking: (id: string, reason: string) => request<Booking>("POST", `/bookings/${encodeURIComponent(id)}/cancel`, { reason }),
  completeBooking: (id: string) => request<Booking>("POST", `/bookings/${encodeURIComponent(id)}/complete`),
  writeReport: (id: string, body: { covered: string; homework: string; how_it_went: HowItWent | null }) => request<Booking>("PUT", `/bookings/${encodeURIComponent(id)}/report`, body),
  setMeeting: (id: string, meeting_url: string) => request<Booking>("PATCH", `/bookings/${encodeURIComponent(id)}/meeting`, { meeting_url }),
  reviewTutor: (id: string, rating: number, comment: string) => request<Booking>("POST", `/bookings/${encodeURIComponent(id)}/review`, { rating, comment }),
  childBookings: (childId: string) => request<Booking[]>("GET", `/family/children/${encodeURIComponent(childId)}/bookings`),
  decideChildBooking: (id: string, decision: "approve" | "decline", reason = "", series = false) => request<Booking>("POST", `/family/bookings/${encodeURIComponent(id)}/${decision}`, { reason, series }),
  reviewChildLesson: (id: string, rating: number, comment: string) => request<Booking>("POST", `/family/bookings/${encodeURIComponent(id)}/review`, { rating, comment }),
  timeOff: () => request<TimeOff[]>("GET", "/tutors/me/time-off"),
  addTimeOff: (body: { first_day: string; last_day: string; note: string }) => request<TimeOff>("POST", "/tutors/me/time-off", body),
  removeTimeOff: (id: string) => request<void>("DELETE", `/tutors/me/time-off/${encodeURIComponent(id)}`),
  favouriteTutors: () => request<TutorCard[]>("GET", "/tutors/favourites"),
  saveTutor: (id: string) => request<void>("PUT", `/tutors/${encodeURIComponent(id)}/favourite`),
  unsaveTutor: (id: string) => request<void>("DELETE", `/tutors/${encodeURIComponent(id)}/favourite`),
  tutorVideoUrl: (id: string) => `${BASE}/tutors/${encodeURIComponent(id)}/video`,
  myVideoUrl: () => `${BASE}/tutors/me/video`,
  adminVideoUrl: (id: string) => `${BASE}/admin/tutors/${encodeURIComponent(id)}/video`,
  uploadVideo: (file: File) => { const f = new FormData(); f.append("file", file); return request<{ video_status: string }>("POST", "/tutors/me/video", f) },
  deleteVideo: () => request<void>("DELETE", "/tutors/me/video"),
  decideVideo: (id: string, decision: "approve" | "reject", note = "") => request<{ video_status: string }>("POST", `/admin/tutors/${encodeURIComponent(id)}/video`, { decision, note }),
  setPackageDiscount: (discount: number) => request<{ package_discount: number }>("PUT", "/tutors/me/packages", { discount }),
  setPromotion: (kind: MyTutor["promo_kind"], percent = 0, trial_price = 0) => request<{ promo_kind: string; promo_percent: number; trial_price: number }>("PUT", "/tutors/me/promotion", { kind, percent, trial_price }),
  myLessonNote: (bookingId: string) => request<{ text: string; updated_at: string | null }>("GET", `/bookings/${encodeURIComponent(bookingId)}/my-note`),
  saveLessonNote: (bookingId: string, text: string) => request<{ text: string; updated_at: string | null }>("PUT", `/bookings/${encodeURIComponent(bookingId)}/my-note`, { text }),
  myCertificates: () => request<Certificate[]>("GET", "/certificates/me"),
  childCertificates: (childId: string) => request<Certificate[]>("GET", `/family/children/${encodeURIComponent(childId)}/certificates`),
  checkCertificate: (code: string) => request<CertificateCheck>("GET", `/certificates/check/${encodeURIComponent(code)}`),
  packages: (tutorId?: string) => request<LessonPackage[]>("GET", `/packages${tutorId ? `?tutor_id=${encodeURIComponent(tutorId)}` : ""}`),
  buyPackage: (body: { tutor_id: string; size: number; duration_minutes: number; subject: string; child_id?: string }) => request<LessonPackage>("POST", "/packages", body),
  cancelPackage: (id: string) => request<void>("DELETE", `/packages/${encodeURIComponent(id)}`),
  refundPackage: (id: string) => request<LessonPackage>("POST", `/packages/${encodeURIComponent(id)}/refund`),
  packageCheckout: (id: string, code?: string, gift_code?: string) => request<PaymentInfo>("POST", `/payments/packages/${encodeURIComponent(id)}/checkout`, code || gift_code ? { code: code ?? null, gift_code: gift_code ?? null } : undefined),
  // Group lessons
  groups: (subject?: string) => request<GroupCard[]>("GET", `/groups${subject ? `?subject=${encodeURIComponent(subject)}` : ""}`),
  tutorGroups: (tutorId: string) => request<GroupCard[]>("GET", `/tutors/${encodeURIComponent(tutorId)}/groups`),
  joinGroup: (id: string, note = "") => request<{ booking_id: string; status: string; payment_status: string }>("POST", `/groups/${encodeURIComponent(id)}/join`, { note }),
  myGroups: () => request<MyGroup[]>("GET", "/tutors/me/groups"),
  createGroup: (body: GroupIn) => request<MyGroup>("POST", "/tutors/me/groups", body),
  cancelGroup: (id: string, reason: string) => request<MyGroup>("POST", `/tutors/me/groups/${encodeURIComponent(id)}/cancel`, { reason }),
  completeGroup: (id: string) => request<MyGroup>("POST", `/tutors/me/groups/${encodeURIComponent(id)}/complete`),
  groupReport: (id: string, body: { covered: string; homework: string; how_it_went: HowItWent | null }) => request<MyGroup>("PUT", `/tutors/me/groups/${encodeURIComponent(id)}/report`, body),
  // Messages with tutors
  tutorThreads: () => request<MessageThread[]>("GET", "/messages"),
  unreadMessages: () => request<{ count: number }>("GET", "/messages/unread"),
  tutorThread: (id: string) => request<TutorThreadDetail>("GET", `/messages/${encodeURIComponent(id)}`),
  writeToTutor: (tutorId: string, body: string, childId?: string) => request<TutorThreadDetail>("POST", `/tutors/${encodeURIComponent(tutorId)}/messages`, { body, child_id: childId ?? null }),
  sendTutorMessage: (id: string, body: string) => request<TutorThreadDetail>("POST", `/messages/${encodeURIComponent(id)}`, { body }),
  blockThread: (id: string) => request<TutorThreadDetail>("POST", `/messages/${encodeURIComponent(id)}/block`),
  unblockThread: (id: string) => request<TutorThreadDetail>("POST", `/messages/${encodeURIComponent(id)}/unblock`),
  reportThread: (id: string, reason: string) => request<TutorThreadDetail>("POST", `/messages/${encodeURIComponent(id)}/report`, { reason }),
  reportedThreads: () => request<AdminThread[]>("GET", "/admin/messages/reported"),
  adminThread: (id: string) => request<AdminThread & { messages: TutorChatMessage[] }>("GET", `/admin/messages/${encodeURIComponent(id)}`),
  decideThread: (id: string, action: "close" | "reopen") => request<AdminThread>("POST", `/admin/messages/${encodeURIComponent(id)}`, { action }),
  // Calendar
  calendarFeed: () => request<CalendarFeed>("GET", "/calendar/feed"),
  newCalendarFeed: () => request<NewCalendarFeed>("POST", "/calendar/feed"),
  stopCalendarFeed: () => request<void>("DELETE", "/calendar/feed"),
  booking: (id: string) => request<Booking>("GET", `/bookings/${encodeURIComponent(id)}`),
  extraTimes: () => request<ExtraTime[]>("GET", "/tutors/me/extra-times"),
  addExtraTime: (start_at: string, end_at: string) => request<ExtraTime>("POST", "/tutors/me/extra-times", { start_at, end_at }),
  removeExtraTime: (id: string) => request<void>("DELETE", `/tutors/me/extra-times/${encodeURIComponent(id)}`),
  lessonFiles: (bookingId: string) => request<LessonFileInfo[]>("GET", `/bookings/${encodeURIComponent(bookingId)}/files`),
  shareLessonFile: (bookingId: string, file: File) => { const f = new FormData(); f.append("file", file); return request<LessonFileInfo>("POST", `/bookings/${encodeURIComponent(bookingId)}/files`, f) },
  groupFiles: (groupId: string) => request<LessonFileInfo[]>("GET", `/tutors/me/groups/${encodeURIComponent(groupId)}/files`),
  shareGroupFile: (groupId: string, file: File) => { const f = new FormData(); f.append("file", file); return request<LessonFileInfo>("POST", `/tutors/me/groups/${encodeURIComponent(groupId)}/files`, f) },
  removeLessonFile: (id: string) => request<void>("DELETE", `/lesson-files/${encodeURIComponent(id)}`),
  lessonFileUrl: (id: string) => `${BASE}/lesson-files/${encodeURIComponent(id)}`,
  myReferrals: () => request<MyReferrals>("GET", "/referrals/me"),
  // Moving a lesson, and a tutor who didn't come
  moveLesson: (id: string, start_at: string, note = "") => request<Booking>("POST", `/bookings/${encodeURIComponent(id)}/move`, { start_at, note }),
  answerMove: (id: string, requestId: string, decision: "accept" | "decline" | "withdraw") => request<Booking>("POST", `/bookings/${encodeURIComponent(id)}/move/${encodeURIComponent(requestId)}/${decision}`),
  tutorNoShow: (id: string, note = "") => request<Booking>("POST", `/bookings/${encodeURIComponent(id)}/no-show`, { note }),
  // Homework from tutors
  lessonHomework: (bookingId: string) => request<TutorHomework[]>("GET", `/bookings/${encodeURIComponent(bookingId)}/homework`),
  setLessonHomework: (bookingId: string, body: { title: string; instructions: string; due_at: string }) => request<TutorHomework>("POST", `/bookings/${encodeURIComponent(bookingId)}/homework`, body),
  groupHomework: (groupId: string) => request<TutorHomework[]>("GET", `/tutors/me/groups/${encodeURIComponent(groupId)}/homework`),
  setGroupHomework: (groupId: string, body: { title: string; instructions: string; due_at: string }) => request<TutorHomework>("POST", `/tutors/me/groups/${encodeURIComponent(groupId)}/homework`, body),
  removeHomework: (id: string) => request<void>("DELETE", `/homework/${encodeURIComponent(id)}`),
  markHomework: (id: string, submissionId: string, score: number | null, feedback: string) => request<TutorHomework>("POST", `/homework/${encodeURIComponent(id)}/submissions/${encodeURIComponent(submissionId)}/mark`, { score, feedback }),
  myHomework: () => request<TutorHomework[]>("GET", "/homework"),
  childHomework: (childId: string) => request<TutorHomework[]>("GET", `/family/children/${encodeURIComponent(childId)}/homework`),
  handInHomework: (id: string, text: string, file?: File | null, removeFile = false) => {
    const f = new FormData(); f.append("text", text); if (file) f.append("file", file); if (removeFile) f.append("remove_file", "true")
    return request<TutorHomework>("PUT", `/homework/${encodeURIComponent(id)}/submission`, f)
  },
  homeworkFileUrl: (submissionId: string) => `${BASE}/homework-submissions/${encodeURIComponent(submissionId)}/file`,
  // Missed-lesson disputes
  disputeLesson: (bookingId: string, note: string) => request<Booking>("POST", `/bookings/${encodeURIComponent(bookingId)}/dispute`, { note }),
  disputes: () => request<Dispute[]>("GET", "/admin/disputes"),
  decideDispute: (id: string, decision: "refund" | "pay_tutor", note: string) => request<Dispute>("POST", `/admin/disputes/${encodeURIComponent(id)}/decide`, { decision, note }),
  // Group waiting list
  waitForSeat: (groupId: string) => request<GroupCard>("POST", `/groups/${encodeURIComponent(groupId)}/waitlist`),
  leaveWaitlist: (groupId: string) => request<GroupCard>("DELETE", `/groups/${encodeURIComponent(groupId)}/waitlist`),
  // Gifts
  gifts: () => request<MyGifts>("GET", "/gifts"),
  buyGift: (body: { amount_birr: number; recipient_name: string; recipient_email: string | null; message: string }) => request<PaymentInfo>("POST", "/gifts", body),
  claimGift: (code: string) => request<Gift>("POST", "/gifts/claim", { code }),
  // Earnings by month
  earningsMonths: () => request<EarningMonths>("GET", "/payments/earnings/months"),
  earningsStatementUrl: (year: number) => `${BASE}/payments/earnings/statement?year=${year}`,
  // Study plan
  studyPlan: () => request<StudyPlanView>("GET", "/study-plan"),
  studyPlanOptions: () => request<PlanOption[]>("GET", "/study-plan/options"),
  saveStudyPlan: (body: { exam_name: string; exam_date: string; grade_subject_ids: string[]; minutes_per_day: number; days: string; reminder_hour: number | null }) => request<StudyPlanView>("PUT", "/study-plan", body),
  removeStudyPlan: () => request<void>("DELETE", "/study-plan"),
  lessonIcsUrl: (bookingId: string) => `${BASE}/bookings/${encodeURIComponent(bookingId)}/calendar.ics`,
  // Discount codes
  checkCode: (code: string, purpose: "lesson" | "package" | "membership") => request<{ code: string; percent: number }>("POST", "/discounts/check", { code, purpose }),
  discountCodes: () => request<DiscountCode[]>("GET", "/admin/discounts"),
  createCode: (body: { code: string; percent: number; applies_to: string; max_uses: number | null; ends_at: string | null; note: string }) => request<DiscountCode>("POST", "/admin/discounts", body),
  editCode: (id: string, body: { active?: boolean; max_uses?: number | null; ends_at?: string | null; note?: string }) => request<DiscountCode>("PATCH", `/admin/discounts/${encodeURIComponent(id)}`, body),
  myReviews: () => request<MyReview[]>("GET", "/tutors/me/reviews"),
  replyToReview: (id: string, text: string) => request<MyReview>("PUT", `/tutors/me/reviews/${encodeURIComponent(id)}/reply`, { text }),
  adminReviews: (hidden?: boolean) => request<AdminReview[]>("GET", `/admin/tutors/reviews${hidden === undefined ? "" : `?hidden=${hidden}`}`),
  hideReview: (id: string) => request<void>("POST", `/admin/tutors/reviews/${encodeURIComponent(id)}/hide`),
  showReview: (id: string) => request<void>("POST", `/admin/tutors/reviews/${encodeURIComponent(id)}/show`),
  adminTutors: (status?: string) => request<AdminTutor[]>("GET", `/admin/tutors${status ? `?status=${status}` : ""}`),
  decideTutorDocument: (id: string, status: "accepted" | "rejected") => request<TutorDocument>("POST", `/admin/tutors/documents/${encodeURIComponent(id)}`, { status }),
  reviewTutorApplication: (id: string, body: { decision: "approve" | "reject" | "suspend"; comment: string; minors_cleared: boolean }) => request<AdminTutor>("POST", `/admin/tutors/${encodeURIComponent(id)}/review`, body),
  tutorDocumentUrl: (id: string) => `${BASE}/admin/tutors/documents/${encodeURIComponent(id)}/file`,

  // Payments
  paymentsConfig: () => request<PaymentsConfig>("GET", "/payments/config"),
  checkout: (bookingId: string, code?: string, gift_code?: string) => request<PaymentInfo>("POST", `/payments/bookings/${encodeURIComponent(bookingId)}/checkout`, code || gift_code ? { code: code ?? null, gift_code: gift_code ?? null } : undefined),
  paymentStatus: (id: string) => request<PaymentInfo>("GET", `/payments/${encodeURIComponent(id)}/status`),
  earnings: () => request<Earnings>("GET", "/payments/earnings"),
  setPayoutAccount: (body: { method: "bank" | "telebirr"; bank_name: string; account_name: string; account_number: string }) => request<Earnings["account"]>("PUT", "/payments/payout-account", body),
  requestPayout: (amount_cents: number) => request<Payout>("POST", "/payments/payouts", { amount_cents }),
  financeSummary: () => request<FinanceSummary>("GET", "/finance/summary"),
  financePayments: (status?: string) => request<FinancePayment[]>("GET", `/finance/payments${status ? `?status=${status}` : ""}`),
  financePayouts: (status?: string) => request<Payout[]>("GET", `/finance/payouts${status ? `?status=${status}` : ""}`),
  revealPayoutAccount: (id: string) => request<{ method: string; bank_name: string; account_name: string; account_number: string }>("GET", `/finance/payouts/${encodeURIComponent(id)}/account`),
  markPayoutPaid: (id: string, reference: string) => request<Payout>("POST", `/finance/payouts/${encodeURIComponent(id)}/paid`, { reference }),
  rejectPayout: (id: string, note: string) => request<Payout>("POST", `/finance/payouts/${encodeURIComponent(id)}/reject`, { note }),
  markRefunded: (id: string, reference: string) => request<FinancePayment>("POST", `/finance/payments/${encodeURIComponent(id)}/refunded`, { reference }),

  // Membership
  plans: () => request<Plan[]>("GET", "/membership/plans"),
  myMembership: () => request<MyMembership>("GET", "/membership/me"),
  buyPlan: (plan_key: string, for_user_id?: string, code?: string) => request<PaymentInfo>("POST", "/membership/checkout", { plan_key, for_user_id: for_user_id ?? null, code: code || null }),
  adminPlans: () => request<Plan[]>("GET", "/admin/membership/plans"),
  editPlan: (key: string, body: Omit<Plan, "key">) => request<Plan>("PUT", `/admin/membership/plans/${encodeURIComponent(key)}`, body),

  // Reports & moderation
  setMyPhoto: (file: File) => { const f = new FormData(); f.append("file", file); return request<Me>("PUT", "/me/photo", f) },
  removeMyPhoto: () => request<Me>("DELETE", "/me/photo"),
  setChildPhoto: (childId: string, file: File) => { const f = new FormData(); f.append("file", file); return request<{ photo_url: string | null }>("PUT", `/family/children/${encodeURIComponent(childId)}/photo`, f) },
  removeChildPhoto: (childId: string) => request<{ photo_url: null }>("DELETE", `/family/children/${encodeURIComponent(childId)}/photo`),
  competitions: () => request<Competition[]>("GET", "/competitions"),
  registerCompetition: (id: string, show_name: boolean) => request<Competition>("POST", `/competitions/${encodeURIComponent(id)}/register`, { show_name }),
  startCompetition: (id: string) => request<{ id: string }>("POST", `/competitions/${encodeURIComponent(id)}/start`),
  competitionResults: (id: string) => request<CompetitionResults>("GET", `/competitions/${encodeURIComponent(id)}/results`),
  adminCompetitions: () => request<Competition[]>("GET", "/admin/competitions"),
  createCompetition: (body: CompetitionInput) => request<Competition>("POST", "/admin/competitions", body),
  competitionAction: (id: string, action: "publish" | "cancel" | "publish-results") => request<Competition>("POST", `/admin/competitions/${encodeURIComponent(id)}/${action}`),
  myAchievements: () => request<Achievements>("GET", "/achievements/me"),
  myClasses: () => request<MyClasses>("GET", "/classes/me"),
  classBoard: (id: string) => request<ClassBoard>("GET", `/classes/${encodeURIComponent(id)}/board`),
  setOnBoard: (membershipId: string, on_board: boolean) => request<{ on_board: boolean }>("PUT", `/classes/memberships/${encodeURIComponent(membershipId)}/board`, { on_board }),
  placementSubjects: () => request<Array<{ id: string; name: string; grades: number[] }>>("GET", "/placement/subjects"),
  startPlacement: (subject_id: string, start_grade: number) => request<PlacementTest>("POST", "/placement", { subject_id, start_grade }),
  placementAnswer: (id: string, body: ExamResponse & { question_id: string }) => request<PlacementTest>("POST", `/placement/${encodeURIComponent(id)}/answer`, body),
  myPlacements: () => request<Array<{ id: string; subject_id: string; subject: string; result_grade: number; finished_at: string | null }>>("GET", "/placement/me"),
  classNotes: (classId: string) => request<ClassNote[]>("GET", `/classes/${encodeURIComponent(classId)}/announcements`),
  postClassNote: (classId: string, text: string) => request<ClassNote>("POST", `/classes/${encodeURIComponent(classId)}/announcements`, { text }),
  deleteClassNote: (classId: string, id: string) => request<void>("DELETE", `/classes/${encodeURIComponent(classId)}/announcements/${encodeURIComponent(id)}`),
  duelOpponents: (classId: string) => request<{ enough_questions: boolean; opponents: Array<{ membership_id: string; name: string }> }>("GET", `/classes/${encodeURIComponent(classId)}/duel-opponents`),
  challenge: (class_id: string, membership_id: string) => request<DuelCard>("POST", "/duels", { class_id, membership_id }),
  myDuels: () => request<DuelCard[]>("GET", "/duels"),
  duel: (id: string) => request<DuelCard>("GET", `/duels/${encodeURIComponent(id)}`),
  startDuel: (id: string) => request<DuelCard & { items: AttemptQuestion[]; started_at: string; max_seconds: number }>("POST", `/duels/${encodeURIComponent(id)}/start`),
  finishDuel: (id: string, answers: Array<ExamResponse & { question_id: string }>) => request<DuelCard>("POST", `/duels/${encodeURIComponent(id)}/finish`, { answers }),
  declineDuel: (id: string) => request<DuelCard>("POST", `/duels/${encodeURIComponent(id)}/decline`),
  myGoal: () => request<WeeklyGoal>("GET", "/goals/me"),
  setMyGoal: (body: { kind: GoalKind; target: number }) => request<WeeklyGoal>("PUT", "/goals/me", body),
  removeMyGoal: () => request<void>("DELETE", "/goals/me"),
  useStreakFreeze: () => request<WeeklyGoal>("POST", "/goals/freeze"),
  childGoal: (childId: string) => request<WeeklyGoal>("GET", `/family/children/${encodeURIComponent(childId)}/goal`),
  setChildGoal: (childId: string, body: { kind: GoalKind; target: number }) => request<WeeklyGoal>("PUT", `/family/children/${encodeURIComponent(childId)}/goal`, body),
  setClassSharing: (membershipId: string, share: boolean) => request<{ shares_week: boolean }>("PUT", `/classes/memberships/${encodeURIComponent(membershipId)}/sharing`, { share }),
  guardianClasses: () => request<Array<{ membership_id: string; child: string; class_name: string; teacher: string; grade_subject: GsLabel; shares_week: boolean; on_board?: boolean; board_on?: boolean; class_id?: string; announcements?: ClassNote[] }>>("GET", "/classes/guardian-classes"),
  joinClass: (code: string) => request<{ status: "active" | "pending_guardian"; class_name: string }>("POST", "/classes/join", { code }),
  leaveClass: (id: string) => request<{ status: string }>("POST", `/classes/${encodeURIComponent(id)}/leave`),
  teachingClasses: () => request<ClassCard[]>("GET", "/classes/teaching"),
  classGradeSubjects: () => request<Array<{ id: string; grade: number; subject: string }>>("GET", "/classes/grade-subjects"),
  createClass: (body: { name: string; grade_subject_id: string | null }) => request<ClassCard>("POST", "/classes", body),
  classReport: (id: string) => request<ClassReport>("GET", `/classes/${encodeURIComponent(id)}/report`),
  classDetail: (id: string) => request<ClassDetail>("GET", `/classes/${encodeURIComponent(id)}`),
  updateClass: (id: string, body: { name?: string; status?: "active" | "archived"; leaderboard_on?: boolean; duels_on?: boolean }) => request<ClassCard>("PATCH", `/classes/${encodeURIComponent(id)}`, body),
  newClassCode: (id: string) => request<ClassCard>("POST", `/classes/${encodeURIComponent(id)}/new-code`),
  removeClassStudent: (id: string, studentId: string) => request<ClassCard>("DELETE", `/classes/${encodeURIComponent(id)}/students/${encodeURIComponent(studentId)}`),
  homeworkOptions: (id: string) => request<{ assessments: Array<{ id: string; title: string; kind: string }>; chapters: Array<{ id: string; title: string; number: number; textbook: string }> }>("GET", `/classes/${encodeURIComponent(id)}/homework-options`),
  setHomework: (id: string, body: { kind: "assessment" | "chapter_practice"; target_id: string; instructions: string; due_at: string | null }) => request<HomeworkBase>("POST", `/classes/${encodeURIComponent(id)}/homework`, body),
  deleteHomework: (id: string, hwId: string) => request<{ deleted: boolean }>("DELETE", `/classes/${encodeURIComponent(id)}/homework/${encodeURIComponent(hwId)}`),
  familyWeek: () => request<{ children: FamilyWeekChild[] }>("GET", "/family/weekly"),
  guardianClassRequests: () => request<GuardianClassRequest[]>("GET", "/classes/guardian-requests"),
  decideClassRequest: (membershipId: string, decision: "allow" | "decline") => request<{ status: string }>("POST", `/classes/memberships/${encodeURIComponent(membershipId)}/guardian`, { decision }),
  notices: (limit?: number) => request<{ items: Notice[]; unread: number }>("GET", limit ? `/notices?limit=${limit}` : "/notices"),
  readNotices: (ids?: string[]) => request<{ unread: number }>("POST", "/notices/read", ids ? { ids } : {}),
  childAchievements: (childId: string) => request<Achievements>("GET", `/family/children/${encodeURIComponent(childId)}/achievements`),
  myReport: (days: 7 | 30) => request<LearnerReport>("GET", `/reports/me?days=${days}`),
  childReport: (childId: string, days: 7 | 30) => request<LearnerReport>("GET", `/family/children/${encodeURIComponent(childId)}/report?days=${days}`),
  reportContent: (body: { target_type: ModReport["target_type"]; target_id: string; reason: ReportReason; details: string }) => request<{ id: string; status: string }>("POST", "/moderation/reports", body),
  moderationReports: (status: "open" | "resolved" | "dismissed") => request<ModReport[]>("GET", `/admin/moderation/reports?status=${status}`),
  resolveReport: (id: string, body: { decision: "resolved" | "dismissed"; note: string; hide_review: boolean }) => request<ModReport>("POST", `/admin/moderation/reports/${encodeURIComponent(id)}/resolve`, body),
  adminSystem: () => request<SystemStatus>("GET", "/admin/system"),
  adminOverview: (days: 7 | 30 | 90) => request<Overview>("GET", `/admin/overview?days=${days}`),

  // Your data
  siltignaGuide: (lang = "en") => request<SiltignaGuide>("GET", `/siltigna/guide?lang=${encodeURIComponent(lang)}`),
  deletionCheck: () => request<{ can_delete: boolean; problems: string[] }>("GET", "/me/deletion-check"),
  deleteAccount: (password: string) => request<void>("POST", "/me/delete", { password, confirm: "DELETE" }),
  deleteChildAccount: (childId: string, password: string) => request<void>("POST", `/family/children/${encodeURIComponent(childId)}/delete`, { password, confirm: "DELETE" }),
  exportUrl: () => `${BASE}/me/export`,

  // Admin — AI
  aiProviders: () => request<AIProvider[]>("GET", "/admin/ai/providers"),
  updateAIProvider: (key: string, body: Record<string, unknown>) => request<AIProvider>("PATCH", `/admin/ai/providers/${encodeURIComponent(key)}`, body),
  testAIProvider: (key: string) =>
    request<{ ok: boolean; model: string | null; latency_ms: number; reply: Record<string, unknown> | null; error: string | null }>("POST", `/admin/ai/providers/${encodeURIComponent(key)}/test`, {}),
  aiUsage: (days: number) => request<UsageReport>("GET", `/admin/ai/usage?days=${days}`),

  // Admin
  adminUsers: (q: string, offset: number) =>
    request<Page<AdminUser>>("GET", `/admin/users?limit=25&offset=${offset}${q ? `&q=${encodeURIComponent(q)}` : ""}`),
  grantRole: (userId: string, role: string) => request<AdminUser>("POST", `/admin/users/${encodeURIComponent(userId)}/roles`, { role }),
  revokeRole: (userId: string, role: string) =>
    request<AdminUser>("DELETE", `/admin/users/${encodeURIComponent(userId)}/roles/${encodeURIComponent(role)}`),
  setActive: (userId: string, is_active: boolean) => request<AdminUser>("PATCH", `/admin/users/${encodeURIComponent(userId)}/active`, { is_active }),
  auditLogs: (offset: number) => request<Page<AuditEntry>>("GET", `/admin/audit-logs?limit=50&offset=${offset}`),
}
