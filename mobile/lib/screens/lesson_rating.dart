import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../i18n.dart';
import '../session.dart';
import '../ui.dart';

/// Rate a completed lesson (1 to 5 stars and an optional comment), on the lesson card.
/// Adult students rate their own lessons; for a child's lesson the parent or guardian rates it from Family,
/// and the child is never named on the tutor's page.
class LessonRating extends StatefulWidget {
  const LessonRating({super.key, required this.b, required this.onChanged});
  final Map<String, dynamic> b;
  final VoidCallback onChanged;
  @override
  State<LessonRating> createState() => _LessonRatingState();
}

class _LessonRatingState extends State<LessonRating> {
  final _comment = TextEditingController();
  int _stars = 0;
  bool _busy = false;

  Map<String, dynamic> get b => widget.b;

  @override
  void dispose() {
    _comment.dispose();
    super.dispose();
  }

  Future<void> _send() async {
    setState(() => _busy = true);
    final path = b['role'] == 'guardian' ? '/family/bookings/${b['id']}/review' : '/bookings/${b['id']}/review';
    try {
      await context.read<Session>().api.post(path, {'rating': _stars, 'comment': _comment.text.trim()});
      if (mounted) toast(context, 'Thank you for your review.');
      widget.onChanged();
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    }
    if (mounted) setState(() => _busy = false);
  }

  @override
  Widget build(BuildContext context) {
    final mine = b['my_review'] as Map<String, dynamic>?;
    if (mine != null) {
      return Padding(padding: const EdgeInsets.only(top: 10),
          child: Text('${tr('Your rating:')} ${'★' * (mine['rating'] as int)} ${mine['comment'] ?? ''}'.trim(), style: const TextStyle(fontWeight: FontWeight.w700)));
    }
    if (b['can_review'] != true) {
      if (b['role'] == 'student' && b['status'] == 'completed' && b['student_is_minor'] == true) {
        return Padding(padding: const EdgeInsets.only(top: 10), child: Muted(tr('Your parent or guardian can rate this lesson.'), size: 12));
      }
      return const SizedBox.shrink();
    }
    return Padding(padding: const EdgeInsets.only(top: 10), child: Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      H(tr('How was the lesson?'), size: 14),
      Row(children: [
        for (var n = 1; n <= 5; n++)
          IconButton(
            key: Key('star-$n'),
            tooltip: tr('{n} stars', {'n': n}),
            onPressed: _busy ? null : () => setState(() => _stars = n),
            icon: Icon(n <= _stars ? Icons.star : Icons.star_border, color: Brand.orange),
          ),
      ]),
      TextField(
        controller: _comment,
        maxLength: 1000,
        maxLines: 2,
        decoration: InputDecoration(
            hintText: b['role'] == 'guardian' ? tr('What went well? (optional, shown as “A parent”)') : tr('What went well? (optional, shown with your first name)')),
      ),
      FilledButton(onPressed: _stars == 0 || _busy ? null : _send, child: Text(tr('Send review'))),
    ])));
  }
}
