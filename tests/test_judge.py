"""The judge, the mesh reader and the generator's promises."""
import os
import tempfile
import unittest
from fractions import Fraction as Q

from cadexact import gen, judge, leangen, mesh

ITEMS = judge.load_items()


def first(**want):
    for it in ITEMS.values():
        if all(it.get(k) == v for k, v in want.items()):
            return it
    raise KeyError(want)


def mid(m):
    return float((Q(m["lo"]) + Q(m["hi"])) / 2)


class Judge(unittest.TestCase):
    def test_exact_volume_passes(self):
        it = first(family="bool.hole")
        obs = {"status": "built", "bodies": 1, "volume": mid(it["expected"]["volume"]), "valid": True}
        j = judge.judge(it, obs)
        self.assertEqual(j["verdict"], "exact")
        self.assertTrue(j["pass"])

    def test_the_noop_volume_is_wrong_and_named(self):
        it = next(i for i in ITEMS.values() if "noop" in i.get("traps", {}) and not i["weak"]
                  and i["class"] == "regular")
        obs = {"status": "built", "bodies": 1, "volume": mid(it["traps"]["noop"]), "valid": True}
        j = judge.judge(it, obs)
        self.assertEqual(j["verdict"], "wrong")
        self.assertFalse(j["pass"])
        self.assertIn("noop", " ".join(j["notes"]))

    def test_a_result_thinner_than_the_tolerance_may_vanish(self):
        gone = {"status": "built", "bodies": 0, "valid": True}
        thin = next(i for i in ITEMS.values() if i["class"] == "subtol"
                    and any(a["bodies"] == 0 for a in i["alts"].values()))
        j = judge.judge(thin, gone)
        self.assertEqual(j["verdict"], "snapped")
        self.assertTrue(j["pass"])
        # only when the whole result is that thin: nothing passes for a sliver cut from a body
        for it in ITEMS.values():
            if any(a["bodies"] == 0 for a in (it.get("alts") or {}).values()):
                self.assertEqual(it["class"], "subtol", it["id"])
                self.assertLessEqual(Q(it["expected"]["volume"]["hi"]),
                                     Q("0.00001") * Q(it["expected"]["area"]["hi"]), it["id"])
        thick = first(family="bool.hole")
        j = judge.judge(thick, gone)
        self.assertEqual(j["verdict"], "empty")
        self.assertFalse(j["pass"])

    def test_a_right_body_with_a_wrong_volume_report_is_mismeasured(self):
        it = first(family="bool.steinmetz")
        v = mid(it["expected"]["volume"])
        obs = {"status": "built", "bodies": 1, "volume": v * 1.01, "valid": True,
               "mesh": {"volume": v, "chord": 0.0, "watertight": True, "triangles": 100}}
        j = judge.judge(it, obs)
        self.assertEqual(j["verdict"], "mismeasured")
        self.assertFalse(j["pass"])
        # a mesh too coarse to tell leaves the verdict at wrong
        obs["mesh"]["chord"] = 1e6
        self.assertEqual(judge.judge(it, obs)["verdict"], "wrong")
        # and so does a mesh that is off as well
        obs["mesh"] = {"volume": v * 1.01, "chord": 0.0}
        self.assertEqual(judge.judge(it, obs)["verdict"], "wrong")

    def test_a_refusal_fails_a_regular_item_and_passes_an_invalid_one(self):
        reg = first(family="prim.box")
        bad = first(family="refuse.input")
        obs = {"status": "refused", "message": "no"}
        self.assertFalse(judge.judge(reg, obs)["pass"])
        self.assertTrue(judge.judge(bad, obs)["pass"])

    def test_building_from_an_invalid_request_is_wrong(self):
        bad = first(family="refuse.input")
        j = judge.judge(bad, {"status": "built", "bodies": 1, "volume": 1.0, "valid": True})
        self.assertEqual(j["verdict"], "wrong")
        self.assertFalse(j["pass"])

    def test_a_body_the_program_calls_invalid_never_passes(self):
        it = first(family="prim.box")
        obs = {"status": "built", "bodies": 1, "volume": mid(it["expected"]["volume"]), "valid": False}
        self.assertEqual(judge.judge(it, obs)["verdict"], "invalid-body")

    def test_crash_and_hang_fail_everywhere(self):
        for it in (first(family="prim.box"), first(family="refuse.input"), first(**{"class": "subtol"})):
            self.assertFalse(judge.judge(it, {"status": "crash"})["pass"])
            self.assertFalse(judge.judge(it, {"status": "timeout"})["pass"])

    def test_a_subtolerance_item_accepts_the_snapped_body(self):
        it = next(i for i in ITEMS.values() if i["class"] == "subtol" and "snapped" in i.get("alts", {}))
        alt = it["alts"]["snapped"]
        obs = {"status": "built", "bodies": alt["bodies"], "valid": True,
               "volume": mid(alt.get("volume", it["expected"]["volume"]))}
        j = judge.judge(it, obs)
        self.assertIn(j["verdict"], ("exact", "snapped"))
        self.assertTrue(j["pass"])

    def test_not_a_number_is_wrong(self):
        it = first(family="prim.box")
        j = judge.judge(it, {"status": "built", "bodies": 1, "volume": float("nan"), "valid": True})
        self.assertEqual(j["verdict"], "wrong")

    def test_two_programs_agreeing_against_the_corpus_is_a_dispute(self):
        it = first(family="prim.box")
        v = mid(it["expected"]["volume"]) * 1.5
        obs = {"id": it["id"], "status": "built", "bodies": 1, "volume": v, "valid": True}
        out = open(os.devnull, "w")
        try:
            found = judge.disputes(ITEMS, [("a", [obs]), ("b", [dict(obs)])], out=out)
        finally:
            out.close()
        self.assertEqual(len(found), 1)


class Mesh(unittest.TestCase):
    CUBE = """v 100000 0 0\nv 100002 0 0\nv 100002 2 0\nv 100000 2 0
v 100000 0 2\nv 100002 0 2\nv 100002 2 2\nv 100000 2 2
f 1 3 2\nf 1 4 3\nf 5 6 7\nf 5 7 8\nf 1 2 6\nf 1 6 5
f 2 3 7\nf 2 7 6\nf 3 4 8\nf 3 8 7\nf 4 1 5\nf 4 5 8\n"""

    def measure(self, text):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "m.obj")
            with open(p, "w") as f:
                f.write(text)
            return mesh.measure(p)

    def test_a_cube_far_from_the_origin(self):
        m = self.measure(self.CUBE)
        self.assertEqual(m["volume"], 8.0)
        self.assertTrue(m["watertight"])

    def test_a_missing_triangle_is_not_watertight(self):
        m = self.measure(self.CUBE.replace("f 4 5 8\n", ""))
        self.assertFalse(m["watertight"])


class Generator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = gen.build_items()

    def test_the_committed_corpus_is_what_the_generator_writes(self):
        self.assertEqual(gen.main(["--check"]), 0)

    def test_every_scored_item_says_what_it_accepts(self):
        for it in self.items:
            if it["scored"]:
                self.assertTrue(it["accept"], it["id"])
            if it["class"] in ("regular", "degenerate"):
                self.assertEqual(it["accept"], ["exact"], it["id"])
                self.assertIsNotNone(it["expected"], it["id"])
            if it["class"] == "invalid":
                self.assertIsNone(it["expected"], it["id"])

    def test_bounds_enclose_and_are_tight(self):
        for it in self.items:
            if it["expected"]:
                m = it["expected"]["volume"]
                lo, hi = Q(m["lo"]), Q(m["hi"])
                self.assertLessEqual(lo, hi)
                if m["tier"] == "P":
                    # a proven enclosure: never more than 20 tolerance bands wide
                    self.assertTrue(m["why"], it["id"])
                    self.assertLessEqual(hi - lo, 20 * Q(it["band"]["volume"]), it["id"])
                else:
                    self.assertLessEqual(hi - lo, max(abs(hi), Q(1, 10 ** 30)) / 10 ** 20, it["id"])

    def test_every_tier_a_value_has_a_lean_theorem(self):
        found = leangen.collect()
        for it in self.items:
            for m in leangen.measures(it):
                self.assertIn(m["lean"].split(".")[-1], found)

    def test_orbits_share_one_volume(self):
        orbits = {}
        for it in self.items:
            if "orbit" in it:
                orbits.setdefault(it["orbit"], set()).add(it["expected"]["volume"]["exact"])
        self.assertTrue(orbits)
        for k, v in orbits.items():
            self.assertEqual(len(v), 1, k)


if __name__ == "__main__":
    unittest.main()
