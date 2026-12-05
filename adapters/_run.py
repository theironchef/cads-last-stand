"""Shared by the adapters: run the items, and keep what is done.

Each observation is appended to <out>.partial as it arrives, so a run that is interrupted
loses nothing: start it again with --missing and it picks up where it stopped.
"""
import json
import os
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def measure_mesh(path):
    """cadexact.mesh.measure(path), in a process of its own: the items run on threads, and
    measuring a fine mesh in this process would make them wait for one another."""
    p = subprocess.run([sys.executable, "-m", "cadexact.mesh", path], capture_output=True, text=True, cwd=ROOT)
    if p.returncode != 0:
        return {"error": "the mesh could not be measured: " + p.stderr.strip()[-200:]}
    return json.loads(p.stdout)


def load(path):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def add_arguments(ap):
    ap.add_argument("--only", help="run only the items whose id starts with this")
    ap.add_argument("--ids", help="run only the items whose ids are listed in this file, one per line")
    ap.add_argument("--merge", action="store_true", help="replace these items in an existing results file")
    ap.add_argument("--missing", action="store_true",
                    help="run only the items the results file does not have yet, and add them to it")


def select(items, opts):
    if opts.only:
        items = [i for i in items if i["id"].startswith(opts.only)]
    if opts.ids:
        with open(opts.ids, encoding="utf-8") as f:
            want = {l.strip() for l in f if l.strip()}
        items = [i for i in items if i["id"] in want]
    return items


def run(items, order, out, observe, opts):
    """Observe `items` and write `out`, in the corpus's order. Returns every result in the
    file and how many were observed now."""
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    keep = opts.merge or opts.missing
    old = load(out) if keep else []
    part = out + ".partial"
    done = load(part) if opts.missing else []
    if not opts.missing and os.path.exists(part):
        os.remove(part)
    if opts.missing:
        have = {r["id"] for r in old} | {r["id"] for r in done}
        items = [i for i in items if i["id"] not in have]
    lock = threading.Lock()

    def one(it):
        r = observe(it)
        with lock:
            with open(part, "a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(r, sort_keys=True) + "\n")
        return r

    with ThreadPoolExecutor(opts.jobs) as pool:
        results = list(pool.map(one, items))
    by_id = {r["id"]: r for r in old}
    by_id.update({r["id"]: r for r in done})
    by_id.update({r["id"]: r for r in results})
    rank = {iid: k for k, iid in enumerate(order)}
    merged = sorted(by_id.values(), key=lambda r: (rank.get(r["id"], len(rank)), r["id"]))
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        for r in merged:
            f.write(json.dumps(r, sort_keys=True) + "\n")
    if os.path.exists(part):
        os.remove(part)
    return merged, len(results)
