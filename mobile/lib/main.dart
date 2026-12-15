import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import 'api.dart';
import 'i18n.dart';
import 'screens/auth.dart';
import 'screens/home.dart';
import 'screens/learn.dart';
import 'screens/profile.dart';
import 'screens/school.dart';
import 'screens/tutors.dart';
import 'session.dart';
import 'ui.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await Lang.instance.load();
  final session = Session(Api())..start();
  runApp(ChangeNotifierProvider.value(value: session, child: const LisanApp()));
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
        title: 'Lisan AI Tutor',
        debugShowCheckedModeBanner: false,
        theme: lisanTheme(),
        locale: Locale(Lang.instance.code),
        supportedLocales: const [Locale('en'), Locale('am'), Locale('ar')],
        localizationsDelegates: GlobalMaterialLocalizations.delegates,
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
  void _go(int i) {
    setState(() => _tab = i);
    widget.onTab?.call(i);
  }

  @override
  Widget build(BuildContext context) {
    final pages = [HomeScreen(onOpenTab: _go), const LearnScreen(), const SchoolScreen(), const TutorsScreen(), const ProfileScreen()];
    return Scaffold(
      body: IndexedStack(index: _tab, children: pages),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _tab,
        onDestinationSelected: _go,
        backgroundColor: Colors.white,
        indicatorColor: Brand.orange.withValues(alpha: 0.15),
        destinations: [
          NavigationDestination(icon: const Icon(Icons.home_outlined), selectedIcon: const Icon(Icons.home), label: tr('Home')),
          NavigationDestination(icon: const Icon(Icons.chat_bubble_outline), selectedIcon: const Icon(Icons.chat_bubble), label: tr('AI Tutor')),
          NavigationDestination(icon: const Icon(Icons.school_outlined), selectedIcon: const Icon(Icons.school), label: tr('School')),
          NavigationDestination(icon: const Icon(Icons.people_outline), selectedIcon: const Icon(Icons.people), label: tr('Tutors')),
          NavigationDestination(icon: const Icon(Icons.person_outline), selectedIcon: const Icon(Icons.person), label: tr('Profile')),
        ],
      ),
    );
  }
}
