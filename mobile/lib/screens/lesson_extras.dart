import 'dart:io';

import 'package:flutter/foundation.dart' show kIsWeb;
import 'package:flutter/services.dart';
import 'package:image_picker/image_picker.dart';
import 'package:material_ui/material_ui.dart';
import 'package:path_provider/path_provider.dart';
import 'package:provider/provider.dart';
import 'package:url_launcher/url_launcher.dart';

import '../i18n.dart';
import '../session.dart';
import '../ui.dart';

/// Lesson files, extra free times, invite friends, unread message badges and making group lessons (rc48).

// --- Unread messages badge ---------------------------------------------------------------------------
class MessagesIcon extends StatefulWidget {
  const MessagesIcon({super.key, required this.onPressed});
  final VoidCallback onPressed;
  @override
  State<MessagesIcon> createState() => _MessagesIconState();
}

class _MessagesIconState extends State<MessagesIcon> {
  late Future<dynamic> _count = context.read<Session>().api.get('/messages/unread');  // asked once, and again after Messages closes

  @override
  Widget build(BuildContext context) => FutureBuilder<dynamic>(
        future: _count,
        builder: (context, snap) {
          final n = snap.data is Map ? (snap.data['count'] as int? ?? 0) : 0;
          return IconButton(key: const Key('open-messages'), tooltip: n > 0 ? tr('Messages, {n} new', {'n': n}) : tr('Messages'),
              onPressed: () {
                final api = context.read<Session>().api;
                widget.onPressed();
                setState(() => _count = Future<dynamic>.delayed(const Duration(seconds: 1), () => api.get('/messages/unread')));
              },
              icon: Badge(isLabelVisible: n > 0, label: Text(n > 9 ? '9+' : '$n'), child: const Icon(Icons.chat_bubble_outline)));
        },
      );
}

// --- Lesson files --------------------------------------------------------------------------------------
String fileSize(num bytes) => bytes >= 1024 * 1024 ? '${(bytes / 1024 / 1024).toStringAsFixed(1)} MB' : '${(bytes / 1024).ceil()} KB';

/// The files on a lesson card. Images open in the app; PDF and Word files are saved on the phone and opened with its own app.
/// Tutors can share a photo of a worksheet ([uploadPath]).
class LessonFilesList extends StatefulWidget {
  const LessonFilesList({super.key, required this.files, this.uploadPath});
  final List<dynamic> files;
  final String? uploadPath;
  @override
  State<LessonFilesList> createState() => _LessonFilesListState();
}

class _LessonFilesListState extends State<LessonFilesList> {
  late List<dynamic> _files = List.of(widget.files);
  bool _busy = false;

  Future<void> _open(Map<String, dynamic> f) async {
    final api = context.read<Session>().api;
    final data = await api.bytes('/lesson-files/${f['id']}');
    if (!mounted) return;
    if (data == null) {
      toast(context, 'File not found.', error: true);
      return;
    }
    final type = f['content_type'] as String;
    if (type.startsWith('image/')) {
      await Navigator.push(context, MaterialPageRoute(builder: (_) => Scaffold(appBar: AppBar(title: Text(f['name'] as String)),
          body: InteractiveViewer(child: Center(child: Image.memory(Uint8List.fromList(data)))))));
      return;
    }
    if (kIsWeb) return;
    final dir = await getApplicationDocumentsDirectory();
    final out = File('${dir.path}/lesson-files/${f['id']}-${(f['name'] as String).replaceAll(RegExp(r'[\\/]'), '_')}');
    await out.parent.create(recursive: true);
    await out.writeAsBytes(data, flush: true);
    final opened = await launchUrl(Uri.file(out.path)).catchError((_) => false);
    if (!opened && mounted) toast(context, "Saved on your phone. If it doesn't open, use the Lisan website to open it.");
  }

  Future<void> _upload() async {
    final pick = await ImagePicker().pickImage(source: ImageSource.camera, maxWidth: 2400, maxHeight: 2400, imageQuality: 85);
    if (pick == null || !mounted) return;
    final api = context.read<Session>().api;
    setState(() => _busy = true);
    try {
      final bytes = await pick.readAsBytes();
      final f = await api.postFile(widget.uploadPath!, bytes, 'worksheet-${DateTime.now().millisecondsSinceEpoch}.jpg');
      setState(() => _files = [..._files, f]);
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    }
    if (mounted) setState(() => _busy = false);
  }

  @override
  Widget build(BuildContext context) {
    if (_files.isEmpty && widget.uploadPath == null) return const SizedBox.shrink();
    return Padding(padding: const EdgeInsets.only(top: 8), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      if (_files.isNotEmpty) Text(tr('Lesson files'), style: const TextStyle(fontWeight: FontWeight.w900)),
      for (final f in _files.cast<Map<String, dynamic>>())
        InkWell(onTap: () => _open(f), child: Padding(padding: const EdgeInsets.symmetric(vertical: 4), child: Row(children: [
          Icon((f['content_type'] as String).startsWith('image/') ? Icons.image_outlined : Icons.description_outlined, color: Brand.orange, size: 18),
          const SizedBox(width: 6),
          Expanded(child: Text(f['name'] as String, style: const TextStyle(decoration: TextDecoration.underline, fontWeight: FontWeight.w700))),
          Muted('${fileSize(f['size_bytes'] as num)}${f['for_group'] == true ? ' · ${tr('for the whole group')}' : ''}', size: 11),
        ]))),
      if (widget.uploadPath != null)
        TextButton.icon(key: const Key('share-file'), onPressed: _busy ? null : _upload, icon: const Icon(Icons.photo_camera_outlined),
            label: Text(tr('Share a photo of a worksheet'))),
    ]));
  }
}

// --- Extra free times ----------------------------------------------------------------------------------
class ExtraTimesSection extends StatelessWidget {
  const ExtraTimesSection({super.key});
  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Loader<List<dynamic>>(
      load: () async => await api.get('/tutors/me/extra-times') as List<dynamic>,
      builder: (context, list, reload) => Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        H(tr('Extra free times'), size: 16),
        Muted(tr("Add a one-off free time on a single day, on top of your weekly hours, for example a Saturday morning before exams. Times are in your device's time zone."), size: 12),
        const SizedBox(height: 6),
        for (final x in list.cast<Map<String, dynamic>>())
          Box(child: Row(children: [
            Expanded(child: Text('${when(x['start_at'] as String)} – ${TimeOfDay.fromDateTime(DateTime.parse(x['end_at'] as String).toLocal()).format(context)}'
                '${(x['booked'] as int) > 0 ? ' · ${tr('{n} booked', {'n': x['booked']})}' : ''}', style: const TextStyle(fontWeight: FontWeight.w800))),
            IconButton(tooltip: tr('Remove extra time'), icon: const Icon(Icons.delete_outline), onPressed: () async {
              try {
                await api.delete('/tutors/me/extra-times/${x['id']}');
                reload();
              } catch (e) {
                if (context.mounted) toast(context, errorText(e), error: true);
              }
            }),
          ])),
        OutlinedButton.icon(key: const Key('add-extra'), icon: const Icon(Icons.more_time), label: Text(tr('Add extra time')), onPressed: () async {
          final day = await showDatePicker(context: context, firstDate: DateTime.now(), lastDate: DateTime.now().add(const Duration(days: 60)));
          if (day == null || !context.mounted) return;
          final from = await showTimePicker(context: context, initialTime: const TimeOfDay(hour: 9, minute: 0), helpText: tr('From'));
          if (from == null || !context.mounted) return;
          final to = await showTimePicker(context: context, initialTime: TimeOfDay(hour: (from.hour + 2) % 24, minute: from.minute), helpText: tr('To'));
          if (to == null || !context.mounted) return;
          DateTime at(TimeOfDay t) => DateTime(day.year, day.month, day.day, t.hour, t.minute ~/ 15 * 15);
          try {
            await api.post('/tutors/me/extra-times', {'start_at': at(from).toUtc().toIso8601String(), 'end_at': at(to).toUtc().toIso8601String()});
            if (context.mounted) toast(context, 'Extra free time added. Students can book inside it.');
            reload();
          } catch (e) {
            if (context.mounted) toast(context, errorText(e), error: true);
          }
        }),
      ]),
    );
  }
}

// --- Invite friends ------------------------------------------------------------------------------------
class InviteFriendsScreen extends StatelessWidget {
  const InviteFriendsScreen({super.key});
  @override
  Widget build(BuildContext context) {
    final api = context.read<Session>().api;
    return Scaffold(
      appBar: AppBar(title: Text(tr('Invite friends'))),
      body: Loader<dynamic>(
        load: () => api.get('/referrals/me'),
        builder: (context, me, _) => ListView(padding: const EdgeInsets.all(16), children: [
          Muted(tr('When a friend signs up with your link and has their first paid lesson, you both get {n}% off a lesson.', {'n': me['reward_percent']})),
          const SizedBox(height: 12),
          Box(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(tr('Your code: {code}', {'code': me['code']}), style: const TextStyle(fontWeight: FontWeight.w900, fontSize: 18)),
            SelectableText(me['link'] as String, style: const TextStyle(fontSize: 12)),
            const SizedBox(height: 8),
            FilledButton.icon(key: const Key('copy-invite'), icon: const Icon(Icons.copy), label: Text(tr('Copy link')), onPressed: () async {
              await Clipboard.setData(ClipboardData(text: me['link'] as String));
              if (context.mounted) toast(context, 'Copied');
            }),
          ])),
          const SizedBox(height: 8),
          Muted('${tr('{n} friends joined', {'n': me['invited']})} · ${tr('{n} had their first lesson', {'n': me['rewarded']})}'),
          if ((me['rewards'] as List).isNotEmpty) ...[
            const SizedBox(height: 16),
            H(tr('Your discount codes'), size: 16),
            for (final r in me['rewards'] as List)
              ListTile(contentPadding: EdgeInsets.zero, title: Text(r['code'] as String, style: const TextStyle(fontWeight: FontWeight.w900)),
                  subtitle: Text('${tr('{n}% off', {'n': r['percent']})} · ${r['used'] == true ? tr('used') : r['expired'] == true ? tr('ended') : r['ends_at'] != null ? tr('until {date}', {'date': when(r['ends_at'] as String)}) : ''}')),
            Muted(tr('Type the code next to Pay on a lesson or package.'), size: 12),
          ],
        ]),
      ),
    );
  }
}

// --- Make a group lesson -------------------------------------------------------------------------------
/// Teaching → Group lessons → New group lesson.
Future<bool> newGroupLesson(BuildContext context) async {
  final api = context.read<Session>().api;
  final me = await api.get('/tutors/me') as Map<String, dynamic>?;
  if (me == null || !context.mounted) return false;
  final made = await Navigator.push<bool>(context, MaterialPageRoute(builder: (_) => _NewGroup(me: me)));
  return made == true;
}

class _NewGroup extends StatefulWidget {
  const _NewGroup({required this.me});
  final Map<String, dynamic> me;
  @override
  State<_NewGroup> createState() => _NewGroupState();
}

class _NewGroupState extends State<_NewGroup> {
  final _title = TextEditingController();
  final _about = TextEditingController();
  late final _price = TextEditingController(text: '${(_full * 0.6).round()}');
  DateTime? _start;
  int _duration = 60;
  int _seats = 4;
  late String _subject = (widget.me['subjects'] as List).first as String;
  String _audience = 'adults';
  bool _busy = false;

  int get _full => ((widget.me['hourly_rate'] as num) * _duration / 60).round();

  Future<void> _pickTime() async {
    final day = await showDatePicker(context: context, firstDate: DateTime.now(), lastDate: DateTime.now().add(const Duration(days: 60)));
    if (day == null || !mounted) return;
    final t = await showTimePicker(context: context, initialTime: const TimeOfDay(hour: 10, minute: 0));
    if (t == null) return;
    setState(() => _start = DateTime(day.year, day.month, day.day, t.hour, t.minute ~/ 15 * 15));
  }

  Future<void> _save() async {
    if (_start == null || _title.text.trim().length < 3) {
      toast(context, 'Add a title and choose a day and time.', error: true);
      return;
    }
    setState(() => _busy = true);
    try {
      await context.read<Session>().api.post('/tutors/me/groups', {
        'start_at': _start!.toUtc().toIso8601String(), 'duration_minutes': _duration, 'subject': _subject, 'title': _title.text.trim(),
        'description': _about.text.trim(), 'seats': _seats, 'price_amount': int.tryParse(_price.text.trim()) ?? 0, 'audience': _audience,
      });
      if (!mounted) return;
      toast(context, 'Group lesson added. Students can join it from Find Tutors.');
      Navigator.pop(context, true);
    } catch (e) {
      if (mounted) toast(context, errorText(e), error: true);
    }
    if (mounted) setState(() => _busy = false);
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: Text(tr('New group lesson'))),
        body: ListView(padding: const EdgeInsets.all(16), children: [
          TextField(key: const Key('group-title'), controller: _title, maxLength: 100, decoration: InputDecoration(labelText: tr('Title'), hintText: tr('e.g. Grade 8 fractions practice'))),
          OutlinedButton.icon(key: const Key('group-when'), icon: const Icon(Icons.event), onPressed: _pickTime,
              label: Text(_start == null ? tr('Day and time') : when(_start!.toUtc().toIso8601String()))),
          const SizedBox(height: 10),
          DropdownButtonFormField<int>(initialValue: _duration, decoration: InputDecoration(labelText: tr('Lesson length')),
              items: [for (final d in [30, 60, 90, 120]) DropdownMenuItem(value: d, child: Text(tr('{n} min', {'n': d})))],
              onChanged: (v) => setState(() => _duration = v ?? 60)),
          DropdownButtonFormField<String>(initialValue: _subject, decoration: InputDecoration(labelText: tr('Subject')),
              items: [for (final x in widget.me['subjects'] as List) DropdownMenuItem(value: x as String, child: Text(tr(x)))],
              onChanged: (v) => setState(() => _subject = v ?? _subject)),
          DropdownButtonFormField<int>(initialValue: _seats, decoration: InputDecoration(labelText: tr('Seats')),
              items: [for (final n in [2, 3, 4, 5, 6]) DropdownMenuItem(value: n, child: Text('$n'))], onChanged: (v) => setState(() => _seats = v ?? 4)),
          TextField(key: const Key('group-price'), controller: _price, keyboardType: TextInputType.number,
              decoration: InputDecoration(labelText: tr('Price per student (Birr)'), helperText: tr('At most your one-to-one price: {amount}. 0 = free.', {'amount': birr(_full)}))),
          DropdownButtonFormField<String>(initialValue: _audience, decoration: InputDecoration(labelText: tr('Who can join')), items: [
            DropdownMenuItem(value: 'adults', child: Text(tr('Adults (18+)'))),
            if (widget.me['minors_cleared'] == true) DropdownMenuItem(value: 'children', child: Text(tr('Students under 18 (a parent approves each seat)'))),
          ], onChanged: (v) => setState(() => _audience = v ?? 'adults')),
          TextField(controller: _about, maxLength: 1000, maxLines: 3, decoration: InputDecoration(labelText: tr('What you will cover (optional)'))),
          Muted(tr("Times are in your device's time zone. The time can't overlap your other lessons or time off."), size: 12),
          const SizedBox(height: 12),
          FilledButton(key: const Key('group-save'), onPressed: _busy ? null : _save, child: Text(tr('Add group lesson'))),
        ]),
      );
}
