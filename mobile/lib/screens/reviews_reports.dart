import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../api.dart';
import '../i18n.dart';
import '../session.dart';
import '../ui.dart';

/// Word review cards (spaced repetition on the server), data saver, and monthly tutor reports (rc53).

const _langs = {'en': 'English', 'ar': 'Arabic', 'am': 'Amharic', 'silt': 'Siltigna'};
const _grades = [
  ('again', 'Again', 'I forgot'),
  ('hard', 'Hard', 'With effort'),
  ('good', 'Good', 'I remembered'),
  ('easy', 'Easy', 'Very easy'),
];

/// "Save for review" under a reviewed Siltigna word.
class SaveToReviewButton extends StatefulWidget {
  const SaveToReviewButton({super.key, required this.body});
  final Map<String, dynamic> body;
  @override
  State<SaveToReviewButton> createState() => _SaveToReviewButtonState();
}

class _SaveToReviewButtonState extends State<SaveToReviewButton> {
  bool _saved = false, _busy = false;
  @override
  Widget build(BuildContext context) => TextButton.icon(
        icon: Icon(_saved ? Icons.bookmark_added : Icons.bookmark_add_outlined),
        label: Text(_saved ? tr('Saved for review') : tr('Save for review')),
        onPressed: _saved || _busy
            ? null
            : () async {
                setState(() => _busy = true);
                try {
                  await context.read<Session>().api.post('/reviews/cards', widget.body);
                  if (mounted) setState(() => _saved = true);
                } catch (e) {
                  if (mounted) toast(this.context, errorText(e), error: true);
                } finally {
                  if (mounted) setState(() => _busy = false);
                }
              },
      );
}

class WordReviewScreen extends StatelessWidget {
  const WordReviewScreen({super.key});
  @override
  Widget build(BuildContext context) => DefaultTabController(
        length: 2,
        child: Scaffold(
          appBar: AppBar(title: Text(tr('Word review')),
              bottom: TabBar(labelColor: Brand.navy, indicatorColor: Brand.orange, tabs: [Tab(text: tr('Review now')), Tab(text: tr('My words'))])),
          body: const TabBarView(children: [_ReviewSession(), _MyWords()]),
        ),
      );
}

class _ReviewSession extends StatefulWidget {
  const _ReviewSession();
  @override
  State<_ReviewSession> createState() => _ReviewSessionState();
}

class _ReviewSessionState extends State<_ReviewSession> {
  List<dynamic>? _queue;
  Map<String, dynamic>? _summary;
  bool _open = false, _busy = false;
  int _done = 0;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final api = context.read<Session>().api;
    try {
      final q = await api.get('/reviews/due?limit=20') as List<dynamic>;
      final s = await api.get('/reviews/summary') as Map<String, dynamic>;
      if (mounted) setState(() { _queue = q; _summary = s; _open = false; _error = null; });
    } catch (e) {
      if (mounted) setState(() => _error = errorText(e));
    }
  }

  Future<void> _grade(String g) async {
    final card = _queue!.first as Map<String, dynamic>;
    setState(() => _busy = true);
    try {
      await context.read<Session>().api.post('/reviews/cards/${card['id']}/grade', {'grade': g});
      _done++;
      if (_queue!.length == 1) {
        await _load();
      } else if (mounted) {
        setState(() { _queue = _queue!.sublist(1); _open = false; });
      }
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_error != null) return Center(child: Padding(padding: const EdgeInsets.all(24), child: Text(_error!)));
    if (_queue == null) return const Center(child: CircularProgressIndicator());
    final s = _summary!;
    if (_queue!.isEmpty) {
      return ListView(padding: const EdgeInsets.all(16), children: [
        if (s['total'] == 0)
          Empty('No saved words yet', 'Tap “Save for review” on a Siltigna word, or add your own in My words.', icon: Icons.style_outlined)
        else
          Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            H(_done > 0 ? tr('Well done! You reviewed {n} words.', {'n': _done}) : tr('Nothing to review right now.'), size: 17),
            const SizedBox(height: 4),
            Muted(tr('{total} words saved · {learned} learned. Come back later for the next ones.', {'total': s['total'], 'learned': s['learned']}), size: 13),
          ])),
      ]);
    }
    final c = _queue!.first as Map<String, dynamic>;
    return ListView(padding: const EdgeInsets.all(16), children: [
      Box(child: Column(children: [
        Muted('${tr('{n} left', {'n': _queue!.length})} · ${tr(_langs[c['language']] ?? c['language'] as String)}', size: 12),
        const SizedBox(height: 12),
        Text(c['front'] as String, key: const Key('review-front'), textAlign: TextAlign.center, style: const TextStyle(fontSize: 32, fontWeight: FontWeight.w900, color: Brand.navy)),
        const SizedBox(height: 12),
        if (!_open)
          FilledButton(key: const Key('show-answer'), onPressed: () => setState(() => _open = true), child: Text(tr('Show the answer')))
        else ...[
          Container(
            width: double.infinity,
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(color: const Color(0xFFEAF1FB), borderRadius: BorderRadius.circular(12)),
            child: Column(children: [
              Text(c['back'] as String, textAlign: TextAlign.center, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800)),
              if ((c['example'] as String).isNotEmpty) Padding(padding: const EdgeInsets.only(top: 4), child: Text('“${c['example']}”', textAlign: TextAlign.center, style: const TextStyle(fontStyle: FontStyle.italic))),
            ]),
          ),
          const SizedBox(height: 10),
          Text(tr('How well did you know it?'), style: const TextStyle(fontWeight: FontWeight.w700)),
          const SizedBox(height: 8),
          Wrap(spacing: 8, runSpacing: 8, alignment: WrapAlignment.center, children: [
            for (final (g, label, hint) in _grades)
              OutlinedButton(key: Key('grade-$g'), onPressed: _busy ? null : () => _grade(g),
                  child: Column(mainAxisSize: MainAxisSize.min, children: [Text(tr(label), style: const TextStyle(fontWeight: FontWeight.w900)), Text(tr(hint), style: const TextStyle(fontSize: 11))])),
          ]),
        ],
      ])),
    ]);
  }
}

class _MyWords extends StatefulWidget {
  const _MyWords();
  @override
  State<_MyWords> createState() => _MyWordsState();
}

class _MyWordsState extends State<_MyWords> {
  int _reload = 0;

  Future<void> _add() async {
    final front = TextEditingController(), back = TextEditingController(), example = TextEditingController();
    var lang = 'en';
    final ok = await showDialog<bool>(context: context, builder: (ctx) => StatefulBuilder(builder: (ctx, set) => AlertDialog(
          title: Text(tr('Add a word')),
          content: SingleChildScrollView(child: Column(mainAxisSize: MainAxisSize.min, children: [
            DropdownButtonFormField<String>(initialValue: lang, decoration: InputDecoration(labelText: tr('Language')),
                items: [for (final e in _langs.entries) DropdownMenuItem(value: e.key, child: Text(tr(e.value)))], onChanged: (v) => set(() => lang = v ?? 'en')),
            TextField(key: const Key('word-front'), controller: front, maxLength: 120, decoration: InputDecoration(labelText: tr('Word or phrase'))),
            TextField(key: const Key('word-back'), controller: back, maxLength: 300, decoration: InputDecoration(labelText: tr('What it means'))),
            TextField(controller: example, maxLength: 300, decoration: InputDecoration(labelText: tr('Example (optional)'))),
          ])),
          actions: [TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(tr('Cancel'))), FilledButton(onPressed: () => Navigator.pop(ctx, true), child: Text(tr('Save word')))],
        )));
    if (ok != true || !mounted) return;
    try {
      await context.read<Session>().api.post('/reviews/cards', {'source': 'own', 'language': lang, 'front': front.text, 'back': back.text, 'example': example.text});
      if (!mounted) return;
      toast(context, 'Word saved. It is ready to review.');
      setState(() => _reload++);
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Scaffold(
      floatingActionButton: FloatingActionButton.extended(key: const Key('add-word'), onPressed: _add, icon: const Icon(Icons.add), label: Text(tr('Add a word'))),
      body: Loader<List<dynamic>>(
        key: ValueKey(_reload),
        load: () async => await api.get('/reviews/cards') as List<dynamic>,
        builder: (context, list, reload) => list.isEmpty
            ? Center(child: Empty('No saved words yet', 'Tap “Save for review” on a Siltigna word, or add your own in My words.', icon: Icons.style_outlined))
            : ListView(padding: const EdgeInsets.fromLTRB(16, 16, 16, 90), children: [
                for (final c in list.cast<Map<String, dynamic>>())
                  Padding(padding: const EdgeInsets.only(bottom: 8), child: Box(child: Row(children: [
                    Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Text(c['front'] as String, style: const TextStyle(fontWeight: FontWeight.w900, fontSize: 16)),
                      Text(c['back'] as String, maxLines: 1, overflow: TextOverflow.ellipsis),
                      Muted(c['learned'] == true ? tr('Learned') : tr('Next review: {date}', {'date': DateFormat.yMMMd().format(DateTime.parse(c['due_at'] as String).toLocal())}), size: 11),
                    ])),
                    IconButton(tooltip: tr('Remove {word}', {'word': c['front']}), icon: const Icon(Icons.delete_outline), onPressed: () async {
                      try {
                        await api.delete('/reviews/cards/${c['id']}');
                        reload();
                      } catch (e) {
                        if (context.mounted) toast(context, errorText(e), error: true);
                      }
                    }),
                  ]))),
              ]),
      ),
    );
  }
}

/// Profile → Data saver.
class DataSaverScreen extends StatefulWidget {
  const DataSaverScreen({super.key});
  @override
  State<DataSaverScreen> createState() => _DataSaverScreenState();
}

class _DataSaverScreenState extends State<DataSaverScreen> {
  bool _busy = false;
  @override
  Widget build(BuildContext context) {
    final s = context.watch<Session>();
    final mb = (Api.downloadedBytes / (1024 * 1024)).toStringAsFixed(1);
    return Scaffold(
      appBar: AppBar(title: Text(tr('Data saver'))),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        Muted(tr("For slow or costly internet. Video lessons start with the camera off and show others' cameras in low quality; videos download only when you press play."), size: 13),
        SwitchListTile(key: const Key('data-saver'), contentPadding: EdgeInsets.zero, title: Text(tr('Use data saver')), value: s.dataSaver, onChanged: _busy ? null : (v) async {
          setState(() => _busy = true);
          try {
            await s.api.patch('/me/profile', {'data_saver': v});
            await s.refresh();
          } catch (e) {
            if (context.mounted) toast(context, errorText(e), error: true);
          } finally {
            if (mounted) setState(() => _busy = false);
          }
        }),
        Muted(tr('Since you opened the app, it downloaded about {amount} MB from Lisan (live lessons not counted).', {'amount': mb}), size: 13),
      ]),
    );
  }
}

String _monthName(String month) => DateFormat.yMMMM().format(DateTime.parse('$month-01'));

/// Reports from tutors: a student's own (Lessons) or a child's (Family). Shows nothing when there are none.
class MonthlyReportsList extends StatelessWidget {
  const MonthlyReportsList({super.key, this.childId});
  final String? childId;
  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Loader<List<dynamic>>(
      load: () async => await api.get(childId == null ? '/bookings/monthly-reports' : '/family/children/$childId/monthly-reports') as List<dynamic>,
      builder: (context, list, _) => list.isEmpty
          ? (childId == null ? const SizedBox.shrink() : Center(child: Empty('No monthly reports yet', 'Tutors write one each month for students they taught.', icon: Icons.description_outlined)))
          : ListView(shrinkWrap: childId == null, physics: childId == null ? const NeverScrollableScrollPhysics() : null, padding: EdgeInsets.all(childId == null ? 0 : 16), children: [
              if (childId == null) Padding(padding: const EdgeInsets.only(bottom: 8), child: H(tr('Monthly reports from tutors'), size: 16)),
              for (final r in list.cast<Map<String, dynamic>>())
                Padding(padding: const EdgeInsets.only(bottom: 10), child: Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text('${_monthName(r['month'] as String)} · ${r['tutor_name']}', style: const TextStyle(fontWeight: FontWeight.w900)),
                  Muted(r['lessons'] == 1 ? tr('1 lesson') : tr('{n} lessons', {'n': r['lessons']}), size: 12),
                  const SizedBox(height: 6),
                  Text(r['progress'] as String),
                  if ((r['next_steps'] as String).isNotEmpty) Padding(padding: const EdgeInsets.only(top: 6), child: Text('${tr('Next:')} ${r['next_steps']}')),
                ]))),
            ]),
    );
  }
}

/// Teaching → Monthly reports: one short note per student taught that month.
class TutorMonthlyReportsView extends StatefulWidget {
  const TutorMonthlyReportsView({super.key});
  @override
  State<TutorMonthlyReportsView> createState() => _TutorMonthlyReportsViewState();
}

class _TutorMonthlyReportsViewState extends State<TutorMonthlyReportsView> {
  late final List<String> _months;
  late String _month;

  @override
  void initState() {
    super.initState();
    final now = DateTime.now().toUtc();
    String ym(DateTime d) => '${d.year}-${d.month.toString().padLeft(2, '0')}';
    _months = [ym(DateTime.utc(now.year, now.month - 1, 1)), ym(now)];
    _month = _months.first;
  }

  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return ListView(padding: const EdgeInsets.all(16), children: [
      Muted(tr('Each month, write a short note for each student you taught: what went well and what to work on next. The student reads it, or for a child, the parent.'), size: 13),
      DropdownButton<String>(value: _month, items: [for (final m in _months) DropdownMenuItem(value: m, child: Text(_monthName(m)))], onChanged: (v) => setState(() => _month = v ?? _month)),
      Loader<List<dynamic>>(
        key: ValueKey(_month),
        load: () async => await api.get('/tutors/me/monthly-reports?month=$_month') as List<dynamic>,
        builder: (context, list, _) => list.isEmpty
            ? Padding(padding: const EdgeInsets.only(top: 12), child: Muted(tr('No finished lessons that month, so there is nothing to write.'), size: 13))
            : Column(children: [for (final r in list.cast<Map<String, dynamic>>()) _ReportForm(key: ValueKey('$_month${r['student_id']}'), month: _month, row: r)]),
      ),
    ]);
  }
}

class _ReportForm extends StatefulWidget {
  const _ReportForm({super.key, required this.month, required this.row});
  final String month;
  final Map<String, dynamic> row;
  @override
  State<_ReportForm> createState() => _ReportFormState();
}

class _ReportFormState extends State<_ReportForm> {
  late final _progress = TextEditingController(text: widget.row['report']?['progress'] as String? ?? '');
  late final _next = TextEditingController(text: widget.row['report']?['next_steps'] as String? ?? '');
  late bool _saved = widget.row['report'] != null;
  bool _busy = false;

  @override
  void dispose() {
    _progress.dispose();
    _next.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final r = widget.row;
    return Padding(padding: const EdgeInsets.only(top: 10), child: Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Text('${r['student_name']} · ${r['lessons'] == 1 ? tr('1 lesson') : tr('{n} lessons', {'n': r['lessons']})}${_saved ? ' · ${tr('Sent')}' : ''}', style: const TextStyle(fontWeight: FontWeight.w900)),
      TextField(key: Key('progress-${r['student_id']}'), controller: _progress, minLines: 2, maxLines: 6, maxLength: 2000, decoration: InputDecoration(labelText: tr('Progress this month'))),
      TextField(controller: _next, minLines: 1, maxLines: 4, maxLength: 1000, decoration: InputDecoration(labelText: tr('What to work on next (optional)'))),
      FilledButton(key: Key('send-report-${r['student_id']}'), onPressed: _busy ? null : () async {
        setState(() => _busy = true);
        try {
          await context.read<Session>().api.put('/tutors/me/monthly-reports', {'student_id': r['student_id'], 'month': widget.month, 'progress': _progress.text, 'next_steps': _next.text});
          if (!mounted) return;
          toast(this.context, _saved ? 'Report updated.' : 'Report sent.');
          setState(() => _saved = true);
        } catch (e) {
          if (mounted) toast(this.context, errorText(e), error: true);
        } finally {
          if (mounted) setState(() => _busy = false);
        }
      }, child: Text(_saved ? tr('Update report') : tr('Send report'))),
    ])));
  }
}
