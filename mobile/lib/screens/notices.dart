import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../i18n.dart';
import '../push.dart';
import '../session.dart';
import '../ui.dart';

/// Texts the server sends for notices (backend app/services/notices.py), so they are translated.
const i18nServerTexts = [
  'Please approve a tutor lesson',
  '{name} asked for a {subject} lesson on {when}. Open Family to approve or decline it.',
  'New lesson request',
  'You have a new {subject} lesson request for {when}. Open Lessons to accept or decline it.',
  "You have a new {subject} lesson request for {when}, approved by the student's guardian.",
  'Your lesson was accepted',
  'Your {subject} lesson on {when} was accepted.',
  'Your {subject} lesson on {when} was accepted. Please pay in Lessons to confirm it.',
  "A tutor accepted your child's lesson",
  'Lesson report',
  '{tutor} wrote a report on your {subject} lesson on {when}.',
  "{tutor} wrote a report on your child's {subject} lesson on {when}.",
  'The {subject} lesson on {when} was accepted.',
  'The {subject} lesson on {when} was accepted. Please pay in Family to confirm it.',
  'Lesson update',
  'Your {subject} lesson request for {when} was declined by the tutor.',
  'Your {subject} lesson on {when} was cancelled by the tutor.',
  'A lesson was cancelled',
  'The {subject} lesson on {when} was cancelled by the student.',
  'Lesson cancelled',
  'Your {subject} lesson on {when} was cancelled because the tutor is no longer available.',
  'Your tutor application',
  'Your tutor profile is approved and now visible to students.',
  'Your tutor application needs changes.',
  'Your tutor profile was suspended.',
  'Membership active',
  'Thank you! The {plan} plan is active until {date}. We received {amount}.',
  'A lesson was paid',
  'The {subject} lesson on {when} is paid. Please add the meeting link in Lessons.',
  'Payment received',
  'We received {amount} for the {subject} lesson on {when}. Thank you!',
  'Refund sent',
  'We refunded {amount} for a cancelled lesson. Reference: {reference}.',
  'Your payout account changed',
  "Your payout account was set to {method} ending in {last4}. If this wasn't you, contact Lisan support now.",
  'Payout sent',
  'We sent {amount} to your {method} account ending in {last4}. Reference: {reference}.',
  'Payout not sent',
  'Your payout request of {amount} was not sent. The money is back in your available balance.',
  'Please allow a class',
  '{name} wants to join the class “{class_name}” by {teacher}. Open Family to allow or decline it.',
  'You joined a class',
  'You are now in the class “{class_name}” by {teacher}.',
  'Class not allowed',
  'Your guardian did not allow the class “{class_name}”.',
  'New homework',
  '{teacher} set “{title}” in {class_name}. Please finish it by {when}.',
  '{teacher} set “{title}” in {class_name}.',
  'Thank you for your Siltigna',
  'A reviewer accepted your Siltigna “{siltigna}”. Students will see it after the final check.',
  'About your Siltigna suggestion',
  'A reviewer did not use your Siltigna “{siltigna}” this time.',
  'Time to learn',
  'A few minutes today keeps your {streak}-day streak going.',
  'A few minutes of learning today starts a new streak.',
  'Please approve weekly tutor lessons',
  '{name} asked for {n} weekly {subject} lessons, starting {when}. Open Family to approve or decline them.',
  'New weekly lesson request',
  'You have a new request for {n} weekly {subject} lessons, starting {when}. Open Lessons to accept or decline them.',
  "You have a new request for {n} weekly {subject} lessons, starting {when}, approved by the student's guardian.",
  'New rating',
  'You got {rating} out of 5 for the {subject} lesson on {when}.',
  'Your weekly lessons were accepted',
  '{n} weekly {subject} lessons, starting {when}, were accepted.',
  '{n} weekly {subject} lessons, starting {when}, were accepted. Pay for each lesson in Lessons to confirm it.',
  "A tutor accepted your child's weekly lessons",
  '{n} weekly {subject} lessons, starting {when}, were accepted. Pay for each lesson in Family to confirm it.',
  'Your request for {n} weekly {subject} lessons, starting {when}, was declined by the tutor.',
  'Your lesson starts soon',
  'Your {subject} lesson with {tutor} starts at {when}.',
  "Your child's lesson starts soon",
  "{name}'s {subject} lesson with {tutor} starts at {when}.",
  'Your {subject} lesson with {student} starts at {when}.',
  'The tutor answered your rating',
  '{tutor} answered your rating of the {subject} lesson on {when}.',
  "{tutor} answered your rating of your child's {subject} lesson on {when}.",
  'Package paid',
  "We received {amount} for {n} {subject} lessons with {tutor}. Book them from the tutor's page.",
  'A package was bought',
  '{name} bought {n} {subject} lessons with you. Their bookings from it need no payment.',
  'New free times',
  '{tutor} added new free times. Book a lesson before they are taken.',
  'Your intro video is live',
  'Our team approved your intro video. It now shows on your page.',
  'About your intro video',
  'Our team could not approve your intro video. See the note and upload a new one.',
  'Please approve a group lesson',
  '{name} wants to join the group lesson “{title}” on {when}. Open Family to approve or decline it.',
  'A student joined your group lesson',
  '{name} joined your group lesson “{title}” on {when}. {taken} of {seats} seats are taken.',
  'Please pay for a group lesson',
  '{name} has a seat in the group lesson “{title}” on {when}. Please pay in Family to keep the seat.',
  'Group lesson cancelled',
  'The group lesson “{title}” on {when} was cancelled by the tutor. If you paid, you get a full refund.',
  "Your child's group lesson “{title}” on {when} was cancelled by the tutor. If you paid, you get a full refund.",
  'New message',
  '{name} sent you a message. Answer it in Messages.',
  '{tutor} answered your message.',
  'Your group lesson starts soon',
  'Your group lesson “{title}” starts at {when}.',
  'A thank-you gift',
  'Thanks for your first lesson! Your code {code} takes {n}% off a lesson or package until {date}.',
  'Your friend joined',
  '{name} had their first lesson. Thank you for inviting them! Your code {code} takes {n}% off a lesson or package until {date}.',
  'New lesson file',
  '{tutor} shared a file for your {subject} lesson on {when}.',
  "{tutor} shared a file for your child's {subject} lesson on {when}.",
  'New homework',
  '{tutor} set homework for your {subject} lesson: “{title}”. Hand it in by {when}.',
  "{tutor} set homework for {name}'s {subject} lesson: “{title}”. It's due {when}.",
  'Homework handed in',
  '{student} handed in “{title}”. Open Lessons to mark it.',
  'Homework marked',
  '{tutor} marked your homework “{title}”.',
  "{tutor} marked {name}'s homework “{title}”.",
  'Request to move a lesson',
  '{who} asked to move the {subject} lesson to {when}. Open Lessons to accept or decline.',
  "{who} asked to move {name}'s {subject} lesson to {when}. Open Family to accept or decline.",
  'Lesson moved',
  'The {subject} lesson is now on {when}.',
  "{name}'s {subject} lesson is now on {when}.",
  'Lesson time not changed',
  'The request to move the {subject} lesson to {when} was declined. The lesson keeps its time.',
  "The request to move {name}'s {subject} lesson to {when} was declined. The lesson keeps its time.",
  'A lesson was marked as missed',
  "{student} said you didn't come to the {subject} lesson on {when}. The money goes back to the student. If this is wrong, contact support.",
  'Your study plan for today',
  '{n} practice tasks are waiting. {days} days until {exam}.',
  'The tutor says they came',
  '{tutor} says they came to the {subject} lesson on {when}. Our team checks the video-room records before the refund goes ahead.',
  "{tutor} says they came to {name}'s {subject} lesson on {when}. Our team checks the video-room records before the refund goes ahead.",
  'Missed lesson: refund confirmed',
  'We checked the {subject} lesson on {when}: the student gets the refund.',
  'We checked the {subject} lesson on {when}: your refund goes ahead.',
  "We checked {name}'s {subject} lesson on {when}: your refund goes ahead.",
  'Missed lesson: you are paid',
  'We checked the {subject} lesson on {when}: it counts as taught and you are paid for it.',
  'Missed lesson: no refund',
  "We checked the {subject} lesson on {when}: the tutor was there, so the lesson counts as taught and isn't refunded.",
  "We checked {name}'s {subject} lesson on {when}: the tutor was there, so the lesson counts as taught and isn't refunded.",
  'Your gift is ready',
  'Your {amount} Birr gift for {name} is paid. The gift code is {code}: send it to them, or we emailed it if you gave their email.',
  'A seat opened for you',
  "A seat in “{title}” on {when} opened and it's yours. Pay in Lessons before the lesson to keep it.",
  "A seat in “{title}” on {when} opened and it's yours. See it in Lessons.",
  'A seat opened for your child',
  'A seat in “{title}” on {when} opened for {name}. Pay in Family before the lesson to keep it.',
  'Homework due soon',
  '“{title}” from {tutor} is due {when}. Hand it in in Lessons.',
  "{name}'s homework “{title}” from {tutor} is due {when} and isn't handed in yet.",
  'Monthly report from your tutor',
  '{tutor} wrote your progress report for {month}. Open Lessons to read it.',
  'Monthly report from the tutor',
  "{tutor} wrote {name}'s progress report for {month}. Open Family to read it.",
  'Time for monthly reports',
  'Write the progress report for {n} student(s) you taught in {month}. They read it in Lisan.',
  'Weekly goal reached!',
  'You reached your learning goal for this week. Well done!',
  'Your weekly goal',
  'You’re at {progress} of {target} this week. A little each day gets you there.',
  "New class note",
  "{teacher} posted a note in “{class_name}”.",
  "{teacher} posted a note in {name}’s class “{class_name}”.",
  "Quiz duel",
  "{name} challenged you to a quiz duel in “{class_name}”. You have 48 hours to play.",
  "Quiz duel finished",
  "Your quiz duel with {name} in “{class_name}” is finished. Open Classes to see who won.",
];

/// Fill a translated notice text; lesson times show in the phone's time zone and language.
String noticeText(String text, Map params) {
  final vars = <String, Object?>{...params.map((k, v) => MapEntry('$k', v))};
  final w = params['when'];
  if (w is String) {
    try {
      vars['when'] = when(w);
    } catch (_) {}
  }
  return tr(text, vars);
}

IconData _icon(String kind) => switch (kind) {
      'lesson' => Icons.menu_book,
      'payment' => Icons.payments_outlined,
      'account' => Icons.verified_user_outlined,
      'reminder' => Icons.local_fire_department,
      'message' => Icons.chat_bubble_outline,
      'homework' => Icons.assignment_turned_in_outlined,
      _ => Icons.notifications_none,
    };

/// Bell on Home with the number of new notices.
class NoticeBell extends StatefulWidget {
  const NoticeBell({super.key});
  @override
  State<NoticeBell> createState() => _NoticeBellState();
}

class _NoticeBellState extends State<NoticeBell> {
  int _unread = 0;

  @override
  void initState() {
    super.initState();
    _check();
    Push.instance.arrived.addListener(_check);
  }

  @override
  void dispose() {
    Push.instance.arrived.removeListener(_check);
    super.dispose();
  }

  Future<void> _check() async {
    try {
      final r = await context.read<Session>().api.get('/notices?limit=1');
      if (mounted) setState(() => _unread = (r['unread'] as num?)?.toInt() ?? 0);
    } catch (_) {}
  }

  @override
  Widget build(BuildContext context) {
    final label = _unread > 0 ? tr('Notices, {count} new', {'count': _unread}) : tr('Notices');
    return IconButton(
      key: const Key('notice-bell'),
      tooltip: label,
      icon: Badge(isLabelVisible: _unread > 0, label: Text(_unread > 9 ? '9+' : '$_unread'), child: const Icon(Icons.notifications_none)),
      onPressed: () async {
        await Navigator.push(context, MaterialPageRoute(builder: (_) => const NoticesScreen()));
        _check();
      },
    );
  }
}

class NoticesScreen extends StatefulWidget {
  const NoticesScreen({super.key});
  @override
  State<NoticesScreen> createState() => _NoticesScreenState();
}

class _NoticesScreenState extends State<NoticesScreen> {
  @override
  Widget build(BuildContext context) {
    final s = context.read<Session>();
    return Scaffold(
      appBar: AppBar(title: Text(tr('Notices'))),
      body: Loader<dynamic>(
        load: () async {
          final r = await s.api.get('/notices');
          if (((r['unread'] as num?) ?? 0) > 0) {
            try {
              await s.api.post('/notices/read');
            } catch (_) {}
          }
          return r;
        },
        builder: (context, r, reload) {
          final items = (r['items'] as List).cast<Map>();
          if (items.isEmpty) return const Empty('No notices yet', 'Lesson updates, payments and study reminders show here.', icon: Icons.notifications_none);
          return RefreshIndicator(
            onRefresh: () async => reload(),
            child: ListView(padding: const EdgeInsets.all(16), children: [
              const Muted('Lesson updates, payments and study reminders. Important ones are emailed too.', size: 13),
              const SizedBox(height: 12),
              for (final n in items)
                Padding(
                  padding: const EdgeInsets.only(bottom: 10),
                  child: Box(
                    child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      CircleAvatar(backgroundColor: const Color(0xFFFFF4E5), child: Icon(_icon(n['kind'] as String), color: const Color(0xFFC2410C))),
                      const SizedBox(width: 12),
                      Expanded(
                        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                          Row(children: [
                            Expanded(child: H(noticeText(n['title'] as String, n['params'] as Map), size: 15)),
                            if (n['read'] != true) const Pill('New', color: Colors.white, bg: Color(0xFFC2410C)),
                          ]),
                          const SizedBox(height: 4),
                          Text(noticeText(n['body'] as String, n['params'] as Map)),
                          if (n['note'] != null) ...[
                            const SizedBox(height: 6),
                            Text('${tr('Message:')} ${n['note']}', style: const TextStyle(fontStyle: FontStyle.italic)),
                          ],
                          const SizedBox(height: 6),
                          Muted(when(n['created_at'] as String), size: 12),
                        ]),
                      ),
                    ]),
                  ),
                ),
            ]),
          );
        },
      ),
    );
  }
}

/// Daily study reminder settings (Profile).
class StudyReminderScreen extends StatefulWidget {
  const StudyReminderScreen({super.key});
  @override
  State<StudyReminderScreen> createState() => _StudyReminderScreenState();
}

class _StudyReminderScreenState extends State<StudyReminderScreen> {
  bool _busy = false;

  Future<void> _save(Map<String, Object> body) async {
    final s = context.read<Session>();
    setState(() => _busy = true);
    try {
      await s.api.patch('/me/profile', body);
      await s.refresh();
    } catch (_) {
      if (mounted) toast(context, 'Could not save. Please try again.', error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  String _hour(int h) {
    final d = DateTime(2026, 1, 1, h);
    final t = TimeOfDay.fromDateTime(d);
    return MaterialLocalizations.of(context).formatTimeOfDay(t);
  }

  @override
  Widget build(BuildContext context) {
    final s = context.watch<Session>();
    final p = (s.user?['profile'] as Map?) ?? const {};
    final on = p['study_reminder'] == true;
    final hour = (p['study_reminder_hour'] as num?)?.toInt() ?? 18;
    return Scaffold(
      appBar: AppBar(title: Text(tr('Daily study reminder'))),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        const Muted('On days you have not learned yet, we remind you once at the time you choose.'),
        const SizedBox(height: 12),
        Box(
          padding: EdgeInsets.zero,
          child: Column(children: [
            SwitchListTile(
              key: const Key('reminder-switch'),
              value: on,
              onChanged: _busy ? null : (v) => _save({'study_reminder': v}),
              title: Text(tr('Daily study reminder'), style: const TextStyle(fontWeight: FontWeight.w800)),
            ),
            if (on) ...[
              ListTile(
                title: Text(tr('Remind me at')),
                subtitle: Text(tr('Your time zone: {zone}', {'zone': p['time_zone'] ?? 'UTC'})),
                trailing: DropdownButton<int>(
                  key: const Key('reminder-hour'),
                  value: hour,
                  onChanged: _busy ? null : (v) => v == null ? null : _save({'study_reminder_hour': v}),
                  items: [for (var h = 0; h < 24; h++) DropdownMenuItem(value: h, child: Text(_hour(h)))],
                ),
              ),
              CheckboxListTile(
                key: const Key('reminder-email'),
                value: p['study_reminder_email'] == true,
                onChanged: _busy || s.user?['email_verified'] != true ? null : (v) => _save({'study_reminder_email': v == true}),
                title: Text(tr('Also send it by email')),
              ),
            ],
          ]),
        ),
        const SizedBox(height: 12),
        const Muted('Reminders show in Notices, on this phone if phone notifications are on, and by email if you choose.', size: 13),
      ]),
    );
  }
}

/// Phone notifications on or off for this phone (see push.dart).
class PhoneNoticesScreen extends StatefulWidget {
  const PhoneNoticesScreen({super.key});
  @override
  State<PhoneNoticesScreen> createState() => _PhoneNoticesScreenState();
}

class _PhoneNoticesScreenState extends State<PhoneNoticesScreen> {
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    Push.instance.checkServer();
  }

  Future<void> _set(bool v) async {
    final push = Push.instance;
    setState(() => _busy = true);
    try {
      if (!v) {
        await push.disable();
        if (mounted) toast(context, 'Phone notifications are off.');
        return;
      }
      final problem = await push.enable();
      if (!mounted) return;
      switch (problem) {
        case null:
          toast(context, 'Phone notifications are on.');
        case PushProblem.unavailable:
          toast(context, 'Phone notifications are not available yet.', error: true);
        case PushProblem.notAllowed:
          toast(context, 'Your phone did not allow notifications for Lisan. You can allow them in your phone settings.', error: true);
        case PushProblem.failed:
          toast(context, 'Could not save. Please try again.', error: true);
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return ListenableBuilder(
      listenable: Push.instance,
      builder: (context, _) {
        final push = Push.instance;
        final available = push.configured && push.serverAvailable != false;
        return Scaffold(
          appBar: AppBar(title: Text(tr('Phone notifications'))),
          body: ListView(padding: const EdgeInsets.all(16), children: [
            const Muted('Get a notification on this phone when there is a new notice: lessons, homework, payments, class requests and study reminders.'),
            const SizedBox(height: 12),
            Box(
              padding: EdgeInsets.zero,
              child: SwitchListTile(
                key: const Key('push-switch'),
                value: push.on && available,
                onChanged: _busy || !available ? null : _set,
                title: Text(tr('Phone notifications'), style: const TextStyle(fontWeight: FontWeight.w800)),
                subtitle: Text(!available ? tr('Phone notifications are not available yet.') : push.on ? tr('On for this phone') : tr('Off')),
              ),
            ),
            const SizedBox(height: 12),
            const Muted('To keep things private, a notification shows only a short title like “Lesson update”. Open Lisan to read the details.', size: 13),
          ]),
        );
      },
    );
  }
}
