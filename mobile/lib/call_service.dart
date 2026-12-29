import 'dart:io' show Platform;

import 'package:flutter/foundation.dart';
import 'package:flutter_foreground_task/flutter_foreground_task.dart';

import 'i18n.dart';

/// Android only: while you are in a video lesson, a "Lesson in progress" notification (a foreground service) keeps
/// the microphone and camera working when you switch to another app. Android 11+ stops them in the background
/// otherwise. It stops when you leave the lesson. iPhone uses background audio instead (Info.plist).
/// While you share your screen on Android, it also covers screen capture (Android 10+ needs that for sharing).
/// Who can share their phone screen in a lesson. Android: always. iPhone and iPad: only in builds made with
/// --dart-define=IOS_SCREEN_SHARE=true, which also add the ScreenShare broadcast extension (ios/scripts/add_screen_share.rb).
class PhoneScreenShare {
  PhoneScreenShare._();

  static const builtForIPhone = bool.fromEnvironment('IOS_SCREEN_SHARE');

  /// Replaceable in tests.
  static bool Function() isIPhone = () => builtForIPhone && !kIsWeb && Platform.isIOS;
  static bool available() => LessonKeepAlive.isAndroid() || isIPhone();
}

class LessonKeepAlive {
  LessonKeepAlive._();

  /// Replaceable in tests; true on Android phones only.
  static bool Function() isAndroid = () => !kIsWeb && Platform.isAndroid; // the real device, not a test's pretend platform
  static bool _ready = false;
  static bool? _withScreen; // what the running service covers: null = not running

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
  /// with that permission granted). Tries camera and microphone, then microphone only. With `screen`, also the
  /// screen-capture type: call it only after the person agreed to share their screen. Never throws.
  static Future<bool> start({bool screen = false}) async {
    if (!isAndroid()) return false;
    try {
      _init();
      if (await FlutterForegroundTask.isRunningService) {
        if (_withScreen == screen) return true;
        await FlutterForegroundTask.stopService(); // the types are set when the service starts
      }
      final base = <List<ForegroundServiceTypes>>[
        [ForegroundServiceTypes.microphone, ForegroundServiceTypes.camera],
        [ForegroundServiceTypes.microphone],
      ];
      for (final types in screen ? [for (final t in base) [...t, ForegroundServiceTypes.mediaProjection], [ForegroundServiceTypes.mediaProjection]] : base) {
        final r = await FlutterForegroundTask.startService(
          serviceId: 401,
          serviceTypes: types,
          notificationTitle: tr('Lesson in progress'),
          notificationText: screen ? tr('You are sharing your screen. Tap to go back to your lesson.') : tr('Tap to go back to your lesson.'),
          callback: lessonServiceCallback,
        );
        if (r is ServiceRequestSuccess) {
          _withScreen = screen;
          return true;
        }
      }
    } catch (_) {/* the lesson goes on; only the background is affected */}
    _withScreen = null;
    return false;
  }

  static Future<void> stop() async {
    if (!isAndroid()) return;
    try {
      if (await FlutterForegroundTask.isRunningService) await FlutterForegroundTask.stopService();
    } catch (_) {/* nothing to stop */}
    _withScreen = null;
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
