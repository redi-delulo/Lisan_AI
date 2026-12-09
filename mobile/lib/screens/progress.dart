import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../session.dart';
import '../ui.dart';

class ProgressScreen extends StatelessWidget {
  const ProgressScreen({super.key});
  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Scaffold(appBar: AppBar(title: const Text('My progress')), body: ReportView(load: (d) => api.get('/reports/me?days=$d')));
  }
}

class ReportView extends StatefulWidget {
  const ReportView({super.key, required this.load});
  final Future<dynamic> Function(int days) load;
  @override
  State<ReportView> createState() => _ReportViewState();
}

class _ReportViewState extends State<ReportView> {
  int _days = 7;
  @override
  Widget build(BuildContext context) => ListView(padding: const EdgeInsets.all(16), children: [
        SegmentedButton<int>(segments: const [ButtonSegment(value: 7, label: Text('Last 7 days')), ButtonSegment(value: 30, label: Text('Last 30 days'))],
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
              Row(children: [stat('Active days', '${r['days_active']} / ${r['days']}'), const SizedBox(width: 8), stat('AI messages', '${r['ai_messages']}')]),
              const SizedBox(height: 8),
              Row(children: [stat('Practice sets', '${r['practice_sets']}'), const SizedBox(width: 8), stat('Quizzes', '${r['exams_finished']}')]),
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
                const H('Quiz results', size: 15),
                if ((r['subjects'] as List).isEmpty) const Muted('No quizzes in this period.', size: 13),
                for (final s in r['subjects'] as List) ...[
                  const SizedBox(height: 8),
                  Text('Grade ${s['grade']} · ${s['subject']} — ${s['average_percent']}%', style: const TextStyle(fontWeight: FontWeight.w800)),
                  const SizedBox(height: 4),
                  LinearProgressIndicator(value: (s['average_percent'] as int) / 100, minHeight: 8, color: (s['average_percent'] as int) >= 60 ? Brand.green : Brand.orange, backgroundColor: Brand.softBlue),
                ],
                if (r['needs_practice'] != null) Padding(padding: const EdgeInsets.only(top: 8), child: Text('Could use more practice: ${r['needs_practice']}', style: const TextStyle(color: Brand.orangeDark, fontWeight: FontWeight.w700))),
              ])),
              const SizedBox(height: 8),
              Muted('Tutor lessons completed: ${r['lessons_completed']}', size: 13),
            ]);
          },
        ),
      ]);
}
