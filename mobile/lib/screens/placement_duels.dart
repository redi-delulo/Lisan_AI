import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../api.dart';
import '../i18n.dart';
import '../offline.dart';
import '../session.dart';
import '../ui.dart';
import 'exams.dart';

/// Placement test, offline chapter practice, class notes and quiz duels.

/// One question with tappable answers (single choice, true/false) or a text box (short answer).
class QuestionChoices extends StatefulWidget {
  const QuestionChoices({super.key, required this.n, required this.q, required this.value, required this.onAnswer});
  final int n;
  final Map q;
  final Map? value;
  final ValueChanged<Map<String, dynamic>> onAnswer;
  @override
  State<QuestionChoices> createState() => _QuestionChoicesState();
}

class _QuestionChoicesState extends State<QuestionChoices> {
  late final _text = TextEditingController(text: widget.value?['text'] as String? ?? '');
  @override
  Widget build(BuildContext context) {
    final q = widget.q;
    final val = widget.value;
    Widget choice(String key, String label, bool selected, Map<String, dynamic> r) => Padding(
          padding: const EdgeInsets.only(top: 8),
          child: InkWell(
            key: Key(key),
            onTap: () => widget.onAnswer(r),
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
    final id = q['id'];
    return Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Text('${widget.n}. ${q['stem']}', style: const TextStyle(fontWeight: FontWeight.w900, fontSize: 15)),
      if (q['kind'] == 'single_choice')
        for (var i = 0; i < (q['options'] as List).length; i++) choice('q-$id-$i', '${String.fromCharCode(65 + i)}.  ${q['options'][i]}', val?['index'] == i, {'index': i}),
      if (q['kind'] == 'true_false') ...[
        choice('q-$id-true', tr('True'), val?['value'] == true, {'value': true}),
        choice('q-$id-false', tr('False'), val?['value'] == false, {'value': false}),
      ],
      if (q['kind'] == 'short_answer')
        Padding(
          padding: const EdgeInsets.only(top: 8),
          child: TextField(key: Key('q-$id-text'), controller: _text, maxLength: 300, decoration: InputDecoration(hintText: tr('Type your answer'), counterText: ''),
              onChanged: (t) => widget.onAnswer({'text': t.trim()})),
        ),
    ]));
  }
}

// --- Placement test -------------------------------------------------------------------------------
class PlacementScreen extends StatefulWidget {
  const PlacementScreen({super.key});
  @override
  State<PlacementScreen> createState() => _PlacementScreenState();
}

class _PlacementScreenState extends State<PlacementScreen> {
  String? _subject;
  int _grade = 6;
  Map? _test;
  Map<String, dynamic>? _answer;
  bool _busy = false;

  Future<void> _run(Future<dynamic> Function() f) async {
    setState(() => _busy = true);
    try {
      final r = await f();
      if (mounted) setState(() { _test = r as Map; _answer = null; });
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    final t = _test;
    return Scaffold(
      appBar: AppBar(title: Text(tr('Placement test'))),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        const Muted('Answer up to 12 checked questions. We suggest which grade to start at. It is not an exam and nobody else sees it.', size: 13),
        const SizedBox(height: 12),
        if (t == null)
          Loader<dynamic>(
            load: () => api.get('/placement/subjects'),
            builder: (context, d, _) {
              final subs = (d as List).cast<Map>();
              if (subs.isEmpty) return const Empty('No placement tests yet', 'Placement tests appear when teachers have checked enough questions for a subject.');
              _subject ??= subs.first['id'] as String;
              return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                DropdownButtonFormField<String>(
                  key: const Key('placement-subject'),
                  initialValue: _subject,
                  decoration: InputDecoration(labelText: tr('Subject')),
                  items: [for (final s in subs) DropdownMenuItem(value: s['id'] as String, child: Text(tr(s['name'] as String)))],
                  onChanged: (v) => setState(() => _subject = v),
                ),
                const SizedBox(height: 10),
                DropdownButtonFormField<int>(
                  key: const Key('placement-grade'),
                  initialValue: _grade,
                  decoration: InputDecoration(labelText: tr('The grade you are in now')),
                  items: [for (var g = 1; g <= 12; g++) DropdownMenuItem(value: g, child: Text(tr('Grade {n}', {'n': g})))],
                  onChanged: (v) => setState(() => _grade = v ?? 6),
                ),
                const SizedBox(height: 14),
                FilledButton(key: const Key('placement-start'), onPressed: _busy ? null : () => _run(() => api.post('/placement', {'subject_id': _subject, 'start_grade': _grade})),
                    child: Text(tr('Start the test'))),
              ]);
            },
          )
        else if (t['status'] == 'in_progress' && t['question'] != null) ...[
          Muted(tr('{subject} · question {n} of up to {max}', {'subject': tr(t['subject'] as String), 'n': (t['answered'] as int) + 1, 'max': t['max_questions']}), size: 12),
          const SizedBox(height: 8),
          QuestionChoices(key: ValueKey(t['question']['id']), n: (t['answered'] as int) + 1, q: t['question'] as Map, value: _answer, onAnswer: (a) => setState(() => _answer = a)),
          const SizedBox(height: 12),
          FilledButton(
            key: const Key('placement-next'),
            onPressed: _busy || _answer == null ? null : () => _run(() => api.post('/placement/${t['id']}/answer', {..._answer!, 'question_id': t['question']['id']})),
            child: Text(tr('Next')),
          ),
        ] else
          Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            H(tr('Start {subject} at Grade {n}', {'subject': tr(t['subject'] as String), 'n': t['result_grade'] ?? 1}), size: 18),
            const Muted('This is a suggestion from a short test. Your teacher knows you best.', size: 13),
            const SizedBox(height: 8),
            OutlinedButton(onPressed: () => setState(() => _test = null), child: Text(tr('Try another subject'))),
          ])),
      ]),
    );
  }
}

// --- Offline chapter practice ---------------------------------------------------------------------
const practicePackPrefix = 'practice-pack/';

extension OfflinePracticeButton on Widget {
  /// The practice button with a "save for offline" button under it.
  Widget withOffline(String chapterId) => Column(crossAxisAlignment: CrossAxisAlignment.start, children: [this, SaveOfflinePractice(chapterId: chapterId)]);
}

class SaveOfflinePractice extends StatefulWidget {
  const SaveOfflinePractice({super.key, required this.chapterId});
  final String chapterId;
  @override
  State<SaveOfflinePractice> createState() => _SaveOfflinePracticeState();
}

class _SaveOfflinePracticeState extends State<SaveOfflinePractice> {
  bool _busy = false;
  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(bottom: 14),
        child: TextButton.icon(
          key: const Key('save-practice-offline'),
          icon: const Icon(Icons.download_outlined),
          label: Text(tr('Save a practice set for offline')),
          onPressed: _busy
              ? null
              : () async {
                  setState(() => _busy = true);
                  try {
                    final att = await context.read<Session>().api.post('/exams/chapters/${widget.chapterId}/practice') as Map;
                    final key = '$practicePackPrefix${att['id']}';
                    await OfflineStore.instance.put(key, {'attempt': att, 'answers': <String, dynamic>{}, 'ready': false}, title: att['title'] as String);
                    await OfflineStore.instance.setPinned(key, true, title: att['title'] as String);
                    if (context.mounted) toast(context, tr('Saved. Answer it any time in School → Offline practice.'));
                  } catch (e) {
                    if (context.mounted) toast(context, errorText(e), error: true);
                  } finally {
                    if (mounted) setState(() => _busy = false);
                  }
                },
        ),
      );
}

/// Send a finished offline practice set. True when the server marked it (the saved copy is then removed).
Future<Map?> sendPracticePack(Api api, String key) async {
  final saved = await OfflineStore.instance.get(key);
  if (saved == null) return null;
  final data = (saved.data as Map).cast<String, dynamic>();
  final att = data['attempt'] as Map;
  final answers = (data['answers'] as Map).entries.map((e) => {...(e.value as Map).cast<String, dynamic>(), 'question_id': e.key}).toList();
  try {
    final r = await api.post('/exams/attempts/${att['id']}/offline-submit', {'answers': answers}) as Map;
    await OfflineStore.instance.remove(key);
    return r;
  } on ApiError catch (e) {
    if (e.status == 404) await OfflineStore.instance.remove(key); // the set is gone on the server: nothing to keep
    rethrow;
  }
}

/// Send every set the learner finished while offline (called when the phone is back online).
Future<void> sendReadyPracticePacks(Api api) async {
  for (final it in await OfflineStore.instance.pinned()) {
    if (!it.key.startsWith(practicePackPrefix)) continue;
    final saved = await OfflineStore.instance.get(it.key);
    if (saved != null && (saved.data as Map)['ready'] == true) {
      try {
        await sendPracticePack(api, it.key);
      } catch (_) {}
    }
  }
}

class OfflinePracticeScreen extends StatelessWidget {
  const OfflinePracticeScreen({super.key});
  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: Text(tr('Offline practice'))),
        body: ListenableBuilder(
          listenable: OfflineStore.instance,
          builder: (context, _) => FutureBuilder(
            future: OfflineStore.instance.pinned(),
            builder: (context, snap) {
              final packs = (snap.data ?? const []).where((it) => it.key.startsWith(practicePackPrefix)).toList();
              if (packs.isEmpty) return const Empty('No saved practice', 'In a chapter, tap “Save a practice set for offline”.', icon: Icons.quiz_outlined);
              return ListView(padding: const EdgeInsets.all(16), children: [
                const Muted('Answer without internet. Your answers are sent and marked when you are online.', size: 13),
                for (final p in packs)
                  ListTile(
                    key: Key('pack-${p.key}'),
                    leading: const Icon(Icons.quiz_outlined),
                    title: Text(p.title, style: const TextStyle(fontWeight: FontWeight.w800)),
                    trailing: const Icon(Icons.chevron_right),
                    onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => OfflinePackScreen(storeKey: p.key))),
                  ),
              ]);
            },
          ),
        ),
      );
}

class OfflinePackScreen extends StatefulWidget {
  const OfflinePackScreen({super.key, required this.storeKey});
  final String storeKey;
  @override
  State<OfflinePackScreen> createState() => _OfflinePackScreenState();
}

class _OfflinePackScreenState extends State<OfflinePackScreen> {
  Map<String, dynamic>? _data;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    OfflineStore.instance.get(widget.storeKey).then((s) {
      if (mounted) setState(() => _data = s == null ? null : (s.data as Map).cast<String, dynamic>());
    });
  }

  Future<void> _answer(String qid, Map<String, dynamic> r) async {
    final answers = (_data!['answers'] as Map).cast<String, dynamic>();
    answers[qid] = r;
    setState(() => _data = {..._data!, 'answers': answers});
    await OfflineStore.instance.put(widget.storeKey, _data);
    await OfflineStore.instance.studiedOfflineToday(); // a learning day, sent with the other offline days
  }

  Future<void> _send() async {
    final api = context.read<Session>().api;
    setState(() => _busy = true);
    try {
      final r = await sendPracticePack(api, widget.storeKey);
      if (!mounted) return;
      if (r != null) {
        Navigator.pushReplacement(context, MaterialPageRoute(builder: (_) => AttemptScreen(id: r['id'] as String)));
      }
    } catch (e) {
      // Offline: keep the answers and send them automatically when the phone is back online.
      await OfflineStore.instance.put(widget.storeKey, {..._data!, 'ready': true});
      if (mounted) toast(context, tr('You are offline. Your answers are saved and will be sent when you are back online.'));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final d = _data;
    if (d == null) return Scaffold(appBar: AppBar(), body: const Center(child: CircularProgressIndicator()));
    final att = d['attempt'] as Map;
    final answers = (d['answers'] as Map).cast<String, dynamic>();
    final qs = (att['questions'] as List).cast<Map>();
    return Scaffold(
      appBar: AppBar(title: Text(att['title'] as String)),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        if (d['ready'] == true) const Padding(padding: EdgeInsets.only(bottom: 8), child: Muted('Waiting for internet to send your answers.', size: 13)),
        for (var i = 0; i < qs.length; i++)
          Padding(padding: const EdgeInsets.only(bottom: 10), child: QuestionChoices(n: i + 1, q: qs[i], value: answers[qs[i]['id']] as Map?, onAnswer: (r) => _answer(qs[i]['id'] as String, r))),
        FilledButton(key: const Key('pack-send'), onPressed: _busy || answers.isEmpty ? null : _send, child: Text(tr('Send my answers'))),
      ]),
    );
  }
}

// --- Class notes ----------------------------------------------------------------------------------
class ClassNotesView extends StatelessWidget {
  const ClassNotesView({super.key, required this.notes});
  final List notes;
  @override
  Widget build(BuildContext context) {
    if (notes.isEmpty) return const SizedBox.shrink();
    return Container(
      key: const Key('class-notes'),
      margin: const EdgeInsets.only(bottom: 8),
      padding: const EdgeInsets.all(10),
      decoration: BoxDecoration(color: const Color(0xFFEAF1FB), borderRadius: BorderRadius.circular(12)),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [const Icon(Icons.campaign_outlined, size: 18, color: Color(0xFFC2410C)), const SizedBox(width: 6), Text(tr('Notes from the teacher'), style: const TextStyle(fontWeight: FontWeight.w800))]),
        for (final n in notes.cast<Map>())
          Padding(
            padding: const EdgeInsets.only(top: 6),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(n['text'] as String, style: const TextStyle(fontWeight: FontWeight.w600)),
              Text('${n['author']} · ${when(n['created_at'] as String)}', style: const TextStyle(fontSize: 11, color: Brand.textSecondary)),
            ]),
          ),
      ]),
    );
  }
}

/// Teacher: post a note to the class; see and delete past notes.
class TeacherNotesView extends StatefulWidget {
  const TeacherNotesView({super.key, required this.classId});
  final String classId;
  @override
  State<TeacherNotesView> createState() => _TeacherNotesViewState();
}

class _TeacherNotesViewState extends State<TeacherNotesView> {
  final _text = TextEditingController();
  int _reload = 0;
  bool _busy = false;

  Future<void> _post() async {
    setState(() => _busy = true);
    try {
      await context.read<Session>().api.post('/classes/${widget.classId}/announcements', {'text': _text.text.trim()});
      _text.clear();
      if (mounted) {
        toast(context, tr('Posted.'));
        setState(() => _reload++);
      }
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Box(child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
      const H('Class notes', size: 16),
      const Muted('Students get a notice. For students under 18, their parent or guardian does too.', size: 12),
      const SizedBox(height: 8),
      TextField(key: const Key('note-text'), controller: _text, maxLength: 1000, minLines: 2, maxLines: 5, decoration: InputDecoration(hintText: tr('For example: Bring your ruler tomorrow.'))),
      Align(alignment: AlignmentDirectional.centerStart, child: FilledButton(key: const Key('note-post'), onPressed: _busy ? null : _post, child: Text(tr('Post note')))),
      Loader<dynamic>(
        key: ValueKey(_reload),
        load: () => api.get('/classes/${widget.classId}/announcements'),
        builder: (context, d, reload) {
          final notes = (d as List).cast<Map>();
          if (notes.isEmpty) return const Padding(padding: EdgeInsets.only(top: 8), child: Muted('No notes yet.', size: 13));
          return Column(children: [
            for (final n in notes)
              ListTile(
                contentPadding: EdgeInsets.zero,
                title: Text(n['text'] as String),
                subtitle: Text(when(n['created_at'] as String)),
                trailing: IconButton(
                  tooltip: tr('Delete note'),
                  icon: const Icon(Icons.delete_outline),
                  onPressed: () async {
                    try {
                      await api.delete('/classes/${widget.classId}/announcements/${n['id']}');
                      reload();
                    } catch (e) {
                      if (context.mounted) toast(context, errorText(e), error: true);
                    }
                  },
                ),
              ),
          ]);
        },
      ),
    ]));
  }
}

// --- Quiz duels -----------------------------------------------------------------------------------
String duelLine(Map d) {
  final name = d['other'];
  switch (d['status']) {
    case 'declined':
      return tr('{name} said no to this duel.', {'name': name});
    case 'expired':
      return tr('This duel ran out of time.');
    case 'done':
      final score = tr('You {mine} – {theirs} {name}', {'mine': d['my_score'] ?? 0, 'theirs': d['other_score'] ?? 0, 'name': name});
      final head = d['result'] == 'win' ? tr('You won!') : d['result'] == 'loss' ? tr('{name} won.', {'name': name}) : tr('A tie.');
      return '$head $score';
  }
  if (d['my_state'] == 'done') return tr('You got {n} of {total}. Waiting for {name}.', {'n': d['my_score'] ?? 0, 'total': d['questions'], 'name': name});
  return d['i_challenged'] == true ? tr('You challenged {name}.', {'name': name}) : tr('{name} challenged you.', {'name': name});
}

class DuelsView extends StatefulWidget {
  const DuelsView({super.key, required this.classId});
  final String classId;
  @override
  State<DuelsView> createState() => _DuelsViewState();
}

class _DuelsViewState extends State<DuelsView> {
  int _reload = 0;
  String? _pick;
  bool _busy = false;

  Future<void> _act(Future<dynamic> Function() f) async {
    setState(() => _busy = true);
    try {
      await f();
      if (mounted) setState(() => _reload++);
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Container(
      key: const Key('duels'),
      padding: const EdgeInsets.all(10),
      decoration: BoxDecoration(border: Border.all(color: Brand.border), borderRadius: BorderRadius.circular(12)),
      child: Loader<List<dynamic>>(
        key: ValueKey(_reload),
        load: () async => [await api.get('/classes/${widget.classId}/duel-opponents'), await api.get('/duels')],
        builder: (context, d, _) {
          final opp = d[0] as Map;
          final duels = (d[1] as List).cast<Map>().where((x) => x['class_id'] == widget.classId).take(6).toList();
          final opponents = (opp['opponents'] as List).cast<Map>();
          _pick ??= opponents.isEmpty ? null : opponents.first['membership_id'] as String;
          return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Row(children: [const Icon(Icons.sports_kabaddi_outlined, size: 18, color: Color(0xFFC2410C)), const SizedBox(width: 6), Text(tr('Quiz duels'), style: const TextStyle(fontWeight: FontWeight.w800))]),
            const Muted('Answer the same 5 questions as a classmate, each in your own time (48 hours). Only first names are shown. There is no chat.', size: 11),
            if (opp['enough_questions'] != true)
              const Muted("Duels need at least 5 checked questions for this class's subject. Ask your teacher.", size: 12)
            else if (opponents.isNotEmpty)
              Row(children: [
                Expanded(
                  child: DropdownButtonFormField<String>(
                    key: const Key('duel-opponent'),
                    initialValue: _pick,
                    decoration: InputDecoration(labelText: tr('Classmate')),
                    items: [for (final o in opponents) DropdownMenuItem(value: o['membership_id'] as String, child: Text(o['name'] as String))],
                    onChanged: (v) => setState(() => _pick = v),
                  ),
                ),
                const SizedBox(width: 8),
                OutlinedButton(key: const Key('duel-challenge'), onPressed: _busy || _pick == null ? null : () => _act(() => api.post('/duels', {'class_id': widget.classId, 'membership_id': _pick})),
                    child: Text(tr('Challenge'))),
              ]),
            for (final x in duels)
              Padding(
                padding: const EdgeInsets.only(top: 6),
                child: Row(children: [
                  Expanded(child: Text(duelLine(x), style: const TextStyle(fontSize: 13, fontWeight: FontWeight.w600))),
                  if (x['status'] == 'open' && x['my_state'] != 'done')
                    TextButton(
                      key: Key('duel-play-${x['id']}'),
                      onPressed: () async {
                        await Navigator.push(context, MaterialPageRoute(builder: (_) => DuelPlayScreen(id: x['id'] as String)));
                        if (mounted) setState(() => _reload++);
                      },
                      child: Text(tr('Play')),
                    ),
                  if (x['status'] == 'open' && x['i_challenged'] != true && x['my_state'] == 'not_started')
                    TextButton(onPressed: _busy ? null : () => _act(() => api.post('/duels/${x['id']}/decline')), child: Text(tr('No thanks'))),
                ]),
              ),
          ]);
        },
      ),
    );
  }
}

class DuelPlayScreen extends StatefulWidget {
  const DuelPlayScreen({super.key, required this.id});
  final String id;
  @override
  State<DuelPlayScreen> createState() => _DuelPlayScreenState();
}

class _DuelPlayScreenState extends State<DuelPlayScreen> {
  List<Map>? _items;
  final Map<String, Map<String, dynamic>> _answers = {};
  Map? _result;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    context.read<Session>().api.post('/duels/${widget.id}/start').then((r) {
      if (mounted) setState(() => _items = ((r as Map)['items'] as List).cast<Map>());
    }).catchError((Object e) {
      if (mounted) {
        toast(context, errorText(e), error: true);
        Navigator.pop(context);
      }
    });
  }

  Future<void> _finish() async {
    setState(() => _busy = true);
    try {
      final r = await context.read<Session>().api.post('/duels/${widget.id}/finish', {
        'answers': [for (final e in _answers.entries) {...e.value, 'question_id': e.key}],
      });
      if (mounted) setState(() => _result = r as Map);
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final items = _items;
    return Scaffold(
      appBar: AppBar(title: Text(tr('Quiz duel'))),
      body: items == null
          ? const Center(child: CircularProgressIndicator())
          : ListView(padding: const EdgeInsets.all(16), children: [
              if (_result != null) ...[
                Box(key: const Key('duel-result'), child: Text(duelLine(_result!), style: const TextStyle(fontWeight: FontWeight.w900, fontSize: 16))),
                const SizedBox(height: 10),
                for (final q in ((_result!['review'] as List?) ?? const []).cast<Map>())
                  ListTile(
                    contentPadding: EdgeInsets.zero,
                    leading: Icon(q['is_correct'] == true ? Icons.check_circle : Icons.cancel, color: q['is_correct'] == true ? Brand.green : Brand.error),
                    title: Text(q['stem'] as String),
                    subtitle: q['is_correct'] == true ? null : Text('${tr('correct answer:')} ${q['correct_answer']}'),
                  ),
              ] else ...[
                Muted(tr('Answer all {n}. If you both get the same number right, the faster one wins.', {'n': items.length}), size: 12),
                const SizedBox(height: 8),
                for (var i = 0; i < items.length; i++)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 10),
                    child: QuestionChoices(n: i + 1, q: items[i], value: _answers[items[i]['id']], onAnswer: (r) => setState(() => _answers[items[i]['id'] as String] = r)),
                  ),
                FilledButton(key: const Key('duel-finish'), onPressed: _busy ? null : _finish, child: Text(tr('Send my answers'))),
              ],
            ]),
    );
  }
}
