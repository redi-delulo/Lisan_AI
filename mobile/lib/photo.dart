import 'dart:typed_data';

import 'package:image_picker/image_picker.dart';
import 'package:material_ui/material_ui.dart';
import 'package:provider/provider.dart';

import 'i18n.dart';
import 'session.dart';
import 'ui.dart';

/// Round avatar: the private profile photo (loaded with the sign-in token) or the first letter of the name.
class PhotoAvatar extends StatefulWidget {
  const PhotoAvatar({super.key, required this.name, required this.photoUrl, this.radius = 30});
  final String name;
  final String? photoUrl;
  final double radius;
  @override
  State<PhotoAvatar> createState() => _PhotoAvatarState();
}

class _PhotoAvatarState extends State<PhotoAvatar> {
  Uint8List? _bytes;
  String? _loadedFor;

  void _load() {
    final url = widget.photoUrl;
    if (url == _loadedFor) return;
    _loadedFor = url;
    if (url == null) {
      setState(() => _bytes = null);
      return;
    }
    context.read<Session>().api.bytes(url).then((b) {
      if (mounted && _loadedFor == url) setState(() => _bytes = b == null ? null : Uint8List.fromList(b));
    });
  }

  @override
  Widget build(BuildContext context) {
    WidgetsBinding.instance.addPostFrameCallback((_) { if (mounted) _load(); });
    return CircleAvatar(
      radius: widget.radius,
      backgroundColor: Brand.orange,
      foregroundColor: Colors.white,
      backgroundImage: _bytes != null ? MemoryImage(_bytes!) : null,
      child: _bytes != null ? null : Text(widget.name.isEmpty ? '?' : widget.name[0], style: TextStyle(fontSize: widget.radius * 0.8, fontWeight: FontWeight.w900)),
    );
  }
}

/// Lets the person take or choose a photo, or remove it. [uploadPath] is /me/photo or /family/children/{id}/photo.
Future<bool> changePhoto(BuildContext context, {required String uploadPath, required bool hasPhoto}) async {
  final choice = await showModalBottomSheet<String>(
    context: context,
    builder: (ctx) => SafeArea(child: Column(mainAxisSize: MainAxisSize.min, children: [
      const Padding(padding: EdgeInsets.fromLTRB(20, 16, 20, 4),
          child: Muted('Only you, a linked parent and Lisan support can see this photo. We keep a small square copy without hidden details such as location.', size: 12)),
      ListTile(leading: const Icon(Icons.photo_camera_outlined), title: Text(tr('Take a photo')), onTap: () => Navigator.pop(ctx, 'camera')),
      ListTile(leading: const Icon(Icons.photo_library_outlined), title: Text(tr('Choose from gallery')), onTap: () => Navigator.pop(ctx, 'gallery')),
      if (hasPhoto) ListTile(leading: const Icon(Icons.delete_outline, color: Brand.error), title: Text(tr('Remove photo')), onTap: () => Navigator.pop(ctx, 'remove')),
    ])),
  );
  if (choice == null || !context.mounted) return false;
  final api = context.read<Session>().api;
  try {
    if (choice == 'remove') {
      await api.delete(uploadPath);
    } else {
      final file = await ImagePicker().pickImage(source: choice == 'camera' ? ImageSource.camera : ImageSource.gallery, maxWidth: 1600, maxHeight: 1600, imageQuality: 90);
      if (file == null) return false;
      await api.putFile(uploadPath, await file.readAsBytes(), file.name);
    }
    if (context.mounted) toast(context, choice == 'remove' ? tr('Photo removed.') : tr('Photo saved.'));
    return true;
  } catch (e) {
    if (context.mounted) toast(context, errorText(e), error: true);
    return false;
  }
}
