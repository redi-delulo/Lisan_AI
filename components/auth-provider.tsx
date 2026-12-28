"use client"

import { createContext, ReactNode, useCallback, useContext, useEffect, useState } from "react"

import { api, ApiError, Me } from "@/lib/api"
import { applyReadingPrefs, loadLocalReadingPrefs } from "@/lib/reading-prefs"

interface AuthState {
  user: Me | null
  loading: boolean
  /** True when the server could not be reached while checking the session. */
  offline: boolean
  refresh: () => Promise<void>
  setUser: (user: Me | null) => void
  signOut: () => Promise<void>
  can: (permission: string) => boolean
}

const AuthContext = createContext<AuthState | null>(null)

/** `initial` comes from the server (lib/server-session.ts): the person is already known when the page arrives.
 * undefined = the server could not check, so the browser asks as before. */
export function AuthProvider({ children, initial }: { children: ReactNode; initial?: Me | null }) {
  const [user, setUser] = useState<Me | null>(initial ?? null)
  const [loading, setLoading] = useState(initial === undefined)
  const [offline, setOffline] = useState(false)

  const refresh = useCallback(async () => {
    try {
      const session = await api.me()
      setUser(session.user)
      setOffline(false)
    } catch (error) {
      setUser(null)
      setOffline(error instanceof ApiError && (error.status === 0 || error.status >= 500))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    applyReadingPrefs(loadLocalReadingPrefs()) // guests and first paint
    if (initial === undefined) void refresh()
    // eslint-disable-next-line react-hooks/exhaustive-deps -- only on first load
  }, [refresh])

  // Signed-in users get their saved reading preferences on every device.
  useEffect(() => {
    if (user) applyReadingPrefs(user.profile)
  }, [user])

  const signOut = useCallback(async () => {
    try {
      await api.logout()
    } finally {
      setUser(null)
    }
  }, [])

  const can = useCallback((permission: string) => Boolean(user?.permissions.includes(permission)), [user])

  return <AuthContext.Provider value={{ user, loading, offline, refresh, setUser, signOut, can }}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>")
  return ctx
}
