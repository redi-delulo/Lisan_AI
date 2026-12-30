import 'package:material_ui/material_ui.dart';

import 'i18n.dart';
import 'ui.dart';

/// Globe button for app bars: choose English, አማርኛ or العربية.
class LanguageButton extends StatelessWidget {
  const LanguageButton({super.key});
  @override
  Widget build(BuildContext context) => PopupMenuButton<String>(
        key: const Key('language'),
        tooltip: tr('Language'),
        icon: const Icon(Icons.language, color: Brand.navy),
        initialValue: Lang.instance.code,
        onSelected: Lang.instance.choose,
        itemBuilder: (_) => [
          for (final e in Lang.names.entries)
            PopupMenuItem(value: e.key, child: Row(children: [
              Expanded(child: Text(e.value, style: const TextStyle(fontWeight: FontWeight.w800))),
              if (e.key == Lang.instance.code) const Icon(Icons.check, color: Brand.orange, size: 18),
            ])),
        ],
      );
}

/// Profile card: the app language, with a note that it does not change what is practised.
class LanguageCard extends StatelessWidget {
  const LanguageCard({super.key});
  @override
  Widget build(BuildContext context) => Box(
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Row(children: [const Icon(Icons.language, color: Brand.orange), const SizedBox(width: 8), H('App language', size: 16)]),
          const SizedBox(height: 10),
          Wrap(spacing: 8, runSpacing: 8, children: [
            for (final e in Lang.names.entries)
              ChoiceChip(
                key: Key('lang-${e.key}'),
                label: Text(e.value, style: const TextStyle(fontWeight: FontWeight.w800)),
                selected: e.key == Lang.instance.code,
                onSelected: (_) => Lang.instance.choose(e.key),
              ),
          ]),
          const SizedBox(height: 8),
          const Muted('Menus and buttons use this language. It does not change the language you practise.', size: 12),
        ]),
      );
}
