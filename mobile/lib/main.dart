import 'dart:async';

import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import 'api.dart';
import 'i18n.dart';
import 'offline.dart';
import 'push.dart';
import 'screens/auth.dart';
import 'screens/home.dart';
import 'screens/learn.dart';
import 'screens/notices.dart';
import 'screens/profile.dart';
import 'screens/school.dart';
import 'screens/tutors.dart';
import 'session.dart';
import 'ui.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await Lang.instance.load();
  final push = Push.instance.client;
  if (push is FirebasePushClient) unawaited(push.start());
  final session = Session(Api())..start();
  listenForPushes(session);
  runApp(ChangeNotifierProvider.value(value: session, child: const LisanApp()));
}

// One key per language: a language change must rebuild the screens, and a shared global key would keep them.
final _navKeys = <String, GlobalKey<NavigatorState>>{};
final _messengerKeys = <String, GlobalKey<ScaffoldMessengerState>>{};
GlobalKey<NavigatorState> get navigatorKey => _navKeys.putIfAbsent(Lang.instance.code, GlobalKey.new);
GlobalKey<ScaffoldMessengerState> get messengerKey => _messengerKeys.putIfAbsent(Lang.instance.code, GlobalKey.new);

/// A tapped push opens Notices; a push while the app is open shows its title.
void listenForPushes(Session session) {
  Push.instance.opened.stream.listen((_) {
    if (session.user == null) return;
    navigatorKey.currentState?.push(MaterialPageRoute(builder: (_) => const NoticesScreen()));
  });
  Push.instance.arrivedTitle.stream.listen((title) {
    if (title.isEmpty) return;
    messengerKey.currentState
      ?..hideCurrentSnackBar()
      ..showSnackBar(SnackBar(
        content: Text(title),
        action: SnackBarAction(
          label: tr('Open'),
          onPressed: () => navigatorKey.currentState?.push(MaterialPageRoute(builder: (_) => const NoticesScreen())),
        ),
      ));
  });
}

/// Remembered so a language change (which rebuilds the app) keeps the open tab.
int _lastTab = 0;

class LisanApp extends StatelessWidget {
  const LisanApp({super.key});
  @override
  Widget build(BuildContext context) {
    final s = context.watch<Session>();
    return ListenableBuilder(
      listenable: Lang.instance,
      // A new key on a language change rebuilds every screen with the new texts and direction.
      builder: (context, _) => MaterialApp(
        key: ValueKey(Lang.instance.code),
        navigatorKey: navigatorKey,
        scaffoldMessengerKey: messengerKey,
        title: 'Lisan AI Tutor',
        debugShowCheckedModeBanner: false,
        theme: lisanTheme(highContrast: s.highContrast, easyReading: s.easyReading),
        locale: Locale(Lang.instance.code),
        supportedLocales: const [Locale('en'), Locale('am'), Locale('ar')],
        localizationsDelegates: GlobalMaterialLocalizations.delegates,
        // Bold text with high contrast; no animations with less motion (or when the phone asks for that).
        builder: (context, child) {
          final mq = MediaQuery.of(context);
          return MediaQuery(
            data: mq.copyWith(boldText: mq.boldText || s.highContrast, disableAnimations: mq.disableAnimations || s.reduceMotion),
            child: OfflineFrame(child: child ?? const SizedBox.shrink()),
          );
        },
        home: s.loading
            ? const Scaffold(body: Center(child: CircularProgressIndicator()))
            : s.user == null
            ? const WelcomeScreen()
            : Shell(initialTab: _lastTab, onTab: (i) => _lastTab = i),
      ),
    );
  }
}

class Shell extends StatefulWidget {
  const Shell({super.key, this.initialTab = 0, this.onTab});
  final int initialTab;
  final void Function(int)? onTab;
  @override
  State<Shell> createState() => _ShellState();
}

class _ShellState extends State<Shell> {
  late int _tab = widget.initialTab;
  // Tabs are built the first time they are opened (then kept), so start-up only loads the open tab's data.
  late final Set<int> _opened = {widget.initialTab};
  void _go(int i) {
    setState(() {
      _tab = i;
      _opened.add(i);
    });
    widget.onTab?.call(i);
  }

  @override
  Widget build(BuildContext context) {
    final pages = [
      HomeScreen(onOpenTab: _go),
      const LearnScreen(),
      const SchoolScreen(),
      const TutorsScreen(),
      const ProfileScreen(),
    ];
    return Scaffold(
      body: Column(
        children: [
          Expanded(
            child: IndexedStack(index: _tab, children: [
              for (var i = 0; i < pages.length; i++) _opened.contains(i) ? pages[i] : const SizedBox.shrink(),
            ]),
          ),
        ],
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _tab,
        onDestinationSelected: _go,
        backgroundColor: Colors.white,
        indicatorColor: Brand.orange.withValues(alpha: 0.15),
        destinations: [
          NavigationDestination(
            icon: const Icon(Icons.home_outlined),
            selectedIcon: const Icon(Icons.home),
            label: tr('Home'),
          ),
          NavigationDestination(
            icon: const Icon(Icons.chat_bubble_outline),
            selectedIcon: const Icon(Icons.chat_bubble),
            label: tr('AI Tutor'),
          ),
          NavigationDestination(
            icon: const Icon(Icons.school_outlined),
            selectedIcon: const Icon(Icons.school),
            label: tr('School'),
          ),
          NavigationDestination(
            icon: const Icon(Icons.people_outline),
            selectedIcon: const Icon(Icons.people),
            label: tr('Tutors'),
          ),
          NavigationDestination(
            icon: const Icon(Icons.person_outline),
            selectedIcon: const Icon(Icons.person),
            label: tr('Profile'),
          ),
        ],
      ),
    );
  }
}

/// Puts the offline banner above every screen (the main tabs and pages opened from them).
class OfflineFrame extends StatelessWidget {
  const OfflineFrame({super.key, required this.child});
  final Widget child;
  @override
  Widget build(BuildContext context) => ValueListenableBuilder<bool>(
    valueListenable: OfflineStore.instance.offline,
    builder: (context, off, _) => !off
        ? child
        : Column(
            children: [
              const OfflineBanner(),
              // The banner already covers the status bar area.
              Expanded(
                child: Semantics(
                  // Keeps a page's own barrier from hiding the banner from screen readers.
                  container: true,
                  child: MediaQuery.removePadding(
                    context: context,
                    removeTop: true,
                    child: child,
                  ),
                ),
              ),
            ],
          ),
  );
}

/// Shown while the phone cannot reach Lisan: saved lessons, word cards and reports keep working.
class OfflineBanner extends StatelessWidget {
  const OfflineBanner({super.key});
  @override
  Widget build(BuildContext context) => ValueListenableBuilder<bool>(
    valueListenable: OfflineStore.instance.offline,
    builder: (context, off, _) => !off
        ? const SizedBox.shrink()
        : Semantics(
            container: true,
            liveRegion:
                true, // screen readers announce it when the connection drops
            child: Material(
              key: const Key('offline-banner'),
              color: const Color(0xFFFFF4E5),
              child: SafeArea(
                bottom: false,
                child: Padding(
                  padding: const EdgeInsets.symmetric(
                    horizontal: 16,
                    vertical: 8,
                  ),
                  child: Row(
                    children: [
                      const Icon(
                        Icons.cloud_off,
                        size: 18,
                        color: Color(0xFFC2410C),
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          tr(
                            'You are offline. Saved lessons, word cards and reports still open.',
                          ),
                          style: const TextStyle(
                            fontWeight: FontWeight.w700,
                            fontSize: 13,
                          ),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            ),
          ),
  );
}
