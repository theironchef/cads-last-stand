"""Run the corpus on FreeCAD: python adapters/freecad.py --cmd PATH/freecadcmd [--out FILE]
    [--jobs 4] [--only PREFIX] [--merge] [--mesh] [--timeout 120]

One freecadcmd process per item, so a crash or a hang costs one item. The process is
given a file with the item's id and build recipe and nothing else (adapters/README.md).
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKER = os.path.join(ROOT, "adapters", "freecad_worker.py")
sys.path.insert(0, ROOT)
from cadexact import mesh  # noqa: E402


def observe(cmd, version, item, timeout, workdir, want_mesh=False):
    tmp = tempfile.mkdtemp(prefix="item-", dir=workdir)
    job, out = os.path.join(tmp, "build.json"), os.path.join(tmp, "obs.json")
    with open(job, "w", encoding="utf-8") as f:
        json.dump({"id": item["id"], "build": item["build"]}, f)
    env = dict(os.environ, OC_BUILD=job, OC_OUT=out)
    obj = os.path.join(tmp, "mesh.obj")
    if want_mesh:
        env["OC_MESH"] = obj
    t0 = time.perf_counter()
    obs = {"id": item["id"]}
    try:
        with open(os.path.join(tmp, "log.txt"), "w") as log:
            p = subprocess.run([cmd, WORKER], env=env, stdout=log, stderr=subprocess.STDOUT, timeout=timeout)
        try:
            with open(out, encoding="utf-8") as f:
                obs = json.load(f)
        except (OSError, ValueError):
            with open(os.path.join(tmp, "log.txt"), errors="replace") as log:
                tail = log.read()[-300:]
            obs.update(status="crash", message="exit %s with no observation: %s" % (p.returncode, tail.strip()))
    except subprocess.TimeoutExpired:
        obs.update(status="timeout", message="no result in %d s" % timeout)
    obs.setdefault("seconds", round(time.perf_counter() - t0, 3))
    chord = obs.pop("mesh_chord", None)
    if obs.get("mesh_error"):
        obs["mesh"] = {"error": obs.pop("mesh_error")}
    elif chord is not None and os.path.exists(obj):
        obs["mesh"] = mesh.measure(obj)
        obs["mesh"]["chord"] = chord
    obs.update(adapter="freecad", version=version)
    shutil.rmtree(tmp, ignore_errors=True)
    return obs


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cmd", required=True, help="the freecadcmd program")
    ap.add_argument("--items", default=os.path.join(ROOT, "corpus", "items.jsonl"))
    ap.add_argument("--out")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--only", help="run only the items whose id starts with this")
    ap.add_argument("--merge", action="store_true", help="replace these items in an existing results file")
    ap.add_argument("--mesh", action="store_true", help="also measure the program's own mesh of each body")
    ap.add_argument("--timeout", type=int, default=120)
    opts = ap.parse_args()
    text = subprocess.run([opts.cmd, "--version"], capture_output=True, text=True, timeout=120).stdout
    m = re.search(r"\d+\.\d+(\.\d+)?", text)
    version = m.group(0) if m else "unknown"
    with open(opts.items, encoding="utf-8") as f:
        items = [json.loads(l) for l in f]
    if opts.only:
        items = [i for i in items if i["id"].startswith(opts.only)]
    out = opts.out or os.path.join(ROOT, "results", "freecad-%s.jsonl" % version)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    workdir = tempfile.mkdtemp(prefix="cadexact-freecad-")
    try:
        with ThreadPoolExecutor(opts.jobs) as pool:
            results = list(pool.map(lambda it: observe(opts.cmd, version, it, opts.timeout, workdir, opts.mesh),
                                    items))
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
    if opts.merge and os.path.exists(out):
        new = {r["id"]: r for r in results}
        with open(out, encoding="utf-8") as f:
            old = [json.loads(l) for l in f]
        results = [new.pop(r["id"], r) for r in old] + list(new.values())
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        for r in results:
            f.write(json.dumps(r, sort_keys=True) + "\n")
    counts = {}
    for r in results:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    print("freecad %s: %d items -> %s  %s" % (version, len(results), out, counts))


if __name__ == "__main__":
    sys.exit(main())
