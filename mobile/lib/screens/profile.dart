import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';
import 'package:url_launcher/url_launcher.dart';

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
          CircleAvatar(radius: 30, backgroundColor: Brand.orange, foregroundColor: Colors.white, child: Text(s.name.isEmpty ? '?' : s.name[0], style: const TextStyle(fontSize: 24, fontWeight: FontWeight.w900))),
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
        const SizedBox(height: 12),
        OutlinedButton.icon(onPressed: s.logout, icon: const Icon(Icons.logout), label: const Text('Sign out')),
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
        builder: (context, kids, _) => kids.isEmpty
            ? const Center(child: Empty('No children yet', 'Add a child on the Lisan website (Family → Add a child).', icon: Icons.family_restroom))
            : ListView(padding: const EdgeInsets.all(16), children: [
                for (final c in kids)
                  Padding(padding: const EdgeInsets.only(bottom: 10), child: Box(
                    onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => ChildScreen(child: c as Map<String, dynamic>))),
                    child: Row(children: [
                      const Icon(Icons.child_care, color: Brand.orange),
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
          ReportView(load: (d) => api.get('/family/children/$id/report?days=$d')),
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
