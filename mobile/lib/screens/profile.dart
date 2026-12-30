import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';
import 'package:url_launcher/url_launcher.dart';

import '../i18n.dart';
import '../language.dart';
import '../photo.dart';
import '../session.dart';
import '../ui.dart';
import 'goals_access.dart';
import 'badges_certs.dart';
import 'homework_plan.dart';
import 'lesson_extras.dart';
import 'notices.dart';
import 'family_week.dart';
import 'progress.dart';
import 'teaching.dart';
import 'tutors.dart';
import 'reviews_reports.dart';

/// Public website, used for things the app leaves to the web (plans checkout, teaching, admin).
const String webBaseUrl = String.fromEnvironment('WEB_BASE_URL', defaultValue: 'http://localhost:3000');

class ProfileScreen extends StatelessWidget {
  const ProfileScreen({super.key});
  @override
  Widget build(BuildContext context) {
    final s = context.watch<Session>();
    final u = s.user!;
    Widget link(IconData icon, String text, VoidCallback onTap) => Padding(
        padding: const EdgeInsets.only(bottom: 8),
        child: Box(onTap: onTap, padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 14),
            child: Row(children: [Icon(icon, color: Brand.orange), const SizedBox(width: 12), Expanded(child: Text(text, style: const TextStyle(fontWeight: FontWeight.w800))), const Icon(Icons.chevron_right)])));
    void web(String path) => launchUrl(Uri.parse('$webBaseUrl$path'), mode: LaunchMode.externalApplication);
    return Scaffold(
      appBar: AppBar(title: Text(tr('Profile'))),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        Row(children: [
          InkWell(
            key: const Key('my-photo'),
            customBorder: const CircleBorder(),
            onTap: () async {
              if (await changePhoto(context, uploadPath: '/me/photo', hasPhoto: u['profile']?['photo_url'] != null)) await s.refresh();
            },
            child: Stack(children: [
              PhotoAvatar(name: s.name, photoUrl: u['profile']?['photo_url'] as String?),
              const PositionedDirectional(end: 0, bottom: 0, child: CircleAvatar(radius: 11, backgroundColor: Colors.white, child: Icon(Icons.photo_camera, size: 14, color: Brand.navy))),
            ]),
          ),
          const SizedBox(width: 14),
          Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [H(s.name, size: 20), Muted((u['email'] ?? '@${u['username']}') as String, size: 13)])),
        ]),
        const SizedBox(height: 16),
        const Padding(padding: EdgeInsets.only(bottom: 8), child: LanguageCard()),
        Loader<dynamic>(
          load: () => s.api.get('/membership/me'),
          builder: (context, m, _) => Padding(padding: const EdgeInsets.only(bottom: 8), child: Box(child: Row(children: [
            const Icon(Icons.workspace_premium, color: Brand.orange),
            const SizedBox(width: 12),
            Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              H(tr('{name} plan', {'name': planName(m['me']['plan_name'] as String?)}), size: 16),
              Muted(tr('AI used today: {used} of {limit}', {'used': m['me']['ai_used_today'], 'limit': m['me']['ai_limit_today']}), size: 12),
            ])),
            if (m['can_buy_for_self'] == true || (m['children'] as List).isNotEmpty) TextButton(onPressed: () => web('/pricing'), child: Text(tr('Plans'))),
          ]))),
        ),
        link(Icons.trending_up, tr('My progress report'), () => Navigator.push(context, MaterialPageRoute(builder: (_) => const ProgressScreen()))),
        link(Icons.notifications_active_outlined, tr('Phone notifications'), () => Navigator.push(context, MaterialPageRoute(builder: (_) => const PhoneNoticesScreen()))),
        if (((u['roles'] as List?) ?? const []).contains('student')) link(Icons.alarm, tr('Daily study reminder'), () => Navigator.push(context, MaterialPageRoute(builder: (_) => const StudyReminderScreen()))),
        if (u['is_minor'] != true) link(Icons.card_giftcard, tr('Invite friends'), () => Navigator.push(context, MaterialPageRoute(builder: (_) => const InviteFriendsScreen()))),
        link(Icons.contrast, tr('Easier to see and read'), () => Navigator.push(context, MaterialPageRoute(builder: (_) => const EasyReadingScreen()))),
        link(Icons.data_saver_on_outlined, tr('Data saver'), () => Navigator.push(context, MaterialPageRoute(builder: (_) => const DataSaverScreen()))),
        link(Icons.workspace_premium, tr('Certificates'), () => Navigator.push(context, MaterialPageRoute(builder: (_) => const CertificatesScreen()))),
        if (u['is_minor'] != true) link(Icons.redeem, tr('Gifts'), () => Navigator.push(context, MaterialPageRoute(builder: (_) => const GiftsScreen()))),
        link(Icons.notifications_none, tr('Notices'), () => Navigator.push(context, MaterialPageRoute(builder: (_) => const NoticesScreen()))),
        if (s.can('bookings:create')) link(Icons.event, tr('My lessons'), () => Navigator.push(context, MaterialPageRoute(builder: (_) => const LessonsScreen()))),
        if (s.can('family:manage')) link(Icons.family_restroom, tr('Family'), () => Navigator.push(context, MaterialPageRoute(builder: (_) => const FamilyScreen()))),
        if (s.can('tutor:teach')) link(Icons.co_present, tr('Teaching'), () => Navigator.push(context, MaterialPageRoute(builder: (_) => const TeachingScreen()))),
        if (s.can('tutor:apply') || s.can('tutor:teach')) link(Icons.school, tr('Teach on Lisan (website)'), () => web('/teach')),
        link(Icons.help_outline, tr('Help Center (website)'), () => web('/help')),
        link(Icons.privacy_tip_outlined, tr('Privacy policy'), () => web('/privacy')),
        link(Icons.description_outlined, tr('Terms of use'), () => web('/terms')),
        link(Icons.download_outlined, tr('Download my data (website)'), () => web('/profile')),
        const SizedBox(height: 12),
        OutlinedButton.icon(onPressed: s.logout, icon: const Icon(Icons.logout), label: Text(tr('Sign out'))),
        const SizedBox(height: 8),
        TextButton.icon(onPressed: () => deleteMyAccount(context), icon: const Icon(Icons.delete_forever, color: Brand.error),
            label: Text(tr('Delete my account'), style: TextStyle(color: Brand.error))),
        const SizedBox(height: 8),
        const Center(child: Muted('Teachers, reviewers and administrators: use the website for those tools.', size: 12)),
      ]),
    );
  }
}

class FamilyScreen extends StatelessWidget {
  const FamilyScreen({super.key});
  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Scaffold(
      appBar: AppBar(title: Text(tr('Family'))),
      body: Loader<List<dynamic>>(
        load: () async => await api.get('/family/children') as List<dynamic>,
        builder: (context, kids, reload) => kids.isEmpty
            ? const Center(child: Empty('No children yet', 'Add a child on the Lisan website (Family → Add a child).', icon: Icons.family_restroom))
            : ListView(padding: const EdgeInsets.all(16), children: [
                const FamilyWeek(),
                const SizedBox(height: 8),
                const H('Children', size: 18),
                const SizedBox(height: 8),
                for (final c in kids)
                  Padding(padding: const EdgeInsets.only(bottom: 10), child: Box(
                    onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => ChildScreen(child: c as Map<String, dynamic>))),
                    child: Row(children: [
                      InkWell(
                        customBorder: const CircleBorder(),
                        onTap: () async {
                          if (await changePhoto(context, uploadPath: '/family/children/${c['id']}/photo', hasPhoto: c['photo_url'] != null)) reload();
                        },
                        child: PhotoAvatar(name: c['full_name'] as String, photoUrl: c['photo_url'] as String?, radius: 20),
                      ),
                      const SizedBox(width: 12),
                      Expanded(child: H(c['full_name'] as String, size: 16)),
                      const Icon(Icons.chevron_right),
                    ]),
                  )),
              ]),
      ),
    );
  }
}

class ChildScreen extends StatelessWidget {
  const ChildScreen({super.key, required this.child});
  final Map<String, dynamic> child;
  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    final id = child['id'] as String;
    return DefaultTabController(
      length: 3,
      child: Scaffold(
        appBar: AppBar(title: Text(child['full_name'] as String),
            bottom: TabBar(isScrollable: true, labelColor: Brand.navy, indicatorColor: Brand.orange, tabs: [Tab(text: tr('Weekly report')), Tab(text: tr('Tutor lessons')), Tab(text: tr('Monthly reports'))])),
        body: TabBarView(children: [
          ReportView(header: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [WeeklyGoalCard(childId: id), const SizedBox(height: 12), AchievementsCard(forChild: true, load: () => api.get('/family/children/$id/achievements'))]), load: (d) => api.get('/family/children/$id/report?days=$d')),
          Loader<List<dynamic>>(
            load: () async => await api.get('/family/children/$id/bookings') as List<dynamic>,
            builder: (context, list, reload) => list.isEmpty
                ? const Center(child: Empty('No tutor lessons', 'Lesson requests from your child appear here for your approval.', icon: Icons.event_outlined))
                : ListView.separated(
                    padding: const EdgeInsets.all(16),
                    itemCount: list.length,
                    separatorBuilder: (_, _) => const SizedBox(height: 10),
                    itemBuilder: (context, i) {
                      final b = list[i] as Map<String, dynamic>;
                      final series = (b['series_waiting'] as int? ?? 0) > 1;
                      return BookingCard(b: b, onChanged: reload, extra: b['needs_guardian'] != true ? null : Padding(
                        padding: const EdgeInsets.only(top: 10),
                        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                        if (series) ...[
                          FilledButton(onPressed: () async {
                            try {
                              await api.post('/family/bookings/${b['id']}/approve', {'reason': '', 'series': true});
                              if (context.mounted) toast(context, 'Approved. The tutor can now accept the weekly lessons.');
                              reload();
                            } catch (e) {
                              if (context.mounted) toast(context, errorText(e), error: true);
                            }
                          }, child: Text(tr('Approve all {n} weekly lessons', {'n': b['series_waiting']}))),
                          OutlinedButton(onPressed: () async {
                            try {
                              await api.post('/family/bookings/${b['id']}/decline', {'reason': '', 'series': true});
                              reload();
                            } catch (e) {
                              if (context.mounted) toast(context, errorText(e), error: true);
                            }
                          }, child: Text(tr('Decline all'))),
                          Padding(padding: const EdgeInsets.only(top: 6, bottom: 4), child: Muted(tr('Or answer just this lesson:'), size: 12)),
                        ],
                        Row(children: [
                          Expanded(child: FilledButton(onPressed: () async {
                            try {
                              await api.post('/family/bookings/${b['id']}/approve', {'reason': ''});
                              reload();
                            } catch (e) {
                              if (context.mounted) toast(context, errorText(e), error: true);
                            }
                          }, child: Text(tr('Approve')))),
                          const SizedBox(width: 8),
                          Expanded(child: OutlinedButton(onPressed: () async {
                            try {
                              await api.post('/family/bookings/${b['id']}/decline', {'reason': ''});
                              reload();
                            } catch (e) {
                              if (context.mounted) toast(context, errorText(e), error: true);
                            }
                          }, child: Text(tr('Decline')))),
                        ]),
                        ]),
                      ));
                    },
                  ),
          ),
          MonthlyReportsList(childId: id),
        ]),
      ),
    );
  }
}


/// In-app account deletion (required by the App Store and Google Play).
Future<void> deleteMyAccount(BuildContext context) async {
  final s = context.read<Session>();
  Map<String, dynamic> check;
  try {
    check = (await s.api.get('/me/deletion-check') as Map).cast<String, dynamic>();
  } catch (e) {
    if (context.mounted) toast(context, errorText(e), error: true);
    return;
  }
  if (!context.mounted) return;
  if (check['can_delete'] != true) {
    await showDialog<void>(context: context, builder: (ctx) => AlertDialog(
      title: Text(tr('Before you can delete your account')),
      content: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start,
          children: [for (final p in check['problems'] as List) Padding(padding: const EdgeInsets.only(bottom: 8), child: Text('• $p'))]),
      actions: [FilledButton(onPressed: () => Navigator.pop(ctx), child: Text(tr('OK')))],
    ));
    return;
  }
  final password = TextEditingController();
  final typed = TextEditingController();
  final ok = await showDialog<bool>(context: context, builder: (ctx) => StatefulBuilder(builder: (ctx, set) => AlertDialog(
    title: Text(tr('Delete my account'), style: TextStyle(color: Brand.error)),
    content: SingleChildScrollView(child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
      Text(tr('Your name, email, sign-in, AI chats, practice and results are deleted for good. Payment records are kept without your name. This cannot be undone.')),
      const SizedBox(height: 12),
      TextField(controller: password, obscureText: true, decoration: InputDecoration(labelText: tr('Your password'))),
      const SizedBox(height: 8),
      TextField(controller: typed, onChanged: (_) => set(() {}), decoration: InputDecoration(labelText: tr('Type DELETE to confirm'))),
    ])),
    actions: [
      TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(tr('Cancel'))),
      FilledButton(style: FilledButton.styleFrom(backgroundColor: Brand.error), onPressed: typed.text == 'DELETE' ? () => Navigator.pop(ctx, true) : null, child: Text(tr('Delete forever'))),
    ],
  )));
  if (ok != true || !context.mounted) return;
  try {
    await s.api.post('/me/delete', {'password': password.text, 'confirm': 'DELETE'});
    await s.logout();
  } catch (e) {
    if (context.mounted) toast(context, errorText(e), error: true);
  }
}
