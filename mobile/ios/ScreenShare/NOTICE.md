# iPhone screen sharing (Broadcast Upload Extension)

When someone taps **Share screen** in a lesson on an iPhone or iPad, iOS shows its own
"Start Broadcast" sheet. After they agree, this small extension (bundle ID
`com.meliqtech.lisanAi.broadcast`) receives the screen from iOS and passes it to the Lisan app
through a local socket in the shared App Group `group.com.meliqtech.lisanAi`. The app then
sends it to the lesson room. Nothing is recorded or stored.

The extension is **not** part of the normal build. `scripts/add_screen_share.rb` adds it to
the Xcode project during a Codemagic build when `IOS_SCREEN_SHARE=true`
(see docs/VIDEO_LESSONS.md for the Apple setup it needs first).

## Where the code comes from

`SampleHandler.swift`, `SampleUploader.swift`, `SocketConnection.swift`,
`DarwinNotificationCenter.swift` and `Atomic.swift` are copied from the example app of the
LiveKit Flutter SDK (livekit_client 2.16.0, `example/ios/LiveKit Broadcast Extension`),
licensed under the Apache License 2.0 (http://www.apache.org/licenses/LICENSE-2.0).
Their original copyright headers (8x8, Inc.; Atlassian Inc.; Maksym Shcheglov) are kept.
Changes: the App Group ID and the log subsystem name in `SampleHandler.swift`.
