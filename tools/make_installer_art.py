"""Render the setup wizard's images (couch mark on the app's espresso background) as BMPs.

Pure standard library, reusing the icon's geometry. Run: python tools/make_installer_art.py <out-dir>
Writes wizard-large-<scale>.bmp (welcome/finish side panel) and wizard-small-<scale>.bmp (page header)
at 100/150/200 % so the wizard stays sharp on scaled displays.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_icon import ACCENT, BG, SEGMENTS, segment_distance  # noqa: E402

LARGE, SMALL = (164, 314), (55, 55)  # Inno Setup's sizes at 100 %


def draw(width: int, height: int, mark_width: float, centre_y: float) -> list[bytearray]:
    """RGB rows, top-down: the couch line drawing, antialiased, centred horizontally."""
    scale = mark_width / 32
    ox, oy = (width - 32 * scale) / 2, centre_y - 11.5 * scale
    half = 2.2 * scale / 2
    x0, x1 = int(ox - half - 2), int(ox + 32 * scale + half + 2)
    y0, y1 = int(oy - half - 2), int(oy + 22 * scale + half + 2)
    rows = []
    for y in range(height):
        row = bytearray(bytes(BG) * width)
        if y0 <= y <= y1:
            for x in range(max(0, x0), min(width, x1 + 1)):
                vx, vy = (x + .5 - ox) / scale, (y + .5 - oy) / scale
                dist = min(segment_distance(vx, vy, a, b) for a, b in SEGMENTS) * scale
                mark = max(0.0, min(1.0, half - dist + .5))
                if mark:
                    row[x * 3:x * 3 + 3] = bytes(round(c0 * (1 - mark) + c1 * mark) for c0, c1 in zip(BG, ACCENT))
        rows.append(row)
    return rows


def bmp(width: int, height: int, rows: list[bytearray]) -> bytes:
    """24-bit BMP: bottom-up rows, BGR pixels, each row padded to 4 bytes."""
    stride = (width * 3 + 3) & ~3
    lines = []
    for row in reversed(rows):
        bgr = bytearray(row)
        bgr[0::3], bgr[2::3] = row[2::3], row[0::3]  # RGB -> BGR
        lines.append(bytes(bgr) + b'\0' * (stride - width * 3))
    pixels = b''.join(lines)
    header = struct.pack('<2sIHHI', b'BM', 54 + len(pixels), 0, 0, 54)
    info = struct.pack('<IiiHHIIiiII', 40, width, height, 1, 24, 0, len(pixels), 2835, 2835, 0, 0)
    return header + info + pixels


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for percent in (100, 150, 200):
        k = percent / 100
        w, h = round(LARGE[0] * k), round(LARGE[1] * k)
        (out / f'wizard-large-{percent}.bmp').write_bytes(bmp(w, h, draw(w, h, w * .56, h * .42)))
        w, h = round(SMALL[0] * k), round(SMALL[1] * k)
        (out / f'wizard-small-{percent}.bmp').write_bytes(bmp(w, h, draw(w, h, w * .78, h * .5)))
    print(f'Wrote wizard images to {out}')


if __name__ == '__main__':
    main(Path(sys.argv[1] if len(sys.argv) > 1 else 'build/installer-art'))
