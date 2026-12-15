import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../i18n.dart';
import '../session.dart';
import '../ui.dart';

Map<String, String> get _reasons => {
      'unsafe': tr('Unsafe or makes me uncomfortable'),
      'inappropriate': tr('Rude or inappropriate'),
      'contact_outside': tr('Asked to talk or pay outside Lisan'),
      'harassment': tr('Bullying or harassment'),
      'wrong_information': tr('Wrong information'),
      'spam': tr('Spam or advertising'),
      'other': tr('Something else'),
    };

/// Opens the "What is wrong?" sheet and sends a safety report.
Future<void> reportContent(BuildContext context, String targetType, String targetId) async {
  String reason = 'unsafe';
  final details = TextEditingController();
  final send = await showModalBottomSheet<bool>(
    context: context,
    isScrollControlled: true,
    builder: (ctx) => StatefulBuilder(
      builder: (ctx, set) => Padding(
        padding: EdgeInsets.fromLTRB(20, 20, 20, MediaQuery.of(ctx).viewInsets.bottom + 20),
        child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          const H('What is wrong?'),
          const SizedBox(height: 8),
          RadioGroup<String>(
            groupValue: reason,
            onChanged: (v) => set(() => reason = v!),
            child: Column(children: [for (final e in _reasons.entries) RadioListTile<String>(value: e.key, title: Text(e.value), dense: true)]),
          ),
          TextField(controller: details, maxLength: 2000, maxLines: 3, decoration: InputDecoration(hintText: tr('Tell us more (optional)'))),
          const Muted('If you feel unsafe, also tell a parent, guardian or teacher.', size: 12),
          const SizedBox(height: 12),
          FilledButton(onPressed: () => Navigator.pop(ctx, true), child: Text(tr('Send report'))),
        ]),
      ),
    ),
  );
  if (send != true || !context.mounted) return;
  try {
    await context.read<Session>().api.post('/moderation/reports', {'target_type': targetType, 'target_id': targetId, 'reason': reason, 'details': details.text});
    if (context.mounted) toast(context, 'Thank you — our team will check this.');
  } catch (e) {
    if (context.mounted) toast(context, errorText(e), error: true);
  }
}
