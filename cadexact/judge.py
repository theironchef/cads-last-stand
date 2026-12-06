"""Judge raw results against the corpus: python -m cadexact.judge results/<file>.jsonl [...]

A results file holds what a program did, one JSON line per item, in the form
adapters/README.md describes. Nothing in it is a verdict: verdicts are worked out here,
from today's corpus, every time. With two or more files the report ends with the items
where the programs agree with each other and not with the corpus.

Verdicts for a built result:
  exact         the right number of bodies and a volume inside the item's band
  snapped       the body a tolerance-sized feature leaves when it is merged away; nothing
                at all, when the whole result is nowhere thicker than the tolerance
  split         the right volume in a different number of bodies (non-manifold contact)
  empty         no body at all
  wrong         a body that is none of the above; the worst outcome, never accepted
  mismeasured   the body is right and a number reported for it is not: the program's own
                mesh of the body has the expected volume and the reported volume is off;
                or the volume is right and a measure the item asks for (a moment of inertia,
                an interference volume, a clearance) is outside its band. Never accepted either
  invalid-body  the program's own check says the body it built is not valid
and otherwise: refused, crash, hang, skipped (the adapter cannot express the item, or
gives none of the measures it asks for).
An item passes when its verdict is in its `accept` list.
"""
import json
import os
import sys
from fractions import Fraction as Q
from math import isqrt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FAILS = ("wrong", "mismeasured", "invalid-body", "crash", "hang")


def load_items(path=None):
    path = path or os.path.join(ROOT, "corpus", "items.jsonl")
    with open(path, encoding="utf-8") as f:
        return {i["id"]: i for i in (json.loads(l) for l in f)}


def _q(v):
    """An observed number as an exact fraction (a float is read as the binary value it is)."""
    if isinstance(v, bool) or v is None:
        raise TypeError("not a number")
    if isinstance(v, float):
        if v != v or v in (float("inf"), float("-inf")):
            raise ValueError("not finite")
        return Q(v)
    return Q(v)


def _within(obs, m, band):
    try:
        x = _q(obs)
    except (TypeError, ValueError):
        return False
    return Q(m["lo"]) - band <= x <= Q(m["hi"]) + band


def _sqrt_up(x):
    n, d = x.numerator, x.denominator
    return Q(isqrt(n * d) + 1, d)


def digits(obs, m):
    """How many decimal digits of the expected value the observed one reproduces."""
    try:
        x = _q(obs)
    except (TypeError, ValueError):
        return None
    lo, hi = Q(m["lo"]), Q(m["hi"])
    err = max(lo - x, x - hi, Q(0))
    ref = max(abs(lo), abs(hi))
    if ref == 0:
        return None
    if err == 0:
        return 16
    rel = err / ref
    d = 0
    while rel < 1 and d < 16:
        rel *= 10
        d += 1
    return d - 1 if d else 0


def judge(item, obs):
    """{"verdict", "pass", "notes", "secondary", "digits"} for one item and one observation."""
    out = {"verdict": None, "pass": None, "notes": [], "secondary": {}, "digits": None}
    st = obs.get("status")
    exp = item.get("expected")
    if st == "unsupported":
        out["verdict"] = "skipped"
        return out
    if st in ("crash", "timeout"):
        out["verdict"] = "crash" if st == "crash" else "hang"
    elif st == "refused":
        out["verdict"] = "refused"
    elif st == "built":
        bodies = obs.get("bodies")
        if obs.get("valid") is False:
            out["verdict"] = "invalid-body"
        elif bodies == 0:
            out["verdict"] = "empty"
            # a result that is nowhere thicker than the tolerance may vanish
            for name, alt in (item.get("alts") or {}).items():
                if alt["bodies"] == 0:
                    out["verdict"] = name
        elif exp is None:
            out["verdict"] = "wrong"
            out["notes"].append("built a body from a request that has no solid answer")
        else:
            band = Q(item["band"]["volume"])
            vol = obs.get("volume")
            if bodies == exp["bodies"] and _within(vol, exp["volume"], band):
                out["verdict"] = "exact"
                out["digits"] = digits(vol, exp["volume"])
            else:
                for name, alt in item.get("alts", {}).items():
                    if bodies == alt["bodies"] and _within(vol, alt.get("volume", exp["volume"]), band):
                        out["verdict"] = name
                        break
                else:
                    out["verdict"] = "wrong"
                    for name, trap in item.get("traps", {}).items():
                        if _within(vol, trap, band):
                            out["notes"].append("the volume is the %s value" % name)
                    if bodies != exp["bodies"] and _within(vol, exp["volume"], band):
                        out["notes"].append("right volume, %s bodies instead of %s" % (bodies, exp["bodies"]))
                    tol = _mesh_tolerance(item, obs)
                    if (bodies == exp["bodies"] and tol is not None
                            and _within(obs["mesh"]["volume"], exp["volume"], tol)
                            and not _within(vol, exp["volume"], tol)):
                        out["verdict"] = "mismeasured"
                        out["notes"].append("the mesh of the body has the expected volume")
            if out["verdict"] in ("exact", "snapped") and "measures" in exp:
                _measures(item, obs, out)
            if out["verdict"] == "exact":
                out["secondary"] = _secondary(item, obs)
                if item.get("weak"):
                    out["notes"].append("weak: the last step changes the volume by less than 4 bands")
    else:
        out["verdict"] = "crash"
        out["notes"].append("unknown status %r" % (st,))
    if item["scored"]:
        out["pass"] = out["verdict"] in item["accept"]
    stage = _first_bad_stage(item, obs)
    if stage is not None:
        out["notes"].append("first wrong volume after step %d" % stage)
    return out


def _measures(item, obs, out):
    """The measures an item asks for beyond the volume: each must be inside its band."""
    got = obs.get("measures") or {}
    want = item["expected"]["measures"]
    if not any(k in got for k in want):
        out["verdict"] = "skipped"
        out["notes"].append("none of the measures the item asks for was reported")
        return
    for k in sorted(want):
        if k not in got or not _within(got[k], want[k], Q(item["band"]["measures"][k])):
            out["verdict"] = "mismeasured"
            out["notes"].append("%s is %s, expected %s" % (k, got.get(k), want[k]["lo"][:14]))


def _mesh_tolerance(item, obs):
    """How far the volume of a mesh may be from the body's: a mesh whose vertices lie on
    the faces and whose triangles stay within `chord` of them is off by at most
    chord x area. None when there is no mesh or no area to bound it with."""
    mesh = obs.get("mesh")
    exp = item.get("expected")
    if not mesh or mesh.get("volume") is None or not exp or "area" not in exp:
        return None
    return Q(item["band"]["volume"]) + Q(str(mesh.get("chord", 0))) * Q(exp["area"]["hi"])


def _secondary(item, obs):
    """Measures that do not decide the verdict: area, centre of mass, bounding box, mesh."""
    exp = item["expected"]
    res = {}
    # Within tolerance the area is not compared: a hole that overlaps its neighbour by 1e-5 mm
    # and one that touches it differ by nothing in volume and by a slot's worth of wall in area.
    if "area" in exp and obs.get("area") is not None and item["class"] != "subtol":
        res["area"] = _within(obs["area"], exp["area"], Q(item["band"]["area"]))
    scale = _sqrt_up(Q(exp["area"]["hi"])) if "area" in exp else Q(1)
    if "centroid" in exp and obs.get("centroid") is not None:
        ok = True
        for o, m in zip(obs["centroid"], exp["centroid"]):
            tol = scale / 10 ** 6 + max(abs(Q(m["lo"])), abs(Q(m["hi"]))) / 10 ** 9
            ok = ok and _within(o, m, tol)
        res["centroid"] = ok
    if "bbox" in exp and obs.get("bbox") is not None:
        ok = True
        for key in ("min", "max"):
            for o, e in zip(obs["bbox"][key], exp["bbox"][key]):
                e = Q(e)
                tol = scale / 10 ** 6 + abs(e) / 10 ** 9
                try:
                    ok = ok and abs(_q(o) - e) <= tol
                except (TypeError, ValueError):
                    ok = False
        res["bbox"] = ok
    mesh = obs.get("mesh")
    if mesh and mesh.get("volume") is not None:
        # a mesh inscribed within `chord` of the faces is off by at most chord x area
        tol = _mesh_tolerance(item, obs)
        if tol is not None:
            res["mesh_volume"] = _within(mesh["volume"], exp["volume"], tol)
        # a zero-thickness wall or a touching contact has no watertight mesh to give
        if mesh.get("watertight") is not None and item["class"] not in ("subtol", "nonmanifold"):
            res["mesh_watertight"] = bool(mesh["watertight"])
    return res


def _first_bad_stage(item, obs):
    sv = obs.get("stage_volumes")
    if not sv or not item.get("stages") or not item.get("band"):
        return None
    band = Q(item["band"]["volume"])
    for k, (o, m) in enumerate(zip(sv, item["stages"])):
        if o is None or m is None:
            continue
        if not _within(o, m, band * 4):
            return k + 1
    return None


def read_results(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def report(items, results, out=sys.stdout):
    rows = []
    for obs in results:
        it = items.get(obs["id"])
        if it is None:
            continue
        rows.append((it, obs, judge(it, obs)))
    w = out.write
    name = results[0].get("adapter", "?") + " " + str(results[0].get("version", "")) if results else "?"
    scored = [r for r in rows if r[2]["pass"] is not None and r[2]["verdict"] != "skipped"]
    passed = [r for r in scored if r[2]["pass"]]
    w("%s: %d of %d scored items pass (%.1f%%); %d skipped; %d recorded but not scored\n" % (
        name, len(passed), len(scored), 100.0 * len(passed) / max(1, len(scored)),
        sum(1 for r in rows if r[2]["verdict"] == "skipped"),
        sum(1 for r in rows if r[2]["pass"] is None and r[2]["verdict"] != "skipped")))
    # the plain cases: nothing at or under the tolerance, nothing degenerate. A program can
    # pass a sub-tolerance item by refusing it, so this is the stricter of the two rates.
    regular = [r for r in scored if r[0]["class"] == "regular"]
    fams = {}
    for it, _, j in scored:
        f = fams.setdefault(it["family"], [0, 0])
        f[0] += 1
        f[1] += bool(j["pass"])
    w("regular items: %d of %d pass (%.1f%%); families with every scored item passing: %d of %d\n" % (
        sum(1 for r in regular if r[2]["pass"]), len(regular),
        100.0 * sum(1 for r in regular if r[2]["pass"]) / max(1, len(regular)),
        sum(1 for n, p in fams.values() if n == p), len(fams)))
    verdicts = {}
    for _, _, j in rows:
        verdicts[j["verdict"]] = verdicts.get(j["verdict"], 0) + 1
    w("verdicts: %s\n" % ", ".join("%s %d" % kv for kv in sorted(verdicts.items())))
    for key in ("subsystem", "class"):
        w("\nby %s\n" % key)
        tab = {}
        for it, _, j in scored:
            t = tab.setdefault(it[key], [0, 0, 0])
            t[0] += 1
            t[1] += bool(j["pass"])
            t[2] += j["verdict"] in FAILS
        for k in sorted(tab):
            n, p, bad = tab[k]
            w("  %-14s %4d of %4d pass   %3d wrong, invalid, crash or hang\n" % (k, p, n, bad))
    sec = {}
    for _, _, j in rows:
        for k, v in j["secondary"].items():
            t = sec.setdefault(k, [0, 0])
            t[0] += 1
            t[1] += bool(v)
    if sec:
        w("\nsecondary measures on exact results\n")
        for k in sorted(sec):
            w("  %-16s %4d of %4d agree\n" % (k, sec[k][1], sec[k][0]))
    dig = sorted(j["digits"] for _, _, j in rows if j["digits"] is not None)
    if dig:
        w("\nvolume digits on exact results: median %d, lowest %d\n" % (dig[len(dig) // 2], dig[0]))
    fails = [r for r in scored if not r[2]["pass"]]
    if fails:
        w("\nfailures\n")
        for it, obs, j in fails:
            msg = (obs.get("message") or "").replace("\n", " ")[:110]
            w("  %-34s %-11s %-12s %s %s\n" % (it["id"], it["class"], j["verdict"], "; ".join(j["notes"]), msg))
    return rows


def disputes(items, named_results, out=sys.stdout):
    """Items where two or more programs give the same volume, to 9 digits, and the corpus
    calls it wrong: either they share a defect or the corpus is mistaken. Each one needs
    a person to re-derive the expected value."""
    per = {}
    for name, results in named_results:
        for obs in results:
            it = items.get(obs["id"])
            if it is None or obs.get("status") != "built" or obs.get("volume") is None:
                continue
            if not it.get("scored") or not (it.get("expected") or {}).get("volume"):
                continue            # nothing to dispute: the corpus gives no volume for it
            if judge(it, obs)["verdict"] in ("wrong", "mismeasured"):
                per.setdefault(obs["id"], []).append((name, obs["volume"], obs.get("bodies")))
    found = []
    for iid, lst in sorted(per.items()):
        for i in range(len(lst)):
            for k in range(i + 1, len(lst)):
                a, b = _q(lst[i][1]), _q(lst[k][1])
                if lst[i][2] == lst[k][2] and abs(a - b) <= max(abs(a), abs(b)) / 10 ** 9:
                    found.append((iid, lst[i][0], lst[k][0], lst[i][1]))
    out.write("\ncorpus disputes (programs agree with each other, not with the corpus): %d\n" % len(found))
    for iid, a, b, v in found:
        out.write("  %s: %s and %s both report %r; expected %s\n" % (
            iid, a, b, v, items[iid]["expected"]["volume"]["exact"]))
    return found


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    items = load_items()
    named = []
    for path in argv:
        results = read_results(path)
        report(items, results)
        print()
        named.append((os.path.basename(path), results))
    if len(named) > 1:
        disputes(items, named)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
