import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import 'api.dart';
import 'screens/auth.dart';
import 'screens/home.dart';
import 'screens/learn.dart';
import 'screens/profile.dart';
import 'screens/school.dart';
import 'screens/tutors.dart';
import 'session.dart';
import 'ui.dart';

void main() {
  final session = Session(Api())..start();
  runApp(ChangeNotifierProvider.value(value: session, child: const LisanApp()));
}

class LisanApp extends StatelessWidget {
  const LisanApp({super.key});
  @override
  Widget build(BuildContext context) {
    final s = context.watch<Session>();
    return MaterialApp(
      title: 'Lisan AI Tutor',
      debugShowCheckedModeBanner: false,
      theme: lisanTheme(),
      home: s.loading
          ? const Scaffold(body: Center(child: CircularProgressIndicator()))
          : s.user == null
              ? const WelcomeScreen()
              : const Shell(),
    );
  }
}

class Shell extends StatefulWidget {
  const Shell({super.key});
  @override
  State<Shell> createState() => _ShellState();
}

class _ShellState extends State<Shell> {
  int _tab = 0;
  @override
  Widget build(BuildContext context) {
    final pages = [HomeScreen(onOpenTab: (i) => setState(() => _tab = i)), const LearnScreen(), const SchoolScreen(), const TutorsScreen(), const ProfileScreen()];
    return Scaffold(
      body: IndexedStack(index: _tab, children: pages),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _tab,
        onDestinationSelected: (i) => setState(() => _tab = i),
        backgroundColor: Colors.white,
        indicatorColor: Brand.orange.withValues(alpha: 0.15),
        destinations: const [
          NavigationDestination(icon: Icon(Icons.home_outlined), selectedIcon: Icon(Icons.home), label: 'Home'),
          NavigationDestination(icon: Icon(Icons.chat_bubble_outline), selectedIcon: Icon(Icons.chat_bubble), label: 'AI Tutor'),
          NavigationDestination(icon: Icon(Icons.school_outlined), selectedIcon: Icon(Icons.school), label: 'School'),
          NavigationDestination(icon: Icon(Icons.people_outline), selectedIcon: Icon(Icons.people), label: 'Tutors'),
          NavigationDestination(icon: Icon(Icons.person_outline), selectedIcon: Icon(Icons.person), label: 'Profile'),
        ],
      ),
    );
  }
}
