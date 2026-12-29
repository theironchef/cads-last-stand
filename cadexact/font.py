"""The corpus's own font: 35 letters, digits and marks, and the TrueType file that holds them.

A text command takes its letters from a font file, so an exact answer needs a font whose every
outline is known. This one is drawn here, from nothing but the numbers below, so that it may be
handed round with the corpus: `corpus/fonts/last-stand.ttf`, written by `python -m cadexact.gen`.

A letter is a few closed contours. A contour is a chain of corners (x, y) or (x, y, r), in font
units, 1000 to the em with capitals 700 high; a corner with an r is rounded by the quadratic
Bezier curve from r before it to r after it with the corner itself as its control point, which is
the only curve a TrueType outline has. Every r is a multiple of 30, so that the cubic with the same
shape has whole control points as well. Outer contours are listed counter-clockwise, the holes in
a letter (its counters) after them; every contour is simple, holes lie inside, and neighbours
keep apart, so the area of a word is a sum of polygon and parabola areas: rational. The length of
a quadratic curve is not. Its speed |P'| is convex, the length of a vector that moves along a
straight line, so on a uniform grid

    midpoint rule  <=  length  <=  trapezoid rule,

and both are worked out in integers (docs/DERIVATIONS.md, "Text").
"""
import struct
from fractions import Fraction as Q
from functools import lru_cache
from math import isqrt, lcm

from . import bezier as B
from .exact import between, q

EM, CAP, DESCENT, SIDE = 1000, 700, 200, 60
NAME = "Last Stand"
WHY = "font.quadratic_length"


def _box(x0, y0, x1, y1, r=0):
    return [(x0, y0, r), (x1, y0, r), (x1, y1, r), (x0, y1, r)]


_SIX = [[(0, 0, 210), (500, 0, 210), (500, 420, 180), (100, 420), (100, 600, 90), (450, 600), (450, 700), (0, 700, 210)],
        _box(100, 100, 400, 320, 90)]
# letter: (its outer contours, its counters)
GLYPHS = {
    "A": ([[(0, 0), (110, 0), (160, 160), (390, 160), (440, 0), (550, 0), (330, 700), (220, 700)]],
          [[(190, 250), (360, 250), (275, 540)]]),
    "B": ([[(0, 0), (500, 0, 180), (500, 390, 30), (450, 390), (450, 700, 180), (0, 700)]],
          [[(100, 100), (400, 100, 90), (400, 300, 90), (100, 300)], [(100, 400), (350, 400, 90), (350, 600, 90), (100, 600)]]),
    "C": ([[(0, 0, 210), (500, 0, 180), (500, 220), (400, 220), (400, 100, 90), (100, 100, 120), (100, 600, 120),
            (400, 600, 90), (400, 480), (500, 480), (500, 700, 180), (0, 700, 210)]], []),
    "D": ([[(0, 0), (500, 0, 240), (500, 700, 240), (0, 700)]], [[(100, 100), (400, 100, 150), (400, 600, 150), (100, 600)]]),
    "E": ([[(0, 0), (450, 0), (450, 100), (100, 100), (100, 300), (380, 300), (380, 400), (100, 400), (100, 600), (450, 600),
            (450, 700), (0, 700)]], []),
    "F": ([[(0, 0), (100, 0), (100, 300), (380, 300), (380, 400), (100, 400), (100, 600), (450, 600), (450, 700), (0, 700)]], []),
    "G": ([[(0, 0, 210), (500, 0, 180), (500, 360), (280, 360), (280, 260), (400, 260), (400, 100, 90), (100, 100, 120),
            (100, 600, 120), (400, 600, 90), (400, 480), (500, 480), (500, 700, 180), (0, 700, 210)]], []),
    "H": ([[(0, 0), (100, 0), (100, 300), (400, 300), (400, 0), (500, 0), (500, 700), (400, 700), (400, 400), (100, 400),
            (100, 700), (0, 700)]], []),
    "I": ([_box(0, 0, 100, 700)], []),
    "K": ([[(0, 0), (100, 0), (100, 240), (180, 330), (390, 0), (510, 0), (250, 410), (490, 700), (360, 700), (100, 380),
            (100, 700), (0, 700)]], []),
    "L": ([[(0, 0), (420, 0), (420, 100), (100, 100), (100, 700), (0, 700)]], []),
    "M": ([[(0, 0), (100, 0), (100, 500), (300, 180), (500, 500), (500, 0), (600, 0), (600, 700), (500, 700), (300, 370),
            (100, 700), (0, 700)]], []),
    "N": ([[(0, 0), (100, 0), (100, 500), (400, 0), (500, 0), (500, 700), (400, 700), (400, 200), (100, 700), (0, 700)]], []),
    "O": ([_box(0, 0, 500, 700, 210)], [_box(100, 100, 400, 600, 120)]),
    "P": ([[(0, 0), (100, 0), (100, 280), (480, 280, 210), (480, 700, 210), (0, 700)]],
          [[(100, 380), (380, 380, 90), (380, 600, 90), (100, 600)]]),
    "R": ([[(0, 0), (100, 0), (100, 280), (230, 280), (370, 0), (490, 0), (340, 300), (480, 300, 120), (480, 700, 210), (0, 700)]],
          [[(100, 380), (380, 380, 90), (380, 600, 90), (100, 600)]]),
    "S": ([[(0, 0, 180), (500, 0, 210), (500, 400, 180), (100, 400, 60), (100, 600, 60), (400, 600, 60), (400, 500), (500, 500),
            (500, 700, 180), (0, 700, 210), (0, 300, 180), (400, 300, 60), (400, 100, 90), (100, 100, 60), (100, 200), (0, 200)]], []),
    "T": ([[(200, 0), (300, 0), (300, 600), (500, 600), (500, 700), (0, 700), (0, 600), (200, 600)]], []),
    "U": ([[(0, 0, 210), (500, 0, 210), (500, 700), (400, 700), (400, 100, 120), (100, 100, 120), (100, 700), (0, 700)]], []),
    "V": ([[(220, 0), (330, 0), (550, 700), (440, 700), (275, 170), (110, 700), (0, 700)]], []),
    "X": ([[(0, 0), (120, 0), (250, 260), (380, 0), (500, 0), (310, 360), (490, 700), (370, 700), (250, 460), (130, 700),
            (10, 700), (190, 360)]], []),
    "Y": ([[(200, 0), (300, 0), (300, 280), (500, 700), (390, 700), (250, 400), (110, 700), (0, 700), (200, 280)]], []),
    "Z": ([[(0, 0), (500, 0), (500, 100), (130, 100), (500, 600), (500, 700), (0, 700), (0, 600), (370, 600), (0, 100)]], []),
    "0": ([_box(0, 0, 440, 700, 180)], [_box(100, 100, 340, 600, 90)]),
    "1": ([[(120, 0), (220, 0), (220, 700), (130, 700), (0, 590), (0, 470), (120, 565)]], []),
    "2": ([[(0, 0), (500, 0), (500, 100), (100, 100), (100, 300, 60), (500, 300, 180), (500, 700, 210), (0, 700, 180), (0, 500),
            (100, 500), (100, 600, 60), (400, 600, 90), (400, 400, 90), (0, 400, 180)]], []),
    "3": ([[(0, 0, 180), (500, 0, 210), (500, 700, 210), (0, 700, 180), (0, 500), (100, 500), (100, 600, 60), (400, 600, 60),
            (400, 400), (150, 400), (150, 300), (400, 300), (400, 100, 60), (100, 100, 60), (100, 200), (0, 200)]], []),
    "4": ([[(300, 0), (400, 0), (400, 160), (500, 160), (500, 260), (400, 260), (400, 700), (300, 700), (0, 260), (0, 160),
            (300, 160)]], [[(120, 260), (300, 260), (300, 520)]]),
    "5": ([[(0, 0, 150), (500, 0, 210), (500, 420, 180), (100, 420), (100, 600), (470, 600), (470, 700), (0, 700), (0, 320),
            (400, 320, 60), (400, 100, 90), (100, 100, 60), (100, 180), (0, 180)]], []),
    "6": ([_SIX[0]], [_SIX[1]]),
    "7": ([[(100, 0), (210, 0), (500, 600), (500, 700), (0, 700), (0, 600), (390, 600)]], []),
    "8": ([_box(0, 0, 500, 700, 210)], [_box(100, 100, 400, 310, 90), _box(100, 410, 400, 600, 90)]),
    "9": tuple([[(500 - p[0], 700 - p[1], *p[2:]) for p in c]] for c in _SIX),
    "-": ([_box(0, 300, 300, 400)], []),
    ".": ([_box(0, 0, 120, 120)], []),
    " ": ([], []),
}


def cubic(piece):
    """The same curve as a cubic, which every sketcher can draw by its control points."""
    if len(piece) != 3:
        return piece
    a, c, b = piece
    mid = lambda e: tuple(x + Q(2, 3) * (y - x) for x, y in zip(e, c))    # noqa: E731
    return a, mid(a), mid(b), b


def _runs(contour):
    """The contour as pieces: lines of two points, quadratic curves of three."""
    n, on = len(contour), []
    for k, c in enumerate(contour):
        x, y = c[:2]
        r = c[2] if len(c) > 2 else 0
        ends = []
        for o in (contour[k - 1], contour[(k + 1) % n]):
            dx, dy = o[0] - x, o[1] - y
            if r and dx and dy:
                raise ValueError("a rounded corner on a slanted side")
            size = abs(dx + dy)
            if r > size:
                raise ValueError("a round longer than its side")
            ends.append((x + dx * r // size, y + dy * r // size) if r else (x, y))
        on.append((ends[0], (x, y), ends[1], r))
    out = []
    for k, (a, c, b, r) in enumerate(on):
        if r:
            out.append((a, c, b))
        nxt = on[(k + 1) % n][0]
        if nxt != b:
            out.append((b, nxt))
    return out


@lru_cache(maxsize=None)
def glyph(ch):
    """(outer outlines, counters, advance width), each outline a counter-clockwise cadexact/bezier
    outline in font units."""
    outer, holes = GLYPHS[ch]
    done = tuple(tuple(B.closed(_runs(c)) for c in cs) for cs in (outer, holes))
    wide = max([p[0] for c in outer for p in c], default=240)
    return done[0], done[1], int(wide) + 2 * SIDE


def width(text, cap):
    """How long the text is with capitals `cap` high, side spaces included."""
    return Q(cap) / CAP * sum(glyph(c)[2] for c in text)


def outlines(text, cap, at=(0, 0)):
    """(outer outlines, counters) of the text on a baseline that starts at `at`."""
    k, x = Q(cap) / CAP, Q(at[0])
    outer, holes = [], []
    for ch in text:
        o, h, adv = glyph(ch)
        for src, dst in ((o, outer), (h, holes)):
            dst += [B.freeze([[(x + k * (SIDE + p[0]), Q(at[1]) + k * p[1]) for p in piece] for piece in c]) for c in src]
        x += k * adv
    return outer, holes


@lru_cache(maxsize=None)
def _quadratic(piece, n=2000):
    """Bounds on the length of a quadratic Bezier curve (font units, whole numbers)."""
    (x0, y0), (x1, y1), (x2, y2) = piece
    a, b = (2 * (x1 - x0), 2 * (y1 - y0)), (2 * (x2 - x1), 2 * (y2 - y1))
    d = lcm(*(Q(v).denominator for v in a + b))
    a, b = [int(v * d) for v in a], [int(v * d) for v in b]
    s, m = 10 ** 12, 2 * n

    def speed2(j):                     # (m d |P'|)^2 at the parameter j / m
        return sum((u * (m - j) + v * j) ** 2 for u, v in zip(a, b)) * s * s
    low = sum(isqrt(speed2(2 * k + 1)) for k in range(n))
    high = sum((isqrt(speed2(2 * k)) + 1) * (1 if k in (0, n) else 2) for k in range(n + 1))
    return Q(low, s * m * d * n), Q(high, 2 * s * m * d * n)


def length(outline, scale=1):
    """The length of a glyph outline drawn `scale` times as large."""
    lo = hi = Q(0)
    straight = q(0)
    for p in outline:
        if len(p) == 2:
            straight = straight + B.length(p)
        else:
            a, b = _quadratic(p)
            lo, hi = lo + a, hi + b
    return (straight + between(lo, hi, WHY) if hi else straight) * Q(scale)


def measures(text, cap):
    """(area, the length of every outline) of the text with capitals `cap` high."""
    k = Q(cap) / CAP
    area, rim = Q(0), q(0)
    for ch in text:
        o, h, _ = glyph(ch)
        area += sum(B.area(c) for c in o) - sum(B.area(c) for c in h)
        for c in o + h:
            rim = rim + length(c)
    return area * k * k, rim * k


# --- the TrueType file --------------------------------------------------------------------

def _points(outline, clockwise):
    """(x, y, on the curve) round a contour; TrueType fills to the right of a contour, so an
    outer one runs clockwise and a counter the other way."""
    pts = []
    for p in outline:
        pts.append((int(p[0][0]) + SIDE, int(p[0][1]), 1))
        if len(p) == 3:
            pts.append((int(p[1][0]) + SIDE, int(p[1][1]), 0))
    return [pts[0]] + pts[:0:-1] if clockwise else pts


def _glyf(contours):
    if not contours:
        return b""
    pts = [p for c in contours for p in c]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    out = struct.pack(">hhhhh", len(contours), min(xs), min(ys), max(xs), max(ys))
    n = -1
    for c in contours:
        n += len(c)
        out += struct.pack(">H", n)
    out += struct.pack(">H", 0) + bytes(p[2] for p in pts)
    for v in (xs, ys):
        out += b"".join(struct.pack(">h", b - a) for a, b in zip([0] + v, v))
    return out + b"\0" * (-len(out) % 4)


def _checksum(data):
    data += b"\0" * (-len(data) % 4)
    return sum(struct.unpack(">%dL" % (len(data) // 4), data)) & 0xFFFFFFFF


def truetype():
    """The font as the bytes of a TrueType file, the same every time."""
    chars = sorted(GLYPHS)
    boxed = [([(0, 0, 1), (0, 700, 1), (400, 700, 1), (400, 0, 1)],)]           # .notdef
    advance, left, big, points, most = [500], [0], [0, 0, 400, 700], 4, 1
    for ch in chars:
        o, h, adv = glyph(ch)
        cs = [_points(c, True) for c in o] + [_points(c, False) for c in h]
        boxed.append(cs)
        pts = [p for c in cs for p in c]
        advance.append(adv)
        left.append(min((p[0] for p in pts), default=0))
        if pts:
            big = [min(big[0], min(p[0] for p in pts)), min(big[1], min(p[1] for p in pts)),
                   max(big[2], max(p[0] for p in pts)), max(big[3], max(p[1] for p in pts))]
        points, most = max(points, len(pts)), max(most, len(cs))
    glyf, loca = b"", [0]
    for cs in boxed:
        glyf += _glyf(list(cs))
        loca.append(len(glyf))
    n = len(boxed)
    right = min(a - max((p[0] for c in cs for p in c), default=0) for a, cs in zip(advance, boxed))
    # cmap: format 4, one segment for each character
    codes = [ord(c) for c in chars] + [0xFFFF]
    deltas = [(k + 1 - c) & 0xFFFF for k, c in enumerate(codes[:-1])] + [1]
    seg = len(codes)
    e = seg.bit_length() - 1
    f4 = struct.pack(">HHHH", 2 * seg, 2 << e, e, 2 * seg - (2 << e))
    f4 += struct.pack(">%dH" % seg, *codes) + b"\0\0" + struct.pack(">%dH" % seg, *codes)
    f4 += struct.pack(">%dH" % seg, *deltas) + b"\0\0" * seg
    f4 = struct.pack(">HHH", 4, len(f4) + 6, 0) + f4
    cmap = struct.pack(">HHHHLHHL", 0, 2, 0, 3, 20, 3, 1, 20) + f4
    names = [(0, "Drawn by cadexact/font.py of cads-last-stand"), (1, NAME), (2, "Regular"), (3, "Last Stand 1.0"), (4, NAME),
             (5, "Version 1.0"), (6, "LastStand-Regular")]
    recs, blob = b"", b""
    for pid, enc, lang, code in ((1, 0, 0, "ascii"), (3, 1, 0x409, "utf-16-be")):
        for k, s in names:
            b = s.encode(code)
            recs += struct.pack(">HHHHHH", pid, enc, lang, k, len(b), len(blob))
            blob += b
    count = 2 * len(names)
    name = struct.pack(">HHH", 0, count, 6 + 12 * count) + recs + blob
    os2 = struct.pack(">HhHHH", 3, sum(advance) // n, 400, 5, 0) + struct.pack(">10h", 650, 600, 0, 75, 650, 600, 0, 350, 50, 300)
    os2 += struct.pack(">h", 0) + bytes(10) + struct.pack(">4L", 1, 0, 0, 0) + b"CDLS"
    os2 += struct.pack(">HHH", 0x40, codes[0], codes[-2]) + struct.pack(">hhhHH", CAP, -DESCENT, 100, CAP + 50, DESCENT)
    os2 += struct.pack(">LL", 1, 0) + struct.pack(">hhHHH", CAP, CAP, 0, 32, 0)
    stamp = 3913056000                # 2028-01-01 in seconds from 1904: a fixed date
    head = struct.pack(">LLLLHHqqhhhhHHhhh", 0x10000, 0x10000, 0, 0x5F0F3CF5, 3, EM, stamp, stamp, *big, 0, 8, 2, 1, 0)
    tables = {
        b"OS/2": os2, b"cmap": cmap, b"glyf": glyf, b"head": head,
        b"hhea": struct.pack(">LhhhHhhhhhhhhhhhH", 0x10000, CAP + 50, -DESCENT, 100, max(advance), min(left), right, big[2],
                             1, 0, 0, 0, 0, 0, 0, 0, n),
        b"hmtx": b"".join(struct.pack(">Hh", a, l) for a, l in zip(advance, left)),
        b"loca": struct.pack(">%dL" % (n + 1), *loca),
        b"maxp": struct.pack(">LHHHHHHHHHHHHHH", 0x10000, n, points, most, 0, 0, 2, 0, 0, 0, 0, 0, 0, 0, 0),
        b"name": name,
        b"post": struct.pack(">LLhhLLLLL", 0x30000, 0, -100, 50, 0, 0, 0, 0, 0),
    }
    k = len(tables)
    e = k.bit_length() - 1
    at = 12 + 16 * k
    top, body = struct.pack(">LHHHH", 0x10000, k, 16 << e, e, 16 * k - (16 << e)), b""
    where = 0
    for tag in sorted(tables):
        d = tables[tag]
        if tag == b"head":
            where = at + len(body)
        top += tag + struct.pack(">LLL", _checksum(d), at + len(body), len(d))
        body += d + b"\0" * (-len(d) % 4)
    whole = bytearray(top + body)
    whole[where + 8:where + 12] = struct.pack(">L", (0xB1B0AFBA - _checksum(bytes(whole))) & 0xFFFFFFFF)
    return bytes(whole)
