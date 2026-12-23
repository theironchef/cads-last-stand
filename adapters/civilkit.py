"""Run the corpus on CivilKit's geometry kernel (WebAssembly) through a small Node worker.

    python adapters/civilkit.py --kernel-dist DIR --wasm FILE [--out results/civilkit-<version>.jsonl]
        [--jobs 4] [--only PREFIX] [--ids FILE] [--merge] [--missing] [--timeout 120]

An adapter turns the neutral build recipe into one program's commands, runs them, and
writes down what the program did (adapters/README.md). It never reads the expected
values and never decides whether a result is right.

The kernel is https://github.com/civilkit/cadkit-kernel. Build it at a release tag:
`cargo build -p ck-wasm --target wasm32-unknown-unknown --release` gives --wasm, and
`npm ci && npm run build` in packages/ gives --kernel-dist (packages/dist). Node 22.

This drives the kernel, not the CivilKit app: civilkit_worker.mjs loads the wasm once per
worker and builds each recipe step by step with the kernel's own features and queries. A
step the worker has no command for makes the item `unsupported`.
"""
import argparse
import base64
import json
import os
import queue
import re
import select
import subprocess
import sys
import tempfile
import time

import _run

HERE = os.path.dirname(os.path.abspath(__file__))


class Pool:
    """`n` Node workers, each holding one kernel wasm; one item at a time per worker."""

    def __init__(self, n, cmd, timeout, env):
        self.q = queue.Queue()
        self.cmd = cmd
        self.timeout = timeout
        self.env = env
        for _ in range(n):
            self.q.put(self._spawn())

    def _spawn(self):
        return subprocess.Popen(self.cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, text=True, bufsize=1, env=self.env)

    def close(self):
        while True:
            try:
                w = self.q.get_nowait()
            except queue.Empty:
                break
            try:
                w.stdin.close()
                w.wait(timeout=3)
            except Exception:
                w.kill()

    def run(self, item):
        """Returns (observation, wall seconds). A worker that times out or dies is killed and replaced,
        so the pool keeps its size (a lost worker used to strand threads on an empty queue)."""
        w = self.q.get()
        t0 = time.time()
        try:
            line = None
            try:
                w.stdin.write(json.dumps({"id": item["id"], "build": item.get("build", [])}) + "\n")
                w.stdin.flush()
            except Exception:
                self._kill(w)
                w = self._spawn()
                try:
                    w.stdin.write(json.dumps({"id": item["id"], "build": item.get("build", [])}) + "\n")
                    w.stdin.flush()
                except Exception as e:  # noqa: BLE001
                    self._kill(w)
                    return {"status": "crash", "message": "worker failed to start: %s" % e}, time.time() - t0
            deadline = t0 + self.timeout
            while True:
                left = deadline - time.time()
                if left <= 0:
                    self._kill(w)
                    return {"status": "timeout", "message": "no result in %d s" % self.timeout}, time.time() - t0
                try:
                    r, _, _ = select.select([w.stdout], [], [], min(left, 0.5))
                except Exception as e:  # noqa: BLE001
                    self._kill(w)
                    return {"status": "crash", "message": "worker failed: %s" % e}, time.time() - t0
                if r:
                    line = w.stdout.readline()
                    break
                if w.poll() is not None:
                    break
            if not line:
                exit_code = w.poll()
                self._kill(w)
                return {"status": "crash", "message": "the worker stopped with no answer (exit %s)" % exit_code}, time.time() - t0
            try:
                obs = json.loads(line)
            except Exception as e:  # noqa: BLE001
                obs = {"status": "crash", "message": "unreadable worker answer: %s" % e}
            return obs, time.time() - t0
        finally:
            # always keep the pool at its size: a killed or dead worker is replaced
            if w is not None and w.poll() is None:
                self.q.put(w)
            else:
                self.q.put(self._spawn())

    @staticmethod
    def _kill(w):
        try:
            w.kill()
            w.wait(timeout=3)
        except Exception:
            pass


def default_version(wasm):
    v = os.environ.get("CIVILKIT_VERSION")
    if v:
        return v
    if wasm:
        m = re.search(r"(\d{8})-([0-9a-f]{8})", os.path.abspath(wasm))
        if m:
            return "kernel-" + m.group(2)
    return "kernel-local"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--corpus", default=_run.ROOT,
                    help="the checkout holding corpus/items.jsonl")
    ap.add_argument("--worker", default=os.path.join(HERE, "civilkit_worker.mjs"))
    ap.add_argument("--kernel-dist", default=os.environ.get("CK_KERNEL_DIST", ""),
                    help="the kernel's built packages/dist (kernel-client, session, ...)")
    ap.add_argument("--wasm", default=os.environ.get("CK_WASM", ""), help="ck_wasm.wasm (the wasm kernel)")
    ap.add_argument("--kernel-url", default=os.environ.get("CK_KERNEL_URL", ""),
                    help="a native kernel service (ck-native) URL; the token comes from CK_KERNEL_TOKEN")
    ap.add_argument("--version", default="")
    ap.add_argument("--out")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--timeout", type=int, default=120)
    ap.add_argument("--node", default=os.environ.get("NODE", "node"))
    args, rest = ap.parse_known_args(argv)

    ap2 = argparse.ArgumentParser(add_help=False)
    _run.add_arguments(ap2)
    opts = ap2.parse_args(rest)
    opts.jobs = args.jobs
    opts.out = args.out

    version = args.version or default_version(args.wasm)
    with open(os.path.join(args.corpus, "corpus", "items.jsonl"), encoding="utf-8") as f:
        items = [json.loads(l) for l in f]
    order = [i["id"] for i in items]
    items = _run.select(items, opts)
    out = args.out or os.path.join(args.corpus, "results", "civilkit-%s.jsonl" % version.split()[-1])

    cmd = [args.node, args.worker, "--kernel-dist", args.kernel_dist]
    if args.wasm:
        cmd += ["--wasm", args.wasm]
    if args.kernel_url:
        cmd += ["--kernel-url", args.kernel_url]
    if not args.kernel_dist or not (args.wasm or args.kernel_url):
        ap.error("give --kernel-dist and one of --wasm or --kernel-url")
    pool = Pool(max(1, args.jobs), cmd, args.timeout, dict(os.environ))

    def observe(item):
        obs, wall = pool.run(item)
        row = {"id": item["id"], "adapter": "civilkit", "version": "civilkit " + version, "seconds": round(wall, 3)}
        row.update(obs)
        row["id"] = item["id"]
        row["adapter"] = "civilkit"
        row["version"] = "civilkit " + version
        row["seconds"] = round(wall, 3)
        if row.get("status") not in ("built", "refused", "crash", "timeout", "unsupported", "unmeasured"):
            row["status"] = "crash"
        if row["status"] in ("refused", "crash", "timeout", "unsupported", "unmeasured"):
            row.pop("volume", None)
            row.pop("area", None)
            row.pop("centroid", None)
            row.pop("bbox", None)
            row.pop("valid", None)
            row.pop("measures", None)
            if row["status"] == "unsupported":
                row.pop("seconds", None)
        stl_b64 = row.pop("mesh_stl", None)
        chord = row.pop("mesh_chord", None)
        if row.get("status") == "built" and stl_b64:
            tmp = None
            try:
                with tempfile.NamedTemporaryFile(suffix=".stl", delete=False) as tf:
                    tf.write(base64.b64decode(stl_b64))
                    tmp = tf.name
                m = _run.measure_mesh(tmp)
            except Exception as e:  # noqa: BLE001
                m = {"error": "the mesh could not be written: %s" % e}
            finally:
                if tmp:
                    try:
                        os.remove(tmp)
                    except OSError:
                        pass
            if m.get("volume") is None:
                row["status"] = "refused"
                row["message"] = "the mesh measure failed: %s" % (m.get("error") or "no volume")
                for k in ("volume", "area", "centroid", "bbox", "valid", "measures", "mesh"):
                    row.pop(k, None)
            else:
                row["mesh"] = {"volume": m["volume"], "watertight": m.get("watertight"),
                               "triangles": m.get("triangles"), "bbox": m.get("bbox"), "chord": chord}
                ms = row.get("measures")
                if not isinstance(ms, dict):
                    ms = {}
                    row["measures"] = ms
                ms["mesh_volume"] = m["volume"]
                ms["watertight"] = 1 if m.get("watertight") else 0
        row.setdefault("message", "")
        return row

    try:
        results, ran = _run.run(items, order, out, observe, opts)
    finally:
        pool.close()
    counts = {}
    for r in results:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    print("%s: ran %d, %d items -> %s  %s" % (version, ran, len(results), out, counts))


if __name__ == "__main__":
    main()
