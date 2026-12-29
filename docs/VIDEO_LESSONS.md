# Video lessons

Students, tutors and parents join a confirmed lesson's video room from **Lessons** on the website or **My lessons**
in the app. Calls run on LiveKit: the MeliQ Tech call server on Oracle Cloud (shared with other MeliQ apps), with
LiveKit Cloud as an optional backup. Until the settings below are set, "Join video lesson" is hidden and lessons
can still use a meeting link from the tutor (Zoom, Meet, Jitsi), as before.

## Who can join, and when

- Only the lesson's tutor, the student, and the student's linked parent or guardian. Anyone else gets "Lesson not found".
- Only for lessons that are **accepted and paid** (or free), with a tutor who is still approved.
- The room opens **10 minutes before** the start and closes **10 minutes after** the end
  (`CALLS_JOIN_EARLY_MINUTES`, `CALLS_STAY_AFTER_MINUTES`). The pass stops working then, and the website and app
  leave the room at that time.
- Everyone in the room sees the student's **first name** only. A parent shows with a "Parent" label.
- **Nothing is recorded.** The pass gives no recording or admin rights, and the backend stores only who joined
  and when (`lesson_joins`), for the lesson record and payout questions.

**Group lessons** use one room for the whole group (`lisan-lesson-<group id>`): the tutor, every student with a confirmed seat and their parents. Students see each other by first name. The tutor opens the room through any confirmed seat (Teach → Group lessons → Open the lesson room). The closing job closes each group room once.

## Screen sharing

On a computer, the tutor and the student can press **Share screen** and pick a whole screen, a window or a browser
tab (the browser asks every time). The shared screen shows large, above the cameras, for everyone in the room,
including in the app. Parents can't share a screen: their pass allows only camera and microphone.
Phone browsers can't share a screen, so they don't show the button. In the **Android app**, Share screen asks
Android's own question ("start recording or casting?"), then shares the whole phone screen; the "Lesson in progress"
notification then also covers screen capture (Android 10+ needs that), and goes back to microphone and camera when
sharing stops.

### iPhone and iPad

The iPhone app can share the phone's screen too, **in builds made with `IOS_SCREEN_SHARE=true`**. Share screen
opens iOS's own "Start Broadcast" sheet. After the person taps it, a small broadcast extension (`mobile/ios/ScreenShare`,
bundle ID `com.meliqtech.lisanAi.broadcast`) passes the screen to the app, which sends it to the room. A red status bar
shows while sharing. It stops from the Stop sharing button or from Control Center. Builds without the setting show no
Share screen button on iPhone (viewing a shared screen always works).

The extension isn't in the Xcode project by default, so builds keep working without the Apple setup.
Turn it on in this order:

1. Apple Developer → Identifiers → **App Groups**: add `group.com.meliqtech.lisanAi`.
2. Identifiers → the app ID `com.meliqtech.lisanAi` → turn on **App Groups** and select that group.
3. Identifiers → add an app ID **`com.meliqtech.lisanAi.broadcast`** with App Groups on and the same group.
4. Profiles: make App Store profiles for both IDs (or let Codemagic fetch or create them). Codemagic's
   `bundle_identifier: com.meliqtech.lisanAi` also picks up `com.meliqtech.lisanAi.*` profiles.
5. Codemagic → environment group `lisan_production` → add **`IOS_SCREEN_SHARE` = `true`**. The build then runs
   `ios/scripts/add_screen_share.rb`, which adds the extension target, embeds it in the app and adds the App Group
   entitlement to both.
6. In App Store Connect review notes, say that the broadcast extension shares the screen only into a live lesson, and
   only after the person taps Start Broadcast.

The extension code comes from the LiveKit Flutter SDK example (Apache 2.0, see `mobile/ios/ScreenShare/NOTICE.md`).
It couldn't be built here (no Mac): the first build with the setting on is the real test.

## Chat

The room has a text chat (website and app). Messages go only to the people in the room, through the call server,
and are **never saved**: they are gone when you leave. In lessons with a student under 18, messages with links, phone
numbers or email addresses are not sent ("Links, phone numbers and email addresses can't be sent…"), so contact stays
inside Lisan. A parent who joins sees the chat too.

## Whiteboard

Press **Whiteboard** in the room (website and app). Everyone draws on the same 4:3 board: pen in four colours,
eraser, text, and **Undo mine** (each person undoes only their own). Only the tutor can **Clear board**. Someone who
joins late gets the tutor's board. A dot on the button shows new drawings while it is closed. The board is sent
through the call server like the chat and **never saved**: it is gone when you leave. Text on the board follows the
chat's rule in lessons with under-18s (no links, phone numbers or email addresses). Same messages on both sides:
`lib/whiteboard.ts` and `mobile/lib/whiteboard.dart`, tested in `scripts/test-whiteboard.mjs` and the app tests.

## Closing rooms

A scheduled job closes each lesson's room on the call server once the room time is over, which also disconnects
anyone still in it (for example an old copy of the page):

```
python -m app.ops.close_rooms      # every 5 minutes: */5 * * * *
```

It only touches lessons someone joined, closes each once (`bookings.call_room_closed_at`), and tries again on the next
run if the call server doesn't answer. It uses a 5-minute admin pass made on the backend. When video lessons are on,
Admin → System and the pre-launch check warn if the job hasn't succeeded in 30 minutes.

## How it works

1. The website or app asks the backend `POST /api/v1/bookings/{id}/call`.
2. The backend checks everything above and returns the call server's address and a short **pass** (a LiveKit
   access token, signed with the server's API secret). The secret never leaves the backend.
3. The website (`livekit-client`) or app (`livekit_client`) connects with the pass. If the main server can't be
   reached and a backup is set, it asks for a backup pass (`{"backup": true}`) and tries LiveKit Cloud.

Video is sent at 360p with simulcast, so slow connections get a smaller copy. "Join with the camera off" makes a
sound-only lesson, which works on weak mobile data.

## Setting it up

### 1. On the MeliQ call server (Oracle VM)

Add a **separate key pair for Lisan** to the LiveKit config (`livekit.yaml`), next to the existing one, so either
app's key can be changed without touching the other:

```yaml
keys:
  <existing key>: <existing secret>
  LISAN_API_KEY_NAME: <a new random secret, at least 32 characters>
```

Make a random secret with `openssl rand -base64 36`, keep it in your password manager, and restart LiveKit.
Room names start with `lisan-lesson-`, so they never clash with other apps' rooms.

For networks that block ordinary video calls (some school and office Wi-Fi), turn on LiveKit's TURN on TLS port 443
if it isn't already: it is in the same `livekit.yaml` (`turn:` with `tls_port: 443` and a domain with a certificate).

### 2. Backend settings (where the API runs)

| Setting | Value |
| --- | --- |
| `CALLS_URL` | `wss://<call server domain>` (must start with `wss://` in production) |
| `CALLS_API_KEY` | the key name from step 1 |
| `CALLS_API_SECRET` | the secret from step 1 (at least 32 characters) |
| `CALLS_BACKUP_URL`, `CALLS_BACKUP_API_KEY`, `CALLS_BACKUP_API_SECRET` | optional: a LiveKit Cloud project's URL and API key |

Never paste these into chat or commit them. The backend refuses to start in production if the three main settings
are only partly set, the URL isn't `wss://`, or a secret is shorter than 32 characters.
`python -m app.ops.preflight` and **Admin → System** show "Video lessons" as on or off.

### 3. Website setting (where the Next.js site runs)

The website's security policy only lets the browser connect to listed call servers:

```
CALLS_HOSTS=<call server domain>,*.livekit.cloud
```

Leave out `*.livekit.cloud` if you don't use a LiveKit Cloud backup (LiveKit Cloud uses regional sub-domains,
hence the `*`). For testing on your own computer, `ws://localhost:7880` is also accepted.

### 4. Check it

1. Book a lesson between two test accounts, accept it, and pay with a Chapa **test** key (or use a free lesson).
2. From 10 minutes before the start, open it on a computer and on a phone, and join from both.
3. Check: both see and hear each other; mute and camera buttons work; chat messages arrive; the whiteboard shows the same drawing on both sides (also website and app together); Share screen on a computer and in the Android app shows the screen on the other side; leaving and joining
   again works; a parent can join their child's lesson; someone else's account can't open the link; after the
   room closes (10 minutes after the end, plus up to 5 minutes for the job) everyone is disconnected.
   On an iPhone and on an Android phone, switch to another app for a minute during the lesson: the sound should
   keep going (Android shows "Lesson in progress").
4. Try a phone on mobile data with the camera off.

## Not tested here yet

This workspace can't run a real LiveKit server (its downloads are blocked). The website, app and backend were tested
against a stand-in server that checks every pass exactly as LiveKit does and then refuses the call, which covers
the join rules, the pass, the switch to the backup server and the error messages. **Real sound and video, and the
in-room buttons, still need the check in step 4 on the real call server.**

## Limits

- iPhone: the sound keeps going when you switch to another app (background audio); the camera pauses until you come
  back, as iOS requires. Android: while you are in a lesson, a "Lesson in progress" notification (a foreground
  service, `mobile/lib/call_service.dart`) keeps the microphone and camera working when you switch apps; tap it to go
  back. It starts after you join and stops when you leave. If Android refuses it, the lesson goes on, only the
  background is affected.
- Screen sharing from a computer, the Android app, and the iPhone app in builds with `IOS_SCREEN_SHARE=true` (see above). If the tutor isn't in the room, someone joining late sees an empty board.
- Background audio, chat and room closing were tested against stand-ins here; check them in step 4 on the real server.
