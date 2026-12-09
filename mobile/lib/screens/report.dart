import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../session.dart';
import '../ui.dart';

const _reasons = {
  'unsafe': 'Unsafe or makes me uncomfortable',
  'inappropriate': 'Rude or inappropriate',
  'contact_outside': 'Asked to talk or pay outside Lisan',
  'harassment': 'Bullying or harassment',
  'wrong_information': 'Wrong information',
  'spam': 'Spam or advertising',
  'other': 'Something else',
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
          TextField(controller: details, maxLength: 2000, maxLines: 3, decoration: const InputDecoration(hintText: 'Tell us more (optional)')),
          const Muted('If you feel unsafe, also tell a parent, guardian or teacher.', size: 12),
          const SizedBox(height: 12),
          FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Send report')),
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
