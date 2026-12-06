"""The site builder: its numbers are the judge's numbers."""
import json
import os
import tempfile
import unittest
from fractions import Fraction as Q

from cadexact import judge, site

ITEMS = judge.load_items()


def mid(m):
    return float((Q(m["lo"]) + Q(m["hi"])) / 2)


def scored(family, n):
    out = [it for it in ITEMS.values()
           if it["family"] == family and it.get("scored") and it["class"] == "regular"]
    return out[:n]


class Site(unittest.TestCase):
    def test_split_name(self):
        self.assertEqual(site.split_name("results/solidcraft-0.55.0.jsonl"), ("solidcraft", "0.55.0"))
        self.assertEqual(site.split_name("freecad-1.1.4.jsonl"), ("freecad", "1.1.4"))

    def test_versions_sort_by_number(self):
        versions = ["0.51.2", "0.9.0", "0.51.10", "0.50.0"]
        self.assertEqual(sorted(versions, key=site._key), ["0.9.0", "0.50.0", "0.51.2", "0.51.10"])

    def test_build(self):
        good, bad = scored("prim.box", 2)
        rows_old = [
            {"id": good["id"], "status": "built", "bodies": 1, "valid": True,
             "volume": mid(good["expected"]["volume"])},
            {"id": bad["id"], "status": "built", "bodies": 1, "valid": True,
             "volume": 2 * mid(bad["expected"]["volume"])},
        ]
        rows_new = [dict(rows_old[0]), dict(rows_old[0], id=bad["id"], volume=mid(bad["expected"]["volume"]))]
        with tempfile.TemporaryDirectory() as tmp:
            paths = []
            for name, rows in (("demo-1.10.0.jsonl", rows_new), ("demo-1.9.0.jsonl", rows_old)):
                p = os.path.join(tmp, name)
                with open(p, "w", encoding="utf-8") as f:
                    for r in rows:
                        f.write(json.dumps(r) + "\n")
                paths.append(p)
            out = os.path.join(tmp, "out")
            summary = site.build(paths, out)

            for rel in ("index.html", "viewer/index.html", "corpus/items.jsonl", "corpus/manifest.json",
                        "data/summary.json", "data/item-results.json", ".nojekyll"):
                self.assertTrue(os.path.exists(os.path.join(out, rel)), rel)
            with open(os.path.join(out, "data", "item-results.json"), encoding="utf-8") as f:
                per_item = json.load(f)

        self.assertEqual(summary["corpus"]["items"], len(ITEMS))
        (program,) = summary["programs"]
        self.assertEqual([r["version"] for r in program["runs"]], ["1.9.0", "1.10.0"])
        old, new = program["runs"]
        self.assertEqual((old["asked"], old["pass"], old["defects"], old["kinds"]["wrong"]), (2, 1, 1, 1))
        self.assertEqual((new["asked"], new["pass"], new["defects"]), (2, 2, 0))
        self.assertEqual(old["families"]["prim.box"], [1, 2])
        self.assertEqual(new["subsystems"][good["subsystem"]], [2, 2])

        self.assertEqual(per_item["runs"], ["demo 1.9.0", "demo 1.10.0"])
        verdict = lambda iid, k: per_item["verdicts"][int(per_item["items"][iid][k], 36)]
        self.assertEqual(verdict(good["id"], 0), "pass")
        self.assertEqual(verdict(bad["id"], 0), "wrong")
        self.assertEqual(verdict(bad["id"], 1), "pass")
        untouched = next(i for i in ITEMS if i not in (good["id"], bad["id"]))
        self.assertEqual(per_item["items"][untouched], "--")


if __name__ == "__main__":
    unittest.main()
