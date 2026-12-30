import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../i18n.dart';
import '../session.dart';
import '../ui.dart';
import 'goals_access.dart';

/// Texts that arrive from the server in English (badges); listed so the app dictionary includes them.
const i18nServerTexts = [
  'First words', 'Send your first message to the AI tutor.', 'Conversation builder', 'Send 50 messages to the AI tutor.',
  'Practice habit', 'Finish 10 practice sets.', 'Sharp mind', 'Get 25 practice answers right.', 'Exam ready', 'Finish your first practice exam.',
  'High score', 'Score 80% or more on a practice exam.', '3-day streak', 'Learn 3 days in a row.', '7-day streak', 'Learn 7 days in a row.',
  '30-day streak', 'Learn 30 days in a row.', 'Met a tutor', 'Complete a lesson with a human tutor.', 'Siltigna helper', 'Have a Siltigna word or correction accepted by reviewers.',
];

class ProgressScreen extends StatelessWidget {
  const ProgressScreen({super.key});
  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Scaffold(appBar: AppBar(title: Text(tr('My progress'))),
        body: ReportView(header: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [const WeeklyGoalCard(), const SizedBox(height: 12), AchievementsCard(load: () => api.get('/achievements/me'))]), load: (d) => api.get('/reports/me?days=$d')));
  }
}

class ReportView extends StatefulWidget {
  const ReportView({super.key, required this.load, this.header});
  final Future<dynamic> Function(int days) load;
  final Widget? header;
  @override
  State<ReportView> createState() => _ReportViewState();
}

class _ReportViewState extends State<ReportView> {
  int _days = 7;
  @override
  Widget build(BuildContext context) => ListView(padding: const EdgeInsets.all(16), children: [
        if (widget.header != null) ...[widget.header!, SizedBox(height: 16)],
        SegmentedButton<int>(segments: [ButtonSegment(value: 7, label: Text(tr('Last 7 days'))), ButtonSegment(value: 30, label: Text(tr('Last 30 days')))],
            selected: {_days}, onSelectionChanged: (v) => setState(() => _days = v.first)),
        const SizedBox(height: 12),
        Loader<dynamic>(
          key: ValueKey(_days),
          load: () => widget.load(_days),
          builder: (context, r, _) {
            final activity = r['activity'] as List;
            final max = activity.fold<int>(1, (m, a) => [m, (a['ai_messages'] as int) + (a['practice_sets'] as int) + (a['exams'] as int)].reduce((x, y) => x > y ? x : y));
            Widget stat(String l, String v) => Expanded(child: Box(padding: const EdgeInsets.all(12), child: Column(children: [H(v, size: 20), Muted(l, size: 11)])));
            return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              Row(children: [stat(tr('Active days'), '${r['days_active']} / ${r['days']}'), const SizedBox(width: 8), stat(tr('AI tutor messages'), '${r['ai_messages']}')]),
              const SizedBox(height: 8),
              Row(children: [stat(tr('Practice sets'), '${r['practice_sets']}'), const SizedBox(width: 8), stat(tr('Quizzes finished'), '${r['exams_finished']}')]),
              const SizedBox(height: 12),
              Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                const H('Daily activity', size: 15),
                const SizedBox(height: 10),
                SizedBox(height: 90, child: Row(crossAxisAlignment: CrossAxisAlignment.end, children: [
                  for (final a in activity)
                    Expanded(child: Padding(padding: const EdgeInsets.symmetric(horizontal: 1), child: Container(
                      height: 90 * (((a['ai_messages'] as int) + (a['practice_sets'] as int) + (a['exams'] as int)) / max).clamp(0.03, 1.0),
                      decoration: BoxDecoration(color: ((a['ai_messages'] as int) + (a['practice_sets'] as int) + (a['exams'] as int)) > 0 ? Brand.orange : Brand.border,
                          borderRadius: const BorderRadius.vertical(top: Radius.circular(3))),
                    ))),
                ])),
              ])),
              const SizedBox(height: 12),
              Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                const H('Quiz and exam results', size: 15),
                if ((r['subjects'] as List).isEmpty) const Muted('No quizzes in this period', size: 13),
                for (final s in r['subjects'] as List) ...[
                  const SizedBox(height: 8),
                  Text('${tr('Grade {n}', {'n': s['grade']})} · ${tr(s['subject'] as String)} — ${s['average_percent']}%', style: const TextStyle(fontWeight: FontWeight.w800)),
                  const SizedBox(height: 4),
                  LinearProgressIndicator(value: (s['average_percent'] as int) / 100, minHeight: 8, color: (s['average_percent'] as int) >= 60 ? Brand.green : Brand.orange, backgroundColor: Brand.softBlue),
                ],
                if (r['needs_practice'] != null) Padding(padding: const EdgeInsets.only(top: 8), child: Text('${tr('Could use more practice:')} ${r['needs_practice']}', style: const TextStyle(color: Brand.orangeDark, fontWeight: FontWeight.w700))),
              ])),
              const SizedBox(height: 8),
              Muted('${tr('Tutor lessons completed:')} ${r['lessons_completed']}', size: 13),
            ]);
          },
        ),
      ]);
}


/// Learning streak and badges from GET /achievements/me. Counted only from real activity.
class AchievementsCard extends StatelessWidget {
  const AchievementsCard({super.key, required this.load, this.forChild = false});
  final Future<dynamic> Function() load;
  final bool forChild;

  static const _icons = {'chat': Icons.chat_bubble_outline, 'practice': Icons.menu_book_outlined, 'target': Icons.track_changes, 'exam': Icons.school_outlined,
    'star': Icons.star_outline, 'flame': Icons.local_fire_department, 'tutor': Icons.people_outline, 'language': Icons.translate};

  static String line(Map a, {bool forChild = false}) {
    final n = a['current_streak'] as int;
    if (n == 0) return forChild ? tr('No learning streak right now.') : tr('Learn today to start a streak.');
    final streak = tr('{n}-day streak.', {'n': n});
    if (forChild) return '$streak ${a['active_today'] == true ? tr('Learned today.') : tr('Not active yet today.')}';
    return '$streak ${a['active_today'] == true ? tr('You learned today.') : tr('Learn today to keep it going.')}';
  }

  @override
  Widget build(BuildContext context) => Loader<dynamic>(
        load: load,
        builder: (context, a, _) {
          final n = a['current_streak'] as int;
          final badges = [...(a['badges'] as List).where((b) => b['earned'] == true), ...(a['badges'] as List).where((b) => b['earned'] != true)];
          return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(children: [
                Container(width: 52, height: 52, decoration: BoxDecoration(color: n > 0 ? Brand.orange : Brand.border, borderRadius: BorderRadius.circular(16)),
                    child: Icon(Icons.local_fire_department, color: n > 0 ? Colors.white : Brand.textSecondary, size: 30)),
                const SizedBox(width: 12),
                Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  H('$n ${n == 1 ? tr('day') : tr('days')}', size: 24),
                  Text(line(a, forChild: forChild), style: const TextStyle(fontWeight: FontWeight.w700, color: Brand.textSecondary)),
                  Muted(tr('Longest: {n} days', {'n': a['longest_streak']}), size: 12),
                ])),
              ]),
              const SizedBox(height: 12),
              Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
                for (var i = 0; i < 7; i++)
                  Container(key: Key('day-$i'), width: 30, height: 30,
                      decoration: BoxDecoration(shape: BoxShape.circle, color: (a['week'] as List)[i] == true ? Brand.orange : Colors.white,
                          border: Border.all(color: (a['week'] as List)[i] == true ? Brand.orange : Brand.border, width: 2)),
                      child: (a['week'] as List)[i] == true ? const Icon(Icons.local_fire_department, size: 16, color: Colors.white) : null),
              ]),
            ])),
            const SizedBox(height: 12),
            H(tr('Badges · {n} of {total}', {'n': a['earned_count'], 'total': (a['badges'] as List).length}), size: 16),
            const SizedBox(height: 6),
            for (final b in badges)
              Padding(padding: const EdgeInsets.only(bottom: 8), child: Box(child: Row(children: [
                Container(width: 42, height: 42, decoration: BoxDecoration(color: b['earned'] == true ? Brand.orange : Brand.border, borderRadius: BorderRadius.circular(12)),
                    child: Icon(b['earned'] == true ? (_icons[b['icon']] ?? Icons.emoji_events) : Icons.lock_outline, color: b['earned'] == true ? Colors.white : Brand.textSecondary, size: 22)),
                const SizedBox(width: 12),
                Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(tr(b['title'] as String), style: const TextStyle(fontWeight: FontWeight.w900)),
                  Muted(b['description'] as String, size: 12),
                  if (b['earned'] == true && b['earned_at'] != null)
                    Text(tr('Earned {date}', {'date': (b['earned_at'] as String).substring(0, 10)}), style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w800, color: Brand.orange))
                  else if ((b['target'] as int) > 1) ...[
                    const SizedBox(height: 4),
                    LinearProgressIndicator(value: (b['progress'] as int) / (b['target'] as int), color: Brand.orange, backgroundColor: Brand.border, minHeight: 5, borderRadius: BorderRadius.circular(4)),
                    Muted(tr('{n} of {total}', {'n': b['progress'], 'total': b['target']}), size: 11),
                  ],
                ])),
              ]))),
            Muted(tr('A learning day is any day with a tutor message, practice set, finished exam or tutor lesson, counted in the {tz} time zone. Badges stay once earned.', {'tz': a['time_zone']}), size: 11),
          ]);
        },
      );
}
