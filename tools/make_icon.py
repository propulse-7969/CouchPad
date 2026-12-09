"""Render CouchPad's mark (index.html #i-couch) to static/couchpad.ico.

The mark is a couch silhouette cut from five spectrum stripes, on an ink tile. Pure standard library,
so no imaging dependency is needed. Run: python tools/make_icon.py
"""
import math
import struct
import zlib
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / 'static' / 'couchpad.ico'
SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)

INK = (0x1b, 0x1c, 0x1f)      # --ink (light theme) / icon tile
PAPER = (0xee, 0xee, 0xea)    # --page (light theme)
SPECTRUM = ((0xe4, 0x57, 0x2e), (0xf3, 0xa7, 0x12), (0x29, 0xa3, 0x6a), (0x2e, 0x6f, 0xd8), (0x8a, 0x4f, 0xd1))

# The couch in index.html's 32 x 22 viewBox: (x0, y0, x1, y1, corner radius). Keep the two in step.
BODY = ((8.5, 2, 23.5, 13, 3), (1, 8.8, 7, 19, 2.4), (25, 8.8, 31, 19, 2.4), (6, 12.2, 26, 19, 1))
LEGS = ((3, 19, 5, 21.5, .6), (27, 19, 29, 21.5, .6))
TOP, BOTTOM = 2, 19             # the stripes span the body's height
BAND = (BOTTOM - TOP) / len(SPECTRUM)
GAP = .7                        # unit gap between stripes; dropped at small sizes, where it would blur


def rounded_box(px, py, box):
    """Signed distance from a point to a rounded rectangle (negative inside)."""
    x0, y0, x1, y1, r = box
    qx = abs(px - (x0 + x1) / 2) - ((x1 - x0) / 2 - r)
    qy = abs(py - (y0 + y1) / 2) - ((y1 - y0) / 2 - r)
    return math.hypot(max(qx, 0), max(qy, 0)) + min(max(qx, qy), 0) - r


def coverage(distance_units, scale):
    return max(0.0, min(1.0, .5 - distance_units * scale))


def mark(vx, vy, scale, gaps=True):
    """Colour and coverage of the mark at a point in viewBox units; scale is pixels per unit."""
    body = coverage(min(rounded_box(vx, vy, box) for box in BODY), scale)
    if body:
        band = min(len(SPECTRUM) - 1, max(0, int((vy - TOP) // BAND)))
        if gaps and band < len(SPECTRUM) - 1:
            # Fade out across the gap at the bottom of each stripe but the last.
            into_gap = vy - (TOP + (band + 1) * BAND - GAP)
            body *= max(0.0, min(1.0, .5 - into_gap * scale))
        return SPECTRUM[band], body
    legs = coverage(min(rounded_box(vx, vy, box) for box in LEGS), scale)
    return SPECTRUM[-1], legs


def blend(under, over, amount):
    return tuple(round(a * (1 - amount) + b * amount) for a, b in zip(under, over))


def render(size):
    """RGBA PNG: the mark on a rounded ink tile."""
    scale = size * .74 / 32                      # couch width as a share of the tile
    ox, oy = (size - 32 * scale) / 2, size / 2 - 11.5 * scale
    radius, rows = size * .22, []
    for y in range(size):
        row = bytearray([0])
        for x in range(size):
            px, py = x + .5, y + .5
            qx = max(abs(px - size / 2) - (size / 2 - radius), 0)
            qy = max(abs(py - size / 2) - (size / 2 - radius), 0)
            tile = max(0.0, min(1.0, radius - math.hypot(qx, qy) + .5))
            colour, amount = mark((px - ox) / scale, (py - oy) / scale, scale, gaps=size >= 32)
            row += bytes(blend(INK, colour, amount * tile)) + bytes([round(tile * 255)])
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
