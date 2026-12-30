import 'dart:async';
import 'dart:convert';

import 'package:flutter_webrtc/flutter_webrtc.dart' show Helper;
import 'package:intl/intl.dart';
import 'package:livekit_client/livekit_client.dart' hide Session;
import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import '../call_service.dart';
import '../i18n.dart';
import '../session.dart';
import '../ui.dart';
import '../whiteboard.dart';

/// Joins a LiveKit room with a pass from our backend. Replaceable in tests.
typedef RoomConnector = Future<Room> Function(String url, String token);

Future<Room> liveKitConnect(String url, String token) async {
  final room = Room(roomOptions: const RoomOptions(
    adaptiveStream: true, dynacast: true,
    defaultCameraCaptureOptions: CameraCaptureOptions(params: VideoParametersPresets.h360_169),
    defaultVideoPublishOptions: VideoPublishOptions(simulcast: true),
    // iPhone: LiveKit opens the "Start Broadcast" sheet and publishes once the ScreenShare extension runs.
    defaultScreenShareCaptureOptions: ScreenShareCaptureOptions(useiOSBroadcastExtension: true, params: VideoParametersPresets.screenShareH720FPS15),
  ));
  try {
    await room.connect(url, token);
  } catch (_) {
    await room.dispose();
    rethrow;
  }
  return room;
}

const _chatTopic = 'lisan-chat';
const _chatMax = 500;
// In lessons with a student under 18, contact details stay inside Lisan: no links, emails or phone numbers.
final _contact = RegExp(r'(https?://|www\.|\b[\w.+-]+@[\w-]+\.[\w.-]+|(?:\+|\b)\d[\d\s().-]{6,}\d)', caseSensitive: false);
bool blockedForChild(String text) => _contact.hasMatch(text);

class _ChatLine {
  _ChatLine(this.name, this.role, this.text, this.mine);
  final String name, role, text;
  final bool mine;
}

String _noDevices() => tr('Lisan can\'t use your camera or microphone. Allow them in your phone\'s settings, or join with them off.');

/// A time like "3:50 PM", in the app language (the same style as lesson times).
String _hm(String iso) {
  final d = DateTime.parse(iso).toLocal();
  try {
    return DateFormat('h:mm a', Lang.instance.code).format(d);
  } catch (_) {
    return DateFormat('h:mm a', 'en').format(d);
  }
}

/// The "Join video lesson" button on a lesson card, for confirmed lessons while the room can still open.
class VideoJoinButton extends StatelessWidget {
  const VideoJoinButton({super.key, required this.b, this.connect});
  final Map<String, dynamic> b;
  final RoomConnector? connect;

  @override
  Widget build(BuildContext context) {
    if (b['calls_available'] != true || b['status'] != 'accepted') return const SizedBox.shrink();
    if (!DateTime.now().isBefore(DateTime.parse(b['call_closes_at'] as String))) return const SizedBox.shrink();
    final opens = DateTime.parse(b['call_opens_at'] as String);
    return Padding(padding: const EdgeInsets.only(top: 10), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      FilledButton.icon(
        icon: const Icon(Icons.videocam),
        label: Text(tr('Join video lesson')),
        onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => LessonCallScreen(b: b, connect: connect))),
      ),
      if (DateTime.now().isBefore(opens))
        Padding(padding: const EdgeInsets.only(top: 4), child: Muted(tr('Opens at {time}, 10 minutes before the lesson.', {'time': _hm(b['call_opens_at'] as String)}), size: 12)),
    ]));
  }
}

class LessonCallScreen extends StatefulWidget {
  const LessonCallScreen({super.key, required this.b, this.connect});
  final Map<String, dynamic> b;
  final RoomConnector? connect;
  @override
  State<LessonCallScreen> createState() => _LessonCallScreenState();
}

enum _Phase { ready, joining, inRoom, reconnecting, left, ended }

class _LessonCallScreenState extends State<LessonCallScreen> {
  _Phase _phase = _Phase.ready;
  bool _mic = true, _cam = true;
  String? _error, _note;
  Room? _room;
  EventsListener<RoomEvent>? _events;
  Timer? _closeTimer, _tick;
  final _chat = <_ChatLine>[];
  final _board = Board();
  bool _sharing = false;
  bool _boardOpen = false;
  final _draft = TextEditingController();
  String? _chatNote;

  Map<String, dynamic> get b => widget.b;

  @override
  void initState() {
    super.initState();
    // Data saver: start with the camera off (it can still be switched on before joining).
    _cam = !context.read<Session>().dataSaver;
    _tick = Timer.periodic(const Duration(seconds: 20), (_) { if (mounted && _phase == _Phase.ready) setState(() {}); });
  }

  @override
  void dispose() {
    _tick?.cancel();
    _closeTimer?.cancel();
    _draft.dispose();
    _board.dispose();
    unawaited(_events?.dispose());
    unawaited(_room?.disconnect());
    unawaited(_room?.dispose());
    if (_room != null) unawaited(LessonKeepAlive.stop());
    super.dispose();
  }

  Future<void> _enter(Map<String, dynamic> pass) async {
    final room = await (widget.connect ?? liveKitConnect)(pass['url'] as String, pass['token'] as String);
    _room = room;
    _events = room.createListener()
      ..on<DataReceivedEvent>((e) {
        if (e.topic == boardTopic) {
          try {
            _board.receive(jsonDecode(utf8.decode(e.data)) as Map<String, dynamic>, e.participant?.identity ?? e.participantIdentity);
            if (mounted && !_boardOpen) setState(() {});
          } catch (_) {/* not a board message */}
          return;
        }
        if (e.topic != _chatTopic) return;
        try {
          final text = ((jsonDecode(utf8.decode(e.data)) as Map<String, dynamic>)['text'] as String? ?? '').trim();
          final who = e.participant;
          if (text.isEmpty || !mounted) return;
          setState(() {
            _chat.add(_ChatLine(who?.name ?? '', (who?.identity ?? e.participantIdentity).split(':').first, text.length > _chatMax ? text.substring(0, _chatMax) : text, false));
            if (_chat.length > 100) _chat.removeAt(0);
          });
        } catch (_) {/* not a chat message */}
      })
      ..on<TrackSubscribedEvent>((e) {
        // Data saver: other people's cameras in low quality; a shared screen stays sharp so it can be read.
        if (mounted && context.read<Session>().dataSaver && e.publication.source == TrackSource.camera) {
          unawaited(e.publication.setVideoQuality(VideoQuality.LOW));
        }
      })
      ..on<ParticipantConnectedEvent>((e) {
        // The tutor's board is the one everyone sees: send it to whoever has just joined.
        if (pass['role'] != 'tutor' || _board.items.isEmpty) return;
        for (final part in _board.stateParts()) {
          unawaited(room.localParticipant?.publishData(utf8.encode(jsonEncode(part)), reliable: true, topic: boardTopic, destinationIdentities: [e.participant.identity]));
        }
      })
      ..on<RoomReconnectingEvent>((_) => _set(_Phase.reconnecting))
      ..on<RoomReconnectedEvent>((_) => _set(_Phase.inRoom))
      ..on<RoomDisconnectedEvent>((_) { if (_room == room && _phase != _Phase.ended) _leave(_Phase.left); })
      // Sharing can start late (iPhone: after the broadcast sheet) or stop outside the app (Control Center).
      ..on<LocalTrackPublishedEvent>((e) { if (e.publication.source == TrackSource.screenShareVideo && mounted) setState(() { _sharing = true; _note = null; }); })
      ..on<LocalTrackUnpublishedEvent>((e) { if (e.publication.source == TrackSource.screenShareVideo && mounted) setState(() => _sharing = false); })
      ..on<RoomEvent>((_) { if (mounted) setState(() {}); });
    final ends = DateTime.parse(pass['expires_at'] as String).difference(DateTime.now());
    _closeTimer = Timer(ends.isNegative ? Duration.zero : ends, () => _leave(_Phase.ended));
    _set(_Phase.inRoom);
    try {
      await room.localParticipant?.setMicrophoneEnabled(_mic);
      await room.localParticipant?.setCameraEnabled(_cam);
    } catch (_) {
      if (mounted) setState(() => _note = _noDevices());
    }
    unawaited(LessonKeepAlive.start()); // Android: keep the microphone and camera on when you switch apps
  }

  void _set(_Phase p) { if (mounted) setState(() => _phase = p); }

  Future<void> _join() async {
    final api = context.read<Session>().api;
    setState(() { _phase = _Phase.joining; _error = null; _note = null; });
    Map<String, dynamic> pass;
    try {
      pass = await api.post('/bookings/${b['id']}/call', {'backup': false}) as Map<String, dynamic>;
    } catch (e) {
      if (mounted) setState(() { _error = errorText(e); _phase = _Phase.ready; });
      return;
    }
    try {
      await _enter(pass);
      return;
    } catch (_) {/* the main call server could not be reached */}
    if (pass['has_backup'] == true) {
      if (mounted) setState(() => _note = tr('Trying the backup video server…'));
      try {
        await _enter(await api.post('/bookings/${b['id']}/call', {'backup': true}) as Map<String, dynamic>);
        if (mounted) setState(() => _note = null);
        return;
      } catch (_) {/* fall through */}
    }
    if (mounted) setState(() { _note = null; _error = tr('We couldn\'t connect to the video lesson. Check your internet connection and try again.'); _phase = _Phase.ready; });
  }

  Future<void> _leave([_Phase why = _Phase.left]) async {
    _closeTimer?.cancel();
    final room = _room;
    _room = null;
    _chat.clear();
    _board.clearAll();
    _boardOpen = false;
    _sharing = false;
    await _events?.dispose();
    _events = null;
    await room?.disconnect();
    await room?.dispose();
    unawaited(LessonKeepAlive.stop());
    _set(why);
  }

  Future<void> _sendChat() async {
    final lp = _room?.localParticipant;
    var text = _draft.text.trim();
    if (lp == null || text.isEmpty) return;
    if (text.length > _chatMax) text = text.substring(0, _chatMax);
    if (b['student_is_minor'] == true && blockedForChild(text)) {
      setState(() => _chatNote = tr('Links, phone numbers and email addresses can\'t be sent in lessons with students under 18.'));
      return;
    }
    try {
      await lp.publishData(utf8.encode(jsonEncode({'text': text})), reliable: true, topic: _chatTopic);
      setState(() { _chat.add(_ChatLine(lp.name, b['role'] as String? ?? '', text, true)); _draft.clear(); _chatNote = null; });
    } catch (_) {
      setState(() => _chatNote = tr('The message was not sent. Check your connection and try again.'));
    }
  }

  /// Share this phone's screen. Android asks first ("start recording or casting?"); iPhone shows the
  /// "Start Broadcast" sheet, and sharing begins when they tap it (the event listener above notices).
  Future<void> _toggleShare() async {
    final lp = _room?.localParticipant;
    if (lp == null) return;
    if (PhoneScreenShare.isIPhone()) {
      try {
        await lp.setScreenShareEnabled(!_sharing); // stopping closes the extension's connection, which ends the broadcast
        if (_sharing && mounted) setState(() => _sharing = false);
      } catch (_) {
        if (mounted) setState(() { _sharing = false; _note = tr('Your screen could not be shared. Please try again.'); });
      }
      return;
    }
    try {
      if (_sharing) {
        await lp.setScreenShareEnabled(false);
        if (mounted) setState(() => _sharing = false);
        await LessonKeepAlive.start(); // back to microphone and camera only
        return;
      }
      if (!await Helper.requestCapturePermission()) return; // they pressed Cancel
      await LessonKeepAlive.start(screen: true); // Android 14: the screen-capture service starts after they agree
      await lp.setScreenShareEnabled(true, screenShareCaptureOptions: const ScreenShareCaptureOptions(params: VideoParametersPresets.screenShareH720FPS15));
      if (mounted) setState(() { _sharing = true; _note = null; });
    } catch (_) {
      await LessonKeepAlive.start();
      if (mounted) setState(() { _sharing = false; _note = tr('Your screen could not be shared. Please try again.'); });
    }
  }

  Future<void> _sendBoard(Map<String, dynamic> msg) async {
    final lp = _room?.localParticipant;
    if (lp == null) return;
    _board.receive(msg, lp.identity);
    try {
      await lp.publishData(utf8.encode(jsonEncode(msg)), reliable: true, topic: boardTopic);
    } catch (_) {
      if (mounted) setState(() => _note = tr('The whiteboard could not be sent. Check your connection.'));
    }
  }

  Future<void> _toggle(bool mic) async {
    final lp = _room?.localParticipant;
    if (lp == null) return;
    try {
      if (mic) {
        await lp.setMicrophoneEnabled(!lp.isMicrophoneEnabled());
      } else {
        await lp.setCameraEnabled(!lp.isCameraEnabled());
      }
      _note = null;
    } catch (_) {
      _note = _noDevices();
    }
    if (mounted) setState(() {});
  }

  String _roleOf(Participant p) {
    final fromId = p.identity.split(':').first;
    if (fromId.isNotEmpty) return fromId;
    try { return (jsonDecode(p.metadata ?? '{}') as Map<String, dynamic>)['role'] as String? ?? ''; } catch (_) { return ''; }
  }

  Widget _tile(Participant p, bool local) {
    final pub = p.videoTrackPublications.where((x) => x.source == TrackSource.camera).firstOrNull;
    final track = pub?.track as VideoTrack?;
    final role = {'tutor': tr('Tutor'), 'student': tr('Student'), 'guardian': tr('Parent')}[_roleOf(p)];
    final name = '${p.name}${local ? ' (${tr('you')})' : ''}${role != null ? ' · $role' : ''}';
    return ClipRRect(
      borderRadius: BorderRadius.circular(12),
      child: Container(
        decoration: BoxDecoration(color: Brand.navy, border: p.isSpeaking ? Border.all(color: Brand.orange, width: 3) : null),
        child: AspectRatio(aspectRatio: 16 / 9, child: Stack(fit: StackFit.expand, children: [
          if (track != null && pub?.muted != true)
            VideoTrackRenderer(track, mirrorMode: local ? VideoViewMirrorMode.mirror : VideoViewMirrorMode.off)
          else
            Center(child: CircleAvatar(radius: 28, backgroundColor: Colors.white24, child: Text((p.name.isEmpty ? '?' : p.name[0]).toUpperCase(), style: const TextStyle(color: Colors.white, fontSize: 22, fontWeight: FontWeight.w900)))),
          Positioned(left: 8, right: 8, bottom: 8, child: Row(children: [
            Flexible(child: Container(padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4), color: Colors.black54,
                child: Text(name, overflow: TextOverflow.ellipsis, style: const TextStyle(color: Colors.white, fontSize: 12, fontWeight: FontWeight.w700)))),
            if (!p.isMicrophoneEnabled()) Padding(padding: const EdgeInsets.only(left: 6), child: Semantics(label: tr('Microphone off'), child: const Icon(Icons.mic_off, color: Colors.white, size: 18))),
          ])),
        ])),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final tutorView = b['role'] == 'tutor';
    final other = tutorView ? tr('Student: {name}', {'name': b['student_name']}) : tr('Tutor: {name}', {'name': b['tutor_name']});
    final live = _phase == _Phase.inRoom || _phase == _Phase.reconnecting;
    final room = _room;
    final now = DateTime.now();
    final opens = DateTime.parse(b['call_opens_at'] as String);
    final closes = DateTime.parse(b['call_closes_at'] as String);
    return Scaffold(
      appBar: AppBar(title: Text(tr('Video lesson'))),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        H('${tr(b['subject'] as String)} · ${when(b['start_at'] as String)}', size: 16),
        Muted(other, size: 13),
        const SizedBox(height: 12),
        if (_phase == _Phase.reconnecting) Box(child: Row(children: [const Icon(Icons.wifi_off, color: Brand.orangeDark), const SizedBox(width: 8), Expanded(child: Text(tr('The connection dropped. Reconnecting…')))])),
        if (_error != null) Padding(padding: const EdgeInsets.only(bottom: 8), child: Text(_error!, style: const TextStyle(color: Brand.error, fontWeight: FontWeight.w700))),
        if (_note != null) Padding(padding: const EdgeInsets.only(bottom: 8), child: Text(_note!, style: const TextStyle(color: Brand.navy, fontWeight: FontWeight.w700))),
        if (live && room != null) ...[
          // Someone sharing their screen (from a computer): shown large, first. Sharing from the app isn't offered yet.
          for (final Participant p in <Participant>[...room.remoteParticipants.values])
            for (final pub in p.videoTrackPublications.where((x) => x.source == TrackSource.screenShareVideo && x.track != null && !x.muted))
              Padding(padding: const EdgeInsets.only(bottom: 10), child: ClipRRect(borderRadius: BorderRadius.circular(12), child: Container(color: Colors.black,
                  child: AspectRatio(aspectRatio: 16 / 9, child: Stack(fit: StackFit.expand, children: [
                    VideoTrackRenderer(pub.track as VideoTrack, fit: VideoViewFit.contain),
                    Positioned(left: 8, bottom: 8, child: Container(padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4), color: Colors.black54,
                        child: Text(tr("{name}'s screen", {'name': p.name}), style: const TextStyle(color: Colors.white, fontSize: 12, fontWeight: FontWeight.w700)))),
                  ]))))),
          for (final Participant p in <Participant>[?room.localParticipant, ...room.remoteParticipants.values])
            Padding(padding: const EdgeInsets.only(bottom: 10), child: _tile(p, p == room.localParticipant)),
          if (_sharing) Padding(padding: const EdgeInsets.only(bottom: 10), child: Box(child: Row(children: [
            const Icon(Icons.screen_share, color: Brand.green), const SizedBox(width: 8),
            Expanded(child: Text(tr('You are sharing your screen. Everyone in the lesson can see it.'), style: const TextStyle(fontWeight: FontWeight.w700))),
          ]))),
          if (room.remoteParticipants.isEmpty) Padding(padding: const EdgeInsets.only(bottom: 10), child: Center(child: Muted(tutorView ? tr('Waiting for the student to join…') : tr('Waiting for the tutor to join…')))),
          Wrap(alignment: WrapAlignment.center, spacing: 8, runSpacing: 8, children: [
            OutlinedButton.icon(onPressed: () => _toggle(true), icon: Icon(room.localParticipant?.isMicrophoneEnabled() == true ? Icons.mic : Icons.mic_off),
                label: Text(room.localParticipant?.isMicrophoneEnabled() == true ? tr('Mute') : tr('Unmute'))),
            OutlinedButton.icon(onPressed: () => _toggle(false), icon: Icon(room.localParticipant?.isCameraEnabled() == true ? Icons.videocam : Icons.videocam_off),
                label: Text(room.localParticipant?.isCameraEnabled() == true ? tr('Stop camera') : tr('Start camera'))),
            if (PhoneScreenShare.available() && b['role'] != 'guardian')
              OutlinedButton.icon(onPressed: _toggleShare, icon: Icon(_sharing ? Icons.stop_screen_share_outlined : Icons.screen_share_outlined),
                  label: Text(_sharing ? tr('Stop sharing') : tr('Share screen'))),
            Badge(isLabelVisible: !_boardOpen && _board.unseen > 0, backgroundColor: Brand.orange,
                child: OutlinedButton.icon(onPressed: () => setState(() => _boardOpen = !_boardOpen), icon: const Icon(Icons.draw_outlined), label: Text(tr('Whiteboard')))),
            FilledButton.icon(style: FilledButton.styleFrom(backgroundColor: Brand.error), onPressed: () => _leave(), icon: const Icon(Icons.call_end), label: Text(tr('Leave'))),
          ]),
          if (_boardOpen) ...[
            const SizedBox(height: 14),
            Box(child: WhiteboardView(board: _board, me: room.localParticipant?.identity ?? '', isTutor: b['role'] == 'tutor', send: _sendBoard,
                blockText: (text) => b['student_is_minor'] == true && blockedForChild(text)
                    ? tr('Links, phone numbers and email addresses can\'t be sent in lessons with students under 18.') : null)),
          ],
          const SizedBox(height: 14),
          Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [const Icon(Icons.chat_outlined, color: Brand.navy, size: 20), const SizedBox(width: 6), H(tr('Chat'), size: 15)]),
            const SizedBox(height: 6),
            if (_chat.isEmpty) Muted(tr('Messages are seen by everyone in the room and are not saved.'), size: 12),
            for (final m in _chat)
              Align(
                alignment: m.mine ? AlignmentDirectional.centerEnd : AlignmentDirectional.centerStart,
                child: Container(
                  margin: const EdgeInsets.only(bottom: 6), padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                  constraints: const BoxConstraints(maxWidth: 280),
                  decoration: BoxDecoration(color: m.mine ? Brand.softBlue : const Color(0xFFF1F3F6), borderRadius: BorderRadius.circular(10)),
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text('${m.mine ? tr('you') : m.name}${{'tutor': ' · ${tr('Tutor')}', 'student': ' · ${tr('Student')}', 'guardian': ' · ${tr('Parent')}'}[m.role] ?? ''}',
                        style: const TextStyle(fontSize: 11, fontWeight: FontWeight.w900, color: Brand.navy)),
                    Text(m.text),
                  ]),
                ),
              ),
            if (_chatNote != null) Padding(padding: const EdgeInsets.only(top: 4), child: Text(_chatNote!, style: const TextStyle(color: Brand.error, fontWeight: FontWeight.w700, fontSize: 12))),
            const SizedBox(height: 6),
            Row(children: [
              Expanded(child: TextField(controller: _draft, maxLength: _chatMax, minLines: 1, maxLines: 3, onSubmitted: (_) => _sendChat(),
                  decoration: InputDecoration(hintText: tr('Write a message'), counterText: '', border: const OutlineInputBorder(), isDense: true))),
              const SizedBox(width: 6),
              IconButton.filled(onPressed: _sendChat, tooltip: tr('Send'), icon: const Icon(Icons.send)),
            ]),
          ])),
        ] else Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          if (_phase == _Phase.ended) Padding(padding: const EdgeInsets.only(bottom: 8), child: H(tr('The lesson time is over. The video room is closed.'), size: 14)),
          if (_phase == _Phase.left) Padding(padding: const EdgeInsets.only(bottom: 8), child: H(tr('You left the lesson. You can join again until the lesson ends.'), size: 14)),
          if (!now.isBefore(closes))
            Muted(tr('This lesson has ended, so the video room is closed.'))
          else ...[
            if (now.isBefore(opens)) Padding(padding: const EdgeInsets.only(bottom: 8), child: Muted(tr('The video room opens at {time}, 10 minutes before the lesson.', {'time': _hm(b['call_opens_at'] as String)}))),
            if (b['role'] == 'guardian') Padding(padding: const EdgeInsets.only(bottom: 8), child: Text(tr('You join as your child\'s parent. The tutor and your child will see that you are in the room.'))),
            SwitchListTile(contentPadding: EdgeInsets.zero, title: Text(tr('Microphone on')), value: _mic, onChanged: (v) => setState(() => _mic = v)),
            SwitchListTile(contentPadding: EdgeInsets.zero, title: Text(tr('Camera on')), value: _cam, onChanged: (v) => setState(() => _cam = v)),
            Muted(tr('Slow internet? Join with the camera off: the lesson works well with sound only.'), size: 12),
            const SizedBox(height: 10),
            FilledButton.icon(
              onPressed: _phase == _Phase.joining || now.isBefore(opens) ? null : _join,
              icon: _phase == _Phase.joining ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2)) : const Icon(Icons.videocam),
              label: Text(_phase == _Phase.left ? tr('Join again') : tr('Join video lesson')),
            ),
          ],
          const SizedBox(height: 12),
          Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            const Icon(Icons.verified_user, color: Brand.green, size: 18), const SizedBox(width: 6),
            Expanded(child: Muted(tr('Lessons are not recorded. Your camera and microphone are used only while you are in the room. Only the tutor, the student and the student\'s parent can join.'), size: 12)),
          ]),
        ])),
      ]),
    );
  }
}
