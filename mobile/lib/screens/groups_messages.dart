import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';
import 'package:url_launcher/url_launcher.dart';

import '../i18n.dart';
import '../session.dart';
import '../ui.dart';
import 'lesson_call.dart';
import 'homework_plan.dart';
import 'lesson_extras.dart';

/// Group lessons, messages with tutors, the calendar link and discount codes (rc47).

// --- Discount codes ---------------------------------------------------------------------------------
/// Whole Birr off, as the server works it out.
num priceAfter(num amount, int percent) => amount - (amount * percent / 100).floor();

/// A Pay button with "Have a discount code?". [pay] starts the checkout with the code and returns its link.
class PayWithCode extends StatefulWidget {
  const PayWithCode({super.key, required this.amount, required this.purpose, required this.pay, this.onPaid});
  final VoidCallback? onPaid;
  final num amount;
  final String purpose; // lesson | package
  /// Starts the checkout with a discount code and a gift code (either can be null). Returns the Chapa page, or null when
  /// nothing is left to pay (a gift paid it all).
  final Future<String?> Function(String? code, String? gift) pay;
  @override
  State<PayWithCode> createState() => _PayWithCodeState();
}

class _PayWithCodeState extends State<PayWithCode> {
  bool _open = false;
  bool _busy = false;
  final _text = TextEditingController();
  Map<String, dynamic>? _code;
  Map<String, dynamic>? _gift; // the claimed gift with the most money left
  bool _useGift = true;

  @override
  void initState() {
    super.initState();
    context.read<Session>().api.get('/gifts').then((g) {
      final mine = ((g as Map)['mine'] as List).cast<Map<String, dynamic>>().where((x) => x['code'] != null && ((x['balance_cents'] as num?) ?? 0) > 0).toList()
        ..sort((a, b) => (b['balance_cents'] as num).compareTo(a['balance_cents'] as num));
      if (mine.isNotEmpty && mounted) setState(() => _gift = mine.first);
    }).catchError((_) {});
  }

  Future<void> _apply() async {
    if (_text.text.trim().isEmpty) return;
    setState(() => _busy = true);
    try {
      final c = await context.read<Session>().api.post('/discounts/check', {'code': _text.text.trim(), 'purpose': widget.purpose}) as Map<String, dynamic>;
      setState(() => _code = c);
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    }
    if (mounted) setState(() => _busy = false);
  }

  Future<void> _go() async {
    setState(() => _busy = true);
    try {
      final gift = _useGift ? (_gift?['code'] as String?) : null;
      final url = await widget.pay(_code?['code'] as String?, gift);
      if (url != null) {
        await launchUrl(Uri.parse(url), mode: LaunchMode.externalApplication);
        if (mounted) toast(context, 'After paying, come back and pull down to refresh.');
      } else if (mounted) {
        toast(context, 'Paid with your gift.');
        widget.onPaid?.call();
      }
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    }
    if (mounted) setState(() => _busy = false);
  }

  @override
  Widget build(BuildContext context) {
    final afterCode = _code == null ? widget.amount : priceAfter(widget.amount, _code!['percent'] as int);
    final fromGift = _gift != null && _useGift ? ((_gift!['balance_cents'] as num) / 100).clamp(0, afterCode) : 0;
    final price = afterCode - fromGift;
    return Padding(padding: const EdgeInsets.only(top: 10), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      FilledButton.icon(key: const Key('pay'), icon: const Icon(Icons.payment), onPressed: _busy ? null : _go,
          label: Text(price > 0 ? tr('Pay {amount}', {'amount': birr(price)}) : tr('Pay with my gift'))),
      if (_gift != null)
        CheckboxListTile(key: const Key('use-gift'), contentPadding: EdgeInsets.zero, dense: true, value: _useGift, onChanged: (v) => setState(() => _useGift = v ?? false),
            title: Text(tr('Use my gift ({amount} left)', {'amount': birr((_gift!['balance_cents'] as num) / 100)}))),
      if (_code != null)
        Row(children: [
          const Icon(Icons.sell_outlined, size: 16, color: Brand.green),
          const SizedBox(width: 4),
          Text(tr('{code}: {n}% off', {'code': _code!['code'], 'n': _code!['percent']}), style: const TextStyle(color: Brand.green, fontWeight: FontWeight.w800)),
          IconButton(tooltip: tr('Remove the discount code'), icon: const Icon(Icons.close, size: 18), onPressed: () => setState(() => _code = null)),
        ])
      else if (!_open)
        TextButton(key: const Key('have-code'), onPressed: () => setState(() => _open = true), child: Text(tr('Have a discount code?')))
      else
        Row(children: [
          Expanded(child: TextField(key: const Key('code-field'), controller: _text, textCapitalization: TextCapitalization.characters, maxLength: 24,
              decoration: InputDecoration(labelText: tr('Discount code'), counterText: ''))),
          TextButton(onPressed: _busy ? null : _apply, child: Text(tr('Apply'))),
        ]),
    ]));
  }
}

// --- Group lessons ----------------------------------------------------------------------------------
class GroupTile extends StatefulWidget {
  const GroupTile({super.key, required this.g, this.showTutor = true, this.onJoined});
  final Map<String, dynamic> g;
  final bool showTutor;
  final VoidCallback? onJoined;
  @override
  State<GroupTile> createState() => _GroupTileState();
}

class _GroupTileState extends State<GroupTile> {
  bool _busy = false;
  late String? _mine = widget.g['my_booking_id'] as String?;
  late int? _place = widget.g['my_waitlist_place'] as int?;

  Future<void> _wait(bool join) async {
    final api = context.read<Session>().api;
    setState(() => _busy = true);
    try {
      final c = join ? await api.post('/groups/${widget.g['id']}/waitlist') : await api.delete('/groups/${widget.g['id']}/waitlist');
      if (mounted) setState(() => _place = (c as Map)['my_waitlist_place'] as int?);
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    }
    if (mounted) setState(() => _busy = false);
  }

  Future<void> _join() async {
    setState(() => _busy = true);
    try {
      final r = await context.read<Session>().api.post('/groups/${widget.g['id']}/join', {'note': ''});
      if (!mounted) return;
      setState(() => _mine = r['booking_id'] as String);
      toast(context, r['status'] == 'pending_guardian' ? tr('Request sent to your parent or guardian for approval.')
          : r['payment_status'] == 'awaiting_payment' ? tr("You have a seat in the group lesson. If it isn't free, pay below to keep it.") : tr('You have a seat. See it in Lessons.'));
      widget.onJoined?.call();
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    }
    if (mounted) setState(() => _busy = false);
  }

  @override
  Widget build(BuildContext context) {
    final g = widget.g;
    final s = context.read<Session>();
    final left = g['seats_left'] as int;
    final price = g['price_amount'] as num;
    return Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Row(children: [const Icon(Icons.groups_outlined, color: Brand.orange, size: 20), const SizedBox(width: 6), Expanded(child: H(g['title'] as String, size: 15))]),
      Muted('${tr(g['subject'] as String)} · ${when(g['start_at'] as String)} · ${tr('{n} min', {'n': g['duration_minutes']})}${widget.showTutor ? ' · ${g['tutor_name']}' : ''}', size: 12),
      if ((g['description'] as String).isNotEmpty) Padding(padding: const EdgeInsets.only(top: 4), child: Text(g['description'] as String)),
      const SizedBox(height: 6),
      Wrap(spacing: 6, runSpacing: 6, children: [
        Pill(price == 0 ? tr('Free') : '${birr(price)} ${tr('per student')}', color: Brand.navy),
        Pill(left > 0 ? tr('{n} of {seats} seats left', {'n': left, 'seats': g['seats']}) : tr('Full'), color: left > 0 ? Brand.green : Colors.grey),
        Pill(tr(g['audience'] == 'children' ? 'For students under 18' : 'For adults')),
      ]),
      if (_mine != null) Padding(padding: const EdgeInsets.only(top: 8), child: Text(tr('You have a seat. See it in Lessons.'), style: const TextStyle(color: Brand.green, fontWeight: FontWeight.w800)))
      else if (s.can('bookings:create') && left > 0)
        Padding(padding: const EdgeInsets.only(top: 8), child: FilledButton(key: Key('join-${g['id']}'), onPressed: _busy ? null : _join,
            child: Text(price == 0 ? tr('Join for free') : tr('Join for {amount}', {'amount': birr(price)})))),
      if (_mine == null && s.can('bookings:create') && left <= 0 && g['status'] == 'open')
        Padding(padding: const EdgeInsets.only(top: 8), child: _place != null
            ? Row(children: [
                Expanded(child: Text(tr('You are number {n} on the waiting list.', {'n': _place}), style: const TextStyle(fontWeight: FontWeight.w800))),
                TextButton(onPressed: _busy ? null : () => _wait(false), child: Text(tr('Leave the list'))),
              ])
            : OutlinedButton(key: Key('wait-${g['id']}'), onPressed: _busy ? null : () => _wait(true), child: Text(tr('Join the waiting list')))),
    ]));
  }
}

class GroupsList extends StatelessWidget {
  const GroupsList({super.key});
  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Loader<List<dynamic>>(
      load: () async => await api.get('/groups') as List<dynamic>,
      builder: (context, list, reload) => list.isEmpty
          ? const Center(child: Empty('No group lessons yet', 'Tutors add group lessons here. Check again soon, or book a one-to-one lesson.', icon: Icons.groups_outlined))
          : RefreshIndicator(onRefresh: () async => reload(), child: ListView(padding: const EdgeInsets.all(16), children: [
              Muted(tr('Learn with 2 to 6 students at once, for a lower price. Everyone meets in one video room and sees each other by first name.'), size: 12),
              const SizedBox(height: 10),
              for (final g in list) Padding(padding: const EdgeInsets.only(bottom: 10), child: GroupTile(g: g as Map<String, dynamic>)),
            ])),
    );
  }
}

/// A tutor's upcoming group lessons on their page (nothing when there are none).
class TutorGroupsSection extends StatelessWidget {
  const TutorGroupsSection({super.key, required this.tutorId});
  final String tutorId;
  @override
  Widget build(BuildContext context) => FutureBuilder<dynamic>(
        future: context.read<Session>().api.get('/tutors/$tutorId/groups'),
        builder: (context, snap) {
          final list = snap.data is List ? snap.data as List : const [];
          if (list.isEmpty) return const SizedBox.shrink();
          return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            const Divider(height: 28),
            const H('Group lessons'),
            const SizedBox(height: 8),
            for (final g in list) Padding(padding: const EdgeInsets.only(bottom: 10), child: GroupTile(g: g as Map<String, dynamic>, showTutor: false)),
          ]);
        },
      );
}

/// Teaching → Groups: the tutor's group lessons. They are made on the website.
class MyGroupsView extends StatelessWidget {
  const MyGroupsView({super.key});
  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Loader<List<dynamic>>(
      load: () async => await api.get('/tutors/me/groups') as List<dynamic>,
      builder: (context, list, reload) {
        Future<void> act(Future<dynamic> Function() fn, String done) async {
          try {
            await fn();
            if (context.mounted) toast(context, done);
            reload();
          } catch (e) {
            if (context.mounted) toast(context, errorText(e), error: true);
          }
        }
        return RefreshIndicator(onRefresh: () async => reload(), child: ListView(padding: const EdgeInsets.all(16), children: [
          FilledButton.icon(key: const Key('new-group'), icon: const Icon(Icons.add), label: Text(tr('New group lesson')), onPressed: () async {
            if (await newGroupLesson(context)) reload();
          }),
          const SizedBox(height: 10),
          if (list.isEmpty) const Empty('No group lessons yet', 'Teach 2 to 6 students at once, at a lower price for each.', icon: Icons.groups_outlined),
          for (final g in list.cast<Map<String, dynamic>>())
            Padding(padding: const EdgeInsets.only(bottom: 10), child: Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              H(g['title'] as String, size: 15),
              Muted('${tr(g['subject'] as String)} · ${when(g['start_at'] as String)} · ${g['status'] == 'cancelled' ? tr('Cancelled') : g['status'] == 'completed' ? tr('Completed')
                  : tr('{taken} of {seats} seats taken', {'taken': (g['seats'] as int) - (g['seats_left'] as int), 'seats': g['seats']})}', size: 12),
              if ((g['students'] as List).isNotEmpty)
                Padding(padding: const EdgeInsets.only(top: 4), child: Text('${tr('Students')}: ${(g['students'] as List).map((x) => '${x['name']}${x['is_minor'] == true ? ' (${tr('under 18')})' : ''}').join(', ')}')),
              if (g['status'] != 'cancelled')
                FutureBuilder<dynamic>(
                  future: api.get('/tutors/me/groups/${g['id']}/files'),
                  builder: (context, snap) => snap.data is List ? LessonFilesList(files: snap.data as List, uploadPath: '/tutors/me/groups/${g['id']}/files') : const SizedBox.shrink(),
                ),
              if (g['status'] != 'cancelled') GroupHomeworkList(key: ValueKey('ghw-${g['id']}'), groupId: g['id'] as String),
              if (g['room_booking_id'] != null && g['status'] == 'open')
                FutureBuilder<dynamic>(
                  future: api.get('/bookings/${g['room_booking_id']}'),
                  builder: (context, snap) => snap.data is Map ? VideoJoinButton(b: snap.data as Map<String, dynamic>) : const SizedBox.shrink(),
                ),
              Wrap(spacing: 6, children: [
                if (g['can_complete'] == true) FilledButton(onPressed: () => act(() => api.post('/tutors/me/groups/${g['id']}/complete'), 'Marked as completed.'), child: Text(tr('Mark as completed'))),
                if (g['can_cancel'] == true) TextButton(onPressed: () async {
                  final ok = await showDialog<bool>(context: context, builder: (ctx) => AlertDialog(
                    content: Text(tr('Cancel this group lesson? Everyone who paid gets a full refund. Tell the students why (optional).')),
                    actions: [TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(tr('Keep it'))), FilledButton(onPressed: () => Navigator.pop(ctx, true), child: Text(tr('Cancel group lesson')))],
                  ));
                  if (ok == true) await act(() => api.post('/tutors/me/groups/${g['id']}/cancel', {'reason': ''}), 'Group lesson cancelled. The students were told.');
                }, child: Text(tr('Cancel group lesson'), style: TextStyle(color: Brand.error))),
              ]),
            ]))),
        ]));
      },
    );
  }
}

// --- Messages with tutors ---------------------------------------------------------------------------
class MessagesScreen extends StatelessWidget {
  const MessagesScreen({super.key});
  @override
  Widget build(BuildContext context) {
    final s = context.read<Session>();
    return Scaffold(
      appBar: AppBar(title: Text(tr('Messages'))),
      body: Loader<List<dynamic>>(
        load: () async => await s.api.get('/messages') as List<dynamic>,
        builder: (context, list, reload) => RefreshIndicator(onRefresh: () async => reload(), child: ListView(padding: const EdgeInsets.all(16), children: [
          if (s.user?['is_minor'] == true) Padding(padding: const EdgeInsets.only(bottom: 10), child: Muted(tr('Please ask your parent or guardian to message the tutor for you.'))),
          if (list.isEmpty) const Empty('No messages yet', "Open a tutor's page and press Message to ask a question.", icon: Icons.chat_bubble_outline),
          for (final th in list)
            Padding(padding: const EdgeInsets.only(bottom: 8), child: Box(
              onTap: () async {
                await Navigator.push(context, MaterialPageRoute(builder: (_) => ConversationScreen(id: th['id'] as String)));
                reload();
              },
              child: Row(children: [
                Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  H('${th['other_name']}${th['child_name'] != null ? ' · ${tr('about {name}', {'name': th['child_name']})}' : ''}', size: 15),
                  Text('${th['last_from_me'] == true ? '${tr('You')}: ' : ''}${th['last_message']}', maxLines: 1, overflow: TextOverflow.ellipsis),
                  Muted(when(th['last_message_at'] as String), size: 11),
                ])),
                if ((th['unread'] as int) > 0) Badge(label: Text('${th['unread']}'), backgroundColor: Brand.orange),
              ]),
            )),
        ])),
      ),
    );
  }
}

class ConversationScreen extends StatefulWidget {
  const ConversationScreen({super.key, required this.id, this.first});
  final String id;
  final Map<String, dynamic>? first; // already loaded (just started)
  @override
  State<ConversationScreen> createState() => _ConversationScreenState();
}

class _ConversationScreenState extends State<ConversationScreen> {
  Map<String, dynamic>? _th;
  final _text = TextEditingController();
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _th = widget.first;
    if (_th == null) _load();
  }

  Future<void> _load() async {
    try {
      final d = await context.read<Session>().api.get('/messages/${widget.id}');
      if (mounted) setState(() => _th = d as Map<String, dynamic>);
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    }
  }

  Future<void> _do(Future<dynamic> Function() fn) async {
    setState(() => _busy = true);
    try {
      final d = await fn();
      if (mounted) setState(() => _th = d as Map<String, dynamic>);
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    }
    if (mounted) setState(() => _busy = false);
  }

  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    final th = _th;
    return Scaffold(
      appBar: AppBar(title: Text(th?['other_name'] as String? ?? tr('Messages')), actions: [
        if (th != null) PopupMenuButton<String>(onSelected: (v) async {
          if (v == 'close') await _do(() => api.post('/messages/${widget.id}/block'));
          if (v == 'open') await _do(() => api.post('/messages/${widget.id}/unblock'));
          if (v == 'report' && mounted) {
            final reason = TextEditingController();
            final ok = await showDialog<bool>(context: this.context, builder: (ctx) => AlertDialog(
              title: Text(tr('Report')),
              content: TextField(controller: reason, maxLines: 3, decoration: InputDecoration(hintText: tr('What is wrong? Our team reads this conversation and the conversation is closed.'))),
              actions: [TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(tr('Cancel'))), FilledButton(onPressed: () => Navigator.pop(ctx, true), child: Text(tr('Report')))],
            ));
            if (ok == true && reason.text.trim().length >= 3) await _do(() => api.post('/messages/${widget.id}/report', {'reason': reason.text.trim()}));
          }
        }, itemBuilder: (_) => [
          if (th['blocked'] != true) PopupMenuItem(value: 'close', child: Text(tr('Close'))),
          if (th['blocked_by_me'] == true && th['reported'] != true) PopupMenuItem(value: 'open', child: Text(tr('Open again'))),
          if (th['reported'] != true) PopupMenuItem(value: 'report', child: Text(tr('Report'))),
        ]),
      ]),
      body: th == null ? const Center(child: CircularProgressIndicator()) : Column(children: [
        if (th['child_name'] != null) Padding(padding: const EdgeInsets.only(top: 8), child: Muted(tr('About {name}', {'name': th['child_name']}))),
        Expanded(child: ListView(reverse: true, padding: const EdgeInsets.all(12), children: [
          for (final m in (th['messages'] as List).reversed)
            Align(
              alignment: m['mine'] == true ? AlignmentDirectional.centerEnd : AlignmentDirectional.centerStart,
              child: Container(
                margin: const EdgeInsets.only(bottom: 6),
                padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 8),
                constraints: const BoxConstraints(maxWidth: 300),
                decoration: BoxDecoration(color: m['mine'] == true ? Brand.navy : Colors.white, borderRadius: BorderRadius.circular(14), border: Border.all(color: const Color(0x14000000))),
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(m['body'] as String, style: TextStyle(color: m['mine'] == true ? Colors.white : Brand.navy)),
                  Text(when(m['created_at'] as String), style: TextStyle(fontSize: 10, color: m['mine'] == true ? Colors.white70 : Colors.black54)),
                ]),
              ),
            ),
        ])),
        if (th['reported'] == true) Padding(padding: const EdgeInsets.all(8), child: Muted(tr('This conversation was reported. Our team will look at it.')))
        else if (th['blocked'] == true) Padding(padding: const EdgeInsets.all(8), child: Muted(tr(th['blocked_by_me'] == true ? 'You closed this conversation.' : 'This conversation is closed.'))),
        if (th['can_send'] == true) SafeArea(top: false, child: Padding(padding: const EdgeInsets.fromLTRB(12, 0, 12, 8), child: Column(children: [
          Row(children: [
            Expanded(child: TextField(key: const Key('message-field'), controller: _text, maxLength: 1000, minLines: 1, maxLines: 4,
                decoration: InputDecoration(hintText: tr('Write a message…'), counterText: ''))),
            IconButton(key: const Key('send-message'), tooltip: tr('Send'), icon: const Icon(Icons.send, color: Brand.orange), onPressed: _busy ? null : () async {
              if (_text.text.trim().isEmpty) return;
              final body = _text.text;
              await _do(() => api.post('/messages/${widget.id}', {'body': body}));
              if (mounted && (_th?['messages'] as List?)?.isNotEmpty == true) _text.clear();
            }),
          ]),
          Muted(tr("Links, phone numbers and email addresses can't be sent. Never pay a tutor outside Lisan."), size: 11),
        ]))),
      ]),
    );
  }
}

/// "Message" on a tutor's page: write the first message (adults and parents; children ask a parent).
class AskTutorButton extends StatelessWidget {
  const AskTutorButton({super.key, required this.tutorId, required this.name});
  final String tutorId;
  final String name;
  @override
  Widget build(BuildContext context) {
    final s = context.read<Session>();
    if (s.user == null || s.user?['is_minor'] == true) return const SizedBox.shrink();
    return OutlinedButton.icon(
      key: const Key('ask-tutor'),
      icon: const Icon(Icons.chat_bubble_outline),
      label: Text(tr('Message')),
      onPressed: () async {
        final text = TextEditingController();
        final ok = await showDialog<bool>(context: context, builder: (ctx) => AlertDialog(
          title: Text(tr('Ask {name} a question', {'name': name})),
          content: Column(mainAxisSize: MainAxisSize.min, children: [
            TextField(key: const Key('ask-field'), controller: text, maxLength: 1000, maxLines: 4, decoration: InputDecoration(hintText: tr('e.g. Do you teach Grade 9 algebra? Which times suit you?'))),
            Muted(tr("Keep it on Lisan: links, phone numbers and email addresses can't be sent. Book and pay only through Lisan."), size: 11),
          ]),
          actions: [TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(tr('Cancel'))), FilledButton(onPressed: () => Navigator.pop(ctx, true), child: Text(tr('Send')))],
        ));
        if (ok != true || text.text.trim().isEmpty || !context.mounted) return;
        try {
          final th = await s.api.post('/tutors/$tutorId/messages', {'body': text.text.trim()}) as Map<String, dynamic>;
          if (context.mounted) await Navigator.push(context, MaterialPageRoute(builder: (_) => ConversationScreen(id: th['id'] as String, first: th)));
        } catch (e) {
          if (context.mounted) toast(context, errorText(e), error: true);
        }
      },
    );
  }
}

// --- Calendar link ----------------------------------------------------------------------------------
class CalendarLinkCard extends StatefulWidget {
  const CalendarLinkCard({super.key});
  @override
  State<CalendarLinkCard> createState() => _CalendarLinkCardState();
}

class _CalendarLinkCardState extends State<CalendarLinkCard> {
  Map<String, dynamic>? _made;
  bool _busy = false;

  Future<void> _make() async {
    setState(() => _busy = true);
    try {
      final f = await context.read<Session>().api.post('/calendar/feed') as Map<String, dynamic>;
      setState(() => _made = f);
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    }
    if (mounted) setState(() => _busy = false);
  }

  @override
  Widget build(BuildContext context) => Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [const Icon(Icons.event_available, color: Brand.orange), const SizedBox(width: 6), Expanded(child: H(tr('Add lessons to your calendar'), size: 15))]),
        const SizedBox(height: 4),
        Muted(tr('Your confirmed lessons appear in Google, Apple or Outlook calendar and update by themselves every few hours. Anyone with the link can see your lesson times, so keep it private.'), size: 12),
        const SizedBox(height: 8),
        if (_made == null)
          OutlinedButton(key: const Key('calendar-link'), onPressed: _busy ? null : _make, child: Text(tr('Get my calendar link')))
        else
          Wrap(spacing: 6, runSpacing: 6, children: [
            FilledButton(onPressed: () => launchUrl(Uri.parse(_made!['google_url'] as String), mode: LaunchMode.externalApplication), child: Text(tr('Add to Google Calendar'))),
            OutlinedButton(onPressed: () => launchUrl(Uri.parse(_made!['webcal_url'] as String), mode: LaunchMode.externalApplication), child: Text(tr('Add to Apple or phone calendar'))),
            TextButton.icon(icon: const Icon(Icons.copy, size: 16), label: Text(tr('Copy link (Outlook and others)')), onPressed: () async {
              await Clipboard.setData(ClipboardData(text: _made!['url'] as String));
              if (context.mounted) toast(context, 'Copied');
            }),
          ]),
      ]));
}
