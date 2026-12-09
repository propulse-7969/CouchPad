"""Render the setup wizard's images (stripe couch mark and spectrum band on the light page colour) as BMPs.

Pure standard library, reusing the icon's geometry. Run: python tools/make_installer_art.py <out-dir>
Writes wizard-large-<scale>.bmp (welcome/finish side panel) and wizard-small-<scale>.bmp (page header)
at 100/150/200 % so the wizard stays sharp on scaled displays.
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_icon import PAPER, SPECTRUM, blend, mark  # noqa: E402

LARGE, SMALL = (164, 314), (55, 55)  # Inno Setup's sizes at 100 %


def draw(width: int, height: int, mark_width: float, centre_y: float, band: int = 0) -> list[bytearray]:
    """RGB rows, top-down: the mark centred horizontally, with an optional spectrum band along the bottom."""
    scale = mark_width / 32
    ox, oy = (width - 32 * scale) / 2, centre_y - 11.5 * scale
    x0, x1, y0, y1 = int(ox) - 2, int(ox + 32 * scale) + 2, int(oy) - 2, int(oy + 22 * scale) + 2
    stripe = band / len(SPECTRUM) if band else 0
    rows = []
    for y in range(height):
        if band and y >= height - band:
            colour = SPECTRUM[min(len(SPECTRUM) - 1, int((y - (height - band)) // stripe))]
            rows.append(bytearray(bytes(colour) * width))
            continue
        row = bytearray(bytes(PAPER) * width)
        if y0 <= y <= y1:
            for x in range(max(0, x0), min(width, x1 + 1)):
                colour, amount = mark((x + .5 - ox) / scale, (y + .5 - oy) / scale, scale, gaps=mark_width >= 32)
                if amount:
                    row[x * 3:x * 3 + 3] = bytes(blend(PAPER, colour, amount))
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
        (out / f'wizard-large-{percent}.bmp').write_bytes(bmp(w, h, draw(w, h, w * .6, h * .4, band=round(30 * k))))
        w, h = round(SMALL[0] * k), round(SMALL[1] * k)
        (out / f'wizard-small-{percent}.bmp').write_bytes(bmp(w, h, draw(w, h, w * .82, h * .5)))
    print(f'Wrote wizard images to {out}')


if __name__ == '__main__':
    main(Path(sys.argv[1] if len(sys.argv) > 1 else 'build/installer-art'))
