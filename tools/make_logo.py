"""Draw the app's logo into fxapp/assets: logo.svg (the header) and favicon.ico (browser tab, window and exe).

The mark: two price lines crossing on a blue tile, the crossing marked by an orange dot. They are a crossover
strategy's fast and slow lines, and together they make the X of FX. Both files come from the numbers below.

    python tools/make_logo.py        # from the project folder; needs Pillow (requirements-build.txt)
"""
from pathlib import Path

from PIL import Image, ImageDraw

ASSETS = Path(__file__).resolve().parent.parent / "fxapp" / "assets"
GRID = 64                       # design units; the tile fills (2, 2) to (62, 62)
TILE, TILE_R = "#2a78d6", 14    # palette slot 1, the app's accent
# Cubic Bezier curves: start, two controls, end. The fast line rises across the slow one.
SLOW = ("#b7d3f6", [(13, 21), (25, 21), (39, 43), (51, 43)])
FAST = ("#ffffff", [(13, 43), (25, 43), (39, 21), (51, 21)])
LINE = 6.0
RING, RING_R, DOT, DOT_R = "#ffffff", 8.0, "#eb6834", 5.5    # the crossover; orange is palette slot 2
ICO_SIZES = (16, 24, 32, 48, 64, 128, 256)


def svg() -> str:
    def path(p):
        return "M{} {} C{} {} {} {} {} {}".format(*[v for xy in p for v in xy])
    lines = "".join(f'<path d="{path(p)}" fill="none" stroke="{c}" stroke-width="{LINE:g}" stroke-linecap="round"/>'
                    for c, p in (SLOW, FAST))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {GRID} {GRID}" role="img" aria-label="FX Strategy Portfolio">'
            f'<rect x="2" y="2" width="60" height="60" rx="{TILE_R}" fill="{TILE}"/>{lines}'
            f'<circle cx="32" cy="32" r="{RING_R:g}" fill="{RING}"/><circle cx="32" cy="32" r="{DOT_R:g}" fill="{DOT}"/></svg>\n')


def _bezier(p, n: int = 480):
    (x0, y0), (x1, y1), (x2, y2), (x3, y3) = p
    pts = []
    for i in range(n + 1):
        t = i / n
        a, b, c, d = (1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t ** 2, t ** 3
        pts.append((a * x0 + b * x1 + c * x2 + d * x3, a * y0 + b * y1 + c * y2 + d * y3))
    return pts


def raster(px: int, ss: int = 8) -> Image.Image:
    """The mark at px × px: drawn ss times larger, then scaled down for smooth edges."""
    s = px * ss / GRID
    img = Image.new("RGBA", (px * ss, px * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([2 * s, 2 * s, 62 * s, 62 * s], radius=TILE_R * s, fill=TILE)
    r = LINE * s / 2
    for color, p in (SLOW, FAST):  # each stroke is a dense run of round stamps: smooth edges, round caps
        for x, y in _bezier(p):
            d.ellipse([x * s - r, y * s - r, x * s + r, y * s + r], fill=color)
    for color, r in ((RING, RING_R), (DOT, DOT_R)):
        d.ellipse([(32 - r) * s, (32 - r) * s, (32 + r) * s, (32 + r) * s], fill=color)
    return img.resize((px, px), Image.LANCZOS)


def main() -> None:
    (ASSETS / "logo.svg").write_text(svg(), encoding="utf-8")
    images = [raster(px) for px in ICO_SIZES]
    images[-1].save(ASSETS / "favicon.ico", format="ICO", sizes=[(px, px) for px in ICO_SIZES], append_images=images[:-1])
    print(f"wrote {ASSETS / 'logo.svg'} and {ASSETS / 'favicon.ico'} ({', '.join(map(str, ICO_SIZES))} px)")


if __name__ == "__main__":
    main()
