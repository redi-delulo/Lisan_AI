import 'package:flutter_tts/flutter_tts.dart';
import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../i18n.dart';
import '../session.dart';
import '../ui.dart';
import 'learn.dart' show langName, langs, ttsLang;

/// Listening practice: the AI writes a short passage and 3 questions; the phone reads the passage aloud.
/// Answers are checked on the server. The text is shown only after answering (or if the phone has no voice).
class ListeningScreen extends StatefulWidget {
  const ListeningScreen({super.key, this.tts});
  final FlutterTts? tts;
  @override
  State<ListeningScreen> createState() => _ListeningScreenState();
}

class _ListeningScreenState extends State<ListeningScreen> {
  late final FlutterTts _tts = widget.tts ?? FlutterTts();
  String _lang = 'en', _level = 'beginner';
  Map<String, dynamic>? _ex;
  Map<String, dynamic>? _result;
  final Map<int, String> _choices = {};
  bool _busy = false, _showText = false, _playing = false;
  String? _error;

  @override
  void dispose() {
    _tts.stop();
    super.dispose();
  }

  Future<void> _start() async {
    setState(() { _busy = true; _error = null; _ex = null; _result = null; _choices.clear(); _showText = false; });
    try {
      final s = context.read<Session>();
      final explain = Lang.instance.code; // explanations in the app language
      final ex = await s.api.post('/ai/practice/listening', {'language': _lang, 'level': _level, 'explanation_language': langs.containsKey(explain) ? explain : 'en'});
      setState(() => _ex = ex as Map<String, dynamic>);
    } catch (e) {
      setState(() => _error = errorText(e));
    } finally {
      setState(() => _busy = false);
    }
  }

  Future<void> _play() async {
    if (_playing) {
      await _tts.stop();
      setState(() => _playing = false);
      return;
    }
    final code = ttsLang[_lang] ?? 'en-US';
    final ok = await _tts.isLanguageAvailable(code);
    if (ok != true) {
      if (mounted) {
        toast(context, tr('Your phone has no {language} voice. Showing the text instead.', {'language': langName(_lang)}), error: true);
        setState(() => _showText = true);
      }
      return;
    }
    await _tts.setLanguage(code);
    await _tts.setSpeechRate(0.42);
    _tts.setCompletionHandler(() { if (mounted) setState(() => _playing = false); });
    setState(() => _playing = true);
    await _tts.speak(_ex!['passage'] as String);
  }

  Future<void> _check() async {
    final qs = _ex!['questions'] as List;
    setState(() { _busy = true; _error = null; });
    try {
      final r = await context.read<Session>().api.post('/ai/practice/${_ex!['id']}/listening-answer', {'choices': [for (var i = 0; i < qs.length; i++) _choices[i]]});
      setState(() => _result = r as Map<String, dynamic>);
    } catch (e) {
      setState(() => _error = errorText(e));
    } finally {
      setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final ex = _ex;
    return Scaffold(
      appBar: AppBar(title: Text(tr('Listening'))),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        if (ex == null) ...[
          const Muted('Listen to a short story or dialogue, then answer 3 questions. Your phone reads it aloud, so turn your sound on.', size: 14),
          SizedBox(height: 12),
          DropdownButtonFormField<String>(initialValue: _lang, decoration: InputDecoration(labelText: tr('Language')),
              items: [for (final e in langs.entries) DropdownMenuItem(value: e.key, child: Text(langName(e.key)))], onChanged: (v) => setState(() => _lang = v!)),
          SizedBox(height: 10),
          DropdownButtonFormField<String>(initialValue: _level, decoration: InputDecoration(labelText: tr('Level')),
              items: [DropdownMenuItem(value: 'beginner', child: Text(tr('Beginner'))), DropdownMenuItem(value: 'intermediate', child: Text(tr('Intermediate'))), DropdownMenuItem(value: 'advanced', child: Text(tr('Advanced')))],
              onChanged: (v) => setState(() => _level = v!)),
          const SizedBox(height: 16),
          FilledButton.icon(key: const Key('start-listening'), onPressed: _busy ? null : _start, icon: const Icon(Icons.headphones),
              label: Text(_busy ? tr('Preparing…') : tr('Start listening'))),
        ],
        if (_error != null) Padding(padding: const EdgeInsets.only(top: 12), child: ErrorBox(_error!)),
        if (ex != null) ...[
          Box(child: Row(children: [
            Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              const Muted('Listen', size: 11),
              H(ex['title'] as String, size: 18),
            ])),
            FilledButton.icon(key: const Key('play'), onPressed: _play, icon: Icon(_playing ? Icons.stop : Icons.play_arrow), label: Text(_playing ? tr('Stop') : tr('Play'))),
          ])),
          const SizedBox(height: 8),
          if (_showText || _result != null)
            Box(child: Text((_result?['passage'] ?? ex['passage']) as String, style: const TextStyle(height: 1.5, fontWeight: FontWeight.w600)))
          else
            Align(alignment: AlignmentDirectional.centerStart, child: TextButton.icon(onPressed: () => setState(() => _showText = true), icon: const Icon(Icons.visibility_outlined, size: 18), label: Text(tr("Can't hear it? Show the text")))),
          for (var i = 0; i < (ex['questions'] as List).length; i++) _question(i, (ex['questions'] as List)[i] as Map<String, dynamic>),
          const SizedBox(height: 8),
          if (_result == null)
            FilledButton(key: const Key('check'), onPressed: _busy || _choices.length < (ex['questions'] as List).length ? null : _check, child: Text(tr('Check answers')))
          else ...[
            Box(child: H('${tr('{n} of {total} correct', {'n': _result!['score'], 'total': _result!['total']})}${_result!['score'] == _result!['total'] ? ' — ${tr('great listening!')}' : ''}', size: 16)),
            const SizedBox(height: 8),
            OutlinedButton(onPressed: _busy ? null : _start, child: Text(tr('New listening exercise'))),
          ],
          const SizedBox(height: 8),
          const Muted("AI-written exercise, read aloud by your phone's voice — not an official exam recording.", size: 11),
        ],
      ]),
    );
  }

  Widget _question(int i, Map<String, dynamic> q) {
    final r = _result == null ? null : (_result!['results'] as List)[i] as Map<String, dynamic>;
    return Padding(
      padding: const EdgeInsets.only(top: 14),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Text('${i + 1}. ${q['question']}', style: const TextStyle(fontWeight: FontWeight.w900)),
        RadioGroup<String>(
          groupValue: _choices[i],
          onChanged: (v) { if (_result == null && v != null) setState(() => _choices[i] = v); },
          child: Column(children: [
            for (final o in q['options'] as List)
              RadioListTile<String>(
                value: o as String,
                enabled: _result == null,
                dense: true,
                contentPadding: EdgeInsets.zero,
                title: Text(o, style: TextStyle(fontWeight: FontWeight.w700,
                    color: r == null ? null : o == r['answer'] ? Brand.green : (o == r['choice'] && r['correct'] != true ? Brand.error : null))),
              ),
          ]),
        ),
        if (r != null) Muted('${r['correct'] == true ? '✓' : '✗'} ${r['explanation']}', size: 12),
      ]),
    );
  }
}
