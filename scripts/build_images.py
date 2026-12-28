"""Make the right-sized pictures the website uses, from the original PNGs in pub/ (the asset pack).

    pip install Pillow
    python scripts/build_images.py        # writes the files below into pub/; npm run build copies pub/ to public/

- Logo mark (pub/icons/favicon.png, 512 px): logo-mark-96/192/320.webp for 48/96/160 px on screen, and
  favicon-32/64.png for browser tabs. favicon.png stays for phones' home screens.
- Illustrations: 800 px wide WebP; hero picture: 1200 px wide WebP; badges: 192 px WebP.
WebP at quality 85 looked the same as the originals side by side; 128- and 256-colour PNGs lost the palest shades.
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image

PUB = Path(__file__).resolve().parents[1] / "pub"


def webp(src: Path, width: int, out: Path) -> None:
    im = Image.open(src).convert("RGBA")
    im.resize((width, round(im.size[1] * width / im.size[0])), Image.LANCZOS).save(out, "WEBP", quality=85, method=6)


def main() -> None:
    logo = PUB / "icons/favicon.png"
    for size in (96, 192, 320):
        webp(logo, size, PUB / f"icons/logo-mark-{size}.webp")
    for size in (32, 64):
        Image.open(logo).convert("RGBA").resize((size, size), Image.LANCZOS).save(PUB / f"icons/favicon-{size}.png", optimize=True)
    for f in sorted((PUB / "illustrations").glob("*.png")):
        webp(f, 800, f.with_suffix(".webp"))
    webp(PUB / "images/lisan-saas-hero.png", 1200, PUB / "images/lisan-saas-hero.webp")
    for f in sorted((PUB / "icons").glob("badge-*.png")):
        webp(f, 192, f.with_suffix(".webp"))
    total = sum(p.stat().st_size for p in PUB.rglob("*.webp")) + sum((PUB / f"icons/favicon-{s}.png").stat().st_size for s in (32, 64))
    print(f"Wrote {len(list(PUB.rglob('*.webp'))) + 2} pictures, {total // 1024} kB in total")


if __name__ == "__main__":
    main()
