"""The angled designs measured again from their recipes alone: the solid is put together here
from the steps, by a second reading that shares nothing with cadexact/fam_angle.py, and its
volume and area are measured by lines through it (tests/independent.py)."""
import unittest
from concurrent.futures import ProcessPoolExecutor
from fractions import Fraction as Q

from cadexact import judge
from cadexact import solid as S
from tests import independent as I
from tests.test_freeform import measure, pieces

ITEMS = [i for i in judge.load_items().values() if i["subsystem"] == "angled"]
AXES = {"+x": (1, 0, 0), "+y": (0, 1, 0), "+z": (0, 0, 1)}


def vec(p):
    return tuple(Q(x) for x in p)


def frame(d):
    """A rotation that takes +Z to the unit vector d: the mirror that swaps the two, after one
    that turns Y over (a cylinder does not mind)."""
    v = (-d[0], -d[1], 1 - d[2])
    vv = sum(x * x for x in v)
    if vv == 0:
        return S.IDENT
    H = [[(1 if i == j else 0) - 2 * v[i] * v[j] / vv for j in range(3)] for i in range(3)]
    return tuple(tuple(H[i][j] * (-1 if j == 1 else 1) for j in range(3)) for i in range(3))


def tool(st):
    if st["op"] == "box":
        lo = vec(st["min"])
        return S.box(lo, tuple(a + b for a, b in zip(lo, vec(st["size"]))))
    if st["op"] == "cylinder":
        d = AXES[st["axis"]] if isinstance(st["axis"], str) else vec(st["axis"])
        assert sum(x * x for x in d) == 1, "the axis is not a unit vector"
        return S.place(S.cyl(Q(st["r"]), Q(st["h"])), vec(st["base"]), frame(tuple(Q(x) for x in d)))
    assert st["op"] == "extrude"
    x, n, o = (vec(st["plane"][k]) for k in ("x", "normal", "point"))
    y = (n[1] * x[2] - n[2] * x[1], n[2] * x[0] - n[0] * x[2], n[0] * x[1] - n[1] * x[0])
    M = tuple((x[i], y[i], n[i]) for i in range(3))
    assert S.is_rotation(M), "the sketch plane is not square"
    prof = st["profile"]
    assert prof["kind"] == "polygon"
    pts = [vec(p) for p in prof["points"]]
    turn = sum(p[0] * q[1] - p[1] * q[0] for p, q in zip(pts, pts[1:] + pts[:1]))
    pts = pts if turn > 0 else pts[::-1]
    walls = [S.half((q[1] - p[1], p[0] - q[0], 0), (q[1] - p[1]) * p[0] + (p[0] - q[0]) * p[1])
             for p, q in zip(pts, pts[1:] + pts[:1])]
    assert all(w[1][0] * v[0] + w[1][1] * v[1] <= w[2] for w in walls for v in pts), "the outline is not convex"
    d1, d2 = Q(st["d1"]), Q(st["d2"])
    lo, hi = [min(p[i] for p in pts) for i in (0, 1)], [max(p[i] for p in pts) for i in (0, 1)]
    return S.place(S.inter(S.box((*lo, -d2), (*hi, d1)), *walls), o, M)


def body(build):
    """The body the steps leave. A last move changes neither volume nor area: it is left out."""
    out, made = None, {}
    for st in build:
        if st["op"] == "move":
            assert st is build[-1]
            continue
        if st["op"] == "pattern_circular":
            assert st["axis"] == {"point": ["0", "0", "0"], "dir": ["0", "0", "1"]}
            turns = {4: ((0, 1), (-1, 0), (0, -1)), 2: ((-1, 0),)}[st["count"]]
            t, mode = made[st["feature"]]
            assert mode == "cut"
            out = S.diff(out, S.union(*[S.place(t, (0, 0, 0), S.rot_axis("z", *t2)) for t2 in turns]))
            continue
        t = tool(st)
        made[st["name"]] = t, st["mode"]
        out = t if st["mode"] == "new" else {"cut": S.diff, "join": S.union}[st["mode"]](out, t)
    return out


def measured(it):
    node = body(it["build"])
    return it["id"], I.chord_volume(node, 200), I.area(node, 120)


def oval(it):
    return any((st.get("profile") or {}).get("kind") == "outline" for st in it["build"])


def one_each():
    """One item of every design but the ovals (test_ovals): at the origin and at size 1 where
    there is one."""
    out = {}
    rank = lambda it: (it["axes"]["pose"] != "origin", it["axes"]["scale"] != "1")
    for it in ITEMS:
        if not oval(it) and (it["design"] not in out or rank(it) < rank(out[it["design"]])):
            out[it["design"]] = it
    return list(out.values())


class Angled(unittest.TestCase):
    def test_volume_and_area_by_lines_through_the_recipe(self):
        its = {it["id"]: it for it in one_each()}
        self.assertEqual(len(its), len({it["design"] for it in ITEMS if not oval(it)}))
        with ProcessPoolExecutor() as pool:
            for name, v, a in pool.map(measured, its.values()):
                e = its[name]["expected"]
                for what, got, tol in (("volume", v, 6e-4), ("area", a, 4e-3)):
                    want = float(I.mid(e[what]))
                    self.assertLess(abs(got - want), tol * want, "%s %s: lines %.9g, closed form %.9g" % (name, what, got, want))

    def test_ovals(self):
        """A free-form section leaning out of the block's top: its area and its girth from the
        control points alone, each times the length of the axis outside (or inside) the top."""
        seen = set()
        for it in ITEMS:
            if not oval(it) or it["axes"]["pose"].startswith("turned"):
                continue
            blk, st = it["build"]
            A, L, first, _ = measure(st["profile"])
            pts = [p for c in pieces(st["profile"]) for p in c]
            flat = sorted((round(x / L, 9) + 0.0, round(y / L, 9) + 0.0) for x, y in pts)
            self.assertEqual(flat, sorted((-x + 0.0, -y + 0.0) for x, y in flat), "%s is not its own half turn" % it["id"])
            a, b, c = (float(Q(x)) for x in blk["size"])
            n, o = st["plane"]["normal"], st["plane"]["point"]
            top = Q(blk["min"][2]) + Q(blk["size"][2])
            t = float((top - Q(o[2])) / Q(n[2]))        # along the axis from the sketch to the top
            join = st["mode"] == "join"
            deep = float(Q(st["d1"])) - t if join else float(Q(st["d2"])) + t
            block, skin = a * b * c, 2 * (a * b + b * c + c * a)
            for key, got in (("volume", block + (1 if join else -1) * A * deep),
                             ("area", skin + L * deep + A - A / float(Q(n[2])))):
                want = float(I.mid(it["expected"][key]))
                self.assertLess(abs(got - want), 1e-9 * want, "%s %s: %.12g, closed form %.12g" % (it["id"], key, got, want))
            seen.add(it["design"])
        self.assertEqual(seen, {it["design"] for it in ITEMS if oval(it)})

    def test_every_direction_is_an_exact_unit_vector(self):
        seen = set()
        for it in ITEMS:
            leaning = 0
            for st in it["build"]:
                d = (st.get("plane") or {}).get("normal") or st.get("axis")
                if st["op"] in ("cylinder", "extrude") and not isinstance(d, str):
                    d = vec(d)
                    self.assertEqual(sum(x * x for x in d), 1, it["id"])
                    leaning += sum(1 for x in d if x) > 1
                    seen.add(d)
            self.assertGreaterEqual(leaning, 1, it["id"])
        self.assertGreaterEqual(len(seen), 20)

    def test_a_square_feature_is_not_taken_for_a_slanted_one(self):
        """The volume the feature would have with its length taken square to the face is a trap
        of its own, outside the band at size 1."""
        n = 0
        for it in ITEMS:
            for name, m in it["traps"].items():
                if "square to the face" in name and it["axes"]["scale"] == "1":
                    self.assertGreater(abs(float(I.mid(m)) - float(I.mid(it["expected"]["volume"]))),
                                       4 * float(it["band"]["volume"]), it["id"])
                    n += 1
        self.assertGreaterEqual(n, 80)


if __name__ == "__main__":
    unittest.main()
