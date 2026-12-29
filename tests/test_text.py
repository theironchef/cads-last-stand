"""The text families measured again from the font file and the recipes alone.

The font is read by a TrueType reader of its own (tables, contours, quadratic curves), sharing
nothing with cadexact/font.py: the area inside each letter by Green's theorem on its curves,
the lengths by Gauss quadrature, how many pieces and holes each has by which contour lies in
which, and that no two contours of a text meet.
"""
import math
import os
import struct
import unittest
from fractions import Fraction as Q

from cadexact import judge
from tests import independent as I
from tests.test_freeform import measure

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ITEMS = [i for i in judge.load_items().values() if i["subsystem"] == "text"]
GAUSS = [(-0.9739065285171717, 0.0666713443086881), (-0.8650633666889845, 0.1494513491505806),
         (-0.6794095682990244, 0.2190863625159820), (-0.4333953941292472, 0.2692667193099963),
         (-0.1488743389816312, 0.2955242247147529)]
GAUSS += [(-x, w) for x, w in GAUSS]


class Font:
    """Letters of a TrueType file: {contour: [(on, control or None, on), ...]}."""

    def __init__(self, data):
        self.data, self.tables = data, {}
        for k in range(struct.unpack(">H", data[4:6])[0]):
            tag, _, at, n = struct.unpack(">4sLLL", data[12 + 16 * k:28 + 16 * k])
            self.tables[tag.decode()] = data[at:at + n]
        t = self.tables
        self.em = struct.unpack(">H", t["head"][18:20])[0]
        self.long = struct.unpack(">h", t["head"][50:52])[0]
        self.cap = struct.unpack(">h", t["OS/2"][88:90])[0]
        self.hmetrics = struct.unpack(">H", t["hhea"][34:36])[0]
        sub = t["cmap"][struct.unpack(">L", t["cmap"][8:12])[0]:]
        assert struct.unpack(">H", sub[:2])[0] == 4
        n = struct.unpack(">H", sub[6:8])[0] // 2
        row = lambda at: struct.unpack(">%dH" % n, sub[at:at + 2 * n])       # noqa: E731
        self.map = {}
        for end, start, delta, off in zip(row(14), row(16 + 2 * n), row(16 + 4 * n), row(16 + 6 * n)):
            assert off == 0
            for c in range(start, end + 1):
                self.map[c] = (c + delta) & 0xFFFF

    def advance(self, ch):
        g = min(self.map[ord(ch)], self.hmetrics - 1)
        return struct.unpack(">H", self.tables["hmtx"][4 * g:4 * g + 2])[0]

    def contours(self, ch):
        g, loca = self.map[ord(ch)], self.tables["loca"]
        a, b = struct.unpack(">LL", loca[4 * g:4 * g + 8]) if self.long else [2 * v for v in struct.unpack(">HH", loca[2 * g:2 * g + 4])]
        d = self.tables["glyf"][a:b]
        if not d:
            return []
        n = struct.unpack(">h", d[:2])[0]
        ends = struct.unpack(">%dH" % n, d[10:10 + 2 * n])
        at = 10 + 2 * n
        at += 2 + struct.unpack(">H", d[at:at + 2])[0]
        flags = []
        while len(flags) <= ends[-1]:
            f = d[at]
            at += 1
            again = 1
            if f & 8:
                again, at = d[at] + 1, at + 1
            flags += [f] * again
        axes = []
        for short, same in ((2, 16), (4, 32)):
            v, out = 0, []
            for f in flags:
                if f & short:
                    v += d[at] if f & same else -d[at]
                    at += 1
                elif not f & same:
                    v += struct.unpack(">h", d[at:at + 2])[0]
                    at += 2
                out.append(v)
            axes.append(out)
        pts = [(x, y, f & 1) for x, y, f in zip(*axes, flags)]
        out, start = [], 0
        for e in ends:
            c, start = pts[start:e + 1], e + 1
            full = []
            for k, p in enumerate(c):                       # a point is implied between two controls
                if not p[2] and not c[k - 1][2]:
                    full.append(((p[0] + c[k - 1][0]) / 2, (p[1] + c[k - 1][1]) / 2, 1))
                full.append(p)
            while not full[0][2]:
                full.append(full.pop(0))
            full.append(full[0])
            segs, k = [], 0
            while k < len(full) - 1:
                if full[k + 1][2]:
                    segs.append((full[k][:2], None, full[k + 1][:2]))
                    k += 1
                else:
                    segs.append((full[k][:2], full[k + 1][:2], full[k + 2][:2]))
                    k += 2
            out.append(segs)
        return out


def at(seg, t):
    a, c, b = seg
    if c is None:
        return tuple(p + t * (q - p) for p, q in zip(a, b))
    return tuple((1 - t) ** 2 * p + 2 * t * (1 - t) * m + t * t * q for p, m, q in zip(a, c, b))


def rate(seg, t):
    a, c, b = seg
    if c is None:
        return b[0] - a[0], b[1] - a[1]
    return tuple(2 * (1 - t) * (m - p) + 2 * t * (q - m) for p, m, q in zip(a, c, b))


def size(contour):
    """(signed area, length) of a contour."""
    A = L = 0.0
    for s in contour:
        for k in range(8):                                  # eight parts of ten points each
            for x, w in GAUSS:
                t = (k + (x + 1) / 2) / 8
                p, d = at(s, t), rate(s, t)
                A += w / 16 * (p[0] * d[1] - p[1] * d[0]) / 2
                L += w / 16 * math.hypot(*d)
    return A, L


def flat(contour):
    return [at(s, k / 16) for s in contour for k in range(16 if s[1] else 1)]


def inside(p, poly):
    odd = False
    for a, b in zip(poly, poly[1:] + poly[:1]):
        if (a[1] > p[1]) != (b[1] > p[1]) and p[0] < a[0] + (p[1] - a[1]) * (b[0] - a[0]) / (b[1] - a[1]):
            odd = not odd
    return odd


def meet(a, b, c, d):
    """Whether the segments ab and cd share a point."""
    side = lambda p, q, r: (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])     # noqa: E731
    if any(max(a[i], b[i]) < min(c[i], d[i]) or max(c[i], d[i]) < min(a[i], b[i]) for i in (0, 1)):
        return False
    return side(a, b, c) * side(a, b, d) <= 0 and side(c, d, a) * side(c, d, b) <= 0


class Text(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(ROOT, "corpus", "fonts", "last-stand.ttf"), "rb") as f:
            cls.font = Font(f.read())

    def letters(self, text):
        """(area, length, pieces, holes, width) of a text in font units."""
        A = L = wide = 0.0
        pieces = holes = 0
        for ch in text:
            cs = self.font.contours(ch)
            for c in cs:
                a, l = size(c)
                A, L = A - a, L + l                         # outer contours run clockwise
                if a < 0:
                    pieces += 1
                else:
                    holes += 1
            wide += self.font.advance(ch)
        return A, L, pieces, holes, wide

    def test_the_file(self):
        data = self.font.data
        whole = sum(struct.unpack(">%dL" % (len(data) // 4), data)) & 0xFFFFFFFF
        self.assertEqual(whole, 0xB1B0AFBA)
        self.assertEqual((self.font.em, self.font.cap), (1000, 700))
        for ch in "HMXAI":                                  # capitals are as high as the file says
            ys = [p[1] for c in self.font.contours(ch) for p in flat(c)]
            self.assertEqual((min(ys), max(ys)), (0, 700))

    def test_every_letter_is_simple(self):
        for code in self.font.map:
            if code == 0xFFFF:
                continue
            ch = chr(code)
            polys = [flat(c) for c in self.font.contours(ch)]
            edges = [(k, i, a, b) for k, p in enumerate(polys) for i, (a, b) in enumerate(zip(p, p[1:] + p[:1]))]
            for n, (k, i, a, b) in enumerate(edges):
                for (m, j, c, d) in edges[:n]:
                    near = k == m and (abs(i - j) == 1 or abs(i - j) == len(polys[k]) - 1)
                    self.assertTrue(near or not meet(a, b, c, d), "%r: two sides meet at %s" % (ch, a))
            for p, c in zip(polys, self.font.contours(ch)):
                depth = sum(inside(p[0], q) for q in polys if q is not p)
                self.assertEqual(depth, 1 if size(c)[0] > 0 else 0, repr(ch))
                self.assertTrue(all(0 < x < self.font.advance(ch) for x, _ in p), repr(ch))

    def test_the_answers(self):
        seen = set()
        for it in ITEMS:
            steps = [s for s in it["build"] if s["op"] in ("text", "extrude")]
            block = next((s for s in it["build"] if s["op"] == "box"), None)
            size3 = [float(Q(v)) for v in block["size"]] if block else None
            V = I.mid(it["expected"]["volume"])
            text, k = it["params"]["text"], float(Q(it["params"]["cap"])) / self.font.cap
            A, L, pieces, holes, wide = self.letters(text)
            A, L, wide = A * k * k, L * k, wide * k
            if it["family"] == "text.drawn":                # the drawn outlines are the font's
                prof = steps[0]["profile"]
                got = [measure(o)[:2] for o in prof["outlines"]], [measure(o)[:2] for o in prof["holes"]]
                self.assertEqual((len(got[0]), len(got[1])), (pieces, holes), it["id"])
                self.assertLess(abs(sum(a for a, _ in got[0]) - sum(a for a, _ in got[1]) - A), 1e-9 * A, it["id"])
                self.assertLess(abs(sum(l for g in got for _, l in g) - L), 1e-7 * L, it["id"])
            high = [float(Q(s["d1"])) + float(Q(s["d2"])) for s in steps]
            fam, case = it["family"], it["params"].get("case")
            v = size3[0] * size3[1] * size3[2] if block else 0.0
            sides = 2 * (size3[0] * size3[1] + size3[1] * size3[2] + size3[2] * size3[0]) if block else 0.0
            if case == "halved":
                keep = next(s for s in it["build"] if s.get("name") == "K")
                y = float(Q(keep["min"][1]))
                v = (size3[0] * y * size3[2]) - A * high[0] / 2
                sides = None
            elif fam == "text.plate":
                pad = next((s for s in it["build"] if s.get("name") == "P"), None)
                if pad:
                    p = [float(Q(x)) for x in pad["size"]]
                    d = p[2] / 2 if pad["mode"] == "cut" else p[2]
                    v += (-1 if pad["mode"] == "cut" else 1) * p[0] * p[1] * d
                    sides += 2 * (p[0] + p[1]) * d
            if case != "halved":
                for s, h in zip(steps, high):
                    v += A * h * (-1 if s["mode"] == "cut" else 1)
                    if case != "refilled":
                        sides += L * h
            through = fam == "text.stencil" or it["params"].get("mode") == "through"
            if through:
                sides -= 2 * A
            if not block:
                sides += 2 * A
            self.assertLess(abs(v - V), 1e-9 * V, it["id"])
            if sides is not None:
                S = I.mid(it["expected"]["area"])
                self.assertLess(abs(sides - S), 1e-7 * S, it["id"])
            self.assertEqual(it["expected"]["bodies"], 1 + holes if through else 1 if block else pieces, it["id"])
            if block:                                       # the text keeps inside the face it is on
                self.assertLess(wide, max(size3), it["id"])
            seen.add(fam)
        self.assertEqual(len(seen), 6)


if __name__ == "__main__":
    unittest.main()
