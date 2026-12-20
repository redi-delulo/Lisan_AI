import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';
import 'package:url_launcher/url_launcher.dart';

import '../i18n.dart';
import '../offline.dart';
import '../session.dart';
import '../ui.dart';

/// Siltigna (ስልጥኘ): sounds & spelling guide, reviewed dictionary, proverbs, word cards, and "suggest a word".
/// Only reviewer-approved entries from licensed sources are ever shown.
class SiltignaScreen extends StatelessWidget {
  const SiltignaScreen({super.key});
  @override
  Widget build(BuildContext context) => DefaultTabController(
        length: 4,
        child: Scaffold(
          appBar: AppBar(
            title: Text(Lang.instance.code == 'am' ? 'ስልጥኛ' : 'ስልጥኘ · ${tr('Siltigna')}'),
            bottom: TabBar(isScrollable: true, labelColor: Brand.navy, indicatorColor: Brand.orange,
                tabs: [Tab(text: tr('Sounds & spelling')), Tab(text: tr('Dictionary')), Tab(text: tr('Proverbs')), Tab(text: tr('Word cards'))]),
          ),
          floatingActionButton: context.read<Session>().can('content:suggest')
              ? FloatingActionButton.extended(onPressed: () => suggestWord(context), icon: const Icon(Icons.add_comment), label: Text(tr('Suggest a word')),
                  backgroundColor: Brand.orange, foregroundColor: Colors.white)
              : null,
          body: TabBarView(children: [const _Guide(), const _Dictionary(), _EntryList(path: '/siltigna/proverbs?count=10', empty: tr('No checked proverbs yet.')),
            _EntryList(path: '/siltigna/flashcards?count=15', empty: tr('No checked words yet.'))]),
        ),
      );
}

class _Guide extends StatelessWidget {
  const _Guide();
  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Loader<dynamic>(
      load: () => api.get('/siltigna/guide?lang=${Lang.instance.code}'),
      builder: (context, g, _) => ListView(padding: const EdgeInsets.all(16), children: [
        Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          const H('How Siltigna sounds and is written', size: 16),
          for (final f in g['facts'] as List) Padding(padding: const EdgeInsets.only(top: 8), child: Text('•  $f', style: const TextStyle(height: 1.4))),
        ])),
        const SizedBox(height: 12),
        const H('Reading the 7 letter forms', size: 16),
        const SizedBox(height: 6),
        for (final v in g['vowel_orders'] as List)
          Padding(padding: const EdgeInsets.only(bottom: 8), child: Box(child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            SizedBox(width: 44, child: Text(v['example_letter'] as String, style: const TextStyle(fontSize: 30, fontWeight: FontWeight.w700))),
            Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text('${v['order']} → ${v['reads_as']}', style: const TextStyle(fontWeight: FontWeight.w900)),
              for (final ex in v['examples'] as List)
                Text('${ex[0]}  ${ex[1]}  ‘${ex[2]}’', style: const TextStyle(color: Brand.textSecondary, fontWeight: FontWeight.w600)),
            ])),
          ]))),
        const SizedBox(height: 8),
        InkWell(
          onTap: () => launchUrl(Uri.parse(g['attribution']['url'] as String), mode: LaunchMode.externalApplication),
          child: Muted('${g['attribution']['text']} (${g['attribution']['license']})', size: 11),
        ),
      ]),
    );
  }
}

class _Dictionary extends StatefulWidget {
  const _Dictionary();
  @override
  State<_Dictionary> createState() => _DictionaryState();
}

class _DictionaryState extends State<_Dictionary> {
  final _q = TextEditingController();
  List<dynamic>? _results;
  String? _error;
  bool _busy = false;

  Future<void> _search() async {
    final q = _q.text.trim();
    if (q.isEmpty) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final r = await context.read<Session>().api.get('/siltigna/search?q=${Uri.encodeQueryComponent(q)}');
      setState(() => _results = r as List<dynamic>);
    } catch (e) {
      setState(() => _error = errorText(e));
    } finally {
      setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => ListView(padding: const EdgeInsets.all(16), children: [
        TextField(controller: _q, textInputAction: TextInputAction.search, onSubmitted: (_) => _search(),
            decoration: InputDecoration(hintText: tr('Search in Siltigna, Amharic or English'), suffixIcon: IconButton(onPressed: _busy ? null : _search, icon: const Icon(Icons.search)))),
        const SizedBox(height: 12),
        if (_error != null) ErrorBox(_error!),
        if (_results != null && _results!.isEmpty)
          const Empty('Not found yet', 'Only words checked by Siltigna reviewers appear here. You can suggest it with “Suggest a word”.', icon: Icons.search_off),
        for (final e in _results ?? const []) Padding(padding: const EdgeInsets.only(bottom: 10), child: EntryCard(e as Map<String, dynamic>)),
      ]);
}

class _EntryList extends StatelessWidget {
  const _EntryList({required this.path, required this.empty});
  final String path;
  final String empty;
  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Loader<List<dynamic>>(
      load: () async {
        final list = await api.get(path) as List<dynamic>;
        // Word cards and proverbs studied from the saved copy count as a learning day (sent when back online).
        if (OfflineStore.instance.offline.value && list.isNotEmpty) await OfflineStore.instance.studiedOfflineToday();
        return list;
      },
      builder: (context, list, reload) => list.isEmpty
          ? Center(child: Empty(empty, 'Reviewers publish entries after checking them and confirming permission from the source.', icon: Icons.menu_book_outlined))
          : RefreshIndicator(onRefresh: () async => reload(), child: ListView(padding: const EdgeInsets.all(16), children: [
              for (final e in list) Padding(padding: const EdgeInsets.only(bottom: 10), child: EntryCard(e as Map<String, dynamic>)),
              const Muted('Pull down for more.', size: 12),
            ])),
    );
  }
}

class EntryCard extends StatelessWidget {
  const EntryCard(this.e, {super.key});
  final Map<String, dynamic> e;
  @override
  Widget build(BuildContext context) => Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text(e['siltigna_text'] as String, style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w900)),
        if ((e['amharic_text'] as String?)?.isNotEmpty ?? false) Text('አማርኛ: ${e['amharic_text']}', style: const TextStyle(fontWeight: FontWeight.w600)),
        if ((e['english_text'] as String?)?.isNotEmpty ?? false) Text(tr('English: {text}', {'text': e['english_text']}), style: const TextStyle(color: Brand.textSecondary)),
        if ((e['example_siltigna'] as String?)?.isNotEmpty ?? false) Padding(padding: const EdgeInsets.only(top: 6), child: Text('“${e['example_siltigna']}”', style: const TextStyle(fontStyle: FontStyle.italic))),
        const SizedBox(height: 6),
        Row(children: [
          Expanded(child: Muted(tr('Source: {name}', {'name': e['source_title']}), size: 11)),
          TextButton(onPressed: () => suggestWord(context, entryId: e['id'] as String), child: Text(tr('Suggest a correction'))),
        ]),
      ]));
}

/// Native speakers suggest a new word or a correction. They agree that Lisan may publish it after review.
Future<void> suggestWord(BuildContext context, {String? entryId}) async {
  final silt = TextEditingController(), am = TextEditingController(), en = TextEditingController(), note = TextEditingController();
  bool agree = false;
  final ok = await showModalBottomSheet<bool>(
    context: context,
    isScrollControlled: true,
    builder: (ctx) => StatefulBuilder(builder: (ctx, set) => Padding(
      padding: EdgeInsets.fromLTRB(20, 20, 20, MediaQuery.of(ctx).viewInsets.bottom + 20),
      child: SingleChildScrollView(child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
        H(entryId == null ? 'Suggest a Siltigna word' : 'Suggest a correction'),
        const SizedBox(height: 10),
        TextField(controller: silt, maxLength: 500, decoration: InputDecoration(labelText: tr('Siltigna (ስልጥኘ)'))),
        TextField(controller: am, maxLength: 500, decoration: InputDecoration(labelText: tr('Amharic meaning'))),
        TextField(controller: en, maxLength: 500, decoration: InputDecoration(labelText: tr('English meaning (optional)'))),
        TextField(controller: note, maxLength: 1000, maxLines: 2, decoration: InputDecoration(labelText: tr('Note: dialect, example, why (optional)'))),
        CheckboxListTile(value: agree, onChanged: (v) => set(() => agree = v ?? false), contentPadding: EdgeInsets.zero, controlAffinity: ListTileControlAffinity.leading,
            title: Text(tr('This is my own knowledge, and I agree that Lisan may publish it after a reviewer checks it.'), style: TextStyle(fontSize: 13))),
        FilledButton(onPressed: agree ? () => Navigator.pop(ctx, true) : null, child: Text(tr('Send'))),
      ])),
    )),
  );
  if (ok != true || !context.mounted) return;
  String? clean(TextEditingController c) => c.text.trim().isEmpty ? null : c.text.trim();
  try {
    final r = await context.read<Session>().api.post('/siltigna/suggestions', {
      'entry_id': entryId, 'siltigna_text': clean(silt), 'amharic_text': clean(am), 'english_text': clean(en), 'comment': note.text.trim(), 'agree_to_license': true,
    });
    if (context.mounted) toast(context, r['message'] as String);
  } catch (e) {
    if (context.mounted) toast(context, errorText(e), error: true);
  }
}
