import 'dart:io' show Platform;

import 'package:flutter/foundation.dart';
import 'package:flutter_foreground_task/flutter_foreground_task.dart';

import 'i18n.dart';

/// Android only: while you are in a video lesson, a "Lesson in progress" notification (a foreground service) keeps
/// the microphone and camera working when you switch to another app. Android 11+ stops them in the background
/// otherwise. It stops when you leave the lesson. iPhone uses background audio instead (Info.plist).
class LessonKeepAlive {
  LessonKeepAlive._();

  /// Replaceable in tests; true on Android phones only.
  static bool Function() isAndroid = () => !kIsWeb && Platform.isAndroid; // the real device, not a test's pretend platform
  static bool _ready = false;

  static void _init() {
    if (_ready) return;
    FlutterForegroundTask.init(
      androidNotificationOptions: AndroidNotificationOptions(
        channelId: 'lisan_lesson',
        channelName: tr('Video lessons'),
        channelDescription: tr('Shown while you are in a video lesson.'),
        onlyAlertOnce: true,
      ),
      iosNotificationOptions: const IOSNotificationOptions(showNotification: false, playSound: false),
      foregroundTaskOptions: ForegroundTaskOptions(
        eventAction: ForegroundTaskEventAction.nothing(),
        autoRunOnBoot: false,
        autoRunOnMyPackageReplaced: false,
        allowWakeLock: true,
        allowWifiLock: true,
      ),
    );
    _ready = true;
  }

  /// Start once you are in the room (Android 14 lets a microphone or camera service start only from the app,
  /// with that permission granted). Tries camera and microphone, then microphone only. Never throws.
  static Future<bool> start() async {
    if (!isAndroid()) return false;
    try {
      _init();
      if (await FlutterForegroundTask.isRunningService) return true;
      for (final types in [
        [ForegroundServiceTypes.microphone, ForegroundServiceTypes.camera],
        [ForegroundServiceTypes.microphone],
      ]) {
        final r = await FlutterForegroundTask.startService(
          serviceId: 401,
          serviceTypes: types,
          notificationTitle: tr('Lesson in progress'),
          notificationText: tr('Tap to go back to your lesson.'),
          callback: lessonServiceCallback,
        );
        if (r is ServiceRequestSuccess) return true;
      }
    } catch (_) {/* the lesson goes on; only the background is affected */}
    return false;
  }

  static Future<void> stop() async {
    if (!isAndroid()) return;
    try {
      if (await FlutterForegroundTask.isRunningService) await FlutterForegroundTask.stopService();
    } catch (_) {/* nothing to stop */}
  }
}

@pragma('vm:entry-point')
void lessonServiceCallback() => FlutterForegroundTask.setTaskHandler(_LessonTask());

/// The service only keeps the app allowed to use the microphone and camera; the call itself runs in the app.
class _LessonTask extends TaskHandler {
  @override
  Future<void> onStart(DateTime timestamp, TaskStarter starter) async {}
  @override
  void onRepeatEvent(DateTime timestamp) {}
  @override
  Future<void> onDestroy(DateTime timestamp, bool isTimeout) async {}
  @override
  void onNotificationPressed() => FlutterForegroundTask.launchApp();
}
