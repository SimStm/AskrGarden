"""Build the AskrGarden icons and logo variants from the source logo files.

A development tool (needs Pillow, so run it with PBRGenerator's environment)::

    ../PBRGenerator/.venv/Scripts/python scripts/make_brand_assets.py

Sources (transparent PNG, as made by the owner): ``docs/brand/source/askrgarden-icon.png`` (the tree, 1:1),
``askrgarden-wordmark.png`` (the lettering) and ``askrgarden-logo.png`` (tree + lettering). Outputs:

* ``docs/brand/``: trimmed logos for the README, each also as ``-dark`` (a thin light outline, for dark backgrounds);
* ``web/public/``: ``favicon.ico`` (16, 32, 48), ``icon-192.png``, ``icon-512.png``, ``apple-touch-icon.png``
  (opaque) and ``manifest.webmanifest``;
* ``packaging/``: ``askrgarden.ico`` and ``askrgarden.icns`` for the released programs;
* ``web/public/brand/``: the icon, the wordmark and the logo for the editor's title bar and About dialog, as drawn.
"""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "docs" / "brand" / "source"
DOCS = ROOT / "docs" / "brand"
PUBLIC = ROOT / "web" / "public"
BRAND = PUBLIC / "brand"
PACKAGING = ROOT / "packaging"
PAPER = (244, 241, 232)  # warm off-white of the brand palette
INK = (21, 23, 27)  # the editor's dark background


def trim(im: Image.Image, pad: float = 0.02) -> Image.Image:
    """Crop to the visible pixels, plus a margin of ``pad`` times the longer side."""
    box = im.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
    im = im.crop(box)
    m = round(max(im.size) * pad)
    out = Image.new("RGBA", (im.width + 2 * m, im.height + 2 * m), (0, 0, 0, 0))
    out.paste(im, (m, m))
    return out


def square(im: Image.Image) -> Image.Image:
    side = max(im.size)
    out = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    out.paste(im, ((side - im.width) // 2, (side - im.height) // 2))
    return out


def outlined(im: Image.Image, width: int) -> Image.Image:
    """The image on a light outline ``width`` pixels wide: readable on a dark background, colours unchanged."""
    pad = width + 2
    base = Image.new("RGBA", (im.width + 2 * pad, im.height + 2 * pad), (0, 0, 0, 0))
    base.paste(im, (pad, pad))
    alpha = base.getchannel("A").point(lambda a: 255 if a > 40 else 0)
    grown = alpha
    step = 5  # several small max filters grow a rounder outline than one big square one
    for _ in range(max(1, width // 2)):
        grown = grown.filter(ImageFilter.MaxFilter(step))
    grown = grown.filter(ImageFilter.GaussianBlur(0.8))
    plate = Image.new("RGBA", base.size, PAPER + (0,))
    plate.putalpha(grown)
    return Image.alpha_composite(plate, base)


def fit(im: Image.Image, height: int | None = None, width: int | None = None) -> Image.Image:
    if height:
        width = round(im.width * height / im.height)
    else:
        height = round(im.height * width / im.width)
    return im.resize((width, height), Image.LANCZOS)


def save(im: Image.Image, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path, optimize=True)
    print(path.relative_to(ROOT), im.size)


def main() -> None:
    icon = square(trim(Image.open(SRC / "askrgarden-icon.png").convert("RGBA"), 0.03))
    word = trim(Image.open(SRC / "askrgarden-wordmark.png").convert("RGBA"))
    logo = trim(Image.open(SRC / "askrgarden-logo.png").convert("RGBA"))

    # README / docs
    save(fit(icon, width=512), DOCS / "askrgarden-icon.png")
    save(fit(logo, width=1600), DOCS / "askrgarden-logo.png")
    save(fit(outlined(fit(logo, width=1600), 6), width=1600), DOCS / "askrgarden-logo-dark.png")
    save(fit(word, width=1600), DOCS / "askrgarden-wordmark.png")
    save(fit(outlined(fit(word, width=1600), 6), width=1600), DOCS / "askrgarden-wordmark-dark.png")

    # app icons: the tree alone; small sizes get a touch of sharpening after the downscale
    def at(n: int) -> Image.Image:
        small = icon.resize((n, n), Image.LANCZOS)
        return small.filter(ImageFilter.UnsharpMask(radius=0.6, percent=60, threshold=0)) if n <= 64 else small

    at(48).save(PUBLIC / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)],
                append_images=[at(16), at(32)])
    print("web/public/favicon.ico")
    save(at(192), PUBLIC / "icon-192.png")
    save(at(512), PUBLIC / "icon-512.png")
    packaging_icons(at)
    touch = Image.new("RGBA", (180, 180), PAPER + (255,))  # iOS draws transparency as black
    touch.alpha_composite(icon.resize((156, 156), Image.LANCZOS), (12, 12))
    save(touch.convert("RGB"), PUBLIC / "apple-touch-icon.png")
    (PUBLIC / "manifest.webmanifest").write_text(json.dumps({
        "name": "AskrGarden",
        "short_name": "AskrGarden",
        "description": "Plant a graph. Grow a tree.",
        "start_url": "/",
        "display": "standalone",
        "background_color": "#15171b",
        "theme_color": "#15171b",
        "icons": [
            {"src": "/icon-192.png", "sizes": "192x192", "type": "image/png"},
            {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png"},
        ],
    }, indent=2) + "\n", encoding="utf-8")
    print("web/public/manifest.webmanifest")

    # editor: title bar (icon 38 px, wordmark 30 px high, 3x for sharp screens) and About dialog
    save(at(128), BRAND / "askrgarden-icon.png")
    save(fit(word, height=96), BRAND / "askrgarden-wordmark.png")
    save(fit(logo, width=1200), BRAND / "askrgarden-logo.png")


def packaging_icons(at) -> None:
    """The released programs' icons (packaging/askrgarden.spec): Windows .ico and macOS .icns, from the tree icon."""
    sizes = [16, 24, 32, 48, 64, 128, 256]
    at(256).save(PACKAGING / "askrgarden.ico", sizes=[(n, n) for n in sizes], append_images=[at(n) for n in sizes[:-1]])
    print("packaging/askrgarden.ico")
    at(512).save(PACKAGING / "askrgarden.icns")
    print("packaging/askrgarden.icns")


if __name__ == "__main__":
    main()
