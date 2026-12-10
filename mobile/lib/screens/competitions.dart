import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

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
  static const _phase = {'open': 'Open now', 'upcoming': 'Upcoming', 'closed': 'Finished', 'cancelled': 'Cancelled'};
  static const _subject = {'math': 'Mathematics', 'science': 'Science', 'english': 'English', 'coding': 'Coding', 'other': 'General'};

  String _when(String iso) {
    final d = DateTime.parse(iso).toLocal();
    String two(int n) => n.toString().padLeft(2, '0');
    return '${d.year}-${two(d.month)}-${two(d.day)} ${two(d.hour)}:${two(d.minute)}';
  }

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
      appBar: AppBar(title: const Text('Competitions')),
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
        Muted('${_subject[c['category']] ?? c['category']} · Grades ${c['grade_min']}–${c['grade_max']} · ${c['questions']} questions'
            '${c['time_limit_minutes'] != null ? ' · ${c['time_limit_minutes']} min' : ''}', size: 12),
        Muted('${_when(c['starts_at'] as String)} → ${_when(c['ends_at'] as String)} · ${c['entrants']} registered', size: 12),
        if ((c['description'] as String).isNotEmpty) Padding(padding: const EdgeInsets.only(top: 6), child: Text(c['description'] as String)),
        const SizedBox(height: 8),
        if (phase != 'cancelled') ...[
          if (c['registered'] != true && (phase == 'open' || phase == 'upcoming'))
            FilledButton(onPressed: () => _register(id, minor, s), child: const Text('Register')),
          if (c['registered'] == true && !taken && phase == 'upcoming') const Muted('You are registered. Come back when it opens.', size: 13),
          if (c['registered'] == true && !taken && phase == 'open')
            FilledButton(
              key: Key('start-$id'),
              onPressed: () => _do(() async {
                final a = await s.api.post('/competitions/$id/start');
                if (mounted) await Navigator.push(context, MaterialPageRoute(builder: (_) => AttemptScreen(id: a['id'] as String)));
              }),
              child: Text(c['my_attempt_id'] != null ? 'Continue' : 'Start now'),
            ),
          if (taken) const Text('You have taken this competition.', style: TextStyle(fontWeight: FontWeight.w800, color: Brand.green)),
          if (phase == 'closed')
            c['results_published'] == true
                ? OutlinedButton.icon(onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => _Results(id: id))), icon: const Icon(Icons.emoji_events), label: const Text('See results'))
                : const Muted('Results will be published soon.', size: 13),
        ],
      ])),
    );
  }

  Future<void> _register(String id, bool minor, Session s) async {
    var show = false;
    final ok = await showDialog<bool>(context: context, builder: (ctx) => StatefulBuilder(builder: (ctx, set) => AlertDialog(
          title: const Text('Register'),
          content: minor
              ? const Text('You can take this competition once while it is open. For your safety, children are never shown by name on results.')
              : CheckboxListTile(value: show, onChanged: (v) => set(() => show = v ?? false), contentPadding: EdgeInsets.zero,
                  title: const Text('Show my name on the results (e.g. “Sara A.”)')),
          actions: [TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')), FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Register'))],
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
      appBar: AppBar(title: const Text('Results')),
      body: Loader<dynamic>(
        load: () => api.get('/competitions/$id/results'),
        builder: (context, r, _) => ListView(padding: const EdgeInsets.all(16), children: [
          H(r['competition']['title'] as String, size: 18),
          Muted('${r['participants']} took part. Ranked by score, then by time.', size: 13),
          if (r['my_row'] != null) Padding(padding: const EdgeInsets.only(top: 10), child: Box(child: H('Your place: ${r['my_row']['rank']} of ${r['participants']}', size: 16))),
          const SizedBox(height: 10),
          for (final row in (r['rows'] as List).cast<Map<String, dynamic>>())
            ListTile(
              tileColor: row['is_me'] == true ? const Color(0xFFFFF3E0) : null,
              leading: CircleAvatar(backgroundColor: Brand.navy, foregroundColor: Colors.white, child: Text('${row['rank']}')),
              title: Text('${row['name']}${row['is_me'] == true ? ' (you)' : ''}', style: const TextStyle(fontWeight: FontWeight.w800)),
              subtitle: Text('${row['score']}/${row['max_score']} · ${row['minutes']} min'),
            ),
        ]),
      ),
    );
  }
}
