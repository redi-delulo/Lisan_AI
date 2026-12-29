import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';
import 'package:url_launcher/url_launcher.dart';
import 'package:video_player/video_player.dart';

import '../api.dart';
import '../i18n.dart';
import '../session.dart';
import '../ui.dart';

/// The tutor's approved intro video. Nothing is downloaded until the person taps it (saves mobile data).
class TutorVideo extends StatefulWidget {
  const TutorVideo({super.key, required this.tutorId});
  final String tutorId;
  @override
  State<TutorVideo> createState() => _TutorVideoState();
}

class _TutorVideoState extends State<TutorVideo> {
  VideoPlayerController? _c;
  bool _failed = false;

  @override
  void dispose() {
    _c?.dispose();
    super.dispose();
  }

  Future<void> _start() async {
    final c = VideoPlayerController.networkUrl(Uri.parse('$apiBaseUrl/api/v1/tutors/${widget.tutorId}/video'));
    setState(() => _c = c);
    try {
      await c.initialize();
      await c.play();
      if (mounted) setState(() {});
    } catch (_) {
      if (mounted) setState(() => _failed = true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = _c;
    if (_failed) return Muted(tr('The video could not be played. Check your connection and try again.'), size: 12);
    if (c == null) {
      return OutlinedButton.icon(key: const Key('play-intro'), onPressed: _start, icon: const Icon(Icons.play_circle_outline), label: Text(tr('Watch the intro video')));
    }
    if (!c.value.isInitialized) return const SizedBox(height: 180, child: Center(child: CircularProgressIndicator()));
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      ClipRRect(borderRadius: BorderRadius.circular(12), child: AspectRatio(aspectRatio: c.value.aspectRatio, child: VideoPlayer(c))),
      IconButton(
        tooltip: c.value.isPlaying ? tr('Pause') : tr('Play'),
        icon: Icon(c.value.isPlaying ? Icons.pause : Icons.play_arrow),
        onPressed: () async {
          c.value.isPlaying ? await c.pause() : await c.play();
          if (mounted) setState(() {});
        },
      ),
    ]);
  }
}

/// Buy 5 or 10 lessons with this tutor at their package discount (for yourself, or a parent for a child).
class PackageBuyCard extends StatefulWidget {
  const PackageBuyCard({super.key, required this.t, required this.onBought});
  final Map<String, dynamic> t;
  final VoidCallback onBought;
  @override
  State<PackageBuyCard> createState() => _PackageBuyCardState();
}

class _PackageBuyCardState extends State<PackageBuyCard> {
  int _size = 5;
  int _duration = 60;
  late String _subject = (widget.t['subjects'] as List).first as String;
  String _for = '';
  List<dynamic> _kids = [];
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    final s = context.read<Session>();
    if (s.can('family:manage') && widget.t['teaches_minors'] == true) {
      s.api.get('/family/children').then((k) { if (mounted) setState(() => _kids = k as List<dynamic>); }).catchError((_) {});
    }
  }

  Future<void> _buy() async {
    setState(() => _busy = true);
    final api = context.read<Session>().api;
    try {
      final p = await api.post('/packages', {'tutor_id': widget.t['id'], 'size': _size, 'duration_minutes': _duration, 'subject': _subject,
          if (_for.isNotEmpty) 'child_id': _for});
      widget.onBought();
      final pay = await api.post('/payments/packages/${p['id']}/checkout');
      if (pay['checkout_url'] != null) await launchUrl(Uri.parse(pay['checkout_url'] as String), mode: LaunchMode.externalApplication);
      if (mounted) toast(context, 'After paying, come back and pull down to refresh.');
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    }
    if (mounted) setState(() => _busy = false);
  }

  @override
  Widget build(BuildContext context) {
    final t = widget.t;
    final discount = t['package_discount'] as int;
    final each = ((t['hourly_rate'] as num) * _duration / 60).round();
    final total = (each * _size * (100 - discount) / 100).round();
    return Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      H(tr('Lesson packages: {n}% off', {'n': discount}), size: 16),
      const SizedBox(height: 4),
      Muted(tr('Pay once for 5 or 10 lessons, then book them one by one with no more payments. A lesson cancelled at least 24 hours before goes back into the package. You can get unused lessons refunded at any time.'), size: 12),
      const SizedBox(height: 8),
      Wrap(spacing: 6, children: [
        for (final n in [5, 10]) ChoiceChip(label: Text(tr('{n} lessons', {'n': n})), selected: _size == n, onSelected: (_) => setState(() => _size = n)),
      ]),
      Wrap(spacing: 6, children: [
        for (final d in [30, 60, 90, 120]) ChoiceChip(label: Text(tr('{n} min', {'n': d})), selected: _duration == d, onSelected: (_) => setState(() => _duration = d)),
      ]),
      DropdownButtonFormField<String>(initialValue: _subject, decoration: InputDecoration(labelText: tr('Subject')),
          items: [for (final x in t['subjects'] as List) DropdownMenuItem(value: x as String, child: Text(tr(x)))], onChanged: (v) => setState(() => _subject = v ?? _subject)),
      if (_kids.isNotEmpty)
        DropdownButtonFormField<String>(initialValue: _for, decoration: InputDecoration(labelText: tr('For')),
            items: [DropdownMenuItem(value: '', child: Text(tr('Me'))), for (final k in _kids) DropdownMenuItem(value: k['id'] as String, child: Text(k['full_name'] as String))],
            onChanged: (v) => setState(() => _for = v ?? '')),
      const SizedBox(height: 8),
      Text(tr('{total} instead of {full}', {'total': birr(total), 'full': birr(each * _size)}), style: const TextStyle(fontWeight: FontWeight.w900)),
      const SizedBox(height: 8),
      FilledButton(onPressed: _busy ? null : _buy, child: Text(tr('Buy and pay with Chapa'))),
    ]));
  }
}

/// My packages (bought for me, or by me for a child): pay, refund unused lessons, see what is left.
class PackagesList extends StatelessWidget {
  const PackagesList({super.key, required this.list, required this.onChanged});
  final List<dynamic> list;
  final VoidCallback onChanged;

  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    final state = {'awaiting_payment': tr('Waiting for payment'), 'active': tr('Active'), 'refund_pending': tr('Refund on its way'), 'refunded': tr('Refunded'),
                   'cancelled': tr('Cancelled')};
    Future<void> act(Future<dynamic> Function() call, [String? done]) async {
      try {
        await call();
        if (done != null && context.mounted) toast(context, done);
        onChanged();
      } catch (e) {
        if (context.mounted) toast(context, errorText(e), error: true);
      }
    }
    return Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      H(tr('Lesson packages'), size: 16),
      for (final p in list.cast<Map<String, dynamic>>())
        Padding(padding: const EdgeInsets.only(top: 8), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text('${tr('{n} × {subject}, {m} min', {'n': p['size'], 'subject': tr(p['subject'] as String), 'm': p['duration_minutes']})} · ${p['tutor_name']}',
              style: const TextStyle(fontWeight: FontWeight.w800)),
          Muted([
            if (p['for_child'] == true) tr('For {name}', {'name': p['student_name']}),
            state[p['status']] ?? p['status'],
            birr(p['price_amount'] as num),
            if (p['status'] == 'active') tr('{left} of {n} left', {'left': p['left'], 'n': p['size']}),
          ].join(' · '), size: 12),
          Wrap(spacing: 6, children: [
            if (p['can_pay'] == true)
              FilledButton(onPressed: () => act(() async {
                final pay = await api.post('/payments/packages/${p['id']}/checkout');
                if (pay['checkout_url'] != null) await launchUrl(Uri.parse(pay['checkout_url'] as String), mode: LaunchMode.externalApplication);
              }, 'After paying, come back and pull down to refresh.'), child: Text(tr('Pay {amount}', {'amount': birr(p['price_amount'] as num)}))),
            if (p['can_pay'] == true) TextButton(onPressed: () => act(() => api.delete('/packages/${p['id']}'), 'Package cancelled.'), child: Text(tr('Cancel'))),
            if (p['can_refund'] == true)
              TextButton(onPressed: () async {
                final ok = await showDialog<bool>(context: context, builder: (ctx) => AlertDialog(
                  content: Text(tr("Refund the {n} lessons you haven't booked? Lessons already booked stay.", {'n': p['left']})),
                  actions: [TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(tr('Keep it'))),
                            FilledButton(onPressed: () => Navigator.pop(ctx, true), child: Text(tr('Refund unused lessons')))],
                ));
                if (ok == true) await act(() => api.post('/packages/${p['id']}/refund'), 'Refund requested. Our finance team sends it back, and you get an email.');
              }, child: Text(tr('Refund unused lessons'))),
          ]),
        ])),
    ]));
  }
}

/// For tutors (Teaching → Time off): days nobody can book.
class TimeOffView extends StatelessWidget {
  const TimeOffView({super.key});

  @override
  Widget build(BuildContext context) {
    String day(String iso) => MaterialLocalizations.of(context).formatMediumDate(DateTime.parse(iso));
    final api = context.read<Session>().api;
    return Loader<List<dynamic>>(
      load: () async => await api.get('/tutors/me/time-off') as List<dynamic>,
      builder: (context, list, reload) => ListView(padding: const EdgeInsets.all(16), children: [
        Muted(tr("Days you can't teach, like holidays or exams. Students can't book them. Days are in your time zone."), size: 12),
        const SizedBox(height: 10),
        for (final o in list.cast<Map<String, dynamic>>())
          Box(child: Row(children: [
            Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(o['first_day'] == o['last_day'] ? day(o['first_day'] as String) : '${day(o['first_day'] as String)} – ${day(o['last_day'] as String)}',
                  style: const TextStyle(fontWeight: FontWeight.w800)),
              if ((o['note'] as String).isNotEmpty) Muted(o['note'] as String, size: 12),
              if ((o['waiting_requests'] as int) + (o['confirmed_lessons'] as int) > 0)
                Text(tr('{w} waiting, {c} confirmed on these days', {'w': o['waiting_requests'], 'c': o['confirmed_lessons']}),
                    style: const TextStyle(color: Brand.orangeDark, fontSize: 12, fontWeight: FontWeight.w800)),
            ])),
            IconButton(tooltip: tr('Remove time off'), icon: const Icon(Icons.delete_outline), onPressed: () async {
              try {
                await api.delete('/tutors/me/time-off/${o['id']}');
                reload();
              } catch (e) {
                if (context.mounted) toast(context, errorText(e), error: true);
              }
            }),
          ])),
        const SizedBox(height: 10),
        FilledButton.icon(icon: const Icon(Icons.event_busy), label: Text(tr('Add time off')), onPressed: () async {
          final range = await showDateRangePicker(context: context, firstDate: DateTime.now(), lastDate: DateTime.now().add(const Duration(days: 365)));
          if (range == null) return;
          String d(DateTime x) => '${x.year.toString().padLeft(4, '0')}-${x.month.toString().padLeft(2, '0')}-${x.day.toString().padLeft(2, '0')}';
          try {
            final o = await api.post('/tutors/me/time-off', {'first_day': d(range.start), 'last_day': d(range.end), 'note': ''});
            if (context.mounted) {
              toast(context, (o['waiting_requests'] as int) + (o['confirmed_lessons'] as int) > 0
                  ? tr('Time off saved. {w} waiting requests and {c} confirmed lessons fall on these days: answer or cancel them in Lessons.',
                      {'w': o['waiting_requests'], 'c': o['confirmed_lessons']})
                  : tr('Time off saved. Nobody can book these days.'));
            }
            reload();
          } catch (e) {
            if (context.mounted) toast(context, errorText(e), error: true);
          }
        }),
        const SizedBox(height: 16),
        Muted(tr('Lesson packages and your intro video are set on the website (Teach on Lisan).'), size: 12),
      ]),
    );
  }
}
