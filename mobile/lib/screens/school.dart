import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../session.dart';
import '../ui.dart';
import 'exams.dart';

class SchoolScreen extends StatelessWidget {
  const SchoolScreen({super.key});
  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Scaffold(
      appBar: AppBar(title: const Text('Ethio School'), actions: [
        TextButton.icon(onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const ExamsScreen())), icon: const Icon(Icons.assignment_turned_in), label: const Text('Exams')),
      ]),
      body: Loader<List<dynamic>>(
        load: () async => await api.get('/school/grades') as List<dynamic>,
        builder: (context, grades, _) => GridView.builder(
          padding: const EdgeInsets.all(16),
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
                Text(g['name'] as String, style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 12)),
                const SizedBox(height: 4),
                Muted(books == 0 ? 'Coming soon' : '$books book${books == 1 ? '' : 's'}', size: 11),
              ]),
            );
          },
        ),
      ),
    );
  }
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
                  H('${s['subject']}  ·  ${s['subject_am']}', size: 16),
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
      appBar: AppBar(title: const Text('Textbook')),
      body: Loader<dynamic>(
        load: () => api.get('/school/textbooks/$id'),
        builder: (context, b, _) => ListView(padding: const EdgeInsets.all(16), children: [
          Muted('Grade ${b['grade']} · ${b['subject']}', size: 13),
          H(b['title'] as String, size: 20),
          Muted('Source: ${b['source']}', size: 12),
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
                    if (c['start_page'] != null) Muted('Pages ${c['start_page']}–${c['end_page'] ?? '?'}', size: 12),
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
            bottom: const TabBar(labelColor: Brand.navy, indicatorColor: Brand.orange, tabs: [Tab(text: 'Ask the AI'), Tab(text: 'Lessons'), Tab(text: 'Read')]),
          ),
          body: TabBarView(children: [
            ListView(padding: const EdgeInsets.all(16), children: [
              if (s.can('exams:take')) _PracticeButton(chapterId: widget.id),
              TextField(controller: _q, minLines: 2, maxLines: 4, maxLength: 1000, decoration: const InputDecoration(hintText: 'Ask about this chapter…')),
              Row(children: [
                const Muted('Explain in:', size: 13),
                const SizedBox(width: 8),
                for (final e in {'en': 'English', 'am': 'አማርኛ', 'ar': 'العربية'}.entries)
                  Padding(padding: const EdgeInsets.only(right: 6), child: ChoiceChip(label: Text(e.value), selected: _explain == e.key, onSelected: (_) => setState(() => _explain = e.key))),
              ]),
              const SizedBox(height: 10),
              FilledButton(onPressed: _asking ? null : _ask, child: _asking ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2)) : const Text('Ask')),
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
                  if (p['page'] != null) Pill('Page ${p['page']}'),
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
                label: Text('Practice (${(r['questions'] as int).clamp(0, 5)} questions)'),
                onPressed: () async {
                  try {
                    final att = await api.post('/exams/chapters/$chapterId/practice');
                    if (context.mounted) Navigator.push(context, MaterialPageRoute(builder: (_) => AttemptScreen(id: att['id'] as String)));
                  } catch (e) {
                    if (context.mounted) toast(context, errorText(e), error: true);
                  }
                },
              ),
            ),
    );
  }
}
