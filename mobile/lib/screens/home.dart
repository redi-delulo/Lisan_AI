import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../i18n.dart';
import '../session.dart';
import '../ui.dart';
import 'exams.dart';
import 'progress.dart';
import 'competitions.dart';
import 'listening.dart';
import 'notices.dart';
import 'classes.dart';
import 'siltigna.dart';
import 'reviews_reports.dart';

class HomeScreen extends StatelessWidget {
  const HomeScreen({super.key, required this.onOpenTab});
  final void Function(int) onOpenTab;

  @override
  Widget build(BuildContext context) {
    final s = context.watch<Session>();
    final u = s.user!;
    return Scaffold(
      appBar: AppBar(title: Row(children: [Image.asset('assets/logo.png', height: 32), const SizedBox(width: 10), const Text('Lisan AI Tutor')]), actions: const [NoticeBell()]),
      body: RefreshIndicator(
        onRefresh: s.refresh,
        child: ListView(padding: const EdgeInsets.all(16), children: [
          H(tr('Selam, {name}!', {'name': s.firstName}), size: 24),
          const SizedBox(height: 4),
          const Muted('What would you like to learn today?'),
          const SizedBox(height: 14),
          if (u['email'] != null && u['email_verified'] != true) ...[
            const ErrorBox('Please verify your email — we sent you a link. Some features stay locked until then.'),
            const SizedBox(height: 12),
          ],
          if (u['guardian_status'] == 'pending') ...[
            const ErrorBox('Waiting for your parent or guardian to agree. Ask them to check their email.'),
            const SizedBox(height: 12),
          ],
          Loader<dynamic>(
            load: () => s.api.get('/membership/me'),
            builder: (context, m, _) {
              final me = m['me'];
              final used = me['ai_used_today'] as int, limit = me['ai_limit_today'] as int;
              return Box(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Row(children: [const Icon(Icons.auto_awesome, color: Brand.orange), const SizedBox(width: 8), H(tr('{name} plan', {'name': planName(me['plan_name'] as String?)}), size: 16)]),
                  const SizedBox(height: 8),
                  ClipRRect(borderRadius: BorderRadius.circular(8),
                      child: LinearProgressIndicator(value: limit == 0 ? 0 : (used / limit).clamp(0, 1).toDouble(), minHeight: 10, color: Brand.orange, backgroundColor: Brand.softBlue)),
                  const SizedBox(height: 6),
                  Muted(tr('AI used today: {used} of {limit}', {'used': used, 'limit': limit}), size: 13),
                ]),
              );
            },
          ),
          const SizedBox(height: 12),
          GridView.count(
            crossAxisCount: 2, shrinkWrap: true, physics: const NeverScrollableScrollPhysics(), mainAxisSpacing: 12, crossAxisSpacing: 12, childAspectRatio: 1.25,
            children: [
              _Tile(Icons.chat_bubble, tr('AI Tutor'), tr('Practise and get corrections'), () => onOpenTab(1)),
              _Tile(Icons.menu_book, tr('Ethio School'), tr('Grades 1–12 textbooks'), () => onOpenTab(2)),
              _Tile(Icons.assignment_turned_in, tr('Exam practice'), tr('Quizzes and mock exams'), () => Navigator.push(context, MaterialPageRoute(builder: (_) => const ExamsScreen()))),
              _Tile(Icons.trending_up, tr('My progress'), tr('This week in numbers'), () => Navigator.push(context, MaterialPageRoute(builder: (_) => const ProgressScreen()))),
              _Tile(Icons.school_outlined, tr('Classes'), context.read<Session>().can('classes:teach') ? tr('Your classes and this week') : tr('Homework from your teacher'), () => Navigator.push(context, MaterialPageRoute(builder: (_) => const ClassesScreen()))),
              _Tile(Icons.emoji_events_outlined, tr('Competitions'), tr('Maths, science, English, coding'), () => Navigator.push(context, MaterialPageRoute(builder: (_) => const CompetitionsScreen()))),
              _Tile(Icons.style_outlined, tr('Word review'), tr('Words you saved come back just before you would forget them.'), () => Navigator.push(context, MaterialPageRoute(builder: (_) => const WordReviewScreen()))),
              _Tile(Icons.headphones, tr('Listening'), tr('Hear a story, answer questions'), () => Navigator.push(context, MaterialPageRoute(builder: (_) => const ListeningScreen()))),
              _Tile(Icons.translate, Lang.instance.code == 'am' ? 'ስልጥኛ' : 'ስልጥኘ ${tr('Siltigna')}', tr('Sounds, words and proverbs'), () => Navigator.push(context, MaterialPageRoute(builder: (_) => const SiltignaScreen()))),
              _Tile(Icons.workspace_premium, tr('Plans'), tr('More AI time each day'), () => onOpenTab(4)),
            ],
          ),
          const SizedBox(height: 12),
          Box(onTap: () => onOpenTab(3), child: const Row(children: [
            Icon(Icons.verified_user, color: Brand.green, size: 32),
            SizedBox(width: 12),
            Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [H('Learn with a human tutor', size: 16), Muted('Every tutor’s identity is checked.', size: 13)])),
            Icon(Icons.chevron_right),
          ])),
        ]),
      ),
    );
  }
}

class _Tile extends StatelessWidget {
  const _Tile(this.icon, this.title, this.text, this.onTap);
  final IconData icon;
  final String title;
  final String text;
  final VoidCallback onTap;
  @override
  Widget build(BuildContext context) => Box(
        onTap: onTap,
        padding: const EdgeInsets.all(14),
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Icon(icon, color: Brand.orange, size: 30),
          const Spacer(),
          H(title, size: 15),
          Muted(text, size: 12),
        ]),
      );
}
