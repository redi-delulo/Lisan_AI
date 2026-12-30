import 'package:image_picker/image_picker.dart';
import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';
import 'package:url_launcher/url_launcher.dart';

import '../i18n.dart';
import '../session.dart';
import '../ui.dart';
import 'exams.dart';

/// Homework from tutors, moving a lesson and "the tutor didn't come", earnings by month, and the study plan (rc49).

bool _confirmed(Map<String, dynamic> b) =>
    ['accepted', 'completed'].contains(b['status']) && ['paid', 'not_required'].contains(b['payment_status']);

// --- Homework --------------------------------------------------------------------------------------------
class LessonHomeworkList extends StatelessWidget {
  const LessonHomeworkList({super.key, required this.b});
  final Map<String, dynamic> b;
  @override
  Widget build(BuildContext context) {
    if (!_confirmed(b)) return const SizedBox.shrink();
    final canSet = b['role'] == 'tutor' && b['group_id'] == null;
    return HomeworkList(loadPath: '/bookings/${b['id']}/homework', setPath: canSet ? '/bookings/${b['id']}/homework' : null, role: b['role'] as String);
  }
}

/// A group lesson's homework, on the tutor's group card.
class GroupHomeworkList extends StatelessWidget {
  const GroupHomeworkList({super.key, required this.groupId});
  final String groupId;
  @override
  Widget build(BuildContext context) =>
      HomeworkList(loadPath: '/tutors/me/groups/$groupId/homework', setPath: '/tutors/me/groups/$groupId/homework', role: 'tutor');
}

class HomeworkList extends StatefulWidget {
  const HomeworkList({super.key, required this.loadPath, required this.role, this.setPath});
  final String loadPath;
  final String? setPath;
  final String role;
  @override
  State<HomeworkList> createState() => _HomeworkListState();
}

class _HomeworkListState extends State<HomeworkList> {
  List<dynamic>? _list;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final l = await context.read<Session>().api.get(widget.loadPath) as List<dynamic>;
      if (mounted) setState(() => _list = l);
    } catch (_) {
      if (mounted) setState(() => _list = const []);
    }
  }

  void _put(Map<String, dynamic> h) => setState(() => _list = [for (final x in _list ?? const []) (x as Map)['id'] == h['id'] ? h : x]);

  Future<void> _new() async {
    final api = context.read<Session>().api;
    final title = TextEditingController(), what = TextEditingController();
    var due = DateTime.now().add(const Duration(days: 7));
    due = DateTime(due.year, due.month, due.day, 18);
    final ok = await showDialog<bool>(context: context, builder: (ctx) => StatefulBuilder(builder: (ctx, set) => AlertDialog(
      title: Text(tr('Set homework')),
      content: SingleChildScrollView(child: Column(mainAxisSize: MainAxisSize.min, children: [
        TextField(key: const Key('hw-title'), controller: title, maxLength: 120, decoration: InputDecoration(labelText: tr('Homework title'), hintText: tr('e.g. Fractions, page 12'))),
        TextField(controller: what, maxLength: 3000, maxLines: 3, decoration: InputDecoration(labelText: tr('What to do (optional)'))),
        ListTile(contentPadding: EdgeInsets.zero, title: Text(tr('Due')), subtitle: Text(when(due.toUtc().toIso8601String())), trailing: const Icon(Icons.edit_calendar),
            onTap: () async {
              final d = await showDatePicker(context: ctx, initialDate: due, firstDate: DateTime.now(), lastDate: DateTime.now().add(const Duration(days: 60)));
              if (d != null) set(() => due = DateTime(d.year, d.month, d.day, due.hour));
            }),
      ])),
      actions: [TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(tr('Cancel'))), FilledButton(key: const Key('hw-save'), onPressed: () => Navigator.pop(ctx, true), child: Text(tr('Set homework')))],
    )));
    if (ok != true || !mounted) return;
    try {
      final h = await api.post(widget.setPath!, {'title': title.text.trim(), 'instructions': what.text.trim(), 'due_at': due.toUtc().toIso8601String()});
      setState(() => _list = [...?_list, h]);
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final list = _list ?? const [];
    if (list.isEmpty && widget.setPath == null) return const SizedBox.shrink();
    return Padding(padding: const EdgeInsets.only(top: 8), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      if (list.isNotEmpty) Text(tr('Homework'), style: const TextStyle(fontWeight: FontWeight.w900)),
      for (final h in list.cast<Map<String, dynamic>>()) HomeworkTile(key: ValueKey(h['id']), h: h, role: widget.role, onChanged: _put),
      if (widget.setPath != null) TextButton.icon(key: const Key('set-homework'), onPressed: _new, icon: const Icon(Icons.assignment_add), label: Text(tr('Set homework'))),
    ]));
  }
}

class HomeworkTile extends StatefulWidget {
  const HomeworkTile({super.key, required this.h, required this.role, required this.onChanged});
  final Map<String, dynamic> h;
  final String role;
  final void Function(Map<String, dynamic>) onChanged;
  @override
  State<HomeworkTile> createState() => _HomeworkTileState();
}

class _HomeworkTileState extends State<HomeworkTile> {
  late final _text = TextEditingController(text: (widget.h['mine'] as Map?)?['text'] as String? ?? '');
  List<int>? _photo;
  bool _busy = false;

  @override
  void dispose() {
    _text.dispose();
    super.dispose();
  }

  Future<void> _handIn() async {
    final api = context.read<Session>().api;
    setState(() => _busy = true);
    try {
      final h = await api.sendForm('PUT', '/homework/${widget.h['id']}/submission', {'text': _text.text},
          bytes: _photo, filename: _photo == null ? null : 'homework-${DateTime.now().millisecondsSinceEpoch}.jpg');
      _photo = null;
      widget.onChanged(h as Map<String, dynamic>);
      if (mounted) toast(context, 'Handed in.');
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    }
    if (mounted) setState(() => _busy = false);
  }

  Future<void> _mark(Map<String, dynamic> s) async {
    final api = context.read<Session>().api;
    final score = TextEditingController(), note = TextEditingController();
    final ok = await showDialog<bool>(context: context, builder: (ctx) => AlertDialog(
      title: Text(tr('Mark')),
      content: Column(mainAxisSize: MainAxisSize.min, children: [
        TextField(key: const Key('hw-score'), controller: score, keyboardType: TextInputType.number, decoration: InputDecoration(labelText: tr('Score out of 100 (optional)'))),
        TextField(controller: note, maxLength: 2000, decoration: InputDecoration(labelText: tr('Comment'))),
      ]),
      actions: [TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(tr('Cancel'))), FilledButton(onPressed: () => Navigator.pop(ctx, true), child: Text(tr('Mark')))],
    ));
    if (ok != true || !mounted) return;
    try {
      final n = int.tryParse(score.text.trim());
      widget.onChanged(await api.post('/homework/${widget.h['id']}/submissions/${s['id']}/mark', {'score': n, 'feedback': note.text.trim()}) as Map<String, dynamic>);
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    }
  }

  Widget _result(Map s) => Padding(padding: const EdgeInsets.only(top: 4), child: Text(
      '${tr('Marked')}${s['score'] != null ? ' · ${tr('{n} out of 100', {'n': s['score']})}' : ''}${(s['feedback'] as String).isNotEmpty ? '\n“${s['feedback']}”' : ''}',
      style: const TextStyle(color: Brand.green, fontWeight: FontWeight.w800)));

  @override
  Widget build(BuildContext context) {
    final h = widget.h;
    final mine = h['mine'] as Map<String, dynamic>?;
    return Container(
      margin: const EdgeInsets.only(top: 6),
      padding: const EdgeInsets.all(10),
      decoration: BoxDecoration(border: Border.all(color: Brand.border), borderRadius: BorderRadius.circular(10)),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text(h['title'] as String, style: const TextStyle(fontWeight: FontWeight.w900)),
        Muted('${tr('Due {when}', {'when': when(h['due_at'] as String)})}${h['for_group'] == true ? ' · ${tr('for the whole group')}' : ''}', size: 12),
        if ((h['instructions'] as String).isNotEmpty) Padding(padding: const EdgeInsets.only(top: 4), child: Text(h['instructions'] as String)),
        if (widget.role == 'tutor') ...[
          Muted(tr('{n} of {m} handed in', {'n': (h['submissions'] as List).length, 'm': h['seats']}), size: 12),
          for (final s in (h['submissions'] as List).cast<Map<String, dynamic>>()) ...[
            const Divider(),
            Text('${s['student_name']} · ${when(s['submitted_at'] as String)}${s['late'] == true ? ' · ${tr('late')}' : ''}', style: const TextStyle(fontWeight: FontWeight.w800)),
            if ((s['text'] as String).isNotEmpty) Text(s['text'] as String),
            if (s['file_name'] != null) Muted(tr('File: {name}', {'name': s['file_name']}), size: 12),
            if (s['marked_at'] != null) _result(s) else TextButton(key: Key('mark-${s['id']}'), onPressed: () => _mark(s), child: Text(tr('Mark'))),
          ],
        ] else ...[
          if (mine != null) ...[
            Muted('${tr('Handed in {when}', {'when': when(mine['submitted_at'] as String)})}${mine['late'] == true ? ' · ${tr('late')}' : ''}', size: 12),
            if (mine['marked_at'] != null) _result(mine),
          ] else if (widget.role == 'guardian')
            Muted(h['overdue'] == true ? tr('Not handed in, and the due date has passed.') : tr('Not handed in yet.'), size: 12),
          if (h['can_submit'] == true) ...[
            const SizedBox(height: 6),
            TextField(key: Key('hw-answer-${h['id']}'), controller: _text, maxLines: 3, maxLength: 5000, decoration: InputDecoration(labelText: tr('Your answer'), border: const OutlineInputBorder())),
            Row(children: [
              TextButton.icon(onPressed: _busy ? null : () async {
                final pick = await ImagePicker().pickImage(source: ImageSource.camera, maxWidth: 2400, maxHeight: 2400, imageQuality: 85);
                if (pick == null) return;
                final bytes = await pick.readAsBytes();
                if (mounted) setState(() => _photo = bytes);
              }, icon: Icon(_photo == null ? Icons.photo_camera_outlined : Icons.check_circle, color: _photo == null ? null : Brand.green),
                  label: Text(_photo == null ? tr('Add a photo') : tr('Photo added'))),
              const Spacer(),
              FilledButton(key: Key('hand-in-${h['id']}'), onPressed: _busy ? null : _handIn, child: Text(mine == null ? tr('Hand in') : tr('Update my answer'))),
            ]),
          ],
        ],
      ]),
    );
  }
}

// --- Moving a lesson, and the tutor didn't come ----------------------------------------------------------
class LessonTimeTools extends StatelessWidget {
  const LessonTimeTools({super.key, required this.b, required this.onChanged});
  final Map<String, dynamic> b;
  final VoidCallback onChanged;

  Future<void> _do(BuildContext context, Future<dynamic> Function() fn, String done) async {
    try {
      await fn();
      if (context.mounted) toast(context, done);
      onChanged();
    } catch (e) {
      if (context.mounted) toast(context, errorText(e), error: true);
    }
  }

  Future<void> _ask(BuildContext context) async {
    final api = context.read<Session>().api;
    String? start;
    if (b['role'] == 'tutor') {
      final d = await showDatePicker(context: context, initialDate: DateTime.now().add(const Duration(days: 2)), firstDate: DateTime.now(), lastDate: DateTime.now().add(const Duration(days: 60)));
      if (d == null || !context.mounted) return;
      final t = await showTimePicker(context: context, initialTime: const TimeOfDay(hour: 16, minute: 0));
      if (t == null) return;
      start = DateTime(d.year, d.month, d.day, t.hour, t.minute - t.minute % 15).toUtc().toIso8601String();
    } else {
      final times = (await api.get('/tutors/${b['tutor_id']}/open-times?duration=${b['duration_minutes']}&days=14') as List).cast<String>()
          .where((x) => x != b['start_at']).toList();
      if (!context.mounted) return;
      if (times.isEmpty) return toast(context, 'The tutor has no other free times in the next 2 weeks.');
      start = await showModalBottomSheet<String>(context: context, builder: (ctx) => SafeArea(child: ListView(children: [
        ListTile(title: Text(tr('New time'), style: const TextStyle(fontWeight: FontWeight.w900))),
        for (final x in times) ListTile(title: Text(when(x)), onTap: () => Navigator.pop(ctx, x)),
      ])));
    }
    if (start == null || !context.mounted) return;
    await _do(context, () => api.post('/bookings/${b['id']}/move', {'start_at': start, 'note': ''}), 'Request sent. The lesson moves when the other side accepts.');
  }

  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    final m = b['move'] as Map<String, dynamic>?;
    final until = b['free_cancel_until'] as String?;
    final showCancelRule = until != null && b['role'] != 'tutor' && b['package_id'] == null && ['paid', 'awaiting_payment'].contains(b['payment_status']);
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      if (showCancelRule)
        Padding(padding: const EdgeInsets.only(top: 6), child: Muted(DateTime.parse(until).isAfter(DateTime.now())
            ? tr("Free cancellation until {when}. After that, the lesson isn't refunded.", {'when': when(until)})
            : tr("The free cancellation time has passed: if you cancel now, the lesson isn't refunded."), size: 12)),
      if (m != null)
        Container(
          margin: const EdgeInsets.only(top: 8),
          padding: const EdgeInsets.all(10),
          decoration: BoxDecoration(color: Brand.orange.withValues(alpha: 0.08), borderRadius: BorderRadius.circular(10)),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(m['by_me'] == true ? tr('You asked to move this lesson to {when}.', {'when': when(m['start_at'] as String)})
                : tr('Asked to move this lesson to {when}.', {'when': when(m['start_at'] as String)}), style: const TextStyle(fontWeight: FontWeight.w800)),
            Wrap(spacing: 8, children: m['by_me'] == true
                ? [TextButton(onPressed: () => _do(context, () => api.post('/bookings/${b['id']}/move/${m['id']}/withdraw'), 'Request withdrawn.'), child: Text(tr('Withdraw')))]
                : [
                    FilledButton(key: const Key('accept-move'), onPressed: () => _do(context, () => api.post('/bookings/${b['id']}/move/${m['id']}/accept'), 'The lesson was moved.'), child: Text(tr('Accept new time'))),
                    OutlinedButton(onPressed: () => _do(context, () => api.post('/bookings/${b['id']}/move/${m['id']}/decline'), 'Declined. The lesson keeps its time.'), child: Text(tr('Keep the old time'))),
                  ]),
          ]),
        ),
      if (b['can_move'] == true)
        TextButton.icon(key: const Key('move-lesson'), onPressed: () => _ask(context), icon: const Icon(Icons.event_repeat), label: Text(tr('Move to another time'))),
      if (b['can_report_no_show'] == true)
        TextButton.icon(onPressed: () async {
          final ok = await showDialog<bool>(context: context, builder: (ctx) => AlertDialog(
            content: Text(tr('Did the tutor not come to the lesson? The lesson is cancelled and you get your money back in full.')),
            actions: [TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(tr('Cancel'))), FilledButton(onPressed: () => Navigator.pop(ctx, true), child: Text(tr("The tutor didn't come")))],
          ));
          if (ok == true && context.mounted) {
            await _do(context, () => api.post('/bookings/${b['id']}/no-show', {'note': ''}), 'Thank you for telling us. The lesson is cancelled and your money comes back in full.');
          }
        }, icon: const Icon(Icons.person_off_outlined, color: Brand.error), label: Text(tr("The tutor didn't come"), style: const TextStyle(color: Brand.error))),
    ]);
  }
}

// --- Earnings by month -----------------------------------------------------------------------------------
class EarningsByMonth extends StatelessWidget {
  const EarningsByMonth({super.key, required this.money});
  final String Function(num cents) money;
  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Loader<Map<String, dynamic>>(
      load: () async => await api.get('/payments/earnings/months') as Map<String, dynamic>,
      builder: (context, m, _) {
        final months = (m['months'] as List).cast<Map<String, dynamic>>().reversed.where((x) => (x['lessons'] as int) > 0 || (x['upcoming_cents'] as num) > 0 || (x['paid_out_cents'] as num) > 0).toList();
        final total = (m['months'] as List).fold<num>(0, (a, x) => a + ((x as Map)['earned_cents'] as num));
        String label(String k) {
          final d = DateTime.parse('$k-01');
          try {
            return DateFormat('MMMM yyyy', Lang.instance.code).format(d);
          } catch (_) {
            return DateFormat('MMMM yyyy', 'en').format(d);
          }
        }
        return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          H(tr('By month'), size: 16),
          Muted(tr('Your share of lessons taught in the last 12 months: {amount}.', {'amount': money(total)}), size: 12),
          for (final x in months)
            ListTile(contentPadding: EdgeInsets.zero, dense: true, title: Text(label(x['month'] as String)),
                subtitle: Text('${tr('{n} lessons', {'n': x['lessons']})}${(x['upcoming_cents'] as num) > 0 ? ' · ${tr('{amount} more after upcoming lessons', {'amount': money(x['upcoming_cents'] as num)})}' : ''}'),
                trailing: Text(money(x['earned_cents'] as num), style: const TextStyle(fontWeight: FontWeight.w900, color: Brand.green))),
          Muted(tr('Download a yearly statement (CSV) on the website, under Earnings.'), size: 12),
        ]);
      },
    );
  }
}

// --- Study plan ------------------------------------------------------------------------------------------
class StudyPlanScreen extends StatefulWidget {
  const StudyPlanScreen({super.key});
  @override
  State<StudyPlanScreen> createState() => _StudyPlanScreenState();
}

class _StudyPlanScreenState extends State<StudyPlanScreen> {
  int _v = 0;
  bool _editing = false;

  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Scaffold(
      appBar: AppBar(title: Text(tr('Study plan'))),
      body: Loader<Map<String, dynamic>>(
        key: ValueKey(_v),
        load: () async => await api.get('/study-plan') as Map<String, dynamic>,
        builder: (context, v, reload) {
          final plan = v['plan'] as Map<String, dynamic>?;
          if (plan == null || _editing) {
            return _PlanForm(view: v, onSaved: () => setState(() { _editing = false; _v++; }), onCancel: plan == null ? null : () => setState(() => _editing = false));
          }
          final tasks = (v['tasks'] as List).cast<Map<String, dynamic>>();
          final week = (v['week'] as List).cast<Map<String, dynamic>>();
          final days = v['days_left'] as int;
          String reason(String? r) => switch (r) { 'new' => tr('Not practised yet'), 'weak' => tr('Needs more practice'), 'review' => tr('Time to review'), 'mock' => tr('Mock exam'), _ => '' };
          return RefreshIndicator(onRefresh: () async => reload(), child: ListView(padding: const EdgeInsets.all(16), children: [
            Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              H(plan['exam_name'] as String, size: 17),
              Muted(days >= 0 ? tr('{n} days to go · {date}', {'n': days, 'date': plan['exam_date']}) : tr('The exam date has passed. Set a new one to keep going.')),
              Muted('${tr('{n} practice sets a day', {'n': plan['tasks_per_day']})} · ${tr('{n} of {m} chapters practised', {'n': v['practised_chapters'], 'm': v['chapters']})}', size: 12),
              Row(children: [
                TextButton(onPressed: () => setState(() => _editing = true), child: Text(tr('Change'))),
                TextButton(onPressed: () async {
                  final ok = await showDialog<bool>(context: context, builder: (ctx) => AlertDialog(content: Text(tr('Delete your study plan? Your practice results stay.')),
                      actions: [TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(tr('Cancel'))), FilledButton(onPressed: () => Navigator.pop(ctx, true), child: Text(tr('Delete')))]));
                  if (ok != true) return;
                  await api.delete('/study-plan');
                  if (mounted) setState(() => _v++);
                }, child: Text(tr('Delete'), style: const TextStyle(color: Brand.error))),
              ]),
            ])),
            const SizedBox(height: 14),
            H(tr('Today'), size: 16),
            if (v['no_material'] == true) Muted(tr('There are no practice questions for these subjects yet.'))
            else if (v['study_day'] != true && tasks.isEmpty) Muted(tr('Today is a rest day in your plan. You can still practise in Ethio School.'))
            else for (final t in tasks)
              ListTile(
                key: Key('task-${t['id']}'),
                contentPadding: EdgeInsets.zero,
                leading: Icon(t['done'] == true ? Icons.check_circle : Icons.radio_button_unchecked, color: t['done'] == true ? Brand.green : Brand.border),
                title: Text(t['kind'] == 'mock' ? t['title'] as String : tr('Practice: {chapter}', {'chapter': t['title']})),
                subtitle: Text('${tr('Grade {n}', {'n': t['grade']})} · ${tr(t['subject'] as String)}${t['done'] == true ? '' : ' · ${reason(t['reason'] as String?)}'}'),
                trailing: t['done'] == true ? null : FilledButton(onPressed: () async {
                  try {
                    final att = t['kind'] == 'mock' ? await api.post('/exams/assessments/${t['id']}/attempts') : await api.post('/exams/chapters/${t['id']}/practice');
                    if (!context.mounted) return;
                    await Navigator.push(context, MaterialPageRoute(builder: (_) => AttemptScreen(id: att['id'] as String)));
                    if (mounted) setState(() => _v++);
                  } catch (e) {
                    if (context.mounted) toast(context, errorText(e), error: true);
                  }
                }, child: Text(tr('Start'))),
              ),
            if (v['study_day'] == true && (v['pending'] as int) == 0 && tasks.isNotEmpty) Text(tr('All done for today. Well done!'), style: const TextStyle(color: Brand.green, fontWeight: FontWeight.w900)),
            const SizedBox(height: 14),
            H(tr('This week'), size: 16),
            const SizedBox(height: 6),
            Row(children: [
              for (final d in week)
                Expanded(child: Container(
                  margin: const EdgeInsets.all(2),
                  padding: const EdgeInsets.symmetric(vertical: 8),
                  decoration: BoxDecoration(border: Border.all(color: d['date'] == v['today'] ? Brand.orange : Brand.border), borderRadius: BorderRadius.circular(8),
                      color: (d['planned'] as int) > 0 && (d['done'] as int) >= (d['planned'] as int) ? Brand.green.withValues(alpha: 0.12) : null),
                  child: Column(children: [
                    Text(DateFormat.E(Lang.instance.code == 'en' ? 'en' : Lang.instance.code).format(DateTime.parse(d['date'] as String)), style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w800)),
                    Text(d['study_day'] == true ? '${d['done']}/${d['planned']}' : '—', style: const TextStyle(fontWeight: FontWeight.w900)),
                  ]),
                )),
            ]),
          ]));
        },
      ),
    );
  }
}

class _PlanForm extends StatefulWidget {
  const _PlanForm({required this.view, required this.onSaved, this.onCancel});
  final Map<String, dynamic> view;
  final VoidCallback onSaved;
  final VoidCallback? onCancel;
  @override
  State<_PlanForm> createState() => _PlanFormState();
}

class _PlanFormState extends State<_PlanForm> {
  late final Map<String, dynamic>? _p = widget.view['plan'] as Map<String, dynamic>?;
  late final _exam = TextEditingController(text: _p?['exam_name'] as String? ?? '');
  late DateTime _date = _p != null ? DateTime.parse(_p['exam_date'] as String) : DateTime.now().add(const Duration(days: 30));
  late final Set<String> _subjects = {...((_p?['grade_subject_ids'] as List?) ?? const []).cast<String>()};
  late int _minutes = _p?['minutes_per_day'] as int? ?? 30;
  late String _days = _p?['days'] as String? ?? '01234';
  late bool _remind = (widget.view['reminder'] as Map)['on'] == true;
  late int _hour = (widget.view['reminder'] as Map)['hour'] as int? ?? 18;
  bool _busy = false;

  @override
  void dispose() {
    _exam.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    final names = [tr('Mon'), tr('Tue'), tr('Wed'), tr('Thu'), tr('Fri'), tr('Sat'), tr('Sun')];
    return Loader<List<dynamic>>(
      load: () async => await api.get('/study-plan/options') as List<dynamic>,
      builder: (context, opts, _) {
        if (opts.isEmpty) {
          return const Center(child: Empty('No practice questions yet', 'A study plan needs checked practice questions. Teachers are adding them; please come back soon.', icon: Icons.event_note_outlined));
        }
        if (_subjects.isEmpty && opts.length == 1) _subjects.add((opts.first as Map)['grade_subject_id'] as String);
        return ListView(padding: const EdgeInsets.all(16), children: [
          Muted(tr('Tell us your exam date and how much time you have. Each day we choose practice from your real results: weak chapters first, then new ones, then reviews.')),
          const SizedBox(height: 10),
          TextField(key: const Key('plan-exam'), controller: _exam, maxLength: 80, decoration: InputDecoration(labelText: tr('Exam'), hintText: tr('e.g. Grade 8 national exam'), border: const OutlineInputBorder())),
          ListTile(contentPadding: EdgeInsets.zero, title: Text(tr('Exam date')), subtitle: Text(DateFormat.yMMMd().format(_date)), trailing: const Icon(Icons.edit_calendar),
              onTap: () async {
                final d = await showDatePicker(context: context, initialDate: _date, firstDate: DateTime.now().add(const Duration(days: 1)), lastDate: DateTime.now().add(const Duration(days: 400)));
                if (d != null) setState(() => _date = d);
              }),
          H(tr('Subjects (up to 6)'), size: 14),
          for (final o in opts.cast<Map<String, dynamic>>())
            CheckboxListTile(contentPadding: EdgeInsets.zero, dense: true, value: _subjects.contains(o['grade_subject_id']),
                onChanged: (on) => setState(() => on == true ? _subjects.add(o['grade_subject_id'] as String) : _subjects.remove(o['grade_subject_id'])),
                title: Text('${tr('Grade {n}', {'n': o['grade']})} · ${tr(o['subject'] as String)}'),
                subtitle: Text(tr('{n} chapters', {'n': o['chapters']}))),
          DropdownButtonFormField<int>(initialValue: _minutes, decoration: InputDecoration(labelText: tr('Time a day')),
              items: [for (final n in [15, 30, 45, 60, 90, 120]) DropdownMenuItem(value: n, child: Text(tr('{n} minutes', {'n': n})))],
              onChanged: (n) => setState(() => _minutes = n ?? 30)),
          const SizedBox(height: 10),
          H(tr('Study days'), size: 14),
          Wrap(spacing: 4, children: [
            for (var i = 0; i < 7; i++)
              FilterChip(label: Text(names[i]), selected: _days.contains('$i'),
                  onSelected: (on) => setState(() => _days = on ? ([..._days.split(''), '$i']..sort()).join() : _days.replaceAll('$i', ''))),
          ]),
          SwitchListTile(contentPadding: EdgeInsets.zero, value: _remind, onChanged: (x) => setState(() => _remind = x), title: Text(tr('Remind me each study day at'))),
          if (_remind)
            DropdownButtonFormField<int>(initialValue: _hour, decoration: InputDecoration(labelText: tr('Reminder time')),
                items: [for (var h = 0; h < 24; h++) DropdownMenuItem(value: h, child: Text(DateFormat.jm().format(DateTime(2026, 1, 1, h))))],
                onChanged: (h) => setState(() => _hour = h ?? 18)),
          const SizedBox(height: 14),
          FilledButton(key: const Key('save-plan'), onPressed: _busy ? null : () async {
            if (_subjects.isEmpty) return toast(context, 'Choose at least one subject.', error: true);
            if (_days.isEmpty) return toast(context, 'Choose at least one day.', error: true);
            setState(() => _busy = true);
            try {
              await api.put('/study-plan', {'exam_name': _exam.text.trim(), 'exam_date': DateFormat('yyyy-MM-dd').format(_date), 'grade_subject_ids': _subjects.toList(),
                'minutes_per_day': _minutes, 'days': _days, 'reminder_hour': _remind ? _hour : null});
              if (context.mounted) toast(context, 'Study plan saved.');
              widget.onSaved();
            } catch (e) {
              if (context.mounted) toast(context, errorText(e), error: true);
            }
            if (mounted) setState(() => _busy = false);
          }, child: Text(tr('Save my plan'))),
          if (widget.onCancel != null) TextButton(onPressed: widget.onCancel, child: Text(tr('Cancel'))),
        ]);
      },
    );
  }
}


// --- Missed-lesson disputes (rc50) ---------------------------------------------------------------------
class DisputeTools extends StatelessWidget {
  const DisputeTools({super.key, required this.b, required this.onChanged});
  final Map<String, dynamic> b;
  final VoidCallback onChanged;
  @override
  Widget build(BuildContext context) {
    final d = b['dispute'] as Map<String, dynamic>?;
    if (d == null) return const SizedBox.shrink();
    if (d['status'] == 'can_dispute') {
      if (b['role'] != 'tutor') return const SizedBox.shrink();
      return Padding(padding: const EdgeInsets.only(top: 6), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Muted(tr("The student said you didn't come. If you were there, you can dispute it until {when}.", {'when': when(d['until'] as String)}), size: 12),
        TextButton.icon(key: const Key('dispute'), icon: const Icon(Icons.gavel_outlined), label: Text(tr('I did come: dispute')), onPressed: () async {
          final note = TextEditingController();
          final ok = await showDialog<bool>(context: context, builder: (ctx) => AlertDialog(
            content: TextField(key: const Key('dispute-note'), controller: note, maxLines: 3, maxLength: 1000, decoration: InputDecoration(labelText: tr('What happened? (at least 10 characters, for our team)'))),
            actions: [TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(tr('Cancel'))), FilledButton(onPressed: () => Navigator.pop(ctx, true), child: Text(tr('I did come: dispute')))],
          ));
          if (ok != true || !context.mounted) return;
          try {
            await context.read<Session>().api.post('/bookings/${b['id']}/dispute', {'note': note.text.trim()});
            if (context.mounted) toast(context, 'Thank you. Our team checks the video-room records and decides; the refund waits until then.');
            onChanged();
          } catch (e) {
            if (context.mounted) toast(context, errorText(e), error: true);
          }
        }),
      ]));
    }
    final text = d['status'] == 'open' ? tr('Missed lesson disputed: our team is checking.')
        : d['status'] == 'refunded' ? tr('Missed lesson checked: refunded.') : tr('Missed lesson checked: it counts as taught.');
    return Padding(padding: const EdgeInsets.only(top: 6), child: Text('$text${(d['decision_note'] as String? ?? '').isNotEmpty ? '\n“${d['decision_note']}”' : ''}',
        style: TextStyle(fontWeight: FontWeight.w800, color: d['status'] == 'open' ? Brand.orangeDark : Brand.navy)));
  }
}

// --- Gifts (rc50) --------------------------------------------------------------------------------------
class GiftsScreen extends StatefulWidget {
  const GiftsScreen({super.key});
  @override
  State<GiftsScreen> createState() => _GiftsScreenState();
}

class _GiftsScreenState extends State<GiftsScreen> {
  int _v = 0;
  final _code = TextEditingController();
  final _name = TextEditingController();
  final _email = TextEditingController();
  final _message = TextEditingController();
  int _amount = 400;
  bool _busy = false;

  @override
  void dispose() {
    for (final c in [_code, _name, _email, _message]) {
      c.dispose();
    }
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Scaffold(
      appBar: AppBar(title: Text(tr('Gifts'))),
      body: Loader<Map<String, dynamic>>(
        key: ValueKey(_v),
        load: () async => await api.get('/gifts') as Map<String, dynamic>,
        builder: (context, g, reload) {
          final mine = (g['mine'] as List).cast<Map<String, dynamic>>();
          final bought = (g['bought'] as List).cast<Map<String, dynamic>>();
          return RefreshIndicator(onRefresh: () async => reload(), child: ListView(padding: const EdgeInsets.all(16), children: [
            if (mine.isNotEmpty) ...[
              H(tr('Your gift money: {amount}', {'amount': birr((g['balance_cents'] as num) / 100)}), size: 16),
              Muted(tr('It pays for lessons and packages when you press Pay (for you, or for your child).'), size: 12),
              for (final x in mine)
                ListTile(contentPadding: EdgeInsets.zero, dense: true, title: Text(x['code'] as String? ?? ''),
                    subtitle: Text(tr('{left} of {amount} left', {'left': birr(((x['balance_cents'] as num?) ?? 0) / 100), 'amount': birr((x['amount_cents'] as num) / 100)}))),
              const Divider(),
            ],
            Row(children: [
              Expanded(child: TextField(key: const Key('gift-code'), controller: _code, textCapitalization: TextCapitalization.characters, maxLength: 24,
                  decoration: InputDecoration(labelText: tr('Got a gift code?'), hintText: 'GIFT-…', counterText: ''))),
              TextButton(key: const Key('claim-gift'), onPressed: () async {
                try {
                  final x = await api.post('/gifts/claim', {'code': _code.text.trim()}) as Map<String, dynamic>;
                  if (context.mounted) toast(context, tr('Gift added: {amount} for your lessons.', {'amount': birr(((x['balance_cents'] as num?) ?? 0) / 100)}));
                  _code.clear();
                  setState(() => _v++);
                } catch (e) {
                  if (context.mounted) toast(context, errorText(e), error: true);
                }
              }, child: Text(tr('Add gift'))),
            ]),
            const SizedBox(height: 14),
            H(tr('Send a lesson gift'), size: 16),
            DropdownButtonFormField<int>(initialValue: _amount, decoration: InputDecoration(labelText: tr('Amount')),
                items: [for (final n in [100, 200, 400, 800, 1200, 2000]) DropdownMenuItem(value: n, child: Text(birr(n)))], onChanged: (n) => setState(() => _amount = n ?? 400)),
            TextField(controller: _name, maxLength: 100, decoration: InputDecoration(labelText: tr('Their name'))),
            TextField(controller: _email, keyboardType: TextInputType.emailAddress, decoration: InputDecoration(labelText: tr('Their email (optional: we email them the code)'))),
            TextField(controller: _message, maxLength: 200, decoration: InputDecoration(labelText: tr('Message (optional)'), hintText: tr('e.g. Good luck with your exams!'))),
            Muted(tr('The gift works for a year, for lessons and lesson packages with any tutor. Pay with Chapa (Telebirr, bank or card).'), size: 12),
            const SizedBox(height: 8),
            FilledButton(key: const Key('buy-gift'), onPressed: _busy ? null : () async {
              setState(() => _busy = true);
              try {
                final p = await api.post('/gifts', {'amount_birr': _amount, 'recipient_name': _name.text.trim(), 'recipient_email': _email.text.trim().isEmpty ? null : _email.text.trim(),
                  'message': _message.text.trim()}) as Map<String, dynamic>;
                if (p['checkout_url'] != null) await launchUrl(Uri.parse(p['checkout_url'] as String), mode: LaunchMode.externalApplication);
                if (context.mounted) toast(context, 'After paying, come back and pull down to refresh.');
              } catch (e) {
                if (context.mounted) toast(context, errorText(e), error: true);
              }
              if (mounted) setState(() => _busy = false);
            }, child: Text(tr('Pay for the gift'))),
            if (bought.isNotEmpty) ...[
              const SizedBox(height: 14),
              H(tr('Gifts you sent'), size: 16),
              for (final x in bought)
                ListTile(contentPadding: EdgeInsets.zero, dense: true, title: Text('${x['recipient_name']} · ${birr((x['amount_cents'] as num) / 100)}'),
                    subtitle: Text('${x['code'] ?? ''} · ${x['claimed'] == true ? tr('claimed') : tr('not claimed yet')}')),
            ],
          ]));
        },
      ),
    );
  }
}
