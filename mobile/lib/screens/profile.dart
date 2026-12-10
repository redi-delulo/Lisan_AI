import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';
import 'package:url_launcher/url_launcher.dart';

import '../photo.dart';
import '../session.dart';
import '../ui.dart';
import 'progress.dart';
import 'tutors.dart';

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
      appBar: AppBar(title: const Text('Profile')),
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
              const Positioned(right: 0, bottom: 0, child: CircleAvatar(radius: 11, backgroundColor: Colors.white, child: Icon(Icons.photo_camera, size: 14, color: Brand.navy))),
            ]),
          ),
          const SizedBox(width: 14),
          Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [H(s.name, size: 20), Muted((u['email'] ?? '@${u['username']}') as String, size: 13)])),
        ]),
        const SizedBox(height: 16),
        Loader<dynamic>(
          load: () => s.api.get('/membership/me'),
          builder: (context, m, _) => Padding(padding: const EdgeInsets.only(bottom: 8), child: Box(child: Row(children: [
            const Icon(Icons.workspace_premium, color: Brand.orange),
            const SizedBox(width: 12),
            Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              H('${m['me']['plan_name']} plan', size: 16),
              Muted('AI today: ${m['me']['ai_used_today']} of ${m['me']['ai_limit_today']}', size: 12),
            ])),
            if (m['can_buy_for_self'] == true || (m['children'] as List).isNotEmpty) TextButton(onPressed: () => web('/pricing'), child: const Text('Plans')),
          ]))),
        ),
        link(Icons.trending_up, 'My progress report', () => Navigator.push(context, MaterialPageRoute(builder: (_) => const ProgressScreen()))),
        if (s.can('bookings:create')) link(Icons.event, 'My lessons', () => Navigator.push(context, MaterialPageRoute(builder: (_) => const LessonsScreen()))),
        if (s.can('family:manage')) link(Icons.family_restroom, 'Family', () => Navigator.push(context, MaterialPageRoute(builder: (_) => const FamilyScreen()))),
        if (s.can('tutor:apply') || s.can('tutor:teach')) link(Icons.school, 'Teach on Lisan (website)', () => web('/teach')),
        link(Icons.help_outline, 'Help Center (website)', () => web('/help')),
        link(Icons.privacy_tip_outlined, 'Privacy policy', () => web('/privacy')),
        link(Icons.description_outlined, 'Terms of use', () => web('/terms')),
        link(Icons.download_outlined, 'Download my data (website)', () => web('/profile')),
        const SizedBox(height: 12),
        OutlinedButton.icon(onPressed: s.logout, icon: const Icon(Icons.logout), label: const Text('Sign out')),
        const SizedBox(height: 8),
        TextButton.icon(onPressed: () => deleteMyAccount(context), icon: const Icon(Icons.delete_forever, color: Brand.error),
            label: const Text('Delete my account', style: TextStyle(color: Brand.error))),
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
      appBar: AppBar(title: const Text('Family')),
      body: Loader<List<dynamic>>(
        load: () async => await api.get('/family/children') as List<dynamic>,
        builder: (context, kids, reload) => kids.isEmpty
            ? const Center(child: Empty('No children yet', 'Add a child on the Lisan website (Family → Add a child).', icon: Icons.family_restroom))
            : ListView(padding: const EdgeInsets.all(16), children: [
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
      length: 2,
      child: Scaffold(
        appBar: AppBar(title: Text(child['full_name'] as String),
            bottom: const TabBar(labelColor: Brand.navy, indicatorColor: Brand.orange, tabs: [Tab(text: 'Weekly report'), Tab(text: 'Tutor lessons')])),
        body: TabBarView(children: [
          ReportView(header: AchievementsCard(forChild: true, load: () => api.get('/family/children/$id/achievements')), load: (d) => api.get('/family/children/$id/report?days=$d')),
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
                      return BookingCard(b: b, onChanged: reload, extra: b['needs_guardian'] != true ? null : Padding(
                        padding: const EdgeInsets.only(top: 10),
                        child: Row(children: [
                          Expanded(child: FilledButton(onPressed: () async {
                            try {
                              await api.post('/family/bookings/${b['id']}/approve', {'reason': ''});
                              reload();
                            } catch (e) {
                              if (context.mounted) toast(context, errorText(e), error: true);
                            }
                          }, child: const Text('Approve'))),
                          const SizedBox(width: 8),
                          Expanded(child: OutlinedButton(onPressed: () async {
                            try {
                              await api.post('/family/bookings/${b['id']}/decline', {'reason': ''});
                              reload();
                            } catch (e) {
                              if (context.mounted) toast(context, errorText(e), error: true);
                            }
                          }, child: const Text('Decline'))),
                        ]),
                      ));
                    },
                  ),
          ),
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
      title: const Text('Before you can delete your account'),
      content: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start,
          children: [for (final p in check['problems'] as List) Padding(padding: const EdgeInsets.only(bottom: 8), child: Text('• $p'))]),
      actions: [FilledButton(onPressed: () => Navigator.pop(ctx), child: const Text('OK'))],
    ));
    return;
  }
  final password = TextEditingController();
  final typed = TextEditingController();
  final ok = await showDialog<bool>(context: context, builder: (ctx) => StatefulBuilder(builder: (ctx, set) => AlertDialog(
    title: const Text('Delete my account', style: TextStyle(color: Brand.error)),
    content: SingleChildScrollView(child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
      const Text('Your name, email, sign-in, AI chats, practice and results are deleted for good. Payment records are kept without your name. This cannot be undone.'),
      const SizedBox(height: 12),
      TextField(controller: password, obscureText: true, decoration: const InputDecoration(labelText: 'Your password')),
      const SizedBox(height: 8),
      TextField(controller: typed, onChanged: (_) => set(() {}), decoration: const InputDecoration(labelText: 'Type DELETE to confirm')),
    ])),
    actions: [
      TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
      FilledButton(style: FilledButton.styleFrom(backgroundColor: Brand.error), onPressed: typed.text == 'DELETE' ? () => Navigator.pop(ctx, true) : null, child: const Text('Delete forever')),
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
