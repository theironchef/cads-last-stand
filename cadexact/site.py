"""Build the static site: results over time for each program, and the item viewer.

    python -m cadexact.site [--out _site] [results/*.jsonl ...]

Every results file is judged with today's corpus, so the numbers on the site are what
`python -m cadexact.judge` prints. With no files named, every `results/*.jsonl` is used.

The site is plain files:

    index.html                 the results page (site/index.html)
    data/summary.json          one row per program and version, by subsystem and by family
    data/item-results.json     what each program did on each item, for the viewer
    viewer/index.html          the item viewer (viewer/index.html)
    corpus/items.jsonl         the corpus, which the viewer reads
    corpus/manifest.json

A results file is named `<program>-<version>.jsonl`. `results/runs.json` gives each
program its display name and, where known, each version's release date.
"""
import glob
import json
import os
import re
import shutil
import sys

from .judge import FAILS, ROOT, judge, load_items, read_results

KINDS = ("wrong", "invalid-body", "mismeasured", "hang", "crash")
CODES = "0123456789abcdefghijklmnopqrstuvwxyz"


def _key(version):
    return tuple((0, int(p)) if p.isdigit() else (1, p) for p in re.split(r"[.\-]", str(version)))


def split_name(path):
    """('solidcraft', '0.55.0') from results/solidcraft-0.55.0.jsonl."""
    base = os.path.basename(path)
    base = base[:-6] if base.endswith(".jsonl") else base
    program, _, version = base.partition("-")
    return program, version


def judge_file(path, items):
    """{id: (item, verdict dict)} for the items of today's corpus the file has."""
    rows = {}
    for obs in read_results(path):
        it = items.get(obs["id"])
        if it is not None:
            rows[obs["id"]] = (it, judge(it, obs))
    return rows


def tally(rows):
    """One version's numbers. `asked` is the scored items the program has a command for."""
    asked = [r for r in rows.values() if r[1]["pass"] is not None and r[1]["verdict"] != "skipped"]
    passed = [r for r in asked if r[1]["pass"]]
    regular = [r for r in asked if r[0]["class"] == "regular"]
    bad = [r for r in asked if r[1]["verdict"] in FAILS]

    def by(key):
        tab = {}
        for it, j in asked:
            t = tab.setdefault(it[key], [0, 0])
            t[0] += bool(j["pass"])
            t[1] += 1
        return {k: tab[k] for k in sorted(tab)}

    return {
        "asked": len(asked),
        "pass": len(passed),
        "regular": [sum(1 for r in regular if r[1]["pass"]), len(regular)],
        "defects": len(bad),
        "kinds": {k: sum(1 for r in bad if r[1]["verdict"] == k) for k in KINDS},
        "gaps": len(asked) - len(passed) - len(bad),
        "skipped": sum(1 for it, j in rows.values() if j["verdict"] == "skipped" and it.get("scored")),
        "subsystems": by("subsystem"),
        "families": by("family"),
    }


def build(paths, out_dir):
    items = load_items()
    with open(os.path.join(ROOT, "corpus", "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    meta = {}
    meta_path = os.path.join(ROOT, "results", "runs.json")
    if os.path.exists(meta_path):
        with open(meta_path, encoding="utf-8") as f:
            meta = json.load(f)

    programs = {}
    for path in paths:
        program, version = split_name(path)
        rows = judge_file(path, items)
        if rows:
            programs.setdefault(program, []).append((version, rows))

    summary = {
        "corpus": {
            "version": manifest.get("version"),
            "items": len(items),
            "scored": sum(1 for i in items.values() if i.get("scored")),
            "families": len({i["family"] for i in items.values()}),
            "subsystems": sorted({i["subsystem"] for i in items.values()}),
            "family_subsystem": {i["family"]: i["subsystem"] for i in items.values()},
        },
        "programs": [],
    }
    labels, columns = [], []
    for program in sorted(programs):
        info = meta.get(program, {})
        runs = sorted(programs[program], key=lambda r: _key(r[0]))
        entry = {"key": program, "name": info.get("name", program), "url": info.get("url"), "runs": []}
        for version, rows in runs:
            row = {"version": version}
            row.update(info.get("versions", {}).get(version, {}))
            row.update(tally(rows))
            entry["runs"].append(row)
            labels.append("%s %s" % (entry["name"], version))
            columns.append(rows)
        summary["programs"].append(entry)

    verdicts = ["pass"]
    per_item = {}
    for iid in sorted(items):
        cells = []
        for rows in columns:
            r = rows.get(iid)
            if r is None or r[1]["verdict"] == "skipped":
                cells.append("-")
                continue
            v = "pass" if r[1]["pass"] else r[1]["verdict"]
            if r[1]["pass"] is None:
                v = "unscored"
            if v not in verdicts:
                verdicts.append(v)
            cells.append(CODES[verdicts.index(v)])
        per_item[iid] = "".join(cells)

    os.makedirs(os.path.join(out_dir, "data"), exist_ok=True)
    os.makedirs(os.path.join(out_dir, "viewer"), exist_ok=True)
    os.makedirs(os.path.join(out_dir, "corpus"), exist_ok=True)
    _dump(os.path.join(out_dir, "data", "summary.json"), summary)
    _dump(os.path.join(out_dir, "data", "item-results.json"), {"runs": labels, "verdicts": verdicts, "items": per_item})
    shutil.copyfile(os.path.join(ROOT, "site", "index.html"), os.path.join(out_dir, "index.html"))
    shutil.copyfile(os.path.join(ROOT, "viewer", "index.html"), os.path.join(out_dir, "viewer", "index.html"))
    for name in ("items.jsonl", "manifest.json"):
        shutil.copyfile(os.path.join(ROOT, "corpus", name), os.path.join(out_dir, "corpus", name))
    with open(os.path.join(out_dir, ".nojekyll"), "w", encoding="utf-8"):
        pass
    return summary


def _dump(path, data):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, separators=(",", ":"), sort_keys=True)
        f.write("\n")


def main(argv):
    out_dir = os.path.join(ROOT, "_site")
    if argv and argv[0] == "--out":
        out_dir, argv = argv[1], argv[2:]
    paths = argv or sorted(glob.glob(os.path.join(ROOT, "results", "*.jsonl")))
    if not paths:
        print("no results files")
        return 2
    summary = build(paths, out_dir)
    for p in summary["programs"]:
        for r in p["runs"]:
            print("%-12s %-8s %5d of %5d pass (%.1f%%)" % (
                p["name"], r["version"], r["pass"], r["asked"], 100.0 * r["pass"] / max(1, r["asked"])))
    print("site written to " + out_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
