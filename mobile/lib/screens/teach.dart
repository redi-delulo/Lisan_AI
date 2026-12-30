// Teachers in the app: their classes, this week's report, homework and students (the same as Classes on the
// website, backend app/api/classes.py). Shown at the top of Classes for people who can teach (classes:teach).
import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../i18n.dart';
import '../session.dart';
import '../ui.dart';
import 'goals_access.dart';
import 'placement_duels.dart';

String gsText(dynamic gs) => gs is Map ? '${tr('Grade {n}', {'n': gs['grade']})} · ${tr(gs['subject'] as String)}' : '';

const _reasons = {'missing': 'Missed homework', 'low': 'Low homework scores', 'inactive': 'Not studied this week'};

/// "Classes I teach" with a button for a new class.
class TeachingSection extends StatefulWidget {
  const TeachingSection({super.key});
  @override
  State<TeachingSection> createState() => _TeachingSectionState();
}

class _TeachingSectionState extends State<TeachingSection> {
  int _reload = 0;

  Future<void> _newClass() async {
    final made = await Navigator.push<bool>(context, MaterialPageRoute(builder: (_) => const NewClassScreen()));
    if (made == true) setState(() => _reload++);
  }

  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      Row(children: [
        const Expanded(child: H('Classes I teach', size: 18)),
        TextButton.icon(key: const Key('new-class'), onPressed: _newClass, icon: const Icon(Icons.add), label: Text(tr('New class'))),
      ]),
      const SizedBox(height: 6),
      Loader<dynamic>(
        key: ValueKey(_reload),
        load: () => api.get('/classes/teaching'),
        builder: (context, d, reload) {
          final classes = (d as List).cast<Map>().where((c) => c['status'] == 'active').toList();
          if (classes.isEmpty) return const Muted('No classes yet. Make one and give your students its code.', size: 13);
          return Column(children: [
            for (final c in classes)
              Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: Material(
                  color: Colors.white,
                  borderRadius: BorderRadius.circular(16),
                  child: ListTile(
                    key: Key('teach-${c['id']}'),
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16), side: const BorderSide(color: Brand.border)),
                    title: Text(c['name'] as String, style: const TextStyle(fontWeight: FontWeight.w800)),
                    subtitle: Text([
                      if (c['grade_subject'] != null) gsText(c['grade_subject']),
                      tr('Students: {n}', {'n': c['students']}),
                      if ((c['waiting'] as int? ?? 0) > 0) tr('Waiting: {n}', {'n': c['waiting']}),
                    ].join(' · ')),
                    trailing: const Icon(Icons.chevron_right),
                    onTap: () async {
                      await Navigator.push(context, MaterialPageRoute(builder: (_) => TeachClassScreen(id: c['id'] as String)));
                      reload();
                    },
                  ),
                ),
              ),
          ]);
        },
      ),
      const SizedBox(height: 18),
    ]);
  }
}

class NewClassScreen extends StatefulWidget {
  const NewClassScreen({super.key});
  @override
  State<NewClassScreen> createState() => _NewClassScreenState();
}

class _NewClassScreenState extends State<NewClassScreen> {
  final _name = TextEditingController();
  String? _gs;
  bool _busy = false;

  Future<void> _save() async {
    if (_name.text.trim().length < 2) return;
    setState(() => _busy = true);
    try {
      await context.read<Session>().api.post('/classes', {'name': _name.text.trim(), 'grade_subject_id': _gs});
      if (mounted) Navigator.pop(context, true);
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Scaffold(
      appBar: AppBar(title: Text(tr('New class'))),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        TextField(key: const Key('class-name'), controller: _name, maxLength: 80, decoration: InputDecoration(labelText: tr('Class name'), hintText: tr('For example Grade 7 A'))),
        const SizedBox(height: 8),
        Loader<dynamic>(
          load: () => api.get('/classes/grade-subjects'),
          builder: (context, d, _) => DropdownButtonFormField<String?>(
            key: const Key('class-gs'),
            initialValue: _gs,
            decoration: InputDecoration(labelText: tr('Grade and subject (optional)')),
            items: [
              DropdownMenuItem<String?>(value: null, child: Text(tr('No subject'))),
              for (final g in (d as List).cast<Map>()) DropdownMenuItem<String?>(value: g['id'] as String, child: Text(gsText(g))),
            ],
            onChanged: (v) => setState(() => _gs = v),
          ),
        ),
        const SizedBox(height: 16),
        FilledButton(key: const Key('class-create'), onPressed: _busy ? null : _save, child: Text(tr('Make the class'))),
      ]),
    );
  }
}

/// One class: join code, this week, homework and students.
class TeachClassScreen extends StatefulWidget {
  const TeachClassScreen({super.key, required this.id});
  final String id;
  @override
  State<TeachClassScreen> createState() => _TeachClassScreenState();
}

class _TeachClassScreenState extends State<TeachClassScreen> {
  int _reload = 0;
  void _again() => setState(() => _reload++);

  Future<void> _act(Future<void> Function() f, String done) async {
    try {
      await f();
      if (mounted) toast(context, done);
      _again();
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    }
  }

  Future<bool> _sure(String question) async =>
      await showDialog<bool>(
        context: context,
        builder: (c) => AlertDialog(
          content: Text(tr(question)),
          actions: [
            TextButton(onPressed: () => Navigator.pop(c, false), child: Text(tr('Cancel'))),
            FilledButton(onPressed: () => Navigator.pop(c, true), child: Text(tr('Yes'))),
          ],
        ),
      ) ==
      true;

  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Loader<List<dynamic>>(
      key: ValueKey(_reload),
      load: () async => [await api.get('/classes/${widget.id}'), await api.get('/classes/${widget.id}/report')],
      builder: (context, d, reload) {
        final c = d[0] as Map;
        final r = d[1] as Map;
        final s = r['summary'] as Map;
        final students = (c['students_list'] as List).cast<Map>();
        final homework = (c['homework_list'] as List).cast<Map>();
        final help = (r['students'] as List).cast<Map>().where((x) => (x['needs_help'] as List).isNotEmpty).toList();
        return Scaffold(
          appBar: AppBar(title: Text(c['name'] as String)),
          floatingActionButton: FloatingActionButton.extended(
            key: const Key('set-homework'),
            onPressed: () async {
              final ok = await Navigator.push<bool>(context, MaterialPageRoute(builder: (_) => SetHomeworkScreen(classId: widget.id)));
              if (ok == true) _again();
            },
            icon: const Icon(Icons.add_task),
            label: Text(tr('Set homework')),
          ),
          body: ListView(padding: const EdgeInsets.fromLTRB(16, 16, 16, 96), children: [
            Box(child: Row(children: [
              Expanded(
                child: Semantics(
                  label: tr('Join code {code}', {'code': c['join_code']}),
                  excludeSemantics: true,
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    const Muted('Class code for your students', size: 12),
                    Text(c['join_code'] as String, style: const TextStyle(fontSize: 26, fontWeight: FontWeight.w900, letterSpacing: 4, color: Brand.navy)),
                  ]),
                ),
              ),
              IconButton(
                key: const Key('copy-code'),
                tooltip: tr('Copy code {code}', {'code': c['join_code']}),
                icon: const Icon(Icons.copy),
                onPressed: () async {
                  await Clipboard.setData(ClipboardData(text: c['join_code'] as String));
                  if (context.mounted) toast(context, 'Copied');
                },
              ),
              IconButton(
                tooltip: tr('New code'),
                icon: const Icon(Icons.refresh),
                onPressed: () async {
                  if (await _sure('Make a new code? The old code stops working.')) _act(() => api.post('/classes/${widget.id}/new-code', {}), 'Saved.');
                },
              ),
            ])),
            const SizedBox(height: 16),
            const H('This week', size: 18),
            const SizedBox(height: 8),
            if ((s['students'] as int) == 0)
              const Muted('No students yet. Give them the class code.', size: 13)
            else ...[
              Row(children: [
                _Tile(tr('Studied this week'), (s['sharing_week'] as int) > 0 ? '${s['active_this_week']}/${s['sharing_week']}' : '—'),
                const SizedBox(width: 8),
                _Tile(tr('Homework done'), s['completion_percent'] == null ? '—' : '${s['completion_percent']}%'),
                const SizedBox(width: 8),
                _Tile(tr('Average score'), s['average_percent'] == null ? '—' : '${s['average_percent']}%'),
              ]),
              if ((s['sharing_week'] as int) < (s['students'] as int)) ...[
                const SizedBox(height: 6),
                Muted(tr('{n} students joined before they were asked to share their week, so you see only their homework.', {'n': (s['students'] as int) - (s['sharing_week'] as int)}), size: 12),
              ],
              const SizedBox(height: 10),
              Text(help.isEmpty ? tr('Everyone is on track this week.') : tr('Needs help: {n}', {'n': help.length}), style: const TextStyle(fontWeight: FontWeight.w800)),
              for (final x in help)
                Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: Box(
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Text(x['name'] as String, style: const TextStyle(fontWeight: FontWeight.w800)),
                      const SizedBox(height: 4),
                      Wrap(spacing: 6, runSpacing: 4, children: [for (final k in (x['needs_help'] as List)) Pill(tr(_reasons[k] ?? k as String))]),
                      const SizedBox(height: 4),
                      Text(
                        [
                          if ((x['homework_missing'] as int) > 0) tr('{n} homework missed', {'n': x['homework_missing']}),
                          if (x['homework_average_percent'] != null) tr('Homework average {n}%', {'n': x['homework_average_percent']}),
                          x['shares_week'] == true ? tr('Studied {n} of 7 days', {'n': x['days_active_7'] ?? 0}) : tr('Week not shared'),
                        ].join(' · '),
                        style: const TextStyle(fontSize: 12, color: Brand.textSecondary),
                      ),
                    ]),
                  ),
                ),
            ],
            const SizedBox(height: 18),
            const H('Homework', size: 18),
            if (homework.isEmpty) const Muted('No homework yet.', size: 13),
            for (final h in homework)
              _HomeworkTile(
                h: h,
                stats: (r['homework'] as List).cast<Map>().firstWhere((x) => x['id'] == h['id'], orElse: () => const {}),
                students: s['students'] as int,
                onDelete: () async {
                  if (await _sure('Remove this homework?')) _act(() => api.delete('/classes/${widget.id}/homework/${h['id']}'), 'Removed.');
                },
              ),
            const SizedBox(height: 18),
            const H('Students', size: 18),
            if (students.isEmpty) const Muted('No students yet. Give them the class code.', size: 13),
            for (final st in students)
              ListTile(
                contentPadding: EdgeInsets.zero,
                title: Text(st['name'] as String),
                subtitle: st['status'] == 'pending_guardian' ? Text(tr('Waiting for a parent or guardian')) : null,
                trailing: IconButton(
                  tooltip: tr('Remove {name} from the class', {'name': st['name']}),
                  icon: const Icon(Icons.person_remove_outlined),
                  onPressed: () async {
                    if (await _sure('Remove this student from the class?')) _act(() => api.delete('/classes/${widget.id}/students/${st['student_id']}'), 'Removed.');
                  },
                ),
              ),
            const SizedBox(height: 16),
            Box(child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              SwitchListTile(
                key: const Key('board-toggle'),
                contentPadding: EdgeInsets.zero,
                value: c['leaderboard_on'] == true,
                title: Text(tr('Weekly class board'), style: const TextStyle(fontWeight: FontWeight.w800)),
                subtitle: Text(tr('Off by default. Shows first names and points for this week. Students and guardians can take a name off.'), style: const TextStyle(fontSize: 12)),
                onChanged: (v) => _act(() => api.patch('/classes/${widget.id}', {'leaderboard_on': v}), 'Saved.'),
              ),
              if (c['leaderboard_on'] == true) ClassBoardView(classId: widget.id),
              SwitchListTile(
                key: const Key('duels-toggle'),
                contentPadding: EdgeInsets.zero,
                value: c['duels_on'] == true,
                title: Text(tr('Quiz duels'), style: const TextStyle(fontWeight: FontWeight.w800)),
                subtitle: Text(tr("Off by default. Students challenge a classmate to 5 checked questions from this class's subject. First names only, no chat."), style: const TextStyle(fontSize: 12)),
                onChanged: (v) => _act(() => api.patch('/classes/${widget.id}', {'duels_on': v}), 'Saved.'),
              ),
            ])),
            const SizedBox(height: 12),
            TeacherNotesView(classId: widget.id),
          ]),
        );
      },
    );
  }
}

class _Tile extends StatelessWidget {
  const _Tile(this.label, this.value);
  final String label;
  final String value;
  @override
  Widget build(BuildContext context) => Expanded(
        child: Semantics(
          container: true,
          label: '$label: $value',
          child: ExcludeSemantics(
            child: Container(
              padding: const EdgeInsets.all(10),
              decoration: BoxDecoration(color: const Color(0xFFEAF1FB), borderRadius: BorderRadius.circular(12)),
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(label, style: const TextStyle(fontSize: 11, color: Brand.textSecondary, fontWeight: FontWeight.w600)),
                Text(value, style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w900, color: Brand.navy)),
              ]),
            ),
          ),
        ),
      );
}

class _HomeworkTile extends StatelessWidget {
  const _HomeworkTile({required this.h, required this.stats, required this.students, required this.onDelete});
  final Map h;
  final Map stats;
  final int students;
  final VoidCallback onDelete;
  @override
  Widget build(BuildContext context) {
    final due = h['due_at'] as String?;
    return ListTile(
      contentPadding: EdgeInsets.zero,
      title: Text(h['title'] as String, style: const TextStyle(fontWeight: FontWeight.w700)),
      subtitle: Text([
        h['kind'] == 'assessment' ? tr('Quiz') : tr('Chapter practice'),
        if (due != null) tr('Due {date}', {'date': when(due)}),
        if (stats.isNotEmpty) '${tr('Done')} ${stats['done']}/$students',
        if (stats.isNotEmpty && (stats['missing'] as int) > 0) '${tr('Missed')} ${stats['missing']}',
        if (stats['average_percent'] != null) '${tr('Average score')} ${stats['average_percent']}%',
      ].join(' · ')),
      trailing: IconButton(tooltip: tr('Remove this homework'), icon: const Icon(Icons.delete_outline), onPressed: onDelete),
    );
  }
}

class SetHomeworkScreen extends StatefulWidget {
  const SetHomeworkScreen({super.key, required this.classId});
  final String classId;
  @override
  State<SetHomeworkScreen> createState() => _SetHomeworkScreenState();
}

class _SetHomeworkScreenState extends State<SetHomeworkScreen> {
  String _kind = 'assessment';
  String? _target;
  DateTime? _due;
  final _instructions = TextEditingController();
  bool _busy = false;

  Future<void> _pickDue() async {
    final now = DateTime.now();
    final day = await showDatePicker(context: context, firstDate: now, lastDate: now.add(const Duration(days: 365)), initialDate: _due ?? now.add(const Duration(days: 7)));
    if (day == null || !mounted) return;
    final time = await showTimePicker(context: context, initialTime: const TimeOfDay(hour: 20, minute: 0));
    if (!mounted) return;
    setState(() => _due = DateTime(day.year, day.month, day.day, time?.hour ?? 20, time?.minute ?? 0));
  }

  Future<void> _save() async {
    if (_target == null) return;
    setState(() => _busy = true);
    try {
      await context.read<Session>().api.post('/classes/${widget.classId}/homework', {
        'kind': _kind,
        'target_id': _target,
        'instructions': _instructions.text.trim(),
        'due_at': _due?.toUtc().toIso8601String(),
      });
      if (mounted) Navigator.pop(context, true);
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Scaffold(
      appBar: AppBar(title: Text(tr('Set homework'))),
      body: Loader<dynamic>(
        load: () => api.get('/classes/${widget.classId}/homework-options'),
        builder: (context, d, _) {
          final options = _kind == 'assessment'
              ? [for (final a in (d['assessments'] as List).cast<Map>()) (a['id'] as String, a['title'] as String)]
              : [for (final c in (d['chapters'] as List).cast<Map>()) (c['id'] as String, '${c['textbook']} — ${tr('Chapter {n}', {'n': c['number']})}: ${c['title']}')];
          return ListView(padding: const EdgeInsets.all(16), children: [
            SegmentedButton<String>(
              segments: [
                ButtonSegment(value: 'assessment', label: Text(tr('Quiz or mock exam'))),
                ButtonSegment(value: 'chapter_practice', label: Text(tr('Chapter practice'))),
              ],
              selected: {_kind},
              onSelectionChanged: (v) => setState(() {
                _kind = v.first;
                _target = null;
              }),
            ),
            const SizedBox(height: 12),
            if (options.isEmpty)
              Muted(_kind == 'assessment' ? 'No published quizzes for this class yet.' : 'No chapters with checked practice questions for this class yet.', size: 13)
            else
              DropdownButtonFormField<String>(
                key: const Key('hw-target'),
                isExpanded: true,
                initialValue: _target,
                decoration: InputDecoration(labelText: tr(_kind == 'assessment' ? 'Quiz' : 'Chapter')),
                items: [for (final o in options) DropdownMenuItem(value: o.$1, child: Text(o.$2, overflow: TextOverflow.ellipsis))],
                onChanged: (v) => setState(() => _target = v),
              ),
            const SizedBox(height: 12),
            TextField(controller: _instructions, maxLength: 500, maxLines: 3, decoration: InputDecoration(labelText: tr('Instructions (optional)'))),
            ListTile(
              contentPadding: EdgeInsets.zero,
              leading: const Icon(Icons.event),
              title: Text(_due == null ? tr('No due date') : tr('Due {date}', {'date': when(_due!.toUtc().toIso8601String())})),
              trailing: TextButton(onPressed: _pickDue, child: Text(tr(_due == null ? 'Add a due date' : 'Change'))),
            ),
            const SizedBox(height: 12),
            FilledButton(key: const Key('hw-save'), onPressed: _busy || _target == null ? null : _save, child: Text(tr('Set homework'))),
          ]);
        },
      ),
    );
  }
}
