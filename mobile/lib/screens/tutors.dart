import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';
import 'package:url_launcher/url_launcher.dart';

import '../i18n.dart';
import '../session.dart';
import '../ui.dart';
import 'lesson_call.dart';
import 'lesson_rating.dart';
import 'tutor_more.dart';
import 'groups_messages.dart';
import 'badges_certs.dart';
import 'homework_plan.dart';
import 'lesson_extras.dart';
import 'lesson_report.dart';
import 'report.dart';
import 'reviews_reports.dart';

class TutorsScreen extends StatefulWidget {
  const TutorsScreen({super.key});
  @override
  State<TutorsScreen> createState() => _TutorsScreenState();
}

class _TutorsScreenState extends State<TutorsScreen> {
  String _sort = 'recommended';
  int _maxRate = 0;
  bool _goodRating = false;
  bool _freeWeek = false;
  bool _saved = false;
  bool _groups = false;

  String get _query {
    final q = <String, String>{'sort': _sort, if (_maxRate > 0) 'max_rate': '$_maxRate', if (_goodRating) 'min_rating': '4', if (_freeWeek) 'free_week': 'true'};
    return q.entries.map((e) => '${e.key}=${e.value}').join('&');
  }

  Widget _filters() => SingleChildScrollView(
        scrollDirection: Axis.horizontal,
        padding: const EdgeInsets.fromLTRB(16, 10, 16, 0),
        child: Row(children: [
          DropdownButton<String>(
            key: const Key('tutor-sort'),
            value: _sort,
            underline: const SizedBox.shrink(),
            items: [
              DropdownMenuItem(value: 'recommended', child: Text(tr('Recommended'))),
              DropdownMenuItem(value: 'rating', child: Text(tr('Best rated'))),
              DropdownMenuItem(value: 'price_low', child: Text(tr('Lowest price'))),
              DropdownMenuItem(value: 'price_high', child: Text(tr('Highest price'))),
            ],
            onChanged: (v) => setState(() => _sort = v ?? 'recommended'),
          ),
          const SizedBox(width: 8),
          FilterChip(key: const Key('groups-chip'), avatar: const Icon(Icons.groups_outlined, size: 16), label: Text(tr('Group lessons')), selected: _groups, onSelected: (v) => setState(() => _groups = v)),
          const SizedBox(width: 8),
          FilterChip(avatar: const Icon(Icons.favorite, size: 16), label: Text(tr('Saved tutors')), selected: _saved, onSelected: (v) => setState(() => _saved = v)),
          const SizedBox(width: 8),
          FilterChip(label: Text(tr('Free this week')), selected: _freeWeek, onSelected: (v) => setState(() => _freeWeek = v)),
          const SizedBox(width: 8),
          FilterChip(label: Text(tr('4 stars or more')), selected: _goodRating, onSelected: (v) => setState(() => _goodRating = v)),
          const SizedBox(width: 8),
          DropdownButton<int>(
            key: const Key('tutor-price'),
            value: _maxRate,
            underline: const SizedBox.shrink(),
            items: [
              DropdownMenuItem(value: 0, child: Text(tr('Any price'))),
              for (final n in [200, 300, 500, 800]) DropdownMenuItem(value: n, child: Text(tr('Up to {amount}', {'amount': birr(n)}))),
            ],
            onChanged: (v) => setState(() => _maxRate = v ?? 0),
          ),
        ]),
      );

  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    final filtered = _maxRate > 0 || _goodRating || _freeWeek;
    return Scaffold(
      appBar: AppBar(title: Text(tr('Find Tutors')), actions: [
        MessagesIcon(onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const MessagesScreen()))),
        TextButton.icon(onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const LessonsScreen())), icon: const Icon(Icons.event), label: Text(tr('My lessons'))),
      ]),
      body: Column(children: [
        _filters(),
        if (_groups) const Expanded(child: GroupsList()) else
        Expanded(child: Loader<List<dynamic>>(
          key: ValueKey('$_saved$_query'),
          load: () async => await api.get(_saved ? '/tutors/favourites' : '/tutors?$_query') as List<dynamic>,
          builder: (context, list, reload) => list.isEmpty
              ? (_saved
                  ? const Center(child: Empty('No saved tutors yet', 'Open a tutor and press Save. We tell you when they add new free times.', icon: Icons.favorite_border))
                  : filtered
                  ? const Center(child: Empty('No tutors match yet', 'Try fewer filters.', icon: Icons.filter_alt_off_outlined))
                  : const Center(child: Empty('No tutors yet', 'We list tutors only after checking their identity.', icon: Icons.verified_user_outlined)))
              : RefreshIndicator(
                  onRefresh: () async => reload(),
                  child: ListView.separated(
                    padding: const EdgeInsets.all(16),
                    itemCount: list.length,
                    separatorBuilder: (_, _) => const SizedBox(height: 10),
                    itemBuilder: (context, i) {
                      final t = list[i];
                      return Box(
                        onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => TutorScreen(id: t['id'] as String))),
                        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                          Row(children: [
                            CircleAvatar(backgroundColor: Brand.orange, foregroundColor: Colors.white, child: Text((t['name'] as String).isEmpty ? '?' : (t['name'] as String)[0])),
                            const SizedBox(width: 10),
                            Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                              Row(children: [Flexible(child: H(t['name'] as String, size: 16)), const SizedBox(width: 4), const Icon(Icons.verified, color: Brand.green, size: 18),
                              if (t['favourite'] == true) const Padding(padding: EdgeInsets.only(left: 4), child: Icon(Icons.favorite, color: Brand.orange, size: 16))]),
                              Muted(t['headline'] as String, size: 12),
                            ])),
                            Text(birr(t['hourly_rate'] as num), style: const TextStyle(fontWeight: FontWeight.w900)),
                          ]),
                          const SizedBox(height: 8),
                          Wrap(spacing: 6, runSpacing: 6, children: [
                            for (final s in t['subjects'] as List) Pill(tr(s as String)),
                            if ((t['package_discount'] as int? ?? 0) > 0) Pill(tr('Packages: {n}% off', {'n': t['package_discount']}), color: Brand.orangeDark),
                            if (t['has_video'] == true) Pill(tr('Intro video')),
                            PromoPill(promo: t['promo'] as Map<String, dynamic>?),
                          ]),
                          TutorBadges(t: t as Map<String, dynamic>),
                          const SizedBox(height: 6),
                          Muted(t['rating'] == null ? tr('New tutor · no reviews yet') : '★ ${t['rating']} (${tr('{n} reviews', {'n': t['reviews']})})', size: 12),
                          if (t['next_open'] != null)
                            Text(tr('Next free time: {when}', {'when': when(t['next_open'] as String)}), style: const TextStyle(color: Brand.green, fontSize: 12, fontWeight: FontWeight.w800)),
                        ]),
                      );
                    },
                  ),
                ),
        )),
      ]),
    );
  }
}

class TutorScreen extends StatefulWidget {
  const TutorScreen({super.key, required this.id, this.duration, this.subject, this.like});
  final String id;
  /// "Book again": the earlier lesson's length, subject and start, to pick the same weekday and time.
  final int? duration;
  final String? subject;
  final String? like;
  @override
  State<TutorScreen> createState() => _TutorScreenState();
}

class _TutorScreenState extends State<TutorScreen> {
  late int _duration = [30, 60, 90, 120].contains(widget.duration) ? widget.duration! : 60;
  int _weeks = 1;
  bool _againDone = false;
  String? _againNote;
  String? _start;
  String? _subject;
  final _note = TextEditingController();
  bool _busy = false;
  bool? _fave;
  List<dynamic> _pkgs = [];
  Map<String, dynamic>? _pkg;

  @override
  void initState() {
    super.initState();
    _loadPackages();
  }

  void _loadPackages() {
    context.read<Session>().api.get('/packages?tutor_id=${widget.id}').then((l) {
      if (mounted) setState(() => _pkgs = (l as List).where((p) => p['mine'] == true && p['status'] == 'active' && (p['left'] as int) > 0).toList());
    }).catchError((_) {});
  }

  Future<void> _toggleFave() async {
    final api = context.read<Session>().api;
    final now = _fave ?? false;
    try {
      now ? await api.delete('/tutors/${widget.id}/favourite') : await api.request('PUT', '/tutors/${widget.id}/favourite');
      setState(() => _fave = !now);
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    }
  }

  Future<void> _book() async {
    if (_start == null) return;
    setState(() => _busy = true);
    try {
      final b = await context.read<Session>().api.post('/bookings', {'tutor_id': widget.id, 'start_at': _start, 'duration_minutes': _duration, 'subject': _pkg?['subject'] ?? _subject, 'note': _note.text, 'weeks': _weeks,
          if (_pkg != null) 'package_id': _pkg!['id']});
      if (!mounted) return;
      toast(context, b['status'] == 'pending_guardian' ? tr('Request sent to your parent or guardian for approval.') : tr('Request sent. The tutor will answer soon.'));
      Navigator.pushReplacement(context, MaterialPageRoute(builder: (_) => const LessonsScreen()));
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
      setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = context.read<Session>();
    return Scaffold(
      appBar: AppBar(title: Text(tr('Tutor')), actions: [
        IconButton(key: const Key('save-tutor'), tooltip: (_fave ?? false) ? tr('Saved') : tr('Save'), onPressed: _fave == null ? null : _toggleFave,
            icon: Icon((_fave ?? false) ? Icons.favorite : Icons.favorite_border, color: Brand.orange)),
      ]),
      body: Loader<dynamic>(
        load: () => s.api.get('/tutors/${widget.id}'),
        builder: (context, t, _) {
          if (_fave == null) WidgetsBinding.instance.addPostFrameCallback((_) { if (mounted && _fave == null) setState(() => _fave = t['favourite'] == true); });
          _subject ??= widget.subject != null && (t['subjects'] as List).contains(widget.subject) ? widget.subject : (t['subjects'] as List).first as String;
          return ListView(padding: const EdgeInsets.all(16), children: [
            Row(children: [Flexible(child: H(t['name'] as String, size: 22)), const SizedBox(width: 6), const Icon(Icons.verified, color: Brand.green)]),
            Muted(t['headline'] as String),
            const SizedBox(height: 6),
            Text(tr('{price} per hour', {'price': birr(t['hourly_rate'] as num)}), style: const TextStyle(fontWeight: FontWeight.w900, fontSize: 18)),
            TutorBadges(t: t as Map<String, dynamic>, full: true),
            if (t['promo'] != null) Padding(padding: const EdgeInsets.only(top: 6), child: PromoPill(promo: t['promo'] as Map<String, dynamic>?)),
            const SizedBox(height: 10),
            if (t['has_video'] == true) Padding(padding: const EdgeInsets.only(bottom: 10), child: TutorVideo(tutorId: widget.id)),
            Text(t['bio'] as String, style: const TextStyle(height: 1.5)),
            const SizedBox(height: 8),
            Text('${tr('Identity checked by Lisan')}${t['teaches_minors'] == true ? ' · ${tr('background check done for students under 18')}' : ''}',
                style: const TextStyle(color: Brand.green, fontWeight: FontWeight.w700)),
            Padding(padding: const EdgeInsets.only(top: 8), child: Align(alignment: AlignmentDirectional.centerStart, child: AskTutorButton(tutorId: widget.id, name: t['name'] as String))),
            Align(alignment: AlignmentDirectional.centerEnd, child: TextButton.icon(onPressed: () => reportContent(context, 'tutor', widget.id),
                icon: const Icon(Icons.flag_outlined, size: 16), label: Text(tr('Report this tutor')))),
            TutorGroupsSection(tutorId: widget.id),
            if ((t['package_discount'] as int? ?? 0) > 0 && s.can('bookings:create')) ...[
              const SizedBox(height: 8),
              PackageBuyCard(t: t, onBought: _loadPackages),
            ],
            const Divider(height: 28),
            const H('Request a lesson'),
            const SizedBox(height: 8),
            if (!s.can('bookings:create')) const Muted('This account can’t book lessons.')
            else ...[
              if (_pkgs.isNotEmpty)
                DropdownButtonFormField<String>(key: const Key('pay-how'), initialValue: _pkg?['id'] as String? ?? '', decoration: InputDecoration(labelText: tr('How to pay')),
                    items: [
                      DropdownMenuItem(value: '', child: Text(tr('Pay for this lesson'))),
                      for (final p in _pkgs) DropdownMenuItem(value: p['id'] as String,
                          child: Text(tr('From my package: {subject}, {n} min ({left} left)', {'subject': tr(p['subject'] as String), 'n': p['duration_minutes'], 'left': p['left']}))),
                    ],
                    onChanged: (v) => setState(() {
                      _pkg = _pkgs.cast<Map<String, dynamic>?>().firstWhere((p) => p!['id'] == v, orElse: () => null);
                      if (_pkg != null) {
                        _duration = _pkg!['duration_minutes'] as int;
                        _start = null;
                        if (_weeks > (_pkg!['left'] as int)) _weeks = 1;
                      }
                    })),
              Wrap(spacing: 6, children: [
                for (final d in _pkg != null ? [_pkg!['duration_minutes'] as int] : [30, 60, 90, 120])
                  ChoiceChip(label: Text('${tr('{n} min', {'n': d})} · ${birr(((t['hourly_rate'] as num) * d / 60).round())}'), selected: _duration == d, onSelected: (_) => setState(() {
                        _duration = d;
                        _start = null;
                      })),
              ]),
              const SizedBox(height: 10),
              Loader<List<dynamic>>(
                key: ValueKey(_duration),
                load: () async => await s.api.get('/tutors/${widget.id}/open-times?duration=$_duration&days=14') as List<dynamic>,
                builder: (context, times, _) {
                  if (widget.like != null && !_againDone) {
                    _againDone = true;
                    final same = sameSlot(times.cast<String>(), widget.like!);
                    WidgetsBinding.instance.addPostFrameCallback((_) {
                      if (mounted) {
                        setState(() {
                          _start = same ?? _start;
                          _againNote = same != null
                              ? tr('Booking again: same length and subject. We picked the same day and time, the next time it is free.')
                              : tr("Booking again: same length and subject. That day and time isn't free in the next two weeks, so please choose another time.");
                        });
                      }
                    });
                  }
                  return times.isEmpty
                    ? const Muted('No open times in the next two weeks.')
                    : SizedBox(
                        height: 44,
                        child: ListView(scrollDirection: Axis.horizontal, children: [
                          for (final ts in times.take(60))
                            Padding(padding: const EdgeInsets.only(right: 6), child: ChoiceChip(label: Text(when(ts as String)), selected: _start == ts, onSelected: (_) => setState(() => _start = ts))),
                        ]),
                      );
                },
              ),
              if (_againNote != null) Padding(padding: const EdgeInsets.only(top: 8), child: Muted(_againNote!, size: 12)),
              const SizedBox(height: 10),
              DropdownButtonFormField<String>(initialValue: _subject, decoration: InputDecoration(labelText: tr('Subject')),
                  items: [for (final x in t['subjects'] as List) DropdownMenuItem(value: x as String, child: Text(x))], onChanged: (v) => setState(() => _subject = v)),
              const SizedBox(height: 10),
              DropdownButtonFormField<int>(key: const Key('weeks'), initialValue: _weeks, decoration: InputDecoration(labelText: tr('How often')),
                  items: [
                    DropdownMenuItem(value: 1, child: Text(tr('Just this lesson'))),
                    for (var n = 2; n <= (_pkg != null ? (_pkg!['left'] as int).clamp(1, 8) : 8); n++) DropdownMenuItem(value: n, child: Text(tr('Every week for {n} weeks', {'n': n}))),
                  ],
                  onChanged: (v) => setState(() => _weeks = v ?? 1)),
              if (_weeks > 1) Padding(padding: const EdgeInsets.only(top: 6),
                  child: Muted(tr('Same day and time each week. The tutor answers all the lessons at once. You pay for each lesson on its own, and you can cancel any one of them.'), size: 12)),
              const SizedBox(height: 10),
              TextField(controller: _note, maxLength: 1000, maxLines: 2, decoration: InputDecoration(hintText: tr('What do you want help with? (optional)'))),
              const Muted('You pay after the tutor accepts. Cancel at least 24 hours before for a full refund. Don’t share phone numbers or pay outside Lisan.', size: 12),
              const SizedBox(height: 10),
              FilledButton(onPressed: _start == null || _busy ? null : _book, child: Text(_start == null ? tr('Choose a time')
                      : _weeks > 1 ? tr('Send request for {n} weeks from {when}', {'n': _weeks, 'when': when(_start!)}) : tr('Send request for {when}', {'when': when(_start!)}))),
            ],
            if ((t['recent_reviews'] as List).isNotEmpty) ...[
              const Divider(height: 28),
              const H('Reviews from completed lessons'),
              for (final r in t['recent_reviews'] as List)
                ListTile(contentPadding: EdgeInsets.zero, title: Text('${'★' * (r['rating'] as int)}  ${r['by_parent'] == true ? tr('A parent') : (r['student'] as String? ?? '').isEmpty ? tr('A student') : r['student']}'),
                    subtitle: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      if ((r['comment'] as String).isNotEmpty) Text(r['comment'] as String),
                      if (r['reply'] != null) Padding(padding: const EdgeInsets.only(top: 4),
                          child: Text('${tr('Answer from {name}:', {'name': t['name']})} ${r['reply']}', style: const TextStyle(fontStyle: FontStyle.italic))),
                    ]),
                    trailing: IconButton(icon: const Icon(Icons.flag_outlined, size: 18), tooltip: tr('Report review'), onPressed: () => reportContent(context, 'review', r['id'] as String))),
            ],
          ]);
        },
      ),
    );
  }
}

/// The first open time on the same weekday and at the same local clock time as `like` (for "Book again").
String? sameSlot(List<String> times, String like) {
  final ref = DateTime.parse(like).toLocal();
  for (final ts in times) {
    final d = DateTime.parse(ts).toLocal();
    if (d.weekday == ref.weekday && d.hour == ref.hour && d.minute == ref.minute && d.isAfter(DateTime.now())) return ts;
  }
  return null;
}

Map<String, String> get statusLabel => {
      'pending_guardian': tr('Waiting for parent approval'), 'requested': tr('Waiting for the tutor'), 'accepted': tr('Confirmed'), 'declined': tr('Declined'),
      'cancelled': tr('Cancelled'), 'completed': tr('Completed'), 'expired': tr('Expired'),
    };

/// One booking card with pay / join / cancel actions. Used in My lessons and in Family.
class BookingCard extends StatelessWidget {
  const BookingCard({super.key, required this.b, required this.onChanged, this.extra});
  final Map<String, dynamic> b;
  final VoidCallback onChanged;
  final Widget? extra;

  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    final awaiting = b['status'] == 'accepted' && b['payment_status'] == 'awaiting_payment';
    final label = awaiting ? tr('Accepted — waiting for payment') : statusLabel[b['status']] ?? b['status'];
    return Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Row(children: [
        Expanded(child: H('${tr(b['subject'] as String)} · ${when(b['start_at'] as String)}', size: 15)),
      ]),
      Muted('${b['role'] == 'tutor' ? tr('Student: {name}', {'name': b['student_name']}) : tr('Tutor: {name}', {'name': b['tutor_name']})} · ${birr(b['price_amount'] as num)} · ${tr('{n} min', {'n': b['duration_minutes']})}', size: 12),
      if (b['package_id'] != null)
        Padding(padding: const EdgeInsets.only(top: 4), child: Row(children: [
          const Icon(Icons.inventory_2_outlined, size: 14, color: Brand.navy),
          const SizedBox(width: 4),
          Text(tr('From a lesson package'), style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w800)),
        ])),
      if (b['group_id'] != null)
        Padding(padding: const EdgeInsets.only(top: 4), child: Row(children: [
          const Icon(Icons.groups_outlined, size: 14, color: Brand.navy),
          const SizedBox(width: 4),
          Flexible(child: Text(tr('Group lesson: {title} · {taken} of {seats} seats taken', {'title': b['group_title'] ?? '', 'taken': b['group_taken'], 'seats': b['group_seats']}),
              style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w800))),
        ])),
      if (b['promo'] != null)
        Padding(padding: const EdgeInsets.only(top: 4), child: Text(b['promo'] == 'trial' ? tr('Trial lesson for new students') : tr('First-lesson discount for new students'),
            style: const TextStyle(color: Brand.orangeDark, fontSize: 12, fontWeight: FontWeight.w800))),
      if (b['on_time_off'] == true)
        Padding(padding: const EdgeInsets.only(top: 4), child: Text(tr("This lesson is on a day you marked as time off. Decline or cancel it if you can't teach."),
            style: const TextStyle(color: Brand.orangeDark, fontSize: 12, fontWeight: FontWeight.w800))),
      if ((b['series_size'] as int? ?? 1) > 1)
        Padding(padding: const EdgeInsets.only(top: 4), child: Row(children: [
          const Icon(Icons.repeat, size: 14, color: Brand.navy),
          const SizedBox(width: 4),
          Text(tr('Weekly lesson {i} of {n}', {'i': b['series_index'], 'n': b['series_size']}), style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w800)),
        ])),
      const SizedBox(height: 6),
      Pill(label as String, color: awaiting || b['status'] == 'requested' || b['status'] == 'pending_guardian' ? Brand.orangeDark : Brand.navy),
      if ((b['status_reason'] as String).isNotEmpty) Padding(padding: const EdgeInsets.only(top: 6), child: Muted(b['status_reason'] as String, size: 12)),
      if (b['can_pay'] == true)
        PayWithCode(amount: b['price_amount'] as num, purpose: 'lesson',
            onPaid: onChanged,
            pay: (code, gift) async => (await api.post('/payments/bookings/${b['id']}/checkout', {'code': ?code, 'gift_code': ?gift}))['checkout_url'] as String?),
      VideoJoinButton(b: b),
      LessonFilesList(files: (b['files'] as List?) ?? const [], uploadPath: b['role'] == 'tutor' && b['group_id'] == null && ['accepted', 'completed'].contains(b['status'])
          && ['paid', 'not_required'].contains(b['payment_status']) ? '/bookings/${b['id']}/files' : null),
      LessonReportView(report: b['report'] as Map<String, dynamic>?),
      LessonHomeworkList(key: ValueKey('hw-${b['id']}'), b: b),
      LessonNoteBox(key: ValueKey('notebox-${b['id']}'), b: b),
      LessonTimeTools(b: b, onChanged: onChanged),
      DisputeTools(b: b, onChanged: onChanged),
      LessonRating(b: b, onChanged: onChanged),
      if (b['role'] == 'student' && b['status'] == 'completed')
        Padding(padding: const EdgeInsets.only(top: 8), child: OutlinedButton.icon(
          icon: const Icon(Icons.repeat),
          label: Text(tr('Book again')),
          onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => TutorScreen(
              id: b['tutor_id'] as String, duration: b['duration_minutes'] as int?, subject: b['subject'] as String?, like: b['start_at'] as String))),
        )),
      if (b['meeting_url'] != null)
        Padding(padding: const EdgeInsets.only(top: 10), child: OutlinedButton.icon(
          icon: const Icon(Icons.videocam, color: Brand.orange),
          label: Text(tr('Join the lesson')),
          onPressed: () => launchUrl(Uri.parse(b['meeting_url'] as String), mode: LaunchMode.externalApplication),
        )),
      if (b['role'] == 'student' && ['pending_guardian', 'requested', 'accepted'].contains(b['status']) && DateTime.parse(b['start_at'] as String).isAfter(DateTime.now()))
        TextButton(onPressed: () async {
          final ok = await showDialog<bool>(context: context, builder: (ctx) => AlertDialog(
            content: Text(tr('Cancel this lesson? Paid lessons are refunded in full only if you cancel at least 24 hours before.')),
            actions: [TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(tr('Keep it'))), FilledButton(onPressed: () => Navigator.pop(ctx, true), child: Text(tr('Cancel lesson')))],
          ));
          if (ok != true) return;
          try {
            await api.post('/bookings/${b['id']}/cancel', {'reason': ''});
            onChanged();
          } catch (e) {
            if (context.mounted) toast(context, errorText(e), error: true);
          }
        }, child: Text(tr('Cancel'), style: TextStyle(color: Brand.error))),
      ?extra,
    ]));
  }
}

class LessonsScreen extends StatelessWidget {
  const LessonsScreen({super.key});
  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Scaffold(
      appBar: AppBar(title: Text(tr('My lessons')), actions: [
        MessagesIcon(onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const MessagesScreen()))),
      ]),
      body: Loader<(List<dynamic>, List<dynamic>)>(
        // Lessons I take, and my lesson packages. Tutors see the lessons they teach in Profile → Teaching.
        load: () async {
          // Open lessons first, soonest first; then past ones, newest first (as on the website).
          bool open(dynamic b) => ['pending_guardian', 'requested', 'accepted'].contains(b['status']);
          final lessons = (await api.get('/bookings') as List<dynamic>).where((b) => b['role'] == 'student').toList()
            ..sort((a, b) => open(a) != open(b) ? (open(a) ? -1 : 1)
                : (open(a) ? (a['start_at'] as String).compareTo(b['start_at'] as String) : (b['start_at'] as String).compareTo(a['start_at'] as String)));
          final packs = (await api.get('/packages') as List<dynamic>).where((p) => p['status'] != 'refunded' || (p['used'] as int) > 0).toList();
          return (lessons, packs);
        },
        builder: (context, data, reload) {
          final (list, packs) = data;
          return RefreshIndicator(
            onRefresh: () async => reload(),
            child: list.isEmpty && packs.isEmpty
                ? ListView(padding: const EdgeInsets.all(16), children: const [Empty('No lessons yet', 'Find a verified tutor and request a lesson.', icon: Icons.event_outlined), CalendarLinkCard()])
                : ListView(padding: const EdgeInsets.all(16), children: [
                    const Padding(padding: EdgeInsets.only(bottom: 10), child: MonthlyReportsList()),
                    if (packs.isNotEmpty) Padding(padding: const EdgeInsets.only(bottom: 10), child: PackagesList(list: packs, onChanged: reload)),
                    for (final b in list) Padding(padding: const EdgeInsets.only(bottom: 10), child: BookingCard(b: b as Map<String, dynamic>, onChanged: reload)),
                    const CalendarLinkCard(),
                  ]),
          );
        },
      ),
    );
  }
}
