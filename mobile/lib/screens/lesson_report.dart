import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../i18n.dart';
import '../session.dart';
import '../ui.dart';

const _howKeys = ['needs_practice', 'doing_well', 'excellent'];
String _howText(String k) => switch (k) {
      'needs_practice' => tr('Needs more practice'),
      'doing_well' => tr('Doing well'),
      _ => tr('Excellent'),
    };

/// The tutor's report after a lesson, on the lesson card (student, parent and tutor).
class LessonReportView extends StatelessWidget {
  const LessonReportView({super.key, required this.report});
  final Map<String, dynamic>? report;
  @override
  Widget build(BuildContext context) {
    final r = report;
    if (r == null) return const SizedBox.shrink();
    final how = r['how_it_went'] as String?;
    return Padding(padding: const EdgeInsets.only(top: 10), child: Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Row(children: [
        H(tr('Lesson report'), size: 14),
        if (how != null) ...[const SizedBox(width: 8), Pill(_howText(how), color: how == 'excellent' ? Brand.green : how == 'needs_practice' ? Brand.orangeDark : Brand.navy)],
      ]),
      const SizedBox(height: 4),
      Text('${tr('Covered')}: ${r['covered']}'),
      if ((r['homework'] as String? ?? '').isNotEmpty) Padding(padding: const EdgeInsets.only(top: 2), child: Text('${tr('Homework')}: ${r['homework']}')),
    ])));
  }
}

/// For tutors: write or change the report (Teaching → a lesson that has ended). True when it was saved.
Future<bool> writeLessonReport(BuildContext context, Map<String, dynamic> b) async =>
    await showModalBottomSheet<bool>(context: context, isScrollControlled: true, builder: (_) => _ReportSheet(b: b)) == true;

class _ReportSheet extends StatefulWidget {
  const _ReportSheet({required this.b});
  final Map<String, dynamic> b;
  @override
  State<_ReportSheet> createState() => _ReportSheetState();
}

class _ReportSheetState extends State<_ReportSheet> {
  late final Map<String, dynamic>? _old = widget.b['report'] as Map<String, dynamic>?;
  late final _covered = TextEditingController(text: _old?['covered'] as String? ?? '');
  late final _homework = TextEditingController(text: _old?['homework'] as String? ?? '');
  late String? _how = _old?['how_it_went'] as String?;
  String? _error;
  bool _busy = false;

  @override
  void dispose() {
    _covered.dispose();
    _homework.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    setState(() { _busy = true; _error = null; });
    try {
      await context.read<Session>().api.put('/bookings/${widget.b['id']}/report',
          {'covered': _covered.text.trim(), 'homework': _homework.text.trim(), 'how_it_went': _how});
      if (mounted) Navigator.pop(context, true);
    } catch (e) {
      if (mounted) setState(() { _busy = false; _error = errorText(e); });
    }
  }

  @override
  Widget build(BuildContext context) => Padding(
        padding: EdgeInsets.only(left: 16, right: 16, top: 16, bottom: MediaQuery.of(context).viewInsets.bottom + 16),
        child: SingleChildScrollView(child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
          H(tr('Lesson report'), size: 17),
          Muted(widget.b['student_is_minor'] == true ? tr('The student and their parent will see this.') : tr('The student will see this.'), size: 12),
          const SizedBox(height: 10),
          TextField(controller: _covered, maxLength: 1000, minLines: 2, maxLines: 5,
              decoration: InputDecoration(labelText: tr('What did you cover?'), border: const OutlineInputBorder())),
          TextField(controller: _homework, maxLength: 1000, minLines: 1, maxLines: 4,
              decoration: InputDecoration(labelText: tr('Homework (optional)'), border: const OutlineInputBorder())),
          Text(tr('How did it go? (optional)'), style: const TextStyle(fontWeight: FontWeight.w700)),
          const SizedBox(height: 6),
          Wrap(spacing: 6, children: [
            for (final k in _howKeys) ChoiceChip(label: Text(_howText(k)), selected: _how == k, onSelected: (_) => setState(() => _how = _how == k ? null : k)),
          ]),
          if (_error != null) Padding(padding: const EdgeInsets.only(top: 8), child: Text(_error!, style: const TextStyle(color: Brand.error, fontWeight: FontWeight.w700))),
          const SizedBox(height: 12),
          FilledButton(onPressed: _busy ? null : _save, child: Text(tr('Save report'))),
        ])),
      );
}
