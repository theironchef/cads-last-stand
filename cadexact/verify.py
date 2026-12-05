"""Cross-check the closed forms against the reference solids:
    python -m cadexact.verify [--every N] [--only PREFIX]

For each item with a reference solid:
  1. proven: the expected volume lies inside the subdivision bounds (exact fractions);
  2. numeric: line integration agrees with it to 0.4% (floats, a third opinion). Bodies
     that are all thin wall are marked "numeric": false and skip this: sampling cannot
     resolve them. Their cavity is checked as a part instead.
  3. where the item asks for moments of inertia: line integration of the second moments
     agrees with each of the six to 1% of their sum.
Two bodies that overlap have no single solid to check: the part they share is checked as
a part, and the bodies themselves are primitives.
The same two checks run on each named part ("delta") of an item, to 1%.
The checks use the solid before its final placement: a rigid motion does not change volume.

--every N checks every Nth item (CI uses this); --only PREFIX checks the items whose id
starts with it; the default checks all of them.
"""
import json
import os
import sys
from fractions import Fraction as Q
from multiprocessing import Pool

from . import numeric
from . import solid as S

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _unplaced(node):
    while node[0] == "pose":
        node = node[3]
    return node


def _one(args):
    name, ref_json, lo, hi, root, tol = args
    node = _unplaced(S.from_json(ref_json))
    lo, hi = Q(lo), Q(hi)
    if root is not None:
        root = (tuple(Q(x) for x in root[0]), tuple(Q(x) for x in root[1]))
    problems = []
    blo, bhi = S.volume_bounds(node, 6000, root)
    if not (blo <= lo and hi <= bhi):
        problems.append("outside the proven bounds [%s, %s]" % (float(blo), float(bhi)))
    if tol is not None:
        try:
            num = numeric.volume(node, root=root)
            mid = float((lo + hi) / 2)
            # an enclosure that is wide (a value known only between bounds) widens the test
            if not float(lo) - tol * abs(mid) <= num <= float(hi) + tol * abs(mid):
                problems.append("numeric %.9g vs closed form %.9g (%.3f%%)"
                                % (num, mid, 100 * abs(num - mid) / abs(mid)))
        except ValueError as e:
            problems.append("numeric check not possible: %s" % e)
    width = float((bhi - blo) / ((lo + hi) / 2))
    return name, problems, width


def _inertia(args):
    name, ref_json, turned, want = args
    node = S.from_json(ref_json)
    M = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
    if turned:                          # the placement is the outermost motion
        M = [[float(x) for x in row] for row in node[1]]
        node = node[3]
    try:
        _, _, s = numeric.moments(node)
    except ValueError as e:
        return name, ["numeric check of the inertia not possible: %s" % e], 0.0
    s = [[sum(M[i][a] * M[j][b] * s[a][b] for a in range(3) for b in range(3)) for j in range(3)] for i in range(3)]
    got = {"ixx": s[1][1] + s[2][2], "iyy": s[2][2] + s[0][0], "izz": s[0][0] + s[1][1],
           "pxy": s[0][1], "pyz": s[1][2], "pzx": s[2][0]}
    size = sum(abs(want[k]) for k in ("ixx", "iyy", "izz"))
    problems = ["%s: numeric %.9g vs closed form %.9g" % (k, got[k], want[k])
                for k in sorted(got) if abs(got[k] - want[k]) > 0.01 * size]
    return name, problems, 0.0


def _ends(v):
    """The certified ends of a measure; both are the value itself when it is rational."""
    p = v.get("qpi")
    if p is not None and set(p) <= {"0"}:
        x = p.get("0", "0")
        return x, x
    return v["lo"], v["hi"]


def jobs(items, every):
    """One job per distinct solid and expected value: the placements of an item share both."""
    seen = set()

    def once(name, ref, lo, hi, root, tol):
        key = json.dumps([S.to_json(_unplaced(S.from_json(ref))), lo, hi, root, tol], sort_keys=True)
        if key not in seen:
            seen.add(key)
            yield (name, ref, lo, hi, root, tol)

    for k, it in enumerate(items):
        if k % every:
            continue
        if it.get("reference") is not None and it.get("expected") and not it.get("overlap"):
            lo, hi = _ends(it["expected"]["volume"])
            yield from once(it["id"], it["reference"], lo, hi, it.get("root"),
                            0.004 if it.get("numeric", True) else None)
        for d in it.get("deltas") or []:
            lo, hi = _ends(d["volume"])
            yield from once(it["id"] + " / " + d["name"], d["reference"], lo, hi, d.get("root"), 0.01)


def main(argv):
    every = int(argv[argv.index("--every") + 1]) if "--every" in argv else 1
    with open(os.path.join(ROOT, "corpus", "items.jsonl"), encoding="utf-8") as f:
        items = [json.loads(l) for l in f]
    if "--only" in argv:
        prefix = argv[argv.index("--only") + 1]
        items = [i for i in items if i["id"].startswith(prefix)]
    work = list(jobs(items, every))
    spins = []
    for k, it in enumerate(items):
        m = (it.get("expected") or {}).get("measures") or {}
        if k % every == 0 and "ixx" in m and it.get("reference") is not None:
            want = {n: (float(Q(v["lo"])) + float(Q(v["hi"]))) / 2 for n, v in m.items()}
            spins.append((it["id"] + " / inertia", it["reference"], it["axes"]["pose"] != "origin", want))
    with Pool() as pool:
        results = pool.map(_one, work, chunksize=4) + pool.map(_inertia, spins, chunksize=2)
    bad = [(n, p) for n, p, _ in results if p]
    widths = sorted(w for n, _, w in results if not n.endswith(" / inertia"))
    widths = widths or [0.0]
    print("%d distinct solids checked; the enclosures computed from the reference solids are %.0f%% wide "
          "at the median, %.0f%% at worst"
          % (len(work), 100 * widths[len(widths) // 2], 100 * widths[-1]))
    if spins:
        print("%d inertia tensors checked by line integration" % len(spins))
    for n, p in bad:
        print("FAIL %s: %s" % (n, "; ".join(p)))
    print("all agree" if not bad else "%d disagree" % len(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
