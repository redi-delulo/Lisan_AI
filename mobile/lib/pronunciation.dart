import 'package:just_audio/just_audio.dart';
import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import 'api.dart';
import 'i18n.dart';
import 'session.dart';
import 'ui.dart';

/// Plays a recording from a URL. Tests replace it (there is no audio device in tests).
Future<void> Function(String url) playAudioUrl = _justAudio;

AudioPlayer? _player;

Future<void> _justAudio(String url) async {
  final p = _player ??= AudioPlayer();
  await p.stop();
  await p.setUrl(url);
  await p.play();
}

/// Listen to a reviewer's recording of a Siltigna word. The server gives a link valid for 15 minutes,
/// because audio players cannot send the sign-in.
class PlayPronunciation extends StatefulWidget {
  const PlayPronunciation({super.key, required this.entryId, required this.word});
  final String entryId;
  final String word;
  @override
  State<PlayPronunciation> createState() => _PlayPronunciationState();
}

class _PlayPronunciationState extends State<PlayPronunciation> {
  bool _busy = false;

  Future<void> _play() async {
    setState(() => _busy = true);
    try {
      final r = await context.read<Session>().api.get('/siltigna/entries/${Uri.encodeComponent(widget.entryId)}/audio-link');
      await playAudioUrl('$apiBaseUrl/api/v1${r['path']}');
    } catch (_) {
      if (mounted) toast(context, 'Could not play the recording.', error: true);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => IconButton(
        key: Key('play-${widget.entryId}'),
        tooltip: tr('Listen to {word}', {'word': widget.word}),
        onPressed: _busy ? null : _play,
        icon: _busy
            ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2))
            : const Icon(Icons.volume_up, color: Color(0xFF137A28)),
      );
}
