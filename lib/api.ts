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
}

export interface Me {
  id: string
  email: string
  email_verified: boolean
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

export interface TutorFeedback {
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

export interface AdminUser {
  id: string
  email: string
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
  constructor(public status: number, message: string) {
    super(message)
  }
}

const BASE = "/api/v1"

function readCookie(name: string): string | null {
  if (typeof document === "undefined") return null
  const match = document.cookie.split("; ").find((row) => row.startsWith(`${name}=`))
  return match ? decodeURIComponent(match.split("=")[1]) : null
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = { Accept: "application/json" }
  if (body !== undefined) headers["Content-Type"] = "application/json"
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
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, "Cannot reach the server. Please check your internet connection.")
  }

  if (response.status === 204) return undefined as T
  const data = await response.json().catch(() => null)
  if (!response.ok) {
    const detail = data && typeof data.detail === "string" ? data.detail : "Something went wrong. Please try again."
    throw new ApiError(response.status, detail)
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
    preferred_language: LanguageCode
    learning_language: LanguageCode | null
    time_zone: string
  }) => request<SessionResponse>("POST", "/auth/signup", body),
  login: (email: string, password: string) => request<SessionResponse>("POST", "/auth/login", { email, password, client: "web" }),
  logout: () => request<void>("POST", "/auth/logout"),
  verifyEmail: (token: string) => request<void>("POST", "/auth/verify-email", { token }),
  resendVerification: () => request<void>("POST", "/auth/resend-verification"),
  forgotPassword: (email: string) => request<{ message: string }>("POST", "/auth/forgot-password", { email }),
  resetPassword: (token: string, new_password: string) => request<void>("POST", "/auth/reset-password", { token, new_password }),
  changePassword: (current_password: string, new_password: string) =>
    request<void>("POST", "/auth/change-password", { current_password, new_password }),

  // Account
  updateProfile: (body: Partial<Omit<Profile, "learning_language">> & { learning_language?: string }) =>
    request<Me>("PATCH", "/me/profile", body),

  // AI tutor
  aiStatus: () => request<{ available: boolean }>("GET", "/ai/status"),
  conversations: () => request<Conversation[]>("GET", "/ai/conversations"),
  createConversation: (body: { learning_language: LanguageCode; explanation_language: LanguageCode; level: Level }) =>
    request<Conversation>("POST", "/ai/conversations", body),
  messages: (conversationId: string) => request<ChatMessage[]>("GET", `/ai/conversations/${encodeURIComponent(conversationId)}/messages`),
  sendMessage: (conversationId: string, content: string) =>
    request<ChatMessage[]>("POST", `/ai/conversations/${encodeURIComponent(conversationId)}/messages`, { content }),

  // Admin
  adminUsers: (q: string, offset: number) =>
    request<Page<AdminUser>>("GET", `/admin/users?limit=25&offset=${offset}${q ? `&q=${encodeURIComponent(q)}` : ""}`),
  grantRole: (userId: string, role: string) => request<AdminUser>("POST", `/admin/users/${encodeURIComponent(userId)}/roles`, { role }),
  revokeRole: (userId: string, role: string) =>
    request<AdminUser>("DELETE", `/admin/users/${encodeURIComponent(userId)}/roles/${encodeURIComponent(role)}`),
  setActive: (userId: string, is_active: boolean) => request<AdminUser>("PATCH", `/admin/users/${encodeURIComponent(userId)}/active`, { is_active }),
  auditLogs: (offset: number) => request<Page<AuditEntry>>("GET", `/admin/audit-logs?limit=50&offset=${offset}`),
}
