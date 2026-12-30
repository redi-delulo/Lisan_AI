import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../i18n.dart';
import '../session.dart';
import '../ui.dart';

/// For tutors (Profile → Teaching → Ratings): the ratings they got, each answered once.
class TutorRatingsView extends StatelessWidget {
  const TutorRatingsView({super.key});
  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Loader<List<dynamic>>(
      load: () async => await api.get('/tutors/me/reviews') as List<dynamic>,
      builder: (context, list, reload) => list.isEmpty
          ? const Center(child: Empty('No ratings yet', 'Students and parents can rate a lesson after it is completed.', icon: Icons.star_outline))
          : RefreshIndicator(
              onRefresh: () async => reload(),
              child: ListView(padding: const EdgeInsets.all(16), children: [
                Muted(tr('You can answer each rating once. Your answer shows under it on your page. Keep it polite and short, and never share contact details.'), size: 12),
                const SizedBox(height: 10),
                for (final r in list.cast<Map<String, dynamic>>())
                  Padding(padding: const EdgeInsets.only(bottom: 10), child: _RatingCard(r: r, onChanged: reload)),
              ]),
            ),
    );
  }
}

class _RatingCard extends StatelessWidget {
  const _RatingCard({required this.r, required this.onChanged});
  final Map<String, dynamic> r;
  final VoidCallback onChanged;

  @override
  Widget build(BuildContext context) {
    final who = r['by_parent'] == true ? tr('A parent') : (r['student'] as String? ?? '').isEmpty ? tr('A student') : r['student'] as String;
    return Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Text('${'★' * (r['rating'] as int)}  $who', style: const TextStyle(fontWeight: FontWeight.w900)),
      Muted('${tr(r['subject'] as String)} · ${when(r['lesson_at'] as String)}${r['hidden'] == true ? ' · ${tr('Hidden by our team')}' : ''}', size: 12),
      if ((r['comment'] as String).isNotEmpty) Padding(padding: const EdgeInsets.only(top: 4), child: Text(r['comment'] as String)),
      if (r['reply'] != null) Padding(padding: const EdgeInsets.only(top: 6),
          child: Text('${tr('Your answer:')} ${r['reply']}', style: const TextStyle(fontStyle: FontStyle.italic))),
      if (r['can_reply'] == true)
        Align(alignment: AlignmentDirectional.centerStart, child: TextButton.icon(
          icon: const Icon(Icons.reply),
          label: Text(tr('Answer')),
          onPressed: () async {
            if (await _answer(context, r['id'] as String) && context.mounted) onChanged();
          },
        )),
    ]));
  }
}

/// True when the answer was saved.
Future<bool> _answer(BuildContext context, String id) async =>
    await showModalBottomSheet<bool>(context: context, isScrollControlled: true, builder: (_) => _AnswerSheet(id: id)) == true;

class _AnswerSheet extends StatefulWidget {
  const _AnswerSheet({required this.id});
  final String id;
  @override
  State<_AnswerSheet> createState() => _AnswerSheetState();
}

class _AnswerSheetState extends State<_AnswerSheet> {
  final _text = TextEditingController();
  bool _busy = false;
  String? _error;

  @override
  void dispose() {
    _text.dispose();
    super.dispose();
  }

  Future<void> _send() async {
    setState(() { _busy = true; _error = null; });
    try {
      await context.read<Session>().api.put('/tutors/me/reviews/${widget.id}/reply', {'text': _text.text.trim()});
      if (mounted) Navigator.pop(context, true);
    } catch (e) {
      if (mounted) setState(() { _busy = false; _error = errorText(e); });
    }
  }

  @override
  Widget build(BuildContext context) => Padding(
        padding: EdgeInsets.fromLTRB(16, 16, 16, 16 + MediaQuery.of(context).viewInsets.bottom),
        child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          H(tr('Your answer'), size: 16),
          const SizedBox(height: 8),
          TextField(controller: _text, maxLength: 1000, maxLines: 3, autofocus: true, onChanged: (_) => setState(() {}),
              decoration: InputDecoration(labelText: tr('Your answer'))),
          if (_error != null) Padding(padding: const EdgeInsets.only(bottom: 8), child: Text(_error!, style: TextStyle(color: Brand.error))),
          FilledButton(onPressed: _busy || _text.text.trim().isEmpty ? null : _send, child: Text(tr('Send answer'))),
        ]),
      );
}
