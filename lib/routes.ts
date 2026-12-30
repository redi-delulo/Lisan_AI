/** URL segments the web app serves. Anything else is a 404. Shared by server and client code. */
export const SCREEN_KEYS = [
  "home", "dashboard", "learn", "school", "ai-tutor", "chat", "tutors", "pricing", "about", "profile", "admin",
  "help", "practice", "siltigna", "review", "content", "exams", "bookings", "messages", "lesson", "teach", "tutor-verification", "earnings", "finance", "progress", "study-plan", "certificates", "verify", "word-review", "placement", "notices", "classes", "competitions", "privacy", "terms", "family", "family-invite", "signin", "signup", "verify-email", "forgot-password", "reset-password", "change-password",
] as const

export function isScreen(page: string): boolean {
  return (SCREEN_KEYS as readonly string[]).includes(page)
}
