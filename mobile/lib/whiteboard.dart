import 'dart:convert';
import 'dart:math' as math;

import 'package:material_ui/material_ui.dart';

import 'i18n.dart';
import 'ui.dart';

/// The lesson whiteboard, the same messages as the website (lib/whiteboard.ts): positions are 0..1 of a 4:3 board,
/// sent over the room's data channel (topic "lisan-board"), never saved.
const boardTopic = 'lisan-board';
const boardColors = ['#1f2a44', '#f97316', '#16a34a', '#dc2626'];
const boardMaxText = 200;
const _maxItems = 2000;
const _partBytes = 12000;

Color _hex(String h) => Color(int.parse('ff${h.substring(1)}', radix: 16));
double _clamp(num n) => (math.min(1, math.max(0, n)) * 1000).round() / 1000;

class BoardItem {
  BoardItem.stroke({required this.id, required this.by, required this.color, this.width = 3, this.erase = false, required this.pts})
      : kind = 'stroke', x = 0, y = 0, text = '';
  BoardItem.text({required this.id, required this.by, required this.color, required this.x, required this.y, required this.text})
      : kind = 'text', width = 0, erase = false, pts = const [];
  final String kind, id, color, text;
  String by;
  final double width, x, y;
  final bool erase;
  final List<List<double>> pts;

  Map<String, dynamic> toJson() => kind == 'stroke'
      ? {'kind': 'stroke', 'id': id, 'by': by, 'color': color, 'width': width, if (erase) 'erase': true, 'pts': pts}
      : {'kind': 'text', 'id': id, 'by': by, 'color': color, 'x': x, 'y': y, 'text': text};

  static BoardItem? fromJson(Object? raw) {
    if (raw is! Map) return null;
    final id = raw['id'], color = raw['color'];
    if (id is! String || id.length > 40 || color is! String || !boardColors.contains(color)) return null;
    if (raw['kind'] == 'stroke' && raw['pts'] is List && raw['width'] is num) {
      final list = raw['pts'] as List;
      if (list.isEmpty || list.length > 600) return null;
      final pts = [
        for (final p in list)
          if (p is List && p.length == 2 && p.every((n) => n is num && n.isFinite)) [_clamp(p[0] as num), _clamp(p[1] as num)]
      ];
      return BoardItem.stroke(id: id, by: '${raw['by'] ?? ''}', color: color, width: math.min(24, math.max(1, (raw['width'] as num).toDouble())), erase: raw['erase'] == true, pts: pts);
    }
    if (raw['kind'] == 'text' && raw['text'] is String && raw['x'] is num && raw['y'] is num) {
      var text = (raw['text'] as String);
      if (text.length > boardMaxText) text = text.substring(0, boardMaxText);
      text = text.trim();
      return text.isEmpty ? null : BoardItem.text(id: id, by: '${raw['by'] ?? ''}', color: color, x: _clamp(raw['x'] as num), y: _clamp(raw['y'] as num), text: text);
    }
    return null;
  }
}

String boardId() => '${math.Random().nextInt(1 << 31).toRadixString(36)}${DateTime.now().millisecondsSinceEpoch.toRadixString(36)}';

/// Fewer points for the same line, kept on the board.
List<List<double>> simplifyStroke(List<List<double>> pts, {double minStep = 0.003}) {
  final out = <List<double>>[];
  for (final p in pts) {
    final q = [_clamp(p[0]), _clamp(p[1])];
    if (out.isEmpty || math.sqrt(math.pow(q[0] - out.last[0], 2) + math.pow(q[1] - out.last[1], 2)) >= minStep) out.add(q);
  }
  if (pts.isNotEmpty && out.length > 1) out[out.length - 1] = [_clamp(pts.last[0]), _clamp(pts.last[1])];
  return out.length > 600 ? out.sublist(0, 600) : out;
}

/// The board's items, changed by messages from the room. `from` is the sender's identity ("tutor:…").
class Board extends ChangeNotifier {
  final items = <BoardItem>[];
  int unseen = 0;

  /// Apply a message; false if it isn't a valid board message from this sender.
  bool receive(Map<String, dynamic> m, String from) {
    switch (m['t']) {
      case 'item':
        final it = BoardItem.fromJson(m['item']);
        if (it == null) return false;
        it.by = from; // an item is always the sender's, whatever it claims
        if (items.any((x) => x.id == it.id)) return true;
        items.add(it);
        unseen++;
      case 'undo':
        items.removeWhere((x) => x.id == m['id'] && x.by == from);
      case 'clear':
        if (!from.startsWith('tutor:')) return false; // only the tutor clears the board
        items.clear();
      case 'state':
        if (!from.startsWith('tutor:') || m['items'] is! List) return false;
        final have = items.map((x) => x.id).toSet();
        items.addAll([for (final raw in m['items'] as List) ?BoardItem.fromJson(raw)].where((x) => !have.contains(x.id)));
      default:
        return false;
    }
    if (items.length > _maxItems) items.removeRange(0, items.length - _maxItems);
    notifyListeners();
    return true;
  }

  void clearAll() {
    items.clear();
    unseen = 0;
    notifyListeners();
  }

  void seen() {
    if (unseen == 0) return;
    unseen = 0;
    notifyListeners();
  }

  /// The board in parts small enough for one data message each, for someone who has just joined.
  List<Map<String, dynamic>> stateParts() {
    final parts = <Map<String, dynamic>>[];
    var part = <Map<String, dynamic>>[];
    var size = 0;
    for (final it in items) {
      final j = it.toJson(), n = jsonEncode(j).length;
      if (part.isNotEmpty && size + n > _partBytes) {
        parts.add({'t': 'state', 'items': part, 'last': false});
        part = [];
        size = 0;
      }
      part.add(j);
      size += n;
    }
    parts.add({'t': 'state', 'items': part, 'last': true});
    return parts;
  }
}

class _BoardPainter extends CustomPainter {
  _BoardPainter(this.items, this.live, this.liveColor, this.liveErase, this.direction) : super();
  final List<BoardItem> items;
  final List<List<double>>? live;
  final String liveColor;
  final bool liveErase;
  final TextDirection direction;

  @override
  void paint(Canvas canvas, Size size) {
    canvas.saveLayer(Offset.zero & size, Paint()); // so the eraser only clears drawings, not the white board
    void stroke(List<List<double>> pts, String color, double width, bool erase) {
      final paint = Paint()
        ..color = erase ? Colors.transparent : _hex(color)
        ..blendMode = erase ? BlendMode.clear : BlendMode.srcOver
        ..strokeWidth = (erase ? width * 4 : width) * size.width / 800
        ..strokeCap = StrokeCap.round
        ..strokeJoin = StrokeJoin.round
        ..style = PaintingStyle.stroke;
      final path = Path()..moveTo(pts.first[0] * size.width, pts.first[1] * size.height);
      for (final p in pts.skip(1)) {
        path.lineTo(p[0] * size.width, p[1] * size.height);
      }
      if (pts.length == 1) path.lineTo(pts.first[0] * size.width + 0.1, pts.first[1] * size.height);
      canvas.drawPath(path, paint);
    }

    for (final it in items) {
      if (it.kind == 'stroke' && it.pts.isNotEmpty) {
        stroke(it.pts, it.color, it.width, it.erase);
      } else if (it.kind == 'text') {
        final tp = TextPainter(
          text: TextSpan(text: it.text, style: TextStyle(color: _hex(it.color), fontSize: size.width / 32, fontWeight: FontWeight.w700)),
          textDirection: direction,
        )..layout(maxWidth: size.width * (1 - it.x) + 1);
        tp.paint(canvas, Offset(it.x * size.width, it.y * size.height));
      }
    }
    if (live != null && live!.isNotEmpty) stroke(live!, liveColor, 3, liveErase);
    canvas.restore();
  }

  @override
  bool shouldRepaint(_BoardPainter old) => true;
}

/// The board with its tools. `send` publishes a message to the room (and it is applied here too).
class WhiteboardView extends StatefulWidget {
  const WhiteboardView({super.key, required this.board, required this.me, required this.isTutor, required this.send, required this.blockText});
  final Board board;
  final String me;
  final bool isTutor;
  final void Function(Map<String, dynamic> msg) send;
  final String? Function(String text) blockText;
  @override
  State<WhiteboardView> createState() => _WhiteboardViewState();
}

class _WhiteboardViewState extends State<WhiteboardView> {
  String _tool = 'pen', _color = boardColors.first;
  List<List<double>>? _live;
  final _text = TextEditingController();
  String? _note;

  @override
  void initState() {
    super.initState();
    widget.board.addListener(_changed);
    WidgetsBinding.instance.addPostFrameCallback((_) => widget.board.seen());
  }

  void _changed() {
    if (mounted) setState(() {});
    widget.board.seen();
  }

  @override
  void dispose() {
    widget.board.removeListener(_changed);
    _text.dispose();
    super.dispose();
  }

  List<double> _at(Offset p, Size s) => [p.dx / s.width, p.dy / s.height];

  void _tap(Offset p, Size s) {
    final value = _text.text.trim();
    if (value.isEmpty) return setState(() => _note = tr('Type your text first, then tap the board where it goes.'));
    final why = widget.blockText(value);
    if (why != null) return setState(() => _note = why);
    final at = _at(p, s);
    widget.send({'t': 'item', 'item': BoardItem.text(id: boardId(), by: widget.me, color: _color, x: at[0], y: at[1],
        text: value.length > boardMaxText ? value.substring(0, boardMaxText) : value).toJson()});
    _text.clear();
    setState(() => _note = null);
  }

  void _end() {
    final pts = _live;
    setState(() => _live = null);
    if (pts == null || pts.isEmpty) return;
    widget.send({'t': 'item', 'item': BoardItem.stroke(id: boardId(), by: widget.me, color: _color, erase: _tool == 'eraser', pts: simplifyStroke(pts)).toJson()});
  }

  @override
  Widget build(BuildContext context) {
    final items = widget.board.items;
    final mine = items.lastWhereOrNull((x) => x.by == widget.me);
    Widget tool(String id, String label, IconData icon) => ChoiceChip(
          avatar: Icon(icon, size: 18), label: Text(tr(label)), selected: _tool == id, showCheckmark: false,
          onSelected: (_) => setState(() { _tool = id; _note = null; }),
        );
    const names = ['Dark blue', 'Orange', 'Green', 'Red'];
    return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
      Wrap(spacing: 6, runSpacing: 6, crossAxisAlignment: WrapCrossAlignment.center, children: [
        tool('pen', 'Pen', Icons.edit),
        tool('eraser', 'Eraser', Icons.auto_fix_normal),
        tool('text', 'Text', Icons.text_fields),
        for (var i = 0; i < boardColors.length; i++)
          Semantics(button: true, selected: _color == boardColors[i], label: tr(names[i]), child: InkWell(
            onTap: () => setState(() => _color = boardColors[i]),
            customBorder: const CircleBorder(),
            child: Container(width: 32, height: 32, decoration: BoxDecoration(color: _hex(boardColors[i]), shape: BoxShape.circle,
                border: Border.all(color: _color == boardColors[i] ? Brand.orange : Colors.white, width: 3))),
          )),
        TextButton.icon(onPressed: mine == null ? null : () => widget.send({'t': 'undo', 'id': mine.id}), icon: const Icon(Icons.undo), label: Text(tr('Undo mine'))),
        if (widget.isTutor)
          TextButton.icon(onPressed: items.isEmpty ? null : () => widget.send({'t': 'clear'}), icon: const Icon(Icons.delete_outline, color: Brand.error),
              label: Text(tr('Clear board'), style: const TextStyle(color: Brand.error))),
      ]),
      if (_tool == 'text')
        Padding(padding: const EdgeInsets.only(top: 6), child: TextField(controller: _text, maxLength: boardMaxText,
            decoration: InputDecoration(hintText: tr('Type, then tap the board where it goes'), counterText: '', border: const OutlineInputBorder(), isDense: true))),
      if (_note != null) Padding(padding: const EdgeInsets.only(top: 4), child: Text(_note!, style: const TextStyle(color: Brand.error, fontWeight: FontWeight.w700, fontSize: 12))),
      const SizedBox(height: 8),
      AspectRatio(aspectRatio: 4 / 3, child: LayoutBuilder(builder: (context, c) {
        final size = Size(c.maxWidth, c.maxHeight);
        return Semantics(label: tr('Whiteboard: {n} items', {'n': items.length}), child: ClipRRect(
          borderRadius: BorderRadius.circular(10),
          child: DecoratedBox(
            decoration: BoxDecoration(color: Colors.white, border: Border.all(color: const Color(0xFFD7DCE5)), borderRadius: BorderRadius.circular(10)),
            child: GestureDetector(
              onTapUp: _tool == 'text' ? (d) => _tap(d.localPosition, size) : null,
              onPanStart: _tool == 'text' ? null : (d) => setState(() => _live = [_at(d.localPosition, size)]),
              onPanUpdate: _tool == 'text' ? null : (d) => setState(() => _live?.add(_at(d.localPosition, size))),
              onPanEnd: _tool == 'text' ? null : (_) => _end(),
              child: CustomPaint(key: const Key('whiteboard-canvas'), size: size, painter: _BoardPainter(items, _live, _color, _tool == 'eraser', Directionality.of(context))),
            ),
          ),
        ));
      })),
      const SizedBox(height: 6),
      Muted(tr('The whiteboard is shared with everyone in the room and is not saved.'), size: 12),
    ]);
  }
}

extension _LastWhere<T> on List<T> {
  T? lastWhereOrNull(bool Function(T) test) {
    for (var i = length - 1; i >= 0; i--) {
      if (test(this[i])) return this[i];
    }
    return null;
  }
}
