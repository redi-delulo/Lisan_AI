import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../i18n.dart';
import '../offline.dart';
import '../session.dart';
import '../ui.dart';
import 'placement_duels.dart';
import 'exams.dart';

/// Subject names arrive from the server in English; listed so the app dictionary includes them.
const i18nServerTexts = ['Mathematics', 'English', 'Amharic', 'Physics', 'Chemistry', 'Biology', 'Geography', 'History', 'Citizenship / Civics', 'ICT', 'General Science', 'Environmental Science', 'Social Studies'];

class SchoolScreen extends StatelessWidget {
  const SchoolScreen({super.key});
  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Scaffold(
      appBar: AppBar(title: Text(tr('Ethio School')), actions: [
        TextButton.icon(onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const ExamsScreen())), icon: const Icon(Icons.assignment_turned_in), label: Text(tr('Exams'))),
      ]),
      body: Loader<List<dynamic>>(
        load: () async => await api.get('/school/grades') as List<dynamic>,
        builder: (context, grades, _) => CustomScrollView(slivers: [
          SliverToBoxAdapter(
            child: Padding(
              padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
              child: OutlinedButton.icon(
                key: const Key('open-placement'),
                icon: const Icon(Icons.explore_outlined),
                label: Text(tr('Not sure which grade? Placement test')),
                onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const PlacementScreen())),
              ),
            ),
          ),
          const SliverToBoxAdapter(child: SavedForOffline()),
          SliverPadding(padding: const EdgeInsets.all(16), sliver: SliverGrid.builder(
          gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(crossAxisCount: 3, mainAxisSpacing: 10, crossAxisSpacing: 10, childAspectRatio: 0.95),
          itemCount: grades.length,
          itemBuilder: (context, i) {
            final g = grades[i];
            final books = g['textbooks'] as int;
            return Box(
              padding: const EdgeInsets.all(10),
              onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => GradeScreen(number: g['number'] as int, name: g['name'] as String))),
              child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
                H('${g['number']}', size: 26),
                Text(tr('Grade {n}', {'n': g['number']}), style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 12)),
                const SizedBox(height: 4),
                Muted(books == 0 ? tr('Coming soon') : books == 1 ? tr('{n} book', {'n': books}) : tr('{n} books', {'n': books}), size: 11),
              ]),
            );
          },
          )),
        ]),
      ),
    );
  }
}

/// Chapters saved with "Save for offline". They open without internet.
class SavedForOffline extends StatelessWidget {
  const SavedForOffline({super.key});
  @override
  Widget build(BuildContext context) => ListenableBuilder(
        listenable: OfflineStore.instance,
        builder: (context, _) => FutureBuilder(
          future: OfflineStore.instance.pinned(),
          builder: (context, snap) {
            final all = snap.data ?? const [];
            final packs = all.where((it) => it.key.startsWith(practicePackPrefix)).length;
            final items = all.where((it) => !it.key.startsWith(practicePackPrefix)).toList();
            if (items.isEmpty && packs == 0) return const SizedBox.shrink();
            return Padding(
              padding: const EdgeInsets.fromLTRB(16, 16, 16, 0),
              child: Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Row(children: [const Icon(Icons.download_done, color: Brand.green), const SizedBox(width: 8), H('Saved for offline', size: 16)]),
                const SizedBox(height: 4),
                const Muted('These open without internet.', size: 12),
                if (packs > 0)
                  ListTile(
                    key: const Key('offline-practice'),
                    contentPadding: EdgeInsets.zero,
                    leading: const Icon(Icons.quiz_outlined, color: Brand.orange),
                    title: Text(tr('Offline practice ({n})', {'n': packs}), style: const TextStyle(fontWeight: FontWeight.w800)),
                    onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const OfflinePracticeScreen())),
                  ),
                for (final it in items)
                  ListTile(
                    key: Key('saved-${it.key}'),
                    contentPadding: EdgeInsets.zero,
                    leading: const Icon(Icons.menu_book_outlined),
                    title: Text(it.title, style: const TextStyle(fontWeight: FontWeight.w800)),
                    subtitle: Text(tr('Saved {date}', {'date': when(it.savedAt.toUtc().toIso8601String())})),
                    onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => ChapterScreen(id: it.key.split('/').last))),
                  ),
              ])),
            );
          },
        ),
      );
}

class GradeScreen extends StatelessWidget {
  const GradeScreen({super.key, required this.number, required this.name});
  final int number;
  final String name;
  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Scaffold(
      appBar: AppBar(title: Text(name)),
      body: Loader<List<dynamic>>(
        load: () async => await api.get('/school/grades/$number/subjects') as List<dynamic>,
        builder: (context, subjects, _) => subjects.isEmpty
            ? const Center(child: Empty('No textbooks yet', 'Books appear here after they are licensed and checked by teachers.', icon: Icons.menu_book_outlined))
            : ListView(padding: const EdgeInsets.all(16), children: [
                for (final s in subjects) ...[
                  H(Lang.instance.code == 'am' ? '${s['subject_am']}' : Lang.instance.code == 'ar' ? tr(s['subject'] as String) : '${s['subject']}  ·  ${s['subject_am']}', size: 16),
                  const SizedBox(height: 8),
                  if ((s['textbooks'] as List).isEmpty) const Padding(padding: EdgeInsets.only(bottom: 12), child: Muted('Textbook coming soon', size: 13)),
                  for (final b in s['textbooks'] as List)
                    Padding(
                      padding: const EdgeInsets.only(bottom: 10),
                      child: Box(
                        onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => BookScreen(id: b['id'] as String))),
                        child: Row(children: [
                          const Icon(Icons.menu_book, color: Brand.orange),
                          const SizedBox(width: 12),
                          Expanded(child: Text(b['title'] as String, style: const TextStyle(fontWeight: FontWeight.w800))),
                          const Icon(Icons.chevron_right),
                        ]),
                      ),
                    ),
                  const SizedBox(height: 8),
                ],
              ]),
      ),
    );
  }
}

class BookScreen extends StatelessWidget {
  const BookScreen({super.key, required this.id});
  final String id;
  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Scaffold(
      appBar: AppBar(title: Text(tr('Textbook'))),
      body: Loader<dynamic>(
        load: () => api.get('/school/textbooks/$id'),
        builder: (context, b, _) => ListView(padding: const EdgeInsets.all(16), children: [
          Muted('${tr('Grade {n}', {'n': b['grade']})} · ${tr(b['subject'] as String)}', size: 13),
          H(b['title'] as String, size: 20),
          Muted('${tr('Source:')} ${b['source']}', size: 12),
          const SizedBox(height: 14),
          for (final c in b['chapters'] as List)
            Padding(
              padding: const EdgeInsets.only(bottom: 10),
              child: Box(
                onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => ChapterScreen(id: c['id'] as String))),
                child: Row(children: [
                  CircleAvatar(backgroundColor: Brand.navy, foregroundColor: Colors.white, child: Text('${c['number']}')),
                  const SizedBox(width: 12),
                  Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(c['title'] as String, style: const TextStyle(fontWeight: FontWeight.w800)),
                    if (c['start_page'] != null) Muted(tr('Pages {from}–{to}', {'from': c['start_page'], 'to': c['end_page'] ?? '?'}), size: 12),
                  ])),
                  const Icon(Icons.chevron_right),
                ]),
              ),
            ),
        ]),
      ),
    );
  }
}

class ChapterScreen extends StatefulWidget {
  const ChapterScreen({super.key, required this.id});
  final String id;
  @override
  State<ChapterScreen> createState() => _ChapterScreenState();
}

class _ChapterScreenState extends State<ChapterScreen> {
  final _q = TextEditingController();
  String _explain = 'en';
  Map<String, dynamic>? _answer;
  String? _error;
  bool _asking = false;

  Future<void> _ask() async {
    if (_q.text.trim().length < 3) return;
    setState(() {
      _asking = true;
      _error = null;
    });
    try {
      final a = await context.read<Session>().api.post('/school/chapters/${widget.id}/ask', {'question': _q.text.trim(), 'explanation_language': _explain});
      setState(() => _answer = (a as Map).cast<String, dynamic>());
    } catch (e) {
      setState(() => _error = errorText(e));
    } finally {
      setState(() => _asking = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = context.read<Session>();
    return Loader<dynamic>(
      load: () => s.api.get('/school/chapters/${widget.id}'),
      builder: (context, ch, _) => DefaultTabController(
        length: 3,
        child: Scaffold(
          appBar: AppBar(
            title: Text('${ch['number']}. ${ch['title']}'),
            actions: [_SaveToggle(path: '/school/chapters/${widget.id}', title: '${ch['number']}. ${ch['title']}')],
            bottom: TabBar(labelColor: Brand.navy, indicatorColor: Brand.orange, tabs: [Tab(text: tr('Ask the AI')), Tab(text: tr('Lessons')), Tab(text: tr('Read the textbook'))]),
          ),
          body: TabBarView(children: [
            ListView(padding: const EdgeInsets.all(16), children: [
              if (s.can('exams:take')) _PracticeButton(chapterId: widget.id),
              TextField(controller: _q, minLines: 2, maxLines: 4, maxLength: 1000, decoration: InputDecoration(hintText: tr('Ask about this chapter…'))),
              Row(children: [
                const Muted('Explain in', size: 13),
                const SizedBox(width: 8),
                for (final e in {'en': 'English', 'am': 'አማርኛ', 'ar': 'العربية'}.entries)
                  Padding(padding: const EdgeInsetsDirectional.only(end: 6), child: ChoiceChip(label: Text(e.value), selected: _explain == e.key, onSelected: (_) => setState(() => _explain = e.key))),
              ]),
              const SizedBox(height: 10),
              FilledButton(onPressed: _asking ? null : _ask, child: _asking ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2)) : Text(tr('Ask'))),
              const SizedBox(height: 12),
              if (_error != null) ErrorBox(_error!),
              if (_answer != null) _AnswerView(_answer!),
            ]),
            (ch['lessons'] as List).isEmpty
                ? const Center(child: Empty('No lessons yet', 'Teachers add lessons after review.', icon: Icons.article_outlined))
                : ListView(padding: const EdgeInsets.all(16), children: [
                    for (final l in ch['lessons'] as List)
                      Padding(padding: const EdgeInsets.only(bottom: 12), child: Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        H('${l['number']}. ${l['title']}', size: 16),
                        if ((l['objectives'] as String).isNotEmpty) Muted(l['objectives'] as String, size: 13),
                        const SizedBox(height: 8),
                        Text(l['body'] as String, style: const TextStyle(height: 1.5)),
                      ]))),
                  ]),
            ListView(padding: const EdgeInsets.all(16), children: [
              for (final p in ch['passages'] as List)
                Padding(padding: const EdgeInsets.only(bottom: 12), child: Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  if (p['page'] != null) Pill(tr('Page {n}', {'n': p['page']})),
                  const SizedBox(height: 6),
                  Text(p['text'] as String, style: const TextStyle(height: 1.5)),
                ]))),
            ]),
          ]),
        ),
      ),
    );
  }
}

/// "Save for offline" on a chapter: keeps its lessons and textbook pages on the phone.
class _SaveToggle extends StatefulWidget {
  const _SaveToggle({required this.path, required this.title});
  final String path;
  final String title;
  @override
  State<_SaveToggle> createState() => _SaveToggleState();
}

class _SaveToggleState extends State<_SaveToggle> {
  bool _saved = false;
  @override
  void initState() {
    super.initState();
    OfflineStore.instance.isPinned(widget.path).then((v) => mounted ? setState(() => _saved = v) : null);
    // Reading a saved chapter without internet still counts as a learning day (sent later).
    if (OfflineStore.instance.offline.value) OfflineStore.instance.studiedOfflineToday();
  }

  @override
  Widget build(BuildContext context) => IconButton(
        key: const Key('save-offline'),
        tooltip: _saved ? tr('Saved for offline — tap to remove') : tr('Save for offline'),
        icon: Icon(_saved ? Icons.download_done : Icons.download_for_offline_outlined, color: _saved ? Brand.green : Brand.navy),
        onPressed: () async {
          await OfflineStore.instance.setPinned(widget.path, !_saved, title: widget.title);
          setState(() => _saved = !_saved);
          if (context.mounted) toast(context, _saved ? 'Saved. This chapter opens without internet.' : 'Removed from offline.');
        },
      );
}

class _AnswerView extends StatelessWidget {
  const _AnswerView(this.a);
  final Map<String, dynamic> a;
  @override
  Widget build(BuildContext context) => Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Box(child: Text(a['answer'] as String, style: const TextStyle(fontWeight: FontWeight.w700, height: 1.4))),
        if ((a['from_textbook'] as List).isNotEmpty) ...[
          const SizedBox(height: 10),
          const H('From the textbook', size: 15),
          for (final f in a['from_textbook'] as List)
            Padding(padding: const EdgeInsets.only(top: 6), child: Text('“${f['text']}” (${f['label']})', style: const TextStyle(color: Brand.green, fontWeight: FontWeight.w700))),
        ],
        if (a['explanation'] != null) ...[
          const SizedBox(height: 10),
          const H('AI explanation (not from the textbook)', size: 15),
          const SizedBox(height: 4),
          Text(a['explanation'] as String, style: const TextStyle(height: 1.4)),
        ],
        if (a['follow_up_question'] != null) Padding(padding: const EdgeInsets.only(top: 10), child: Text('👉 ${a['follow_up_question']}', style: const TextStyle(fontWeight: FontWeight.w800))),
        const SizedBox(height: 8),
        const Muted('Check with your teacher if something is unclear.', size: 12),
      ]);
}

class _PracticeButton extends StatelessWidget {
  const _PracticeButton({required this.chapterId});
  final String chapterId;
  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Loader<dynamic>(
      load: () => api.get('/exams/chapters/$chapterId/practice-available'),
      builder: (context, r, _) => (r['questions'] as int) == 0
          ? const SizedBox.shrink()
          : Padding(
              padding: const EdgeInsets.only(bottom: 14),
              child: OutlinedButton.icon(
                icon: const Icon(Icons.quiz, color: Brand.orange),
                label: Text(tr('Practice ({n} questions)', {'n': (r['questions'] as int).clamp(0, 5)})),
                onPressed: () async {
                  try {
                    final att = await api.post('/exams/chapters/$chapterId/practice');
                    if (context.mounted) Navigator.push(context, MaterialPageRoute(builder: (_) => AttemptScreen(id: att['id'] as String)));
                  } catch (e) {
                    if (context.mounted) toast(context, errorText(e), error: true);
                  }
                },
              ),
            ).withOffline(chapterId),
    );
  }
}
