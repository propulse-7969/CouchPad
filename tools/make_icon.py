"""Render the web app's couch mark (index.html #i-couch) to static/couchpad.ico.

Pure standard library, so no imaging dependency is needed. Run: python tools/make_icon.py
"""
import math
import struct
import zlib
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / 'static' / 'couchpad.ico'
SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)
BG = (0x1a, 0x16, 0x13)       # --bg
ACCENT = (0xef, 0x80, 0x48)   # --accent


def arc(cx, cy, r, t0, t1, steps=12):
    return [(cx + r * math.cos(math.radians(t0 + (t1 - t0) * i / steps)),
             cy + r * math.sin(math.radians(t0 + (t1 - t0) * i / steps))) for i in range(steps + 1)]


# The SVG symbol's paths in its 32x22 viewBox, flattened to polylines.
BACK = [(7, 9.5), *arc(10.5, 6.5, 3.5, 180, 270), *arc(21.5, 6.5, 3.5, 270, 360), (25, 9.5)]
SEAT = [*arc(4, 12, 2.5, 270, 360), (6.5, 13.5), (25.5, 13.5), *arc(28, 12, 2.5, 180, 360),
        (30.5, 17.5), (1.5, 17.5), *arc(4, 12, 2.5, 180, 270)]
LEGS = [[(4.5, 17.5), (4.5, 20)], [(27.5, 17.5), (27.5, 20)]]
SEGMENTS = [(a, b) for line in (BACK, SEAT, *LEGS) for a, b in zip(line, line[1:])]


def segment_distance(px, py, a, b):
    (ax, ay), (bx, by) = a, b
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy or 1)))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


def render(size):
    scale = size * .76 / 32                       # couch width as a share of the tile
    ox, oy = (size - 32 * scale) / 2, size / 2 - 11.5 * scale
    half = (2.2 if size >= 32 else 2.8) * scale / 2  # thicker strokes keep 16-24 px legible
    radius, rows = size * .22, []
    for y in range(size):
        row = bytearray([0])
        for x in range(size):
            px, py = x + .5, y + .5
            # Rounded-square background, antialiased by signed distance.
            qx = max(abs(px - size / 2) - (size / 2 - radius), 0)
            qy = max(abs(py - size / 2) - (size / 2 - radius), 0)
            bg = max(0.0, min(1.0, radius - math.hypot(qx, qy) + .5))
            vx, vy = (px - ox) / scale, (py - oy) / scale
            dist = min(segment_distance(vx, vy, a, b) for a, b in SEGMENTS) * scale
            mark = max(0.0, min(1.0, half - dist + .5)) * bg
            row += bytes(round(c0 * (1 - mark) + c1 * mark) for c0, c1 in zip(BG, ACCENT)) + bytes([round(bg * 255)])
        rows.append(bytes(row))
    return png(size, b''.join(rows))


def png(size, raw):
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', size, size, 8, 6, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def main():
    images = [render(s) for s in SIZES]
    header = struct.pack('<HHH', 0, 1, len(images))
    offset, entries = 6 + 16 * len(images), b''
    for size, data in zip(SIZES, images):
        entries += struct.pack('<BBBBHHII', size % 256, size % 256, 0, 0, 1, 32, len(data), offset)
        offset += len(data)
    OUT.write_bytes(header + entries + b''.join(images))
    print(f'Wrote {OUT}')


if __name__ == '__main__':
    main()
