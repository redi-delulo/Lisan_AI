import 'package:intl/intl.dart';
import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';
import 'package:url_launcher/url_launcher.dart';

import '../i18n.dart';
import '../session.dart';
import '../ui.dart';
import 'profile.dart' show webBaseUrl;

/// Tutor badges and promotions, private lesson notes, and certificates (rc51).

const _badgeText = {
  'id_checked': 'ID checked',
  'background_checked': 'Background checked',
  'qualification': 'Qualification checked',
  'lessons_taught': 'Experienced on Lisan',
};

/// Only what our team checked, or what Lisan's own records show. Years of experience are the tutor's own words.
class TutorBadges extends StatelessWidget {
  const TutorBadges({super.key, required this.t, this.full = false});
  final Map<String, dynamic> t;
  final bool full;
  @override
  Widget build(BuildContext context) {
    final all = ((t['badges'] as List?) ?? const []).cast<Map<String, dynamic>>();
    final shown = full ? all : all.where((b) => b['key'] != 'id_checked').toList();
    final years = t['years_experience'] as int? ?? 0;
    if (shown.isEmpty && !(full && years > 0)) return const SizedBox.shrink();
    const green = Color(0xFFEAF8EE);
    return Padding(padding: const EdgeInsets.only(top: 6), child: Wrap(spacing: 6, runSpacing: 6, children: [
      for (final b in shown)
        Pill(b['key'] == 'lessons_taught' ? tr('{n} lessons on Lisan', {'n': b['detail']})
            : '${tr(_badgeText[b['key']] ?? 'Checked by Lisan')}${full && b['key'] == 'qualification' && (b['detail'] as String).isNotEmpty ? ' · ${b['detail']}' : ''}',
            color: Brand.green, bg: green),
      if (full && years > 0) Pill(years == 1 ? tr('Says: 1 year of teaching') : tr('Says: {n} years of teaching', {'n': years})),
    ]));
  }
}

String? promoText(Map<String, dynamic>? p) {
  if (p == null) return null;
  if (p['kind'] == 'first_discount') return tr('New students: {n}% off the first lesson', {'n': p['percent']});
  return (p['price'] as num? ?? 0) == 0 ? tr('New students: free 30-minute trial') : tr('New students: 30-minute trial for {price}', {'price': birr(p['price'] as num)});
}

class PromoPill extends StatelessWidget {
  const PromoPill({super.key, required this.promo});
  final Map<String, dynamic>? promo;
  @override
  Widget build(BuildContext context) {
    final text = promoText(promo);
    return text == null ? const SizedBox.shrink() : Pill(text, color: Brand.orangeDark, bg: const Color(0xFFFFF4E5));
  }
}

/// The student's or parent's own note on a lesson. The tutor never sees it.
class LessonNoteBox extends StatefulWidget {
  const LessonNoteBox({super.key, required this.b});
  final Map<String, dynamic> b;
  @override
  State<LessonNoteBox> createState() => _LessonNoteBoxState();
}

class _LessonNoteBoxState extends State<LessonNoteBox> {
  late String _note = (widget.b['my_note'] as String?) ?? '';

  Future<void> _edit() async {
    final c = TextEditingController(text: _note);
    final ok = await showDialog<bool>(context: context, builder: (ctx) => AlertDialog(
      title: Text(tr('My note (only you can see it, not the tutor)')),
      content: TextField(key: const Key('lesson-note'), controller: c, maxLines: 5, maxLength: 4000,
          decoration: InputDecoration(hintText: tr('What to ask, what you learned, what to practise…'))),
      actions: [TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(tr('Cancel'))), FilledButton(onPressed: () => Navigator.pop(ctx, true), child: Text(tr('Save note')))],
    ));
    if (ok != true || !mounted) return;
    try {
      final r = await context.read<Session>().api.put('/bookings/${widget.b['id']}/my-note', {'text': c.text});
      if (!mounted) return;
      setState(() => _note = r['text'] as String);
      toast(context, _note.isEmpty ? 'Note removed.' : 'Note saved.');
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    if (widget.b['role'] == 'tutor') return const SizedBox.shrink();
    return Padding(padding: const EdgeInsets.only(top: 6), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      if (_note.isNotEmpty) Text('${tr('My note')}: $_note', style: const TextStyle(fontSize: 13)),
      TextButton.icon(key: Key('note-${widget.b['id']}'), icon: const Icon(Icons.edit_note), label: Text(_note.isEmpty ? tr('Add a private note') : tr('Edit my note')), onPressed: _edit),
    ]));
  }
}

String certTitle(Map<String, dynamic> c) =>
    c['kind'] == 'streak' && c['streak_days'] != null ? tr('{n}-day learning streak', {'n': c['streak_days']}) : c['title'] as String;

class CertificatesScreen extends StatelessWidget {
  const CertificatesScreen({super.key});
  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Scaffold(
      appBar: AppBar(title: Text(tr('Certificates'))),
      body: Loader<dynamic>(
        load: () => api.get('/certificates/me'),
        builder: (context, list, reload) => RefreshIndicator(onRefresh: () async => reload(), child: ListView(padding: const EdgeInsets.all(16), children: [
          Muted(tr('Earned from real results: passing a mock exam, or a learning streak of 30, 100 or 365 days. Anyone you show a certificate to can check its code.'), size: 13),
          const SizedBox(height: 10),
          if ((list as List).isEmpty) Empty(tr('No certificates yet'), tr('Pass a mock exam, or keep a 30-day learning streak, to earn a certificate.'), icon: Icons.workspace_premium),
          for (final c in list.cast<Map<String, dynamic>>())
            Padding(padding: const EdgeInsets.only(bottom: 8), child: Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Row(children: [const Icon(Icons.workspace_premium, color: Brand.orange), const SizedBox(width: 8), Expanded(child: H(certTitle(c), size: 16))]),
              const SizedBox(height: 4),
              if ((c['detail'] as String).isNotEmpty) Text(c['detail'] as String, style: const TextStyle(fontWeight: FontWeight.w700)),
              Muted('${DateFormat.yMMMd().format(DateTime.parse(c['issued_at'] as String).toLocal())} · ${c['code']}${c['revoked'] == true ? ' · ${tr('Taken back')}' : ''}', size: 12),
              TextButton.icon(icon: const Icon(Icons.print_outlined), label: Text(tr('Print or save as PDF')),
                  onPressed: () => launchUrl(Uri.parse('$webBaseUrl/certificates?code=${Uri.encodeComponent(c['code'] as String)}'), mode: LaunchMode.externalApplication)),
            ]))),
        ])),
      ),
    );
  }
}
