#!/usr/bin/env python3
"""Draw the extension icons (a smiley) as PNGs, no image libraries needed."""

import math
import os
import struct
import sys
import zlib

SS = 4  # supersampling factor for anti-aliasing
FACE_TOP = (255, 216, 107)
FACE_BOTTOM = (245, 166, 35)
INK = (61, 42, 18)


def write_png(path, width, height, rows):
    raw = b"".join(b"\x00" + bytes(v for px in row for v in px) for row in rows)

    def chunk(tag, data):
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )
    with open(path, "wb") as fh:
        fh.write(png)


def sample(x, y, size):
    """Colour of the icon at (x, y) in a size x size canvas, or None for empty."""
    cx = cy = size / 2
    r = size * 0.47
    dx, dy = x - cx, y - cy
    dist = math.hypot(dx, dy)
    if dist > r:
        return None

    # Eyes
    eye_dx = r * 0.36
    eye_dy = -r * 0.22
    eye_rx, eye_ry = r * 0.115, r * 0.17
    for sx in (-1, 1):
        ex, ey = cx + sx * eye_dx, cy + eye_dy
        if ((x - ex) / eye_rx) ** 2 + ((y - ey) / eye_ry) ** 2 <= 1:
            return INK

    # Smile: lower part of an annulus
    mouth_r = r * 0.62
    thickness = r * 0.115
    my = y - (cy - r * 0.12)
    md = math.hypot(dx, my)
    if abs(md - mouth_r) <= thickness / 2 and my > mouth_r * 0.42:
        return INK

    t = (y - (cy - r)) / (2 * r)
    t = min(1.0, max(0.0, t))
    return tuple(round(FACE_TOP[i] + (FACE_BOTTOM[i] - FACE_TOP[i]) * t) for i in range(3))


def render(size):
    rows = []
    for py in range(size):
        row = []
        for px in range(size):
            acc = [0, 0, 0, 0]
            for sy in range(SS):
                for sx in range(SS):
                    x = px + (sx + 0.5) / SS
                    y = py + (sy + 0.5) / SS
                    color = sample(x, y, size)
                    if color is not None:
                        acc[0] += color[0]
                        acc[1] += color[1]
                        acc[2] += color[2]
                        acc[3] += 255
            n = SS * SS
            alpha = acc[3] // n
            if alpha == 0:
                row.append((0, 0, 0, 0))
            else:
                # Un-premultiply so edges stay the face colour, not dark fringes.
                hits = acc[3] / 255
                row.append((round(acc[0] / hits), round(acc[1] / hits), round(acc[2] / hits), alpha))
        rows.append(row)
    return rows


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else "icons"
    os.makedirs(out_dir, exist_ok=True)
    for size in (16, 32, 48, 128):
        path = os.path.join(out_dir, f"icon{size}.png")
        write_png(path, size, size, render(size))
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
