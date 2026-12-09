import 'package:material_ui/material_ui.dart';

import 'api.dart';

class Brand {
  static const navy = Color(0xFF082B5F);
  static const orange = Color(0xFFFF6B00);
  static const orangeDark = Color(0xFFFF4D00);
  static const green = Color(0xFF27B83F);
  static const softBlue = Color(0xFFF4F8FF);
  static const border = Color(0xFFE5ECF5);
  static const textSecondary = Color(0xFF5F6F89);
  static const error = Color(0xFFE53935);
}

ThemeData lisanTheme() {
  final base = ThemeData(useMaterial3: true, colorScheme: ColorScheme.fromSeed(seedColor: Brand.orange, primary: Brand.orange, secondary: Brand.navy));
  return base.copyWith(
    scaffoldBackgroundColor: Brand.softBlue,
    appBarTheme: const AppBarTheme(backgroundColor: Colors.white, foregroundColor: Brand.navy, elevation: 0, centerTitle: false,
        titleTextStyle: TextStyle(color: Brand.navy, fontSize: 20, fontWeight: FontWeight.w900)),
    textTheme: base.textTheme.apply(bodyColor: Brand.navy, displayColor: Brand.navy),
    filledButtonTheme: FilledButtonThemeData(style: FilledButton.styleFrom(backgroundColor: Brand.orange, foregroundColor: Colors.white,
        minimumSize: const Size(48, 48), textStyle: const TextStyle(fontWeight: FontWeight.w800), shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)))),
    outlinedButtonTheme: OutlinedButtonThemeData(style: OutlinedButton.styleFrom(foregroundColor: Brand.navy, minimumSize: const Size(48, 44),
        side: const BorderSide(color: Brand.border), textStyle: const TextStyle(fontWeight: FontWeight.w800), shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14)))),
    inputDecorationTheme: InputDecorationTheme(filled: true, fillColor: Colors.white, border: OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: const BorderSide(color: Brand.border)),
        enabledBorder: OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: const BorderSide(color: Brand.border))),
    cardTheme: CardThemeData(color: Colors.white, elevation: 0, margin: EdgeInsets.zero,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(18), side: const BorderSide(color: Brand.border))),
  );
}

class Box extends StatelessWidget {
  const Box({super.key, required this.child, this.padding = const EdgeInsets.all(16), this.onTap});
  final Widget child;
  final EdgeInsets padding;
  final VoidCallback? onTap;
  @override
  Widget build(BuildContext context) => Card(child: InkWell(borderRadius: BorderRadius.circular(18), onTap: onTap, child: Padding(padding: padding, child: child)));
}

class H extends StatelessWidget {
  const H(this.text, {super.key, this.size = 18});
  final String text;
  final double size;
  @override
  Widget build(BuildContext context) => Text(text, style: TextStyle(fontSize: size, fontWeight: FontWeight.w900, color: Brand.navy));
}

class Muted extends StatelessWidget {
  const Muted(this.text, {super.key, this.size = 14});
  final String text;
  final double size;
  @override
  Widget build(BuildContext context) => Text(text, style: TextStyle(fontSize: size, fontWeight: FontWeight.w600, color: Brand.textSecondary));
}

class Pill extends StatelessWidget {
  const Pill(this.text, {super.key, this.color = Brand.navy, this.bg = Brand.softBlue});
  final String text;
  final Color color;
  final Color bg;
  @override
  Widget build(BuildContext context) => Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(99)),
      child: Text(text, style: TextStyle(color: color, fontSize: 12, fontWeight: FontWeight.w800)));
}

class Empty extends StatelessWidget {
  const Empty(this.title, this.text, {super.key, this.icon = Icons.inbox_outlined});
  final String title;
  final String text;
  final IconData icon;
  @override
  Widget build(BuildContext context) => Padding(
      padding: const EdgeInsets.all(24),
      child: Column(mainAxisSize: MainAxisSize.min, children: [
        Icon(icon, size: 44, color: Brand.orange),
        const SizedBox(height: 10),
        H(title),
        const SizedBox(height: 6),
        Text(text, textAlign: TextAlign.center, style: const TextStyle(color: Brand.textSecondary, fontWeight: FontWeight.w600)),
      ]));
}

class ErrorBox extends StatelessWidget {
  const ErrorBox(this.message, {super.key, this.onRetry});
  final String message;
  final VoidCallback? onRetry;
  @override
  Widget build(BuildContext context) => Container(
      width: double.infinity,
      padding: const EdgeInsets.all(14),
      decoration: BoxDecoration(color: const Color(0xFFFFEBEE), borderRadius: BorderRadius.circular(14)),
      child: Row(children: [
        Expanded(child: Text(message, style: const TextStyle(color: Brand.error, fontWeight: FontWeight.w700))),
        if (onRetry != null) TextButton(onPressed: onRetry, child: const Text('Try again')),
      ]));
}

/// Loads data once and shows loading, error (with retry) or the content.
class Loader<T> extends StatefulWidget {
  const Loader({super.key, required this.load, required this.builder});
  final Future<T> Function() load;
  final Widget Function(BuildContext context, T data, VoidCallback reload) builder;
  @override
  State<Loader<T>> createState() => _LoaderState<T>();
}

class _LoaderState<T> extends State<Loader<T>> {
  late Future<T> _future = widget.load();
  void _reload() => setState(() => _future = widget.load());
  @override
  Widget build(BuildContext context) => FutureBuilder<T>(
      future: _future,
      builder: (context, snap) {
        if (snap.connectionState != ConnectionState.done) return const Center(child: Padding(padding: EdgeInsets.all(32), child: CircularProgressIndicator()));
        if (snap.hasError) return Padding(padding: const EdgeInsets.all(16), child: ErrorBox(errorText(snap.error), onRetry: _reload));
        return widget.builder(context, snap.data as T, _reload);
      });
}

String errorText(Object? e) => e is ApiError ? e.message : 'Something went wrong. Please try again.';

void toast(BuildContext context, String text, {bool error = false}) =>
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(text), backgroundColor: error ? Brand.error : Brand.navy));

String birr(num amount) => '${amount.toStringAsFixed(amount == amount.roundToDouble() ? 0 : 2)} Birr';

String when(String iso) {
  final d = DateTime.parse(iso).toLocal();
  const days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
  const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  final h = d.hour % 12 == 0 ? 12 : d.hour % 12;
  return '${days[d.weekday - 1]} ${d.day} ${months[d.month - 1]}, $h:${d.minute.toString().padLeft(2, '0')} ${d.hour < 12 ? 'AM' : 'PM'}';
}
