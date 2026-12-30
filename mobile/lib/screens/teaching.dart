import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../i18n.dart';
import '../session.dart';
import '../ui.dart';
import 'lesson_report.dart';
import 'tutor_more.dart';
import 'tutor_ratings.dart';
import 'groups_messages.dart';
import 'homework_plan.dart';
import 'lesson_extras.dart';
import 'tutors.dart';
import 'reviews_reports.dart';

/// For verified tutors (tutor:teach): lesson requests and lessons, and earnings with payout requests.
/// The payout account (bank details) is set on the website, where the password is asked again.
class TeachingScreen extends StatelessWidget {
  const TeachingScreen({super.key});
  @override
  Widget build(BuildContext context) => DefaultTabController(
        length: 6,
        child: Scaffold(
          appBar: AppBar(title: Text(tr('Teaching')), actions: [
            MessagesIcon(onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const MessagesScreen()))),
          ],
              bottom: TabBar(isScrollable: true, labelColor: Brand.navy, indicatorColor: Brand.orange,
                  tabs: [Tab(text: tr('Lessons')), Tab(text: tr('Group lessons')), Tab(text: tr('Earnings')), Tab(text: tr('Ratings')), Tab(text: tr('Time off')), Tab(text: tr('Monthly reports'))])),
          body: const TabBarView(children: [TeachingLessons(), MyGroupsView(), EarningsView(), TutorRatingsView(), TimeOffView(), TutorMonthlyReportsView()]),
        ),
      );
}

String _money(num cents) => birr(cents / 100);

bool _ended(Map<String, dynamic> b) => !DateTime.parse(b['end_at'] as String).isAfter(DateTime.now());

class TeachingLessons extends StatelessWidget {
  const TeachingLessons({super.key});
  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Loader<List<dynamic>>(
      load: () async => (await api.get('/bookings') as List<dynamic>).where((b) => b['role'] == 'tutor').toList(),
      builder: (context, list, reload) {
        final all = list.cast<Map<String, dynamic>>();
        int byStart(Map<String, dynamic> a, Map<String, dynamic> b) => (a['start_at'] as String).compareTo(b['start_at'] as String);
        final requests = all.where((b) => b['status'] == 'requested').toList()..sort(byStart);
        final upcoming = all.where((b) => b['status'] == 'accepted').toList()..sort(byStart);
        final past = all.where((b) => !['requested', 'accepted'].contains(b['status'])).toList()..sort((a, b) => byStart(b, a));
        Widget section(String title, List<Map<String, dynamic>> items) => items.isEmpty
            ? const SizedBox.shrink()
            : Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Padding(padding: const EdgeInsets.only(top: 8, bottom: 6), child: H(title, size: 16)),
                for (final b in items)
                  Padding(padding: const EdgeInsets.only(bottom: 10),
                      child: BookingCard(b: b, onChanged: reload, extra: TutorLessonActions(key: ValueKey('act-${b['id']}'), b: b, onChanged: reload))),
              ]);
        return RefreshIndicator(
          onRefresh: () async => reload(),
          child: all.isEmpty
              ? ListView(children: const [Empty('No requests yet', 'Requests from students appear here.', icon: Icons.event_outlined)])
              : ListView(padding: const EdgeInsets.all(16), children: [
                  section(tr('New requests'), requests),
                  section(tr('Upcoming lessons'), upcoming),
                  section(tr('Past lessons'), past),
                ]),
        );
      },
    );
  }
}

Future<String?> _askReason(BuildContext context, String question, {bool required = false}) {
  final ctrl = TextEditingController();
  return showDialog<String>(context: context, builder: (ctx) => StatefulBuilder(builder: (ctx, setState) => AlertDialog(
        content: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(question),
          const SizedBox(height: 8),
          TextField(controller: ctrl, maxLength: 500, maxLines: 3, onChanged: (_) => setState(() {}), decoration: const InputDecoration(border: OutlineInputBorder())),
        ]),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx), child: Text(tr('Back'))),
          FilledButton(onPressed: required && ctrl.text.trim().isEmpty ? null : () => Navigator.pop(ctx, ctrl.text.trim()), child: Text(tr('Send'))),
        ],
      )));
}

/// Accept / decline a request; meeting link and cancel for a confirmed lesson; mark as completed after it ends.
class TutorLessonActions extends StatefulWidget {
  const TutorLessonActions({super.key, required this.b, required this.onChanged});
  final Map<String, dynamic> b;
  final VoidCallback onChanged;
  @override
  State<TutorLessonActions> createState() => _TutorLessonActionsState();
}

class _TutorLessonActionsState extends State<TutorLessonActions> {
  late final _link = TextEditingController(text: widget.b['meeting_url'] as String? ?? '');
  bool _busy = false;

  Map<String, dynamic> get b => widget.b;

  Future<void> _do(Future<dynamic> Function() call, String done) async {
    setState(() => _busy = true);
    try {
      await call();
      if (mounted) toast(context, done);
      widget.onChanged();
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    }
    if (mounted) setState(() => _busy = false);
  }

  /// Series answers come back with their own message (for example how many lessons clashed).
  Future<void> _doSeries(Future<dynamic> Function() call) async {
    setState(() => _busy = true);
    try {
      final out = await call();
      if (mounted) toast(context, out['message'] as String);
      widget.onChanged();
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    }
    if (mounted) setState(() => _busy = false);
  }

  @override
  void dispose() {
    _link.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    final id = b['id'];
    final status = b['status'];
    if (status == 'requested') {
      final waiting = b['series_waiting'] as int? ?? 0;
      final one = Padding(padding: const EdgeInsets.only(top: 10), child: Row(children: [
        Expanded(child: FilledButton.icon(icon: const Icon(Icons.check), label: Text(tr('Accept')),
            onPressed: _busy ? null : () => _do(() => api.post('/bookings/$id/accept'), b['calls_available'] == true ? 'Accepted.' : 'Accepted. Add a meeting link so the student can join.'))),
        const SizedBox(width: 8),
        Expanded(child: OutlinedButton(onPressed: _busy ? null : () async {
          final reason = await _askReason(context, tr('Reason for declining (shown to the student)'));
          if (reason != null) await _do(() => api.post('/bookings/$id/decline', {'reason': reason}), 'Declined.');
        }, child: Text(tr('Decline')))),
      ]));
      if (waiting < 2) return one;
      return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        const SizedBox(height: 10),
        FilledButton.icon(icon: const Icon(Icons.done_all), label: Text(tr('Accept all {n} weekly lessons', {'n': waiting})),
            onPressed: _busy ? null : () => _doSeries(() => api.post('/bookings/$id/accept-series'))),
        OutlinedButton(onPressed: _busy ? null : () async {
          final reason = await _askReason(context, tr('Reason for declining (shown to the student)'));
          if (reason != null) await _doSeries(() => api.post('/bookings/$id/decline-series', {'reason': reason}));
        }, child: Text(tr('Decline all'))),
        Padding(padding: const EdgeInsets.only(top: 6), child: Muted(tr('Or answer just this lesson:'), size: 12)),
        one,
      ]);
    }
    final report = b['can_report'] == true
        ? OutlinedButton.icon(icon: const Icon(Icons.edit_note), label: Text(b['report'] == null ? tr('Write a lesson report') : tr('Change the report')),
            onPressed: () async { if (await writeLessonReport(context, b)) { if (context.mounted) toast(context, 'Report saved.'); widget.onChanged(); } })
        : null;
    if (status == 'completed') return report == null ? const SizedBox.shrink() : Padding(padding: const EdgeInsets.only(top: 10), child: report);
    if (status != 'accepted') return const SizedBox.shrink();
    if (_ended(b)) {
      return Padding(padding: const EdgeInsets.only(top: 10), child: Wrap(spacing: 8, runSpacing: 8, children: [
        FilledButton.icon(icon: const Icon(Icons.task_alt), label: Text(tr('Mark as completed')),
            onPressed: _busy ? null : () => _do(() => api.post('/bookings/$id/complete'), 'Marked as completed.')),
        ?report,
      ]));
    }
    final waitingPay = b['payment_status'] == 'awaiting_payment';
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      if (waitingPay)
        Padding(padding: const EdgeInsets.only(top: 8), child: Muted(b['student_is_minor'] == true
            ? tr('Waiting for the student’s parent to pay. The meeting link is shared after payment.')
            : tr('Waiting for the student to pay. The meeting link is shared after payment.'), size: 12)),
      const SizedBox(height: 10),
      TextField(
        controller: _link,
        keyboardType: TextInputType.url,
        decoration: InputDecoration(
          labelText: b['calls_available'] == true ? tr('Meeting link (optional: video lessons work without one)') : tr('Meeting link'),
          hintText: tr('https://meet.jit.si/… or Google Meet / Zoom link'),
          border: const OutlineInputBorder(), isDense: true,
        ),
      ),
      const SizedBox(height: 6),
      Wrap(spacing: 8, children: [
        OutlinedButton(onPressed: _busy ? null : () => _do(() => api.patch('/bookings/$id/meeting', {'meeting_url': _link.text.trim()}), 'Meeting link saved.'),
            child: Text(tr('Save link'))),
        TextButton(onPressed: _busy ? null : () async {
          final reason = await _askReason(context, tr('Cancel this confirmed lesson? Tell the student why.'), required: true);
          if (reason != null) await _do(() => api.post('/bookings/$id/decline', {'reason': reason}), 'Lesson cancelled.');
        }, child: Text(tr('Cancel lesson'), style: const TextStyle(color: Brand.error))),
      ]),
    ]);
  }
}

class EarningsView extends StatefulWidget {
  const EarningsView({super.key});
  @override
  State<EarningsView> createState() => _EarningsViewState();
}

class _EarningsViewState extends State<EarningsView> {
  final _amount = TextEditingController();
  bool _busy = false;

  @override
  void dispose() {
    _amount.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Loader<Map<String, dynamic>>(
      load: () async => await api.get('/payments/earnings') as Map<String, dynamic>,
      builder: (context, e, reload) {
        final fee = e['platform_fee_percent'] as num;
        final available = e['available_cents'] as num, minC = e['min_payout_cents'] as num, requested = e['requested_cents'] as num;
        final acc = e['account'] as Map<String, dynamic>?;
        if (_amount.text.isEmpty && available > 0) _amount.text = (available / 100).toStringAsFixed(2);
        Widget figure(String label, num cents, Color color) => Expanded(child: Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(_money(cents), style: TextStyle(fontSize: 17, fontWeight: FontWeight.w900, color: color)),
              Muted(tr(label), size: 12),
            ])));
        final lines = (e['lines'] as List).cast<Map<String, dynamic>>();
        final payouts = (e['payouts'] as List).cast<Map<String, dynamic>>();
        return RefreshIndicator(
          onRefresh: () async => reload(),
          child: ListView(padding: const EdgeInsets.all(16), children: [
            Muted(tr('You earn {you}% of each paid lesson. Lisan keeps {fee}% for the platform and payment costs.', {'you': 100 - fee, 'fee': fee})),
            const SizedBox(height: 10),
            Row(children: [figure('Available', available, Brand.green), const SizedBox(width: 8), figure('After lessons finish', e['pending_cents'] as num, Brand.navy)]),
            const SizedBox(height: 8),
            Row(children: [figure('Payout requested', requested, Brand.orangeDark), const SizedBox(width: 8), figure('Paid to you', e['paid_out_cents'] as num, Brand.navy)]),
            const SizedBox(height: 14),
            H(tr('Payout account'), size: 16),
            const SizedBox(height: 6),
            if (acc == null)
              Muted(tr('Add your payout account on the website, under Lessons and then Earnings. For your safety it asks for your password again.'))
            else ...[
              Text('${acc['method'] == 'telebirr' ? tr('Telebirr') : (acc['bank_name'] as String)} · ${acc['account_name']} · ${tr('ending in {n}', {'n': acc['account_last4']})}'),
              const SizedBox(height: 10),
              Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                SizedBox(width: 140, child: TextField(controller: _amount, keyboardType: const TextInputType.numberWithOptions(decimal: true),
                    decoration: InputDecoration(labelText: tr('Amount (Birr)'), border: const OutlineInputBorder(), isDense: true))),
                const SizedBox(width: 8),
                FilledButton(
                  onPressed: _busy || available < minC || requested > 0 ? null : () async {
                    final value = double.tryParse(_amount.text.replaceAll(',', '').trim());
                    if (value == null || value <= 0) return toast(context, 'Please enter an amount.', error: true);
                    setState(() => _busy = true);
                    try {
                      await api.post('/payments/payouts', {'amount_cents': (value * 100).round()});
                      if (context.mounted) toast(context, 'Payout requested. Our finance team usually sends it within 3 working days.');
                      _amount.clear();
                      reload();
                    } catch (err) {
                      if (context.mounted) toast(context, errorText(err), error: true);
                    }
                    if (mounted) setState(() => _busy = false);
                  },
                  child: Text(tr('Request payout')),
                ),
              ]),
              const SizedBox(height: 6),
              Muted(requested > 0 ? tr('You have a payout request waiting.')
                  : tr('Smallest payout: {amount}. Money becomes available after a lesson is marked completed.', {'amount': _money(minC)}), size: 12),
            ],
            const SizedBox(height: 16),
            EarningsByMonth(money: _money),
            const SizedBox(height: 16),
            H(tr('Paid lessons'), size: 16),
            const SizedBox(height: 6),
            if (lines.isEmpty) Muted(tr('When a student pays for a lesson it appears here.'))
            else for (final l in lines)
              ListTile(contentPadding: EdgeInsets.zero, dense: true,
                  title: Text('${tr(l['subject'] as String)} · ${when(l['start_at'] as String)}'),
                  subtitle: Text('${tr('Paid')} ${_money(l['amount_cents'] as num)} · ${tr('Lisan {n}%', {'n': fee})} ${_money(l['platform_fee_cents'] as num)}'),
                  trailing: Text(_money(l['tutor_amount_cents'] as num), style: const TextStyle(fontWeight: FontWeight.w900, color: Brand.green))),
            if (payouts.isNotEmpty) ...[
              const SizedBox(height: 16),
              H(tr('Payouts'), size: 16),
              for (final p in payouts)
                ListTile(contentPadding: EdgeInsets.zero, dense: true,
                    title: Text(_money(p['amount_cents'] as num)),
                    subtitle: Text(when(p['created_at'] as String)),
                    trailing: Pill({'requested': tr('Waiting'), 'paid': tr('Paid'), 'rejected': tr('Not sent')}[p['status']] ?? p['status'] as String,
                        color: p['status'] == 'paid' ? Brand.green : p['status'] == 'rejected' ? Brand.error : Brand.orangeDark)),
            ],
          ]),
        );
      },
    );
  }
}
