"use client"

/**
 * Live video lesson room (LiveKit). The join pass comes from our backend for one confirmed lesson; the LiveKit
 * code is loaded only on this page. Lessons are not recorded. Low-bandwidth friendly: 360p video, simulcast, and
 * "join with camera off" for audio-only lessons.
 */
import Link from "next/link"
import { useSearchParams } from "next/navigation"
import { useCallback, useEffect, useRef, useState } from "react"
import type { Participant, RemoteTrack, Room, Track } from "livekit-client"
import { ArrowLeft, Loader2, LogOut, MessageSquare, PenLine, Mic, MicOff, MonitorUp, MonitorX, Send, ShieldCheck, Video, VideoOff, WifiOff } from "lucide-react"

import { Card, ErrorState, LoadingState } from "@/components/shell"
import { LessonWhiteboard } from "@/components/lesson-whiteboard"
import { useT } from "@/components/i18n-provider"
import { api, ApiError, Booking, CallInfo } from "@/lib/api"
import { cn } from "@/lib/utils"
import { useDataSaver } from "@/lib/data-saver"
import { BOARD_TOPIC, BoardItem, BoardMessage, apply, readMessage, stateParts } from "@/lib/whiteboard"

type Phase = "ready" | "joining" | "in" | "reconnecting" | "left" | "ended"
type ChatLine = { id: number; name: string; role: string; text: string; mine: boolean }

const CHAT_TOPIC = "lisan-chat"
const CHAT_MAX = 500
// In lessons with a student under 18, contact details stay inside Lisan: no links, emails or phone numbers.
const CONTACT = /(https?:\/\/|www\.|\b[\w.+-]+@[\w-]+\.[\w.-]+|(?:\+|\b)\d[\d\s().-]{6,}\d)/i
export function blockedForChild(text: string): boolean { return CONTACT.test(text) }
type Tile = { id: string; name: string; role: string; local: boolean; video: Track | null; micOn: boolean; camOn: boolean; speaking: boolean; screen?: boolean }

const ROLE_LABEL: Record<string, string> = { tutor: "Tutor", student: "Student", guardian: "Parent" }

function roleOf(p: Participant): string {
  try { return (JSON.parse(p.metadata || "{}") as { role?: string }).role || "" } catch { return "" }
}

function VideoTile({ tile }: { tile: Tile }) {
  const t = useT()
  const ref = useRef<HTMLVideoElement>(null)
  useEffect(() => {
    const el = ref.current
    if (!el || !tile.video) return
    tile.video.attach(el)
    return () => { tile.video?.detach(el) }
  }, [tile.video, tile.camOn])
  return (
    <div className={cn("relative aspect-video overflow-hidden rounded-xl bg-[var(--navy)]", tile.speaking && "ring-4 ring-[var(--orange)]")}>
      {tile.video && tile.camOn
        ? <video ref={ref} autoPlay playsInline muted={tile.local} className={cn("h-full w-full", tile.screen ? "object-contain" : "object-cover", tile.local && !tile.screen && "-scale-x-100")} />
        : <div className="flex h-full items-center justify-center"><span className="flex h-16 w-16 items-center justify-center rounded-full bg-white/15 text-2xl font-black text-white">{(tile.name || "?").slice(0, 1).toUpperCase()}</span></div>}
      <div className="absolute inset-x-2 bottom-2 flex items-center gap-2">
        <span className="rounded-lg bg-black/60 px-2 py-1 text-xs font-bold text-white" dir="auto">
          {tile.screen ? t("{name}'s screen", { name: tile.local ? t("you") : tile.name }) : <>{tile.name}{tile.local ? ` (${t("you")})` : ""}{ROLE_LABEL[tile.role] ? ` · ${t(ROLE_LABEL[tile.role])}` : ""}</>}
        </span>
        {!tile.screen && !tile.micOn && <span className="rounded-lg bg-black/60 p-1 text-white" title={t("Microphone off")}><MicOff className="h-3.5 w-3.5" /><span className="sr-only">{t("Microphone off")}</span></span>}
      </div>
    </div>
  )
}

export function LessonScreen() {
  const t = useT()
  const params = useSearchParams()
  const id = params?.get("booking") || ""
  const [booking, setBooking] = useState<Booking | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [phase, setPhase] = useState<Phase>("ready")
  const [error, setError] = useState<string | null>(null)
  const [note, setNote] = useState<string | null>(null)
  const saver = useDataSaver()
  const [camWanted, setCamWanted] = useState(true)
  const saverRef = useRef(saver)
  // Data saver: start with the camera off (the choice can still be changed before joining).
  useEffect(() => { saverRef.current = saver; if (saver) setCamWanted(false) }, [saver])
  const [micWanted, setMicWanted] = useState(true)
  const [tiles, setTiles] = useState<Tile[]>([])
  const [info, setInfo] = useState<CallInfo | null>(null)
  const [chat, setChat] = useState<ChatLine[]>([])
  const [sharing, setSharing] = useState(false)
  const [board, setBoard] = useState<BoardItem[]>([])
  const [boardOpen, setBoardOpen] = useState(false)
  const [boardNew, setBoardNew] = useState(false)
  const boardRef = useRef<BoardItem[]>([])
  const boardOpenRef = useRef(false)
  useEffect(() => { boardRef.current = board }, [board])
  useEffect(() => { boardOpenRef.current = boardOpen; if (boardOpen) setBoardNew(false) }, [boardOpen])
  // Browsers on phones and tablets can't share a screen; parents don't share one (the pass doesn't allow it).
  const canShare = typeof navigator !== "undefined" && typeof navigator.mediaDevices?.getDisplayMedia === "function"
  const [draft, setDraft] = useState("")
  const [chatNote, setChatNote] = useState<string | null>(null)
  const chatId = useRef(0)
  const roomRef = useRef<Room | null>(null)
  const audioRef = useRef<HTMLDivElement>(null)

  // Find this lesson among the user's own lessons or their children's (parents).
  useEffect(() => {
    if (!id) { setLoadError("This lesson link is not complete. Open it from Lessons."); return }
    api.bookings().then(async (mine) => {
      let b = mine.find((x) => x.id === id) || null
      if (!b) {
        const kids = await api.children().catch(() => [])
        for (const k of kids) {
          b = (await api.childBookings(k.id).catch(() => [])).find((x) => x.id === id) || null
          if (b) break
        }
      }
      if (!b) b = await api.booking(id).catch(() => null)  // a seat in a group lesson the tutor teaches
      if (b) setBooking(b)
      else setLoadError("Lesson not found.")
    }).catch((e) => setLoadError(e instanceof ApiError ? e.message : "Something went wrong. Please try again."))
  }, [id])

  const refresh = useCallback(() => {
    const room = roomRef.current
    if (!room) return
    const people: Participant[] = [room.localParticipant, ...Array.from(room.remoteParticipants.values())]
    const screens: Tile[] = people.flatMap((p) => {
      const pub = Array.from(p.trackPublications.values()).find((x) => x.source === "screen_share")
      return pub?.track ? [{ id: `${p.identity}:screen`, name: p.name || "", role: p.identity.split(":")[0], local: p === room.localParticipant,
        video: pub.track, camOn: !pub.isMuted, micOn: true, speaking: false, screen: true }] : []
    })
    setSharing(room.localParticipant.isScreenShareEnabled)
    setTiles([...screens, ...people.map((p) => {
      const cam = Array.from(p.trackPublications.values()).find((pub) => pub.source === "camera")
      return {
        id: p.identity, name: p.name || "", role: p.identity.split(":")[0] || roleOf(p), local: p === room.localParticipant,
        video: cam?.track ?? null, camOn: !!cam?.track && !cam.isMuted, micOn: p.isMicrophoneEnabled, speaking: p.isSpeaking,
      }
    })])
  }, [])

  const leave = useCallback(async (why: Phase = "left") => {
    const room = roomRef.current
    roomRef.current = null
    if (room) await room.disconnect().catch(() => {})
    if (audioRef.current) audioRef.current.innerHTML = ""
    setTiles([])
    setChat([])
    setBoard([])
    setBoardOpen(false)
    setPhase(why)
  }, [])

  useEffect(() => () => { void roomRef.current?.disconnect() }, [])

  // Close the room on our side when the lesson time is over.
  useEffect(() => {
    if (!info || (phase !== "in" && phase !== "reconnecting")) return
    const ms = new Date(info.expires_at).getTime() - Date.now()
    const timer = window.setTimeout(() => void leave("ended"), Math.max(0, ms))
    return () => window.clearTimeout(timer)
  }, [info, phase, leave])

  async function connect(pass: CallInfo): Promise<void> {
    setInfo(pass)
    const lk = await import("livekit-client")
    const room = new lk.Room({
      adaptiveStream: true, dynacast: true,
      videoCaptureDefaults: { resolution: lk.VideoPresets.h360.resolution },
      publishDefaults: { simulcast: true, videoSimulcastLayers: [lk.VideoPresets.h180] },
    })
    room
      .on(lk.RoomEvent.TrackSubscribed, (track: RemoteTrack, pub: import("livekit-client").RemoteTrackPublication) => {
        if (track.kind === lk.Track.Kind.Audio && audioRef.current) audioRef.current.appendChild(track.attach())
        // Data saver: cameras in low quality; a shared screen stays sharp so it can be read.
        if (saverRef.current && track.kind === lk.Track.Kind.Video && pub.source === lk.Track.Source.Camera) pub.setVideoQuality(lk.VideoQuality.LOW)
        refresh()
      })
      .on(lk.RoomEvent.TrackUnsubscribed, (track: RemoteTrack) => { track.detach().forEach((el) => el.remove()); refresh() })
      .on(lk.RoomEvent.ParticipantConnected, (p: Participant) => {
        refresh()
        // The tutor's board is the one everyone sees: send it to whoever has just joined.
        if (pass.role === "tutor" && boardRef.current.length) {
          for (const part of stateParts(boardRef.current)) {
            void room.localParticipant.publishData(new TextEncoder().encode(JSON.stringify(part)), { reliable: true, topic: BOARD_TOPIC, destinationIdentities: [p.identity] }).catch(() => {})
          }
        }
      })
      .on(lk.RoomEvent.ParticipantDisconnected, refresh)
      .on(lk.RoomEvent.TrackMuted, refresh)
      .on(lk.RoomEvent.TrackUnmuted, refresh)
      .on(lk.RoomEvent.LocalTrackPublished, refresh)
      .on(lk.RoomEvent.LocalTrackUnpublished, refresh)
      .on(lk.RoomEvent.ActiveSpeakersChanged, refresh)
      .on(lk.RoomEvent.DataReceived, (payload: Uint8Array, from?: Participant, _kind?: unknown, topic?: string) => {
        if (topic === BOARD_TOPIC && from) {
          try {
            const msg = readMessage(JSON.parse(new TextDecoder().decode(payload)), from.identity)
            if (msg) { setBoard((b) => apply(b, msg, from.identity)); if (msg.t === "item" && !boardOpenRef.current) setBoardNew(true) }
          } catch { /* not a board message */ }
          return
        }
        if (topic !== CHAT_TOPIC || !from) return
        try {
          const text = String((JSON.parse(new TextDecoder().decode(payload)) as { text?: unknown }).text ?? "").slice(0, CHAT_MAX).trim()
          if (text) setChat((c) => [...c.slice(-99), { id: ++chatId.current, name: from.name || "", role: from.identity.split(":")[0], text, mine: false }])
        } catch { /* not a chat message */ }
      })
      .on(lk.RoomEvent.Reconnecting, () => setPhase("reconnecting"))
      .on(lk.RoomEvent.Reconnected, () => { setPhase("in"); refresh() })
      .on(lk.RoomEvent.Disconnected, () => { if (roomRef.current === room) { roomRef.current = null; setTiles([]); setPhase("left") } })
    try {
      await room.connect(pass.url, pass.token)
    } catch (e) {
      await room.disconnect().catch(() => {})
      throw e
    }
    roomRef.current = room
    setPhase("in")
    refresh()
    try {
      await room.localParticipant.setMicrophoneEnabled(micWanted)
      await room.localParticipant.setCameraEnabled(camWanted)
    } catch {
      setNote("Lisan can't use your camera or microphone. Allow them in your browser settings, or join with them off.")
    }
    refresh()
  }

  async function join() {
    setPhase("joining")
    setError(null)
    setNote(null)
    let pass: CallInfo
    try {
      pass = await api.joinCall(id)
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Something went wrong. Please try again.")
      setPhase("ready")
      return
    }
    try {
      await connect(pass)
      return
    } catch { /* the main call server could not be reached */ }
    if (pass.has_backup) {
      setNote("Trying the backup video server…")
      try {
        await connect(await api.joinCall(id, true))
        setNote(null)
        return
      } catch { /* fall through */ }
    }
    setNote(null)
    setError("We couldn't connect to the video lesson. Check your internet connection and try again.")
    setPhase("ready")
  }

  function sendBoard(msg: BoardMessage) {
    const room = roomRef.current
    if (!room) return
    setBoard((b) => apply(b, msg, room.localParticipant.identity))
    room.localParticipant.publishData(new TextEncoder().encode(JSON.stringify(msg)), { reliable: true, topic: BOARD_TOPIC })
      .catch(() => setNote("The whiteboard could not be sent. Check your connection."))
  }

  async function toggleShare() {
    const lp = roomRef.current?.localParticipant
    if (!lp) return
    try {
      await lp.setScreenShareEnabled(!lp.isScreenShareEnabled, { audio: false, resolution: { width: 1920, height: 1080, frameRate: 15 } })
      setNote(null)
    } catch (e) {
      // Pressing Cancel in the browser's own "choose what to share" window is not an error.
      if (!(e instanceof Error && e.name === "NotAllowedError")) setNote("Your screen could not be shared. Try again, or share a single window or tab.")
    }
    refresh()
  }

  async function sendChat() {
    const room = roomRef.current
    const text = draft.trim().slice(0, CHAT_MAX)
    if (!room || !text) return
    if (booking?.student_is_minor && blockedForChild(text)) {
      setChatNote("Links, phone numbers and email addresses can't be sent in lessons with students under 18.")
      return
    }
    try {
      await room.localParticipant.publishData(new TextEncoder().encode(JSON.stringify({ text })), { reliable: true, topic: CHAT_TOPIC })
      setChat((c) => [...c.slice(-99), { id: ++chatId.current, name: room.localParticipant.name || "", role: booking?.role || "", text, mine: true }])
      setDraft("")
      setChatNote(null)
    } catch {
      setChatNote("The message was not sent. Check your connection and try again.")
    }
  }

  async function toggle(kind: "mic" | "cam") {
    const lp = roomRef.current?.localParticipant
    if (!lp) return
    try {
      if (kind === "mic") await lp.setMicrophoneEnabled(!lp.isMicrophoneEnabled)
      else await lp.setCameraEnabled(!lp.isCameraEnabled)
      setNote(null)
    } catch {
      setNote("Lisan can't use your camera or microphone. Allow them in your browser settings, or join with them off.")
    }
    refresh()
  }

  if (loadError) return <div className="mx-auto max-w-3xl space-y-4"><ErrorState message={t(loadError)} /><Link href="/bookings" className="btn-secondary inline-flex items-center gap-2"><ArrowLeft className="h-4 w-4 rtl:rotate-180" /> {t("Lessons")}</Link></div>
  if (!booking) return <LoadingState />

  const opens = new Date(booking.call_opens_at)
  const closes = new Date(booking.call_closes_at)
  const now = Date.now()
  const other = booking.role === "tutor" ? booking.student_name : booking.tutor_name
  const live = phase === "in" || phase === "reconnecting"
  const me = roomRef.current?.localParticipant

  return (
    <div className="mx-auto max-w-5xl space-y-4">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <Link href="/bookings" className="inline-flex items-center gap-1 text-sm font-bold text-[var(--text-secondary)] underline"><ArrowLeft className="h-4 w-4 rtl:rotate-180" /> {t("Lessons")}</Link>
          <h1 className="text-2xl font-black text-[var(--navy)]">{t("Video lesson")}: {booking.subject}</h1>
          <p className="text-sm font-semibold text-[var(--text-secondary)]" dir="auto">{t(booking.role === "tutor" ? "Student" : "Tutor")}: {other} · {new Date(booking.start_at).toLocaleString(undefined, { weekday: "short", hour: "numeric", minute: "2-digit" })}–{new Date(booking.end_at).toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" })}</p>
        </div>
        {live && <span className="inline-flex items-center gap-2 rounded-full bg-[var(--success-bg)] px-3 py-1 text-sm font-black text-[var(--green-dark)]"><span className="h-2 w-2 rounded-full bg-[var(--green-dark)]" />{t("In the lesson")}</span>}
      </header>

      {phase === "reconnecting" && <p className="flex items-center gap-2 rounded-lg bg-[var(--warning-bg)] p-3 text-sm font-bold text-[var(--orange-text)]" role="status"><WifiOff className="h-4 w-4" /> {t("The connection dropped. Reconnecting…")}</p>}
      {error && <ErrorState message={t(error)} />}
      {note && <p className="rounded-lg bg-[var(--soft-blue)] p-3 text-sm font-bold text-[var(--navy)]" role="status">{t(note)}</p>}

      {live ? (
        <>
          <div className={cn("grid gap-3", tiles.length > 1 ? "sm:grid-cols-2" : "")}>
            {tiles.map((x) => <div key={x.id} className={x.screen ? "sm:col-span-2" : undefined}><VideoTile tile={x} /></div>)}
          </div>
          {tiles.filter((x) => !x.screen).length === 1 && <p className="text-center text-sm font-semibold text-[var(--text-secondary)]">{t(booking.role === "tutor" ? "Waiting for the student to join…" : "Waiting for the tutor to join…")}</p>}
          <div className="flex flex-wrap justify-center gap-2">
            <button type="button" onClick={() => void toggle("mic")} aria-pressed={!!me?.isMicrophoneEnabled} className="btn-secondary inline-flex items-center gap-2">
              {me?.isMicrophoneEnabled ? <Mic className="h-5 w-5" /> : <MicOff className="h-5 w-5" />} {t(me?.isMicrophoneEnabled ? "Mute" : "Unmute")}
            </button>
            <button type="button" onClick={() => void toggle("cam")} aria-pressed={!!me?.isCameraEnabled} className="btn-secondary inline-flex items-center gap-2">
              {me?.isCameraEnabled ? <Video className="h-5 w-5" /> : <VideoOff className="h-5 w-5" />} {t(me?.isCameraEnabled ? "Stop camera" : "Start camera")}
            </button>
            <button type="button" onClick={() => setBoardOpen((o) => !o)} aria-pressed={boardOpen} aria-expanded={boardOpen} className="btn-secondary relative inline-flex items-center gap-2">
              <PenLine className="h-5 w-5" /> {t("Whiteboard")}
              {boardNew && <span className="absolute -end-1 -top-1 h-3 w-3 rounded-full bg-[var(--orange)]" aria-label={t("New on the whiteboard")} />}
            </button>
            {canShare && booking.role !== "guardian" && (
              <button type="button" onClick={() => void toggleShare()} aria-pressed={sharing} className="btn-secondary inline-flex items-center gap-2">
                {sharing ? <MonitorX className="h-5 w-5" /> : <MonitorUp className="h-5 w-5" />} {sharing ? t("Stop sharing") : t("Share screen")}
              </button>
            )}
            <button type="button" onClick={() => void leave()} className="inline-flex items-center gap-2 rounded-xl bg-[var(--error)] px-5 py-2 font-black text-white"><LogOut className="h-5 w-5" /> {t("Leave")}</button>
          </div>
          {boardOpen && roomRef.current && (
            <Card className="space-y-3 p-4">
              <h2 className="flex items-center gap-2 font-black text-[var(--navy)]"><PenLine className="h-5 w-5" /> {t("Whiteboard")}</h2>
              <LessonWhiteboard items={board} me={roomRef.current.localParticipant.identity} isTutor={booking.role === "tutor"} send={sendBoard}
                blockText={(text) => booking.student_is_minor && blockedForChild(text) ? "Links, phone numbers and email addresses can't be sent in lessons with students under 18." : null} />
            </Card>
          )}
          <Card className="space-y-3 p-4">
            <h2 className="flex items-center gap-2 font-black text-[var(--navy)]"><MessageSquare className="h-5 w-5" /> {t("Chat")}</h2>
            <ol className="max-h-56 space-y-2 overflow-y-auto" aria-live="polite" aria-label={t("Chat messages")}>
              {chat.length === 0 && <li className="text-sm font-semibold text-[var(--text-secondary)]">{t("Messages are seen by everyone in the room and are not saved.")}</li>}
              {chat.map((m) => (
                <li key={m.id} className={cn("max-w-[85%] rounded-xl px-3 py-2 text-sm", m.mine ? "ms-auto bg-[var(--soft-blue)]" : "bg-gray-100")}>
                  <span className="block text-xs font-black text-[var(--navy)]" dir="auto">{m.mine ? t("you") : m.name}{ROLE_LABEL[m.role] ? ` · ${t(ROLE_LABEL[m.role])}` : ""}</span>
                  <span className="whitespace-pre-wrap break-words" dir="auto">{m.text}</span>
                </li>
              ))}
            </ol>
            {chatNote && <p className="text-sm font-bold text-[var(--error)]" role="alert">{t(chatNote)}</p>}
            <form method="post" onSubmit={(e) => { e.preventDefault(); void sendChat() }} className="flex gap-2">
              <input value={draft} onChange={(e) => setDraft(e.target.value)} maxLength={CHAT_MAX} dir="auto" aria-label={t("Write a message")} placeholder={t("Write a message")} className="h-10 min-w-0 flex-1 rounded-lg border border-[var(--border)] px-3 text-sm" />
              <button type="submit" disabled={!draft.trim()} className="btn-primary inline-flex min-h-0 items-center gap-1 px-4 py-2 text-sm"><Send className="h-4 w-4 rtl:-scale-x-100" /> {t("Send")}</button>
            </form>
          </Card>
        </>
      ) : (
        <Card className="space-y-4 p-5">
          {phase === "ended" && <p className="font-black text-[var(--navy)]">{t("The lesson time is over. The video room is closed.")}</p>}
          {phase === "left" && <p className="font-black text-[var(--navy)]">{t("You left the lesson. You can join again until the lesson ends.")}</p>}
          {!booking.calls_available ? (
            <p className="font-semibold text-[var(--text-secondary)]">{t(booking.status === "accepted" ? "Video lessons are not available for this lesson yet." : "This lesson is not confirmed, so the video room is closed.")}</p>
          ) : now >= closes.getTime() ? (
            <p className="font-semibold text-[var(--text-secondary)]">{t("This lesson has ended, so the video room is closed.")}</p>
          ) : (
            <>
              {now < opens.getTime() && <p className="font-semibold text-[var(--text-secondary)]">{t("The video room opens at {time}, 10 minutes before the lesson.", { time: opens.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" }) })}</p>}
              {booking.role === "guardian" && <p className="rounded-lg bg-[var(--soft-blue)] p-3 text-sm font-semibold text-[var(--navy)]">{t("You join as your child's parent. The tutor and your child will see that you are in the room.")}</p>}
              <fieldset className="flex flex-wrap gap-4">
                <legend className="sr-only">{t("Before you join")}</legend>
                <label className="inline-flex items-center gap-2 font-bold text-[var(--navy)]"><input type="checkbox" checked={micWanted} onChange={(e) => setMicWanted(e.target.checked)} className="h-5 w-5" /> {t("Microphone on")}</label>
                <label className="inline-flex items-center gap-2 font-bold text-[var(--navy)]"><input type="checkbox" checked={camWanted} onChange={(e) => setCamWanted(e.target.checked)} className="h-5 w-5" /> {t("Camera on")}</label>
              </fieldset>
              <p className="text-sm font-semibold text-[var(--text-secondary)]">{t("Slow internet? Join with the camera off: the lesson works well with sound only.")}</p>
              {saver && <p className="text-sm font-bold text-[var(--green-dark)]" data-testid="saver-note">{t("Data saver is on: the camera starts off and others' cameras are shown in low quality.")}</p>}
              <button type="button" disabled={phase === "joining" || now < opens.getTime()} onClick={() => void join()} className="btn-primary inline-flex items-center gap-2 px-6">
                {phase === "joining" ? <Loader2 className="h-5 w-5 animate-spin" /> : <Video className="h-5 w-5" />} {t(phase === "left" ? "Join again" : "Join video lesson")}
              </button>
            </>
          )}
          <p className="flex items-start gap-2 text-sm font-semibold text-[var(--text-secondary)]"><ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-[var(--green-dark)]" /> {t("Lessons are not recorded. Your camera and microphone are used only while you are in the room. Only the tutor, the student and the student's parent can join.")}</p>
        </Card>
      )}
      <div ref={audioRef} className="hidden" aria-hidden="true" />
    </div>
  )
}
