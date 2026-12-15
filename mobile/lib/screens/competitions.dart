import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../i18n.dart';
import '../session.dart';
import '../ui.dart';
import 'exams.dart' show AttemptScreen;

/// Competitions run by Lisan: register, take the paper once while it is open, see results after staff publish them.
class CompetitionsScreen extends StatefulWidget {
  const CompetitionsScreen({super.key});
  @override
  State<CompetitionsScreen> createState() => _CompetitionsScreenState();
}

class _CompetitionsScreenState extends State<CompetitionsScreen> {
  int _v = 0;
  static Map<String, String> get _phase => {'open': tr('Open now'), 'upcoming': tr('Upcoming'), 'closed': tr('Finished'), 'cancelled': tr('Cancelled')};
  static Map<String, String> get _subject => {'math': tr('Mathematics'), 'science': tr('Science'), 'english': tr('English'), 'coding': tr('Coding'), 'other': tr('General')};

  Future<void> _do(Future<void> Function() job) async {
    try {
      await job();
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    }
    if (mounted) setState(() => _v++);
  }

  @override
  Widget build(BuildContext context) {
    final s = context.read<Session>();
    final minor = s.user?['is_minor'] == true;
    return Scaffold(
      appBar: AppBar(title: Text(tr('Competitions'))),
      body: Loader<List<dynamic>>(
        key: ValueKey(_v),
        load: () async => await s.api.get('/competitions') as List<dynamic>,
        builder: (context, list, _) => list.isEmpty
            ? const Center(child: Empty('No competitions yet', 'When Lisan announces a competition, it appears here. You can register before it starts.', icon: Icons.emoji_events_outlined))
            : ListView(padding: const EdgeInsets.all(16), children: [
                const Muted('One try each, marked on the server, ranked by score and then by time.', size: 13),
                const SizedBox(height: 10),
                for (final c in list.cast<Map<String, dynamic>>()) _card(c, minor, s),
              ]),
      ),
    );
  }

  Widget _card(Map<String, dynamic> c, bool minor, Session s) {
    final id = c['id'] as String;
    final phase = c['phase'] as String;
    final taken = c['my_attempt_status'] != null && c['my_attempt_status'] != 'in_progress';
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [
          Expanded(child: H(c['title'] as String, size: 17)),
          Chip(label: Text(_phase[phase] ?? phase, style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w800)), visualDensity: VisualDensity.compact),
        ]),
        Muted([
          _subject[c['category']] ?? '${c['category']}',
          tr('Grades {a}–{b}', {'a': c['grade_min'], 'b': c['grade_max']}),
          tr('{n} questions', {'n': c['questions']}),
          if (c['time_limit_minutes'] != null) tr('{n} min', {'n': c['time_limit_minutes']}),
        ].join(' · '), size: 12),
        Muted('${when(c['starts_at'] as String)} – ${when(c['ends_at'] as String)} · ${tr('{n} registered', {'n': c['entrants']})}', size: 12),
        if ((c['description'] as String).isNotEmpty) Padding(padding: const EdgeInsets.only(top: 6), child: Text(c['description'] as String)),
        const SizedBox(height: 8),
        if (phase != 'cancelled') ...[
          if (c['registered'] != true && (phase == 'open' || phase == 'upcoming'))
            FilledButton(onPressed: () => _register(id, minor, s), child: Text(tr('Register'))),
          if (c['registered'] == true && !taken && phase == 'upcoming') const Muted('You are registered. Come back when it opens.', size: 13),
          if (c['registered'] == true && !taken && phase == 'open')
            FilledButton(
              key: Key('start-$id'),
              onPressed: () => _do(() async {
                final a = await s.api.post('/competitions/$id/start');
                if (mounted) await Navigator.push(context, MaterialPageRoute(builder: (_) => AttemptScreen(id: a['id'] as String)));
              }),
              child: Text(c['my_attempt_id'] != null ? tr('Continue') : tr('Start now')),
            ),
          if (taken) Text(tr('You have taken this competition.'), style: TextStyle(fontWeight: FontWeight.w800, color: Brand.green)),
          if (phase == 'closed')
            c['results_published'] == true
                ? OutlinedButton.icon(onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => _Results(id: id))), icon: const Icon(Icons.emoji_events), label: Text(tr('See results')))
                : const Muted('Results will be published soon.', size: 13),
        ],
      ])),
    );
  }

  Future<void> _register(String id, bool minor, Session s) async {
    var show = false;
    final ok = await showDialog<bool>(context: context, builder: (ctx) => StatefulBuilder(builder: (ctx, set) => AlertDialog(
          title: Text(tr('Register')),
          content: minor
              ? Text(tr('You can take this competition once while it is open. For your safety, children are never shown by name on results.'))
              : CheckboxListTile(value: show, onChanged: (v) => set(() => show = v ?? false), contentPadding: EdgeInsets.zero,
                  title: Text(tr('Show my name on the results (e.g. “Sara A.”)'))),
          actions: [TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(tr('Cancel'))), FilledButton(onPressed: () => Navigator.pop(ctx, true), child: Text(tr('Register')))],
        )));
    if (ok == true) await _do(() async => s.api.post('/competitions/$id/register', {'show_name': show}));
  }
}

class _Results extends StatelessWidget {
  const _Results({required this.id});
  final String id;
  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Scaffold(
      appBar: AppBar(title: Text(tr('Results'))),
      body: Loader<dynamic>(
        load: () => api.get('/competitions/$id/results'),
        builder: (context, r, _) => ListView(padding: const EdgeInsets.all(16), children: [
          H(r['competition']['title'] as String, size: 18),
          Muted(tr('{n} took part. Ranked by score, then by time taken.', {'n': r['participants']}), size: 13),
          if (r['my_row'] != null) Padding(padding: const EdgeInsets.only(top: 10), child: Box(child: H(tr('Your place: {rank} of {n}', {'rank': r['my_row']['rank'], 'n': r['participants']}), size: 16))),
          const SizedBox(height: 10),
          for (final row in (r['rows'] as List).cast<Map<String, dynamic>>())
            ListTile(
              tileColor: row['is_me'] == true ? const Color(0xFFFFF3E0) : null,
              leading: CircleAvatar(backgroundColor: Brand.navy, foregroundColor: Colors.white, child: Text('${row['rank']}')),
              title: Text('${row['name']}${row['is_me'] == true ? ' ${tr('(you)')}' : ''}', style: const TextStyle(fontWeight: FontWeight.w800)),
              subtitle: Text('${row['score']}/${row['max_score']} · ${tr('{n} min', {'n': row['minutes']})}'),
            ),
        ]),
      ),
    );
  }
}
