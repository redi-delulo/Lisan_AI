import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../i18n.dart';
import '../session.dart';
import '../ui.dart';
import 'goals_access.dart';
import 'placement_duels.dart';
import 'classes.dart';
import 'lesson_report.dart';

/// Parents: each child's last 7 days next to the week before, streak, class homework, and what is waiting.
class FamilyWeek extends StatefulWidget {
  const FamilyWeek({super.key});
  @override
  State<FamilyWeek> createState() => _FamilyWeekState();
}

class _FamilyWeekState extends State<FamilyWeek> {
  int _reload = 0;

  Future<void> _decide(String id, String decision) async {
    try {
      await context.read<Session>().api.post('/classes/memberships/$id/guardian', {'decision': decision});
      if (mounted) setState(() => _reload++);
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Loader<List<dynamic>>(
      key: ValueKey(_reload),
      load: () async {
        final week = await api.get('/family/weekly');
        final requests = await api.get('/classes/guardian-requests');
        final classes = await api.get('/classes/guardian-classes');
        return [week, requests, classes];
      },
      builder: (context, d, reload) {
        final kids = ((d[0] as Map)['children'] as List).cast<Map>();
        final requests = (d[1] as List).cast<Map>();
        final classes = (d[2] as List).cast<Map>();
        if (kids.isEmpty) return const SizedBox.shrink();
        return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          const H('This week', size: 18),
          const SizedBox(height: 8),
          for (final r in requests)
            Padding(
              padding: const EdgeInsets.only(bottom: 10),
              child: Box(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Row(children: [
                    const Icon(Icons.school_outlined, color: Color(0xFFC2410C)),
                    const SizedBox(width: 8),
                    Expanded(child: Text(tr('{child} wants to join “{class_name}” by {teacher}.', {'child': r['child'], 'class_name': r['class_name'], 'teacher': r['teacher']}),
                        style: const TextStyle(fontWeight: FontWeight.w700))),
                  ]),
                  const SizedBox(height: 4),
                  const Muted("If you allow it, the teacher sees your child's name, results on the class homework, practice in the class's subject and how many days they studied. Never what they asked the AI.", size: 12),
                  const SizedBox(height: 6),
                  Row(children: [
                    FilledButton(key: Key('allow-${r['membership_id']}'), onPressed: () => _decide(r['membership_id'] as String, 'allow'), child: Text(tr('Allow'))),
                    const SizedBox(width: 8),
                    OutlinedButton(onPressed: () => _decide(r['membership_id'] as String, 'decline'), child: Text(tr('Decline'))),
                  ]),
                ]),
              ),
            ),
          for (final k in kids) Padding(padding: const EdgeInsets.only(bottom: 12), child: _ChildWeek(k)),
          if (classes.isNotEmpty) ...[
            const H("Your children's classes", size: 18),
            const SizedBox(height: 8),
            for (final m in classes)
              Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: Box(child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  Text('${m['child']} · ${m['class_name']}', style: const TextStyle(fontWeight: FontWeight.w800)),
                  Text(tr('Teacher: {name}', {'name': m['teacher']}), style: const TextStyle(color: Brand.textSecondary)),
                  const SizedBox(height: 8),
                  ClassNotesView(notes: (m['announcements'] as List?) ?? const []),
                  ShareWeekTile(membershipId: m['membership_id'] as String, on: m['shares_week'] == true, canStart: true, teacher: m['teacher'] as String, child: m['child'] as String, onChanged: reload),
                  if (m['board_on'] == true) ...[
                    const SizedBox(height: 8),
                    BoardSwitchTile(membershipId: m['membership_id'] as String, on: m['on_board'] == true, canShow: true, child: m['child'] as String, onChanged: reload),
                  ],
                ])),
              ),
          ],
        ]);
      },
    );
  }
}

class _ChildWeek extends StatelessWidget {
  const _ChildWeek(this.k);
  final Map k;

  @override
  Widget build(BuildContext context) {
    final now = (k['this_week'] as Map).cast<String, dynamic>();
    final before = (k['last_week'] as Map).cast<String, dynamic>();
    final days = (k['activity'] as List).cast<Map>();
    final top = days.fold<int>(0, (m, d) => [m, (d['ai_messages'] as int) + (d['practice_sets'] as int) + (d['exams'] as int)].reduce((a, b) => a > b ? a : b));
    final homework = (k['homework'] as List).cast<Map>();
    final streak = k['streak'] as int;
    return Box(
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [
          Expanded(child: H(k['name'] as String, size: 17)),
          if (streak > 0)
            Semantics(
              container: true,
              label: tr('{n}-day streak', {'n': streak}),
              child: ExcludeSemantics(child: Row(children: [const Icon(Icons.local_fire_department, color: Color(0xFFC2410C), size: 20), Text(' $streak', style: const TextStyle(fontWeight: FontWeight.w900))])),
            ),
        ]),
        const SizedBox(height: 8),
        // Seven days of activity: one bar per day, height = things done that day.
        Semantics(
          container: true,
          label: tr('Active on {n} of 7 days', {'n': now['days_active']}),
          child: ExcludeSemantics(
            child: SizedBox(
              height: 44,
              child: Row(crossAxisAlignment: CrossAxisAlignment.end, children: [
                for (final d in days)
                  Expanded(
                    child: Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 2),
                      child: Builder(builder: (_) {
                        final n = (d['ai_messages'] as int) + (d['practice_sets'] as int) + (d['exams'] as int);
                        return Container(
                          height: n == 0 ? 3 : 6 + 38 * n / (top == 0 ? 1 : top),
                          decoration: BoxDecoration(color: n == 0 ? const Color(0xFFE7E7E7) : Brand.orange, borderRadius: const BorderRadius.vertical(top: Radius.circular(4))),
                        );
                      }),
                    ),
                  ),
              ]),
            ),
          ),
        ),
        const SizedBox(height: 10),
        Wrap(spacing: 8, runSpacing: 8, children: [
          _Stat(label: tr('Days active'), now: now['days_active'] as int, before: before['days_active'] as int),
          _Stat(label: tr('AI tutor messages'), now: now['ai_messages'] as int, before: before['ai_messages'] as int),
          _Stat(label: tr('Practice sets'), now: now['practice_sets'] as int, before: before['practice_sets'] as int),
          _Stat(label: tr('Quizzes finished'), now: now['exams_finished'] as int, before: before['exams_finished'] as int),
        ]),
        if (now['exam_average_percent'] != null) ...[
          const SizedBox(height: 8),
          Text(tr('Average quiz score: {n}%', {'n': now['exam_average_percent']}), style: const TextStyle(fontWeight: FontWeight.w700)),
        ],
        if (k['needs_practice'] != null) Text(tr('Needs practice: {subject}', {'subject': k['needs_practice']}), style: const TextStyle(color: Color(0xFFC2410C))),
        if (homework.isNotEmpty) ...[
          const SizedBox(height: 10),
          const H('Homework', size: 15),
          for (final h in homework)
            Padding(
              padding: const EdgeInsets.only(top: 4),
              child: Row(children: [
                Icon(h['status'] == 'done' ? Icons.check_circle : Icons.radio_button_unchecked, size: 18,
                    color: h['status'] == 'done' ? const Color(0xFF137A28) : Brand.textSecondary),
                const SizedBox(width: 6),
                Expanded(child: Text('${h['title']} · ${h['class_name']}', maxLines: 2, overflow: TextOverflow.ellipsis)),
                Text(
                  h['status'] == 'done'
                      ? [h['best_percent'] != null ? '${h['best_percent']}%' : tr('Done'), if (h['late'] == true) tr('late')].join(' · ')
                      : (h['due_at'] != null ? tr('Due {date}', {'date': when(h['due_at'] as String)}) : tr('Not yet')),
                  style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700),
                ),
              ]),
            ),
        ],
        if ((k['tutor_lessons'] as List? ?? []).isNotEmpty) ...[
          const SizedBox(height: 10),
          const H('Tutor lessons', size: 15),
          for (final l in (k['tutor_lessons'] as List).cast<Map>())
            Padding(
              padding: const EdgeInsets.only(top: 6),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text('${tr(l['subject'] as String)}${(l['tutor_name'] as String).isEmpty ? '' : ' · ${l['tutor_name']}'} · ${when(l['start_at'] as String)}',
                    style: const TextStyle(fontWeight: FontWeight.w800)),
                if (l['report'] != null) ...[
                  Text('${tr('Covered')}: ${(l['report'] as Map)['covered']}'),
                  if (((l['report'] as Map)['homework'] as String? ?? '').isNotEmpty) Text('${tr('Homework')}: ${(l['report'] as Map)['homework']}'),
                  if ((l['report'] as Map)['how_it_went'] != null) Padding(padding: const EdgeInsets.only(top: 2), child: Pill(howText((l['report'] as Map)['how_it_went'] as String))),
                ] else
                  Muted(l['status'] == 'completed' ? tr('No lesson report yet.') : tr('Not marked as completed yet.'), size: 12),
                if (l['rating'] != null) Text('${tr('Your rating:')} ${'★' * (l['rating'] as int)}', style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w700)),
                if (l['can_rate'] == true) Muted(tr('You can rate this lesson in Family → your child → Tutor lessons.'), size: 12),
              ]),
            ),
        ],
        if ((k['tutor_homework'] as List? ?? []).isNotEmpty) ...[
          const SizedBox(height: 10),
          const H('Homework from tutors', size: 15),
          for (final h in (k['tutor_homework'] as List).cast<Map>())
            Padding(
              padding: const EdgeInsets.only(top: 6),
              child: Row(children: [
                Expanded(child: Text('${h['title']} · ${tr(h['subject'] as String)}', style: const TextStyle(fontWeight: FontWeight.w800))),
                Text(h['marked'] == true ? (h['score'] != null ? tr('Marked: {n} out of 100', {'n': h['score']}) : tr('Marked'))
                    : h['handed_in'] == true ? (h['late'] == true ? tr('Handed in late') : tr('Handed in'))
                    : h['overdue'] == true ? tr('Not handed in, and the due date has passed.') : tr('Not handed in yet.'),
                    style: TextStyle(fontSize: 12, fontWeight: FontWeight.w800, color: h['marked'] == true ? Brand.green : h['overdue'] == true && h['handed_in'] != true ? Brand.error : Brand.navy)),
              ]),
            ),
        ],
        if ((k['waiting'] as Map)['lesson_approvals'] as int > 0) ...[
          const SizedBox(height: 8),
          Text(tr('{n} tutor lesson(s) waiting for your approval', {'n': (k['waiting'] as Map)['lesson_approvals']}),
              style: const TextStyle(color: Color(0xFFC2410C), fontWeight: FontWeight.w800)),
        ],
      ]),
    );
  }
}

class _Stat extends StatelessWidget {
  const _Stat({required this.label, required this.now, required this.before});
  final String label;
  final int now;
  final int before;
  @override
  Widget build(BuildContext context) {
    final diff = now - before;
    final change = diff == 0 ? tr('same as last week') : diff > 0 ? tr('{n} more than last week', {'n': diff}) : tr('{n} fewer than last week', {'n': -diff});
    return Semantics(
      container: true,
      label: '$label: $now, $change',
      child: ExcludeSemantics(
        child: Container(
          width: 150,
          padding: const EdgeInsets.all(10),
          decoration: BoxDecoration(color: Brand.softBlue, borderRadius: BorderRadius.circular(12)),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              Text('$now', style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w900, color: Brand.navy)),
              const SizedBox(width: 6),
              if (diff != 0) Icon(diff > 0 ? Icons.arrow_upward : Icons.arrow_downward, size: 16, color: diff > 0 ? const Color(0xFF137A28) : Brand.textSecondary),
              if (diff != 0) Text('${diff.abs()}', style: TextStyle(fontWeight: FontWeight.w800, color: diff > 0 ? const Color(0xFF137A28) : Brand.textSecondary)),
            ]),
            Text(label, style: const TextStyle(fontSize: 12, color: Brand.textSecondary, fontWeight: FontWeight.w600)),
          ]),
        ),
      ),
    );
  }
}
