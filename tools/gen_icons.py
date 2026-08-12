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


def sample(x, y, cx, cy, r):
    """Colour of the face at (x, y) for a circle of radius r at (cx, cy), or None."""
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


def render(width, height=None, radius=None, background=None):
    """Draw the face centred on a canvas, optionally over an opaque background."""
    height = height or width
    cx, cy = width / 2, height / 2
    r = radius if radius is not None else min(width, height) * 0.47
    rows = []
    for py in range(height):
        row = []
        for px in range(width):
            acc = [0, 0, 0, 0]
            for sy in range(SS):
                for sx in range(SS):
                    x = px + (sx + 0.5) / SS
                    y = py + (sy + 0.5) / SS
                    color = sample(x, y, cx, cy, r)
                    if color is None and background is not None:
                        color = background(x, y, width, height)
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


def promo_background(x, y, width, height):
    """Soft diagonal wash behind the face on the store promo tile."""
    t = min(1.0, max(0.0, (x / width + y / height) / 2))
    top, bottom = (255, 248, 230), (255, 226, 168)
    return tuple(round(top[i] + (bottom[i] - top[i]) * t) for i in range(3))


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else "icons"
    os.makedirs(out_dir, exist_ok=True)
    for size in (16, 32, 48, 128):
        path = os.path.join(out_dir, f"icon{size}.png")
        # The store wants a circular listing icon at 85-90% of the canvas, with
        # the rest transparent padding; toolbar sizes stay full-bleed.
        radius = size * 0.4375 if size == 128 else None
        write_png(path, size, size, render(size, radius=radius))
        print(f"wrote {path}")

    # Chrome Web Store small promo tile — a listing asset, so it is kept out of
    # the icons directory that gets packaged into the extension.
    store_dir = sys.argv[2] if len(sys.argv) > 2 else "store"
    os.makedirs(store_dir, exist_ok=True)
    promo = os.path.join(store_dir, "promo-440x280.png")
    write_png(promo, 440, 280, render(440, 280, radius=95, background=promo_background))
    print(f"wrote {promo}")


if __name__ == "__main__":
    main()
