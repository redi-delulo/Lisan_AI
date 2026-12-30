import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../i18n.dart';
import '../session.dart';
import '../ui.dart';
import 'goals_access.dart';
import 'placement_duels.dart';
import 'exams.dart';
import 'teach.dart';

/// Classes: join a teacher's class with a code and see homework. (Teachers run classes on the website.)
class ClassesScreen extends StatefulWidget {
  const ClassesScreen({super.key});
  @override
  State<ClassesScreen> createState() => _ClassesScreenState();
}

class _ClassesScreenState extends State<ClassesScreen> {
  final _code = TextEditingController();
  bool _busy = false;
  int _reload = 0;

  @override
  void dispose() {
    _code.dispose();
    super.dispose();
  }

  Future<void> _join() async {
    final code = _code.text.trim();
    if (code.length < 4) return;
    setState(() => _busy = true);
    try {
      final r = await context.read<Session>().api.post('/classes/join', {'code': code});
      if (!mounted) return;
      toast(context, r['status'] == 'active' ? tr('You joined {name}.', {'name': r['class_name']}) : tr('Asked your parent or guardian to allow {name}.', {'name': r['class_name']}));
      _code.clear();
      setState(() => _reload++);
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final session = context.read<Session>();
    final api = session.api;
    final teaches = session.can('classes:teach');
    if (teaches && !session.can('exams:take')) {
      // Only teaches: just their classes.
      return Scaffold(appBar: AppBar(title: Text(tr('Classes'))), body: ListView(padding: const EdgeInsets.all(16), children: const [TeachingSection()]));
    }
    return Scaffold(
      appBar: AppBar(title: Text(tr('Classes'))),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        if (teaches) const TeachingSection(),
        const Muted("Join your teacher's class with a code and see your homework."),
        const SizedBox(height: 12),
        Row(children: [
          Expanded(
            child: TextField(
              key: const Key('class-code'),
              controller: _code,
              maxLength: 12,
              textCapitalization: TextCapitalization.characters,
              autocorrect: false,
              decoration: InputDecoration(labelText: tr('Class code from your teacher'), counterText: ''),
              onSubmitted: (_) => _join(),
            ),
          ),
          const SizedBox(width: 8),
          FilledButton(key: const Key('class-join'), onPressed: _busy ? null : _join, child: Text(tr('Join'))),
        ]),
        const SizedBox(height: 6),
        const Muted("By joining, your teacher sees your name, your results on this class's homework, your practice in this class's subject and how many days you studied. Never what you asked the AI.", size: 12),
        const SizedBox(height: 16),
        Loader<dynamic>(
          key: ValueKey(_reload),
          load: () => api.get('/classes/me'),
          builder: (context, d, reload) {
            final classes = (d['classes'] as List).cast<Map>();
            final waiting = (d['waiting_for_guardian'] as List).cast<Map>();
            if (classes.isEmpty && waiting.isEmpty) {
              return const Empty('No classes yet', 'When your teacher gives you a class code, type it above.', icon: Icons.school_outlined);
            }
            return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              for (final c in waiting)
                Padding(
                  padding: const EdgeInsets.only(bottom: 10),
                  child: Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    H(c['name'] as String, size: 16),
                    const Muted('Waiting for your parent or guardian to allow this class.', size: 13),
                  ])),
                ),
              for (final c in classes)
                Padding(
                  padding: const EdgeInsets.only(bottom: 12),
                  child: Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    H(c['name'] as String, size: 17),
                    Text(tr('Teacher: {name}', {'name': c['teacher']}), style: const TextStyle(color: Brand.textSecondary)),
                    const SizedBox(height: 8),
                    ClassNotesView(notes: (c['announcements'] as List?) ?? const []),
                    if ((c['homework'] as List).isEmpty) const Muted('No homework yet.', size: 13),
                    for (final h in (c['homework'] as List).cast<Map>()) _HomeworkRow(h),
                    const SizedBox(height: 8),
                    ShareWeekTile(
                      membershipId: c['membership_id'] as String,
                      on: c['shares_week'] == true,
                      canStart: c['can_share'] == true,
                      teacher: c['teacher'] as String,
                      help: c['can_share'] == true ? null : 'Your parent or guardian can turn this on.',
                      onChanged: reload,
                    ),
                    if (c['duels_on'] == true) ...[const SizedBox(height: 10), DuelsView(classId: c['id'] as String)],
                    if (c['leaderboard_on'] == true) ...[
                      const SizedBox(height: 10),
                      ClassBoardView(key: ValueKey('${c['id']}-${c['on_board']}'), classId: c['id'] as String),
                      const SizedBox(height: 8),
                      BoardSwitchTile(
                        membershipId: c['membership_id'] as String,
                        on: c['on_board'] == true,
                        canShow: c['can_show_on_board'] == true,
                        help: c['can_show_on_board'] == true ? null : 'Your parent or guardian can put you back on the board.',
                        onChanged: reload,
                      ),
                    ],
                  ])),
                ),
            ]);
          },
        ),
      ]),
    );
  }
}

class _HomeworkRow extends StatelessWidget {
  const _HomeworkRow(this.h);
  final Map h;
  @override
  Widget build(BuildContext context) {
    final done = h['status'] == 'done';
    final due = h['due_at'] as String?;
    final pct = h['best_percent'];
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Row(children: [
        const Icon(Icons.assignment_outlined, color: Color(0xFFC2410C)),
        const SizedBox(width: 10),
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(h['title'] as String, style: const TextStyle(fontWeight: FontWeight.w800)),
            Text([h['kind'] == 'assessment' ? tr('Quiz') : tr('Chapter practice'), if (due != null) tr('Due {date}', {'date': when(due)})].join(' · '),
                style: const TextStyle(fontSize: 12, color: Brand.textSecondary)),
            if ((h['instructions'] as String? ?? '').isNotEmpty) Text(h['instructions'] as String, style: const TextStyle(fontSize: 13)),
          ]),
        ),
        if (done)
          Text(
            [pct != null ? tr('Done · {n}%', {'n': pct}) : tr('Done'), if (h['late'] == true) tr('late')].join(' · '),
            style: TextStyle(fontWeight: FontWeight.w800, color: h['late'] == true ? const Color(0xFFC2410C) : const Color(0xFF137A28)),
          )
        else if (h['kind'] == 'assessment')
          TextButton(onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const ExamsScreen())), child: Text(tr('Open Exams')))
        else
          Text(tr('Not yet'), style: const TextStyle(color: Brand.textSecondary, fontWeight: FontWeight.w700)),
      ]),
    );
  }
}

/// Share this week's numbers (days studied, practice in the class's subject) with the teacher, or stop.
/// Students (a child can only stop) and guardians (Family → This week).
class ShareWeekTile extends StatefulWidget {
  const ShareWeekTile({super.key, required this.membershipId, required this.on, required this.canStart, this.canStop = true, required this.teacher, this.child, this.help, required this.onChanged});
  final String membershipId;
  final bool on;
  final bool canStart; // a child can stop sharing, but only a guardian can start it
  final bool canStop;
  final String teacher;
  final String? child;
  final String? help;
  final VoidCallback onChanged;
  @override
  State<ShareWeekTile> createState() => _ShareWeekTileState();
}

class _ShareWeekTileState extends State<ShareWeekTile> {
  bool _busy = false;
  late bool _on = widget.on;

  @override
  void didUpdateWidget(ShareWeekTile old) {
    super.didUpdateWidget(old);
    if (old.on != widget.on) _on = widget.on;
  }

  Future<void> _set(bool v) async {
    setState(() => _busy = true);
    try {
      final r = await context.read<Session>().api.put('/classes/memberships/${widget.membershipId}/sharing', {'share': v});
      if (mounted) setState(() => _on = r['shares_week'] == true); // the server's answer
      widget.onChanged();
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Material(
      color: const Color(0xFFEAF1FB),
      borderRadius: BorderRadius.circular(12),
      clipBehavior: Clip.antiAlias,
      child: SwitchListTile(
        key: Key('share-${widget.membershipId}'),
        value: _on,
        onChanged: _busy || !(_on ? widget.canStop : widget.canStart) ? null : _set,
        title: Text(
          widget.child != null ? tr("Share {child}'s week with {teacher}", {'child': widget.child, 'teacher': widget.teacher}) : tr('Share my week with {teacher}', {'teacher': widget.teacher}),
          style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14),
        ),
        subtitle: Text(
          [tr("How many days studied and practice in this class's subject. Never what was asked of the AI."), if (widget.help != null && !_on) tr(widget.help!)].join('\n'),
          style: const TextStyle(fontSize: 12),
        ),
      ),
    );
  }
}
