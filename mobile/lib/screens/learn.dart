import 'package:material_ui/material_ui.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:flutter_tts/flutter_tts.dart';
import 'package:speech_to_text/speech_to_text.dart';
import 'package:provider/provider.dart';

import '../api.dart';
import '../i18n.dart';
import '../session.dart';
import '../ui.dart';
import 'report.dart';

const langs = {'en': 'English', 'ar': 'Arabic (العربية)', 'am': 'Amharic (አማርኛ)'};
/// Language names in the app language (the keys of [langs]).
String langName(String? code) => switch (code) {
      'en' => tr('English'),
      'ar' => tr('Arabic (العربية)'),
      'am' => tr('Amharic (አማርኛ)'),
      _ => code ?? '',
    };
String levelName(String? level) => switch (level) {
      'beginner' => tr('Beginner'),
      'intermediate' => tr('Intermediate'),
      'advanced' => tr('Advanced'),
      _ => level ?? '',
    };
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
            DropdownButtonFormField<String>(initialValue: learn, decoration: InputDecoration(labelText: tr('I want to practise')),
                items: [for (final e in langs.entries) DropdownMenuItem(value: e.key, child: Text(langName(e.key)))], onChanged: (v) => set(() => learn = v!)),
            SizedBox(height: 10),
            DropdownButtonFormField<String>(initialValue: explain, decoration: InputDecoration(labelText: tr('Explain to me in')),
                items: [for (final e in langs.entries) DropdownMenuItem(value: e.key, child: Text(langName(e.key)))], onChanged: (v) => set(() => explain = v!)),
            SizedBox(height: 10),
            DropdownButtonFormField<String>(initialValue: level, decoration: InputDecoration(labelText: tr('My level')),
                items: [DropdownMenuItem(value: 'beginner', child: Text(tr('Beginner'))), DropdownMenuItem(value: 'intermediate', child: Text(tr('Intermediate'))), DropdownMenuItem(value: 'advanced', child: Text(tr('Advanced')))],
                onChanged: (v) => set(() => level = v!)),
            const SizedBox(height: 16),
            FilledButton(onPressed: () => Navigator.pop(ctx, true), child: Text(tr('Start'))),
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
      appBar: AppBar(title: Text(tr('AI Tutor'))),
      floatingActionButton: FloatingActionButton.extended(onPressed: _newChat, icon: const Icon(Icons.add), label: Text(tr('New practice')), backgroundColor: Brand.orange, foregroundColor: Colors.white),
      body: Loader<List<dynamic>>(
        key: ValueKey(_version),
        load: () async {
          final status = await s.api.get('/ai/status');
          if (status['available'] != true) throw ApiError(503, tr('The AI tutor is not available right now. Please try again later.'));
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
                        Muted([langName(c['learning_language'] as String?), levelName(c['level'] as String?)].join(' · '), size: 12),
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
  final _speech = SpeechToText();
  bool _listening = false;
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

  static const _speechLocale = {'en': 'en', 'ar': 'ar', 'am': 'am'};

  /// Speak instead of typing. The phone's own speech service turns the voice into text;
  /// the words go into the box so the learner checks them before sending. Lisan never gets the audio.
  Future<void> _toggleMic() async {
    if (_listening) {
      await _speech.stop();
      setState(() => _listening = false);
      return;
    }
    final want = _speechLocale[_lang];
    if (want == null) {
      toast(context, 'Speaking is not available for this language yet. Please type.', error: true);
      return;
    }
    const store = FlutterSecureStorage();
    if (await store.read(key: 'mic_notice') != '1') {
      if (!mounted) return;
      final ok = await showDialog<bool>(context: context, builder: (ctx) => AlertDialog(
            title: Text(tr('Speak instead of typing')),
            content: Text(tr('Your phone turns your voice into text with its own speech service (Google or Apple). Lisan never receives your voice, only the words. The words appear in the box so you can check them before you send.')),
            actions: [TextButton(onPressed: () => Navigator.pop(ctx, false), child: Text(tr('Not now'))),
              FilledButton(onPressed: () => Navigator.pop(ctx, true), child: Text(tr('Start speaking')))],
          ));
      if (ok != true) return;
      await store.write(key: 'mic_notice', value: '1');
    }
    final ready = await _speech.initialize(
      onStatus: (s) { if ((s == 'done' || s == 'notListening') && mounted) setState(() => _listening = false); },
      onError: (e) { if (mounted) { setState(() => _listening = false); toast(context, e.errorMsg == 'error_no_match' || e.errorMsg == 'error_speech_timeout' ? tr('We did not hear anything. Tap the microphone and speak again.') : tr('Speech-to-text stopped. Please try again or type.'), error: true); } },
    );
    if (!mounted) return;
    if (!ready) {
      toast(context, 'Speech-to-text is not available. Allow the microphone for Lisan in your phone settings, or type instead.', error: true);
      return;
    }
    final locales = await _speech.locales();
    final match = locales.where((l) => l.localeId.toLowerCase().startsWith(want)).toList();
    if (!mounted) return;
    if (match.isEmpty) {
      toast(context, 'Your phone cannot turn speech into text in this language yet. Please type.', error: true);
      return;
    }
    final base = _input.text.trimRight();
    setState(() => _listening = true);
    await _speech.listen(
      listenOptions: SpeechListenOptions(localeId: match.first.localeId, partialResults: true, cancelOnError: true),
      onResult: (r) {
        final words = r.recognizedWords.trim();
        _input.text = base.isEmpty ? words : '$base $words';
        _input.selection = TextSelection.collapsed(offset: _input.text.length);
      },
    );
  }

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
    _speech.cancel();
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
                      alignment: mine ? AlignmentDirectional.centerEnd : AlignmentDirectional.centerStart,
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
                              TextButton.icon(onPressed: () => _speak((fb?['correction'] as String?) ?? (m['content'] as String)), icon: const Icon(Icons.volume_up, size: 18), label: Text(tr('Listen'))),
                              TextButton.icon(onPressed: () => reportContent(context, 'ai_message', m['id'] as String), icon: const Icon(Icons.flag_outlined, size: 16, color: Brand.textSecondary),
                                  label: Text(tr('Report'), style: TextStyle(color: Brand.textSecondary))),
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
              IconButton(key: const Key('mic'), onPressed: _toggleMic, tooltip: _listening ? tr('Stop listening') : tr('Speak instead of typing'),
                  icon: Icon(_listening ? Icons.stop_circle : Icons.mic, color: _listening ? Brand.orange : Brand.navy)),
              Expanded(child: TextField(key: const Key('chat-input'), controller: _input, minLines: 1, maxLines: 4, maxLength: 4000, textInputAction: TextInputAction.send,
                  onSubmitted: (_) => _send(), decoration: InputDecoration(hintText: tr('Type your message…'), counterText: ''))),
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
      row(tr('✓ Better:'), fb['correction'] as String?, Brand.green),
      row(tr('Why:'), fb['explanation'] as String?, Brand.navy),
      row(tr('Tip:'), fb['tip'] as String?, Brand.orangeDark),
      row('👉', fb['follow_up_question'] as String?, Brand.navy),
    ];
  }
}
