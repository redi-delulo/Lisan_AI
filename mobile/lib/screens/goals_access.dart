import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../i18n.dart';
import '../session.dart';
import '../ui.dart';

/// Weekly learning goal with the monthly streak freeze, easier-reading settings, and the class weekly board.
/// Every number comes from the server, counted from real activity this week.

const _kinds = <String, List<int>>{'days': [1, 7, 4], 'words': [5, 500, 30], 'exercises': [1, 100, 10]};
const _kindLabels = {'days': 'Days of learning', 'words': 'Words reviewed', 'exercises': 'Exercises done'};

String goalLine(Map g) {
  final v = {'n': g['progress'], 'target': g['target']};
  switch (g['kind']) {
    case 'days':
      return tr('{n} of {target} days this week', v);
    case 'words':
      return tr('{n} of {target} words reviewed this week', v);
    default:
      return tr('{n} of {target} exercises this week', v);
  }
}

/// The learner's own goal (childId null) or a parent's view of a child's goal.
class WeeklyGoalCard extends StatefulWidget {
  const WeeklyGoalCard({super.key, this.childId});
  final String? childId;
  @override
  State<WeeklyGoalCard> createState() => _WeeklyGoalCardState();
}

class _WeeklyGoalCardState extends State<WeeklyGoalCard> {
  Map? _goal;
  String? _error;
  bool _busy = false;

  String get _path => widget.childId == null ? '/goals/me' : '/family/children/${widget.childId}/goal';

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final g = await context.read<Session>().api.get(_path) as Map;
      if (mounted) setState(() { _goal = g; _error = null; });
    } catch (e) {
      if (mounted) setState(() => _error = errorText(e));
    }
  }

  Future<void> _run(Future<dynamic> Function() f, String done) async {
    setState(() => _busy = true);
    try {
      final r = await f();
      if (r is Map) { if (mounted) setState(() => _goal = r); } else { await _load(); }
      if (mounted) toast(context, tr(done));
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _edit() async {
    final g = _goal!;
    String kind = (g['kind'] as String?) ?? 'days';
    final target = TextEditingController(text: '${g['kind'] != null ? g['target'] : _kinds[kind]![2]}');
    final ok = await showDialog<bool>(
      context: context,
      builder: (c) => StatefulBuilder(builder: (c, set) {
        final spec = _kinds[kind]!;
        return AlertDialog(
          title: Text(tr('Weekly goal')),
          content: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
            Wrap(spacing: 6, runSpacing: 6, children: [
              for (final k in _kinds.keys)
                ChoiceChip(key: Key('goal-kind-$k'), label: Text(tr(_kindLabels[k]!)), selected: kind == k, onSelected: (_) => set(() { kind = k; target.text = '${_kinds[k]![2]}'; })),
            ]),
            const SizedBox(height: 10),
            TextField(key: const Key('goal-target'), controller: target, keyboardType: TextInputType.number,
                decoration: InputDecoration(labelText: tr('Target each week ({low}–{high})', {'low': spec[0], 'high': spec[1]}))),
          ]),
          actions: [
            TextButton(onPressed: () => Navigator.pop(c, false), child: Text(tr('Cancel'))),
            FilledButton(key: const Key('goal-save'), onPressed: () => Navigator.pop(c, true), child: Text(tr('Save goal'))),
          ],
        );
      }),
    );
    if (ok != true || !mounted) return;
    final n = int.tryParse(target.text.trim()) ?? 0;
    await _run(() => context.read<Session>().api.put(_path, {'kind': kind, 'target': n}), 'Goal saved.');
  }

  @override
  Widget build(BuildContext context) {
    if (_error != null) return ErrorBox(_error!, onRetry: _load);
    final g = _goal;
    if (g == null) return const Padding(padding: EdgeInsets.all(16), child: Center(child: CircularProgressIndicator()));
    final mine = widget.childId == null;
    final has = g['kind'] != null;
    final target = (g['target'] as int?) ?? 0;
    final part = target > 0 ? ((g['progress'] as int) / target).clamp(0.0, 1.0) : 0.0;
    return Box(
      child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        const H('Weekly goal', size: 17),
        const SizedBox(height: 8),
        if (has)
          Row(children: [
            SizedBox(
              width: 64, height: 64,
              child: Stack(alignment: Alignment.center, children: [
                SizedBox(width: 64, height: 64, child: CircularProgressIndicator(value: part, strokeWidth: 7, backgroundColor: Brand.border,
                    color: part >= 1 ? const Color(0xFF137A28) : const Color(0xFFC2410C))),
                Text('${(part * 100).round()}%', style: const TextStyle(fontWeight: FontWeight.w900, color: Brand.navy)),
              ]),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(goalLine(g), key: const Key('goal-line'), style: const TextStyle(fontWeight: FontWeight.w800)),
                Muted(g['reached'] == true ? tr('Goal reached this week. Well done!') : tr('{n} days left this week (Monday to Sunday).', {'n': g['days_left']}), size: 12),
                if (mine && g['set_by_parent'] == true) const Muted('Set by your parent.', size: 12),
              ]),
            ),
          ])
        else
          Muted(mine ? 'Set a small goal for each week. It helps you keep going.' : 'No weekly goal yet. You can set one for your child.', size: 13),
        const SizedBox(height: 6),
        Wrap(spacing: 8, children: [
          OutlinedButton(key: const Key('goal-edit'), onPressed: _busy ? null : _edit, child: Text(tr(has ? 'Change goal' : 'Set a goal'))),
          if (mine && has) TextButton(onPressed: _busy ? null : () => _run(() => context.read<Session>().api.delete('/goals/me'), 'Goal removed.'), child: Text(tr('Remove goal'))),
        ]),
        if (mine) ...[
          const SizedBox(height: 8),
          Container(
            padding: const EdgeInsets.all(12),
            decoration: BoxDecoration(color: const Color(0xFFEAF1FB), borderRadius: BorderRadius.circular(12)),
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(children: [const Icon(Icons.ac_unit, size: 18, color: Brand.navy), const SizedBox(width: 6), Text(tr('Streak freeze'), style: const TextStyle(fontWeight: FontWeight.w800))]),
              Muted(
                g['freeze_used_this_month'] == true
                    ? 'You used this month’s streak freeze. You get a new one next month.'
                    : g['freeze_available'] == true
                        ? 'You missed yesterday. Use your streak freeze to keep your streak going.'
                        : 'Once a month, you can cover one missed day so your streak keeps going.',
                size: 12,
              ),
              if (g['freeze_available'] == true)
                Padding(
                  padding: const EdgeInsets.only(top: 6),
                  child: FilledButton(key: const Key('use-freeze'), onPressed: _busy ? null : () => _run(() => context.read<Session>().api.post('/goals/freeze', {}), 'Streak freeze used. Your streak keeps going.'),
                      child: Text(tr('Use streak freeze'))),
                ),
            ]),
          ),
        ],
      ]),
    );
  }
}

/// Profile → Easier to see and read: high contrast, easy reading, less motion. Saved in the profile.
class EasyReadingScreen extends StatefulWidget {
  const EasyReadingScreen({super.key});
  @override
  State<EasyReadingScreen> createState() => _EasyReadingScreenState();
}

class _EasyReadingScreenState extends State<EasyReadingScreen> {
  bool _busy = false;

  Future<void> _set(String key, bool v) async {
    final s = context.read<Session>();
    setState(() => _busy = true);
    try {
      await s.api.patch('/me/profile', {key: v});
      await s.refresh();
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = context.watch<Session>();
    Widget row(String key, bool value, String title, String note) => SwitchListTile(
          key: Key('pref-$key'), contentPadding: EdgeInsets.zero, value: value, onChanged: _busy ? null : (v) => _set(key, v),
          title: Text(tr(title)), subtitle: Text(tr(note), style: const TextStyle(fontSize: 12)));
    return Scaffold(
      appBar: AppBar(title: Text(tr('Easier to see and read'))),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        row('high_contrast', s.highContrast, 'High contrast', 'Darker text and borders, and clear outlines around the item you are on.'),
        row('easy_reading', s.easyReading, 'Easy reading', 'More space between lines, words and letters.'),
        row('reduce_motion', s.reduceMotion, 'Less motion', 'Stops moving effects and animations.'),
        const Muted('Your choice applies on all your devices.', size: 12),
      ]),
    );
  }
}

/// The class's weekly board: first names and points. Shown to the teacher and the class's students.
class ClassBoardView extends StatelessWidget {
  const ClassBoardView({super.key, required this.classId});
  final String classId;
  @override
  Widget build(BuildContext context) => Loader<dynamic>(
        load: () => context.read<Session>().api.get('/classes/$classId/board'),
        builder: (context, d, _) {
          final b = d as Map;
          if (b['on'] != true) return const Muted('The teacher has not turned on the class board.', size: 13);
          final rows = (b['rows'] as List).cast<Map>();
          return Column(key: const Key('class-board'), crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Row(children: [const Icon(Icons.emoji_events_outlined, size: 18, color: Color(0xFFC2410C)), const SizedBox(width: 6), Text(tr('This week’s class board'), style: const TextStyle(fontWeight: FontWeight.w800))]),
            const SizedBox(height: 6),
            if (rows.isEmpty) const Muted('No one is on the board yet.', size: 13),
            for (final r in rows)
              Container(
                margin: const EdgeInsets.only(bottom: 4),
                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                decoration: BoxDecoration(
                  color: r['me'] == true ? const Color(0xFFFFF4E5) : Colors.white,
                  borderRadius: BorderRadius.circular(10),
                  border: Border.all(color: r['me'] == true ? const Color(0xFFC2410C) : Brand.border),
                ),
                child: Row(children: [
                  Expanded(child: Text('${r['place']}. ${r['name']}${r['me'] == true ? ' (${tr('you')})' : ''}', style: const TextStyle(fontWeight: FontWeight.w700))),
                  Text(tr('{n} points', {'n': r['points']}), style: const TextStyle(fontWeight: FontWeight.w900)),
                ]),
              ),
            const Muted('Points this week: 10 for each day of learning, 5 for each exercise, 1 for each word reviewed. Only first names are shown.', size: 11),
          ]);
        },
      );
}

/// Show me (or my child) on the class board. A child can take their name off; only a guardian puts it back.
class BoardSwitchTile extends StatefulWidget {
  const BoardSwitchTile({super.key, required this.membershipId, required this.on, required this.canShow, this.child, this.help, required this.onChanged});
  final String membershipId;
  final bool on;
  final bool canShow;
  final String? child;
  final String? help;
  final VoidCallback onChanged;
  @override
  State<BoardSwitchTile> createState() => _BoardSwitchTileState();
}

class _BoardSwitchTileState extends State<BoardSwitchTile> {
  bool _busy = false;
  late bool _on = widget.on;

  @override
  void didUpdateWidget(BoardSwitchTile old) {
    super.didUpdateWidget(old);
    if (old.on != widget.on) _on = widget.on;
  }

  Future<void> _set(bool v) async {
    setState(() => _busy = true);
    try {
      final r = await context.read<Session>().api.put('/classes/memberships/${widget.membershipId}/board', {'on_board': v});
      if (mounted) setState(() => _on = r['on_board'] == true);
      widget.onChanged();
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => Material(
        color: const Color(0xFFEAF1FB),
        borderRadius: BorderRadius.circular(12),
        clipBehavior: Clip.antiAlias,
        child: SwitchListTile(
          key: Key('board-${widget.membershipId}'),
          value: _on,
          onChanged: _busy || !(_on || widget.canShow) ? null : _set,
          title: Text(widget.child != null ? tr('Show {child} on the class board', {'child': widget.child}) : tr('Show me on the class board'),
              style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14)),
          subtitle: Text(
            [tr("Only the first name and this week's points. Classmates and the teacher can see it."), if (widget.help != null && !_on) tr(widget.help!)].join('\n'),
            style: const TextStyle(fontSize: 12),
          ),
        ),
      );
}
