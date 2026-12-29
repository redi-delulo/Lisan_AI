import 'dart:async';

import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../api.dart';
import '../i18n.dart';
import '../session.dart';
import '../ui.dart';
import 'homework_plan.dart';

class ExamsScreen extends StatefulWidget {
  const ExamsScreen({super.key});
  @override
  State<ExamsScreen> createState() => _ExamsScreenState();
}

class _ExamsScreenState extends State<ExamsScreen> {
  int _v = 0;
  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Scaffold(
      appBar: AppBar(title: Text(tr('Exam practice')), actions: [
        IconButton(key: const Key('open-study-plan'), tooltip: tr('My study plan'), icon: const Icon(Icons.event_note_outlined),
            onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const StudyPlanScreen()))),
      ]),
      body: Loader<List<dynamic>>(
        key: ValueKey(_v),
        load: () async => await api.get('/exams/assessments') as List<dynamic>,
        builder: (context, list, _) => list.isEmpty
            ? const Center(child: Empty('No exams yet', 'Teachers publish exams after every question is checked. Try chapter practice in Ethio School.', icon: Icons.assignment_outlined))
            : ListView.separated(
                padding: const EdgeInsets.all(16),
                itemCount: list.length,
                separatorBuilder: (_, _) => const SizedBox(height: 10),
                itemBuilder: (context, i) {
                  final c = list[i];
                  final limit = c['time_limit_minutes'];
                  return Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Muted('${tr('Grade {n}', {'n': c['grade']})} · ${tr(c['subject'] as String)} · ${c['kind'] == 'mock_exam' ? tr('Mock exam') : tr('Quiz')}', size: 12),
                    H(c['title'] as String, size: 16),
                    const SizedBox(height: 6),
                    Wrap(spacing: 6, runSpacing: 6, children: [
                      Pill(tr('{n} questions', {'n': c['questions']})),
                      Pill(limit == null ? tr('No time limit') : tr('{n} min', {'n': limit})),
                      Pill(tr('Pass: {n}%', {'n': c['pass_percent']})),
                      if (c['best_percent'] != null) Pill(tr('Best: {n}%', {'n': c['best_percent']}), color: Brand.green, bg: const Color(0xFFE8F5E9)),
                    ]),
                    const SizedBox(height: 10),
                    SizedBox(width: double.infinity, child: FilledButton(
                      onPressed: () async {
                        if (c['in_progress_attempt_id'] == null && limit != null) {
                          final ok = await showDialog<bool>(context: context, builder: (ctx) => AlertDialog(
                            title: Text(tr('Start the timer?')),
                            content: Text(tr('This exam has a {n}-minute timer. It starts now and keeps running even if you leave. Start?', {'n': limit})),
                            actions: [TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(tr('Not now'))), FilledButton(onPressed: () => Navigator.pop(ctx, true), child: Text(tr('Start')))],
                          ));
                          if (ok != true) return;
                        }
                        try {
                          final att = await api.post('/exams/assessments/${c['id']}/attempts');
                          if (!context.mounted) return;
                          await Navigator.push(context, MaterialPageRoute(builder: (_) => AttemptScreen(id: att['id'] as String)));
                          setState(() => _v++);
                        } catch (e) {
                          if (context.mounted) toast(context, errorText(e), error: true);
                        }
                      },
                      child: Text(c['in_progress_attempt_id'] != null ? tr('Continue') : (c['attempts'] as int) > 0 ? tr('Try again') : tr('Start')),
                    )),
                  ]));
                },
              ),
      ),
    );
  }
}

class AttemptScreen extends StatefulWidget {
  const AttemptScreen({super.key, required this.id});
  final String id;
  @override
  State<AttemptScreen> createState() => _AttemptScreenState();
}

class _AttemptScreenState extends State<AttemptScreen> {
  Map<String, dynamic>? _att;
  final Map<String, Map<String, dynamic>> _answers = {};
  final Map<String, TextEditingController> _text = {};
  String? _error;
  Timer? _timer;
  Duration? _offset;
  int? _left;
  bool _submitting = false;

  Api get _api => context.read<Session>().api;
  bool get _closed => _att?['status'] != 'in_progress';

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  void _apply(Map<String, dynamic> a) {
    _att = a;
    for (final q in a['questions'] as List) {
      if (q['response'] != null) _answers[q['id'] as String] = (q['response'] as Map).cast<String, dynamic>();
      if (q['kind'] == 'short_answer') _text.putIfAbsent(q['id'] as String, () => TextEditingController(text: (q['response']?['text'] as String?) ?? ''));
    }
    _timer?.cancel();
    if (a['due_at'] != null && a['status'] == 'in_progress') {
      // Trust the server's clock, not the phone's.
      _offset = DateTime.parse(a['server_now'] as String).difference(DateTime.now());
      final due = DateTime.parse(a['due_at'] as String);
      void tick() {
        final left = due.difference(DateTime.now().add(_offset!)).inSeconds;
        setState(() => _left = left < 0 ? 0 : left);
        if (left <= 0) {
          _timer?.cancel();
          _submit();
        }
      }
      tick();
      _timer = Timer.periodic(const Duration(seconds: 1), (_) => tick());
    }
  }

  Future<void> _load() async {
    try {
      final a = await _api.get('/exams/attempts/${widget.id}');
      setState(() => _apply((a as Map).cast<String, dynamic>()));
    } catch (e) {
      setState(() => _error = errorText(e));
    }
  }

  Future<void> _save(String qid, Map<String, dynamic> r) async {
    setState(() => _answers[qid] = r);
    try {
      await _api.put('/exams/attempts/${widget.id}/answers/$qid', r);
    } on ApiError catch (e) {
      if (e.status == 409) {
        _load();
      } else if (mounted) {
        toast(context, e.message, error: true);
      }
    }
  }

  Future<void> _submit() async {
    if (_submitting || _closed) return;
    setState(() => _submitting = true);
    try {
      final a = await _api.post('/exams/attempts/${widget.id}/submit');
      setState(() => _apply((a as Map).cast<String, dynamic>()));
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final a = _att;
    if (a == null) return Scaffold(appBar: AppBar(), body: Center(child: _error != null ? ErrorBox(_error!) : const CircularProgressIndicator()));
    final qs = a['questions'] as List;
    final unanswered = qs.where((q) => !_answers.containsKey(q['id'])).length;
    return Scaffold(
      appBar: AppBar(title: Text(a['title'] as String), actions: [
        if (_left != null && !_closed)
          Padding(padding: const EdgeInsets.only(right: 12), child: Center(child: Pill('⏱ ${_left! ~/ 60}:${(_left! % 60).toString().padLeft(2, '0')}',
              color: _left! < 60 ? Brand.error : Brand.navy))),
      ]),
      body: ListView(padding: const EdgeInsets.fromLTRB(16, 16, 16, 100), children: [
        if (_closed) _Result(a),
        for (var i = 0; i < qs.length; i++) Padding(padding: const EdgeInsets.only(bottom: 12), child: _question(i + 1, qs[i] as Map<String, dynamic>)),
      ]),
      bottomSheet: _closed
          ? null
          : Container(
              color: Colors.white,
              padding: const EdgeInsets.all(12),
              child: SafeArea(top: false, child: Row(children: [
                Expanded(child: Muted(tr('{n}/{total} answered · saved automatically', {'n': qs.length - unanswered, 'total': qs.length}), size: 13)),
                FilledButton(onPressed: _submitting ? null : () async {
                  if (unanswered > 0) {
                    final ok = await showDialog<bool>(context: context, builder: (ctx) => AlertDialog(
                      content: Text(tr('{n} question(s) have no answer. Submit anyway?', {'n': unanswered})),
                      actions: [TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(tr('Keep going'))), FilledButton(onPressed: () => Navigator.pop(ctx, true), child: Text(tr('Submit')))],
                    ));
                    if (ok != true) return;
                  }
                  _submit();
                }, child: Text(tr('Submit'))),
              ])),
            ),
    );
  }

  Widget _question(int n, Map<String, dynamic> q) {
    final id = q['id'] as String;
    final val = _answers[id];
    Widget choice(String label, bool selected, VoidCallback onTap) => Padding(
          padding: const EdgeInsets.only(top: 8),
          child: InkWell(
            onTap: _closed ? null : onTap,
            borderRadius: BorderRadius.circular(12),
            child: Container(
              width: double.infinity,
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(borderRadius: BorderRadius.circular(12), border: Border.all(color: selected ? Brand.orange : Brand.border, width: 2),
                  color: selected ? const Color(0xFFFFF3E8) : Colors.white),
              child: Text(label, style: const TextStyle(fontWeight: FontWeight.w700)),
            ),
          ),
        );
    return Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Text('$n. ${q['stem']}', style: const TextStyle(fontWeight: FontWeight.w900, fontSize: 15)),
      if (q['kind'] == 'single_choice')
        for (var i = 0; i < (q['options'] as List).length; i++) choice('${String.fromCharCode(65 + i)}.  ${q['options'][i]}', val?['index'] == i, () => _save(id, {'index': i})),
      if (q['kind'] == 'true_false') ...[choice(tr('True'), val?['value'] == true, () => _save(id, {'value': true})), choice(tr('False'), val?['value'] == false, () => _save(id, {'value': false}))],
      if (q['kind'] == 'short_answer')
        Padding(padding: const EdgeInsets.only(top: 8), child: Focus(
          onFocusChange: (f) {
            final t = _text[id]!.text.trim();
            if (!f && t.isNotEmpty && t != val?['text']) _save(id, {'text': t});
          },
          child: TextField(controller: _text[id], enabled: !_closed, maxLength: 300, decoration: InputDecoration(hintText: tr('Type your answer'), counterText: '')),
        )),
      if (_closed && !q.containsKey('is_correct'))
        const Padding(padding: EdgeInsets.only(top: 8), child: Muted('Marks for each question appear when the competition ends.', size: 12)),
      if (_closed && q.containsKey('is_correct')) ...[
        const SizedBox(height: 8),
        Container(
          width: double.infinity,
          padding: const EdgeInsets.all(10),
          decoration: BoxDecoration(color: q['is_correct'] == true ? const Color(0xFFE8F5E9) : const Color(0xFFFFEBEE), borderRadius: BorderRadius.circular(10)),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(q['is_correct'] == true ? '✓ ${tr('Correct')}' : q['response'] == null ? tr('No answer') : '✗ ${tr('Not correct')}${q['correct_answer'] != null ? ' — ${tr('correct answer:')} ${q['correct_answer']}' : ''}',
                style: const TextStyle(fontWeight: FontWeight.w900)),
            if ((q['explanation'] as String?)?.isNotEmpty ?? false) Text(q['explanation'] as String),
            if (q['source_page'] != null) Muted(tr('See the textbook, page {n}.', {'n': q['source_page']}), size: 12),
          ]),
        ),
      ],
    ]));
  }
}

class _Result extends StatelessWidget {
  const _Result(this.a);
  final Map<String, dynamic> a;
  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(bottom: 12),
        child: Box(child: Row(children: [
          Icon(Icons.emoji_events, size: 40, color: a['passed'] == false ? Brand.orange : Brand.green),
          const SizedBox(width: 12),
          Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            H('${a['score']}/${a['max_score']}  (${a['percent']}%)', size: 22),
            Muted(a['status'] == 'expired' ? tr('Time ran out — your saved answers were marked.') : a['passed'] == true ? tr('You passed. Well done!') : a['passed'] == false ? tr('Not passed yet. Read the explanations below and try again.') : tr('Read the explanations below to learn from each question.'), size: 13),
          ])),
        ])),
      );
}
