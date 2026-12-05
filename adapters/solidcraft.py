"""Run the corpus on SolidCraft through its command-line tool.

    python adapters/solidcraft.py --cli PATH/solidcraft-cli [--out results/FILE.jsonl]
        [--jobs 4] [--only PREFIX] [--mesh] [--stages] [--timeout 120]

An adapter turns the neutral build recipe into one program's commands, runs them, and
writes down what the program did (adapters/README.md). It never reads the expected
values and never decides whether a result is right.
"""
import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from cadexact import mesh  # noqa: E402

AXES = {"+x": [1, 0, 0], "+y": [0, 1, 0], "+z": [0, 0, 1]}
OPS = {"new": "new", "join": "join", "cut": "cut", "intersect": "intersect"}


class Unsupported(Exception):
    pass


def F(v):
    return float(v)


def V(v):
    return [float(x) for x in v]


def _combine(st, params):
    params["operation"] = OPS[st["mode"]]
    params["name"] = st["name"]
    if st["mode"] == "new":
        params["body_name"] = st["name"]
    else:
        params["targets"] = [st["target"]]
    return params


def _plane(p):
    return {"origin": V(p["point"]), "normal": V(p["normal"])}


def _axis(a):
    return AXES[a] if isinstance(a, str) else V(a)


def command(st, bodies):
    """One build step as a SolidCraft command."""
    op = st["op"]
    if op == "box":
        s = V(st["size"])
        return "solid.box", _combine(st, {"length": s[0], "width": s[1], "height": s[2], "corner": V(st["min"])})
    if op == "cylinder":
        return "solid.cylinder", _combine(st, {"radius": F(st["r"]), "height": F(st["h"]), "base": V(st["base"]),
                                                "axis": _axis(st["axis"])})
    if op == "cone":
        return "solid.cone", _combine(st, {"radius": F(st["r0"]), "top_radius": F(st["r1"]), "height": F(st["h"]),
                                            "base": V(st["base"]), "axis": AXES[st["axis"]]})
    if op == "sphere":
        return "solid.sphere", _combine(st, {"center": V(st["center"]), "radius": F(st["r"])})
    if op == "torus":
        if st["axis"] != "+z":
            raise Unsupported("a torus about an axis other than Z")
        return "solid.torus", _combine(st, {"center": V(st["center"]), "major": F(st["R"]), "minor": F(st["r"])})
    if op == "fillet":
        return "solid.fillet", {"edges": [V(e["point"]) for e in st["edges"]], "radius": F(st["r"]), "body": st["body"]}
    if op == "chamfer":
        p = {"edges": [V(e["point"]) for e in st["edges"]], "distance": F(st["d1"]), "body": st["body"]}
        if st["d1"] != st["d2"]:
            p["distance2"] = F(st["d2"])
            # SolidCraft measures `distance` on the face that faces up most. Both faces at a
            # vertical edge face sideways; measured on 0.55.0, it then takes the face the
            # corpus calls the d1 face when flip is false (see adapters/README.md).
            p["flip"] = False
        return "solid.chamfer", p
    if op == "shell":
        return "solid.shell", {"faces": [V(f["point"]) for f in st["open"]], "thickness": F(st["t"]), "body": st["body"]}
    if op == "offset_face":
        return "solid.offset_face", {"faces": [V(st["face"]["point"])], "distance": F(st["d"]), "body": st["body"]}
    if op == "draft":
        deg = math.degrees(math.atan(F(st["slope"])))
        return "solid.draft", {"faces": [V(f["point"]) for f in st["faces"]], "angle": "%r deg" % deg,
                               "neutral": _plane(st["neutral"]), "pull": V(st["neutral"]["normal"]), "body": st["body"]}
    if op == "pattern_linear":
        return "solid.pattern.rectangular", {"features": [st["feature"]], "dir1": V(st["dir"]),
                                             "count1": st["count"], "spacing1": F(st["pitch"])}
    if op == "pattern_circular":
        return "solid.pattern.circular", {"features": [st["feature"]], "count": st["count"],
                                          "axis": {"origin": V(st["axis"]["point"]), "dir": V(st["axis"]["dir"])}}
    if op == "mirror":
        return "solid.mirror", {"bodies": [st["body"]], "plane": _plane(st["plane"]), "combine": bool(st["join"])}
    if op == "split":
        return "solid.split_body", {"body": st["body"], "plane": _plane(st["plane"])}
    if op == "move":
        r, t = st["rotation"], V(st["translation"])
        return "solid.move", {"bodies": list(bodies), "matrix": [V(r[i]) + [t[i]] for i in range(3)]}
    raise Unsupported("no command for %r" % op)


def script(build, bodies=()):
    cmds = []
    for st in build:
        name, params = command(st, bodies)
        cmds.append({"command": name, "params": params})
    return {"commands": cmds}


def first_error(text):
    for line in text.splitlines():
        if "error" in line.lower() or "panick" in line.lower():
            return line.strip()[:400]
    return text.strip()[:400]


def run(cli, tmp, name, scr, timeout, extra=()):
    """(status, message, measurement, seconds) of one script."""
    path = os.path.join(tmp, name + ".json")
    out = os.path.join(tmp, name + ".eval.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(scr, f)
    t0 = time.perf_counter()
    try:
        p = subprocess.run([cli, "eval", path, "--json-out", out, "--quiet", *extra], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        return "timeout", "no result in %d s" % timeout, None, time.perf_counter() - t0
    secs = time.perf_counter() - t0
    text = p.stderr + p.stdout
    if p.returncode != 0:
        if "could not be measured" in text:
            # every step succeeded and the tool then failed to measure the body it built:
            # that is a body its own check does not accept, not a refusal
            return "unmeasured", first_error(text), None, secs
        if "panick" in text.lower() or p.returncode not in (1, 2):
            return "crash", first_error(text) or "exit %d" % p.returncode, None, secs
        return "refused", first_error(text), None, secs
    try:
        with open(out, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return "crash", "exit 0 but no measurement", None, secs
    return "built", "", data, secs


def summarise(data):
    """The neutral measures from SolidCraft's measurement."""
    bodies = data.get("bodies") or []
    tot = data.get("total") or {}
    obs = {"bodies": data.get("body_count", len(bodies)), "volume": tot.get("volume_mm3"), "area": tot.get("area_mm2")}
    vols = [b.get("volume_mm3") for b in bodies]
    if bodies and all(v for v in vols) and all(b.get("center_of_mass") for b in bodies):
        s = sum(vols)
        obs["centroid"] = [sum(v * b["center_of_mass"][i] for v, b in zip(vols, bodies)) / s for i in range(3)]
    if bodies and all(b.get("bbox") for b in bodies):
        obs["bbox"] = {"min": [min(b["bbox"]["min"][i] for b in bodies) for i in range(3)],
                       "max": [max(b["bbox"]["max"][i] for b in bodies) for i in range(3)]}
    obs["valid"] = all(b.get("closed", True) for b in bodies) and not tot.get("open_bodies_skipped")
    obs["names"] = [b.get("name") for b in bodies]
    return obs


def observe(cli, version, item, opts, workdir):
    tmp = tempfile.mkdtemp(prefix="item-", dir=workdir)
    obs = {"id": item["id"], "adapter": "solidcraft", "version": version}
    try:
        build = item["build"]
        moved = build and build[-1]["op"] == "move"
        try:
            head = script(build[:-1] if moved else build)
        except Unsupported as e:
            obs.update(status="unsupported", message=str(e))
            return obs
        status, msg, data, secs = run(cli, tmp, "head", head, opts.timeout)
        total = secs
        if status == "built" and moved:
            # the move needs the names of the bodies the steps before it made
            names = summarise(data)["names"]
            if names:
                status, msg, data, secs = run(cli, tmp, "full", script(build, names), opts.timeout)
                total += secs
        if status == "unmeasured":
            obs.update(status="built", valid=False, message=msg, seconds=round(total, 3))
            return obs
        obs.update(status=status, message=msg, seconds=round(total, 3))
        if status != "built":
            return obs
        s = summarise(data)
        s.pop("names")
        obs.update(s)
        if opts.stages and len(build) > 1:
            stages = []
            for k in range(1, len(build)):
                if build[k - 1]["op"] == "move":
                    break
                st, _, d, _ = run(cli, tmp, "stage%d" % k, script(build[:k]), opts.timeout)
                stages.append((d.get("total") or {}).get("volume_mm3") if st == "built" else None)
            obs["stage_volumes"] = stages + [obs.get("volume")]
        if opts.mesh and obs["bodies"]:
            obs["mesh"] = export_mesh(cli, tmp, script(build, summarise(data)["names"]) if moved else head, obs, opts)
        return obs
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def export_mesh(cli, tmp, scr, obs, opts):
    path = os.path.join(tmp, "mesh.json")
    out = os.path.join(tmp, "mesh.obj")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(scr, f)
    # a chord of 1e-4 of the body's size, never under the 0.001 mm the tool allows
    size = 1.0
    if obs.get("bbox"):
        size = max(obs["bbox"]["max"][i] - obs["bbox"]["min"][i] for i in range(3))
    chord = min(1000.0, max(0.001, size * 1e-4))
    try:
        p = subprocess.run([cli, "run", path, "--out", out, "--chord", repr(chord), "--quiet"], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=opts.timeout)
    except subprocess.TimeoutExpired:
        return {"error": "no mesh in %d s" % opts.timeout}
    if p.returncode != 0 or not os.path.exists(out):
        return {"error": first_error(p.stderr + p.stdout)}
    m = mesh.measure(out)
    m["chord"] = chord
    return m


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cli", required=True)
    ap.add_argument("--items", default=os.path.join(ROOT, "corpus", "items.jsonl"))
    ap.add_argument("--out")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--only", help="run only the items whose id starts with this")
    ap.add_argument("--merge", action="store_true", help="replace these items in an existing results file")
    ap.add_argument("--mesh", action="store_true", help="also export a mesh of each body and measure it")
    ap.add_argument("--stages", action="store_true", help="also measure the volume after every step")
    ap.add_argument("--timeout", type=int, default=120)
    opts = ap.parse_args()
    version = subprocess.run([opts.cli, "--version"], capture_output=True, text=True).stdout.strip() or "unknown"
    with open(opts.items, encoding="utf-8") as f:
        items = [json.loads(l) for l in f]
    if opts.only:
        items = [i for i in items if i["id"].startswith(opts.only)]
    out = opts.out or os.path.join(ROOT, "results", "solidcraft-%s.jsonl" % version.split()[-1])
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    workdir = tempfile.mkdtemp(prefix="cadexact-solidcraft-")
    try:
        with ThreadPoolExecutor(opts.jobs) as pool:
            results = list(pool.map(lambda it: observe(opts.cli, version, it, opts, workdir), items))
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
    if opts.merge and os.path.exists(out):
        new = {r["id"]: r for r in results}
        with open(out, encoding="utf-8") as f:
            results = [new.pop(r["id"], r) for r in (json.loads(l) for l in f if l.strip())] + list(new.values())
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        for r in results:
            f.write(json.dumps(r, sort_keys=True) + "\n")
    counts = {}
    for r in results:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    print("%s: %d items -> %s  %s" % (version, len(results), out, counts))


if __name__ == "__main__":
    main()
