import 'package:material_ui/material_ui.dart';
import 'package:flutter_tts/flutter_tts.dart';
import 'package:provider/provider.dart';

import '../api.dart';
import '../session.dart';
import '../ui.dart';
import 'report.dart';

const langs = {'en': 'English', 'ar': 'Arabic (العربية)', 'am': 'Amharic (አማርኛ)'};
const ttsLang = {'en': 'en-US', 'ar': 'ar-SA', 'am': 'am-ET'};

class LearnScreen extends StatefulWidget {
  const LearnScreen({super.key});
  @override
  State<LearnScreen> createState() => _LearnScreenState();
}

class _LearnScreenState extends State<LearnScreen> {
  int _version = 0;

  Future<void> _newChat() async {
    final s = context.read<Session>();
    String learn = 'en', explain = 'en', level = 'beginner';
    final ok = await showModalBottomSheet<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, set) => Padding(
          padding: const EdgeInsets.all(20),
          child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            const H('New practice'),
            const SizedBox(height: 12),
            DropdownButtonFormField<String>(initialValue: learn, decoration: const InputDecoration(labelText: 'I want to practise'),
                items: [for (final e in langs.entries) DropdownMenuItem(value: e.key, child: Text(e.value))], onChanged: (v) => set(() => learn = v!)),
            const SizedBox(height: 10),
            DropdownButtonFormField<String>(initialValue: explain, decoration: const InputDecoration(labelText: 'Explain to me in'),
                items: [for (final e in langs.entries) DropdownMenuItem(value: e.key, child: Text(e.value))], onChanged: (v) => set(() => explain = v!)),
            const SizedBox(height: 10),
            DropdownButtonFormField<String>(initialValue: level, decoration: const InputDecoration(labelText: 'My level'),
                items: const [DropdownMenuItem(value: 'beginner', child: Text('Beginner')), DropdownMenuItem(value: 'intermediate', child: Text('Intermediate')), DropdownMenuItem(value: 'advanced', child: Text('Advanced'))],
                onChanged: (v) => set(() => level = v!)),
            const SizedBox(height: 16),
            FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Start')),
          ]),
        ),
      ),
    );
    if (ok != true || !mounted) return;
    try {
      final conv = await s.api.post('/ai/conversations', {'learning_language': learn, 'explanation_language': explain, 'level': level});
      if (!mounted) return;
      await Navigator.push(context, MaterialPageRoute(builder: (_) => ChatScreen(conversation: conv as Map<String, dynamic>)));
      setState(() => _version++);
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    }
  }

  @override
  Widget build(BuildContext context) {
    final s = context.watch<Session>();
    return Scaffold(
      appBar: AppBar(title: const Text('AI Tutor')),
      floatingActionButton: FloatingActionButton.extended(onPressed: _newChat, icon: const Icon(Icons.add), label: const Text('New practice'), backgroundColor: Brand.orange, foregroundColor: Colors.white),
      body: Loader<List<dynamic>>(
        key: ValueKey(_version),
        load: () async {
          final status = await s.api.get('/ai/status');
          if (status['available'] != true) throw ApiError(503, 'The AI tutor is not available right now. Please try again later.');
          return await s.api.get('/ai/conversations') as List<dynamic>;
        },
        builder: (context, list, reload) => list.isEmpty
            ? const Center(child: Empty('Start practising', 'Tap “New practice” to chat with the AI tutor. It corrects your mistakes and explains them simply.', icon: Icons.chat_bubble_outline))
            : ListView.separated(
                padding: const EdgeInsets.fromLTRB(16, 16, 16, 96),
                itemCount: list.length,
                separatorBuilder: (_, _) => const SizedBox(height: 10),
                itemBuilder: (context, i) {
                  final c = list[i] as Map<String, dynamic>;
                  return Box(
                    onTap: () async {
                      await Navigator.push(context, MaterialPageRoute(builder: (_) => ChatScreen(conversation: c)));
                      reload();
                    },
                    child: Row(children: [
                      const Icon(Icons.forum_outlined, color: Brand.orange),
                      const SizedBox(width: 12),
                      Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                        Text(c['title'] as String, style: const TextStyle(fontWeight: FontWeight.w800)),
                        Muted('${langs[c['learning_language']] ?? c['learning_language']} · ${c['level']}', size: 12),
                      ])),
                      const Icon(Icons.chevron_right),
                    ]),
                  );
                },
              ),
      ),
    );
  }
}

class ChatScreen extends StatefulWidget {
  const ChatScreen({super.key, required this.conversation});
  final Map<String, dynamic> conversation;
  @override
  State<ChatScreen> createState() => _ChatScreenState();
}

class _ChatScreenState extends State<ChatScreen> {
  final _input = TextEditingController();
  final _scroll = ScrollController();
  final _tts = FlutterTts();
  List<Map<String, dynamic>> _messages = [];
  bool _loading = true, _sending = false;
  String? _error;

  String get _id => widget.conversation['id'] as String;
  String get _lang => widget.conversation['learning_language'] as String;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final list = await context.read<Session>().api.get('/ai/conversations/$_id/messages') as List<dynamic>;
      setState(() => _messages = list.cast<Map<String, dynamic>>());
      _toEnd();
    } catch (e) {
      setState(() => _error = errorText(e));
    } finally {
      setState(() => _loading = false);
    }
  }

  void _toEnd() => WidgetsBinding.instance.addPostFrameCallback((_) {
        if (_scroll.hasClients) _scroll.animateTo(_scroll.position.maxScrollExtent, duration: const Duration(milliseconds: 250), curve: Curves.easeOut);
      });

  Future<void> _send() async {
    final text = _input.text.trim();
    if (text.isEmpty || _sending) return;
    setState(() {
      _sending = true;
      _error = null;
    });
    try {
      final out = await context.read<Session>().api.post('/ai/conversations/$_id/messages', {'content': text}) as List<dynamic>;
      _input.clear();
      setState(() => _messages = [..._messages, ...out.cast<Map<String, dynamic>>()]);
      _toEnd();
    } catch (e) {
      setState(() => _error = errorText(e));
    } finally {
      setState(() => _sending = false);
    }
  }

  Future<void> _speak(String text) async {
    await _tts.setLanguage(ttsLang[_lang] ?? 'en-US');
    await _tts.speak(text);
  }

  @override
  void dispose() {
    _tts.stop();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final rtl = _lang == 'ar';
    return Scaffold(
      appBar: AppBar(title: Text(widget.conversation['title'] as String)),
      body: Column(children: [
        Expanded(
          child: _loading
              ? const Center(child: CircularProgressIndicator())
              : ListView.builder(
                  controller: _scroll,
                  padding: const EdgeInsets.all(16),
                  itemCount: _messages.length,
                  itemBuilder: (context, i) {
                    final m = _messages[i];
                    final mine = m['role'] == 'user';
                    final fb = (m['feedback'] as Map?)?.cast<String, dynamic>();
                    return Align(
                      alignment: mine ? Alignment.centerRight : Alignment.centerLeft,
                      child: Container(
                        constraints: BoxConstraints(maxWidth: MediaQuery.of(context).size.width * 0.82),
                        margin: const EdgeInsets.only(bottom: 10),
                        padding: const EdgeInsets.all(12),
                        decoration: BoxDecoration(
                          color: mine ? Brand.orange : Colors.white,
                          borderRadius: BorderRadius.circular(16),
                          border: mine ? null : Border.all(color: Brand.border),
                        ),
                        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                          Text(m['content'] as String, textDirection: rtl && mine ? TextDirection.rtl : null,
                              style: TextStyle(color: mine ? Colors.white : Brand.navy, fontWeight: FontWeight.w600, fontSize: 15)),
                          if (!mine && fb != null) ..._feedback(fb),
                          if (!mine)
                            Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
                              TextButton.icon(onPressed: () => _speak((fb?['correction'] as String?) ?? (m['content'] as String)), icon: const Icon(Icons.volume_up, size: 18), label: const Text('Listen')),
                              TextButton.icon(onPressed: () => reportContent(context, 'ai_message', m['id'] as String), icon: const Icon(Icons.flag_outlined, size: 16, color: Brand.textSecondary),
                                  label: const Text('Report', style: TextStyle(color: Brand.textSecondary))),
                            ]),
                        ]),
                      ),
                    );
                  },
                ),
        ),
        if (_error != null) Padding(padding: const EdgeInsets.symmetric(horizontal: 12), child: ErrorBox(_error!)),
        SafeArea(
          top: false,
          child: Padding(
            padding: const EdgeInsets.all(10),
            child: Row(children: [
              Expanded(child: TextField(key: const Key('chat-input'), controller: _input, minLines: 1, maxLines: 4, maxLength: 4000, textInputAction: TextInputAction.send,
                  onSubmitted: (_) => _send(), decoration: const InputDecoration(hintText: 'Type your message…', counterText: ''))),
              const SizedBox(width: 8),
              IconButton.filled(onPressed: _sending ? null : _send, icon: _sending ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2)) : const Icon(Icons.send),
                  style: IconButton.styleFrom(backgroundColor: Brand.orange)),
            ]),
          ),
        ),
      ]),
    );
  }

  List<Widget> _feedback(Map<String, dynamic> fb) {
    Widget row(String label, String? v, Color c) => v == null || v.isEmpty
        ? const SizedBox.shrink()
        : Padding(padding: const EdgeInsets.only(top: 8), child: Container(
            width: double.infinity,
            padding: const EdgeInsets.all(10),
            decoration: BoxDecoration(color: c.withValues(alpha: 0.08), borderRadius: BorderRadius.circular(10)),
            child: Text.rich(TextSpan(children: [TextSpan(text: '$label  ', style: TextStyle(fontWeight: FontWeight.w900, color: c)), TextSpan(text: v)]))));
    return [
      row('✓ Better:', fb['correction'] as String?, Brand.green),
      row('Why:', fb['explanation'] as String?, Brand.navy),
      row('Tip:', fb['tip'] as String?, Brand.orangeDark),
      row('👉', fb['follow_up_question'] as String?, Brand.navy),
    ];
  }
}
