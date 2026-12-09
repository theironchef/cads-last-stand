"""One program across its versions.

    python -m cadexact.history results/solidcraft-*.jsonl

Judges each file with today's corpus and prints, as Markdown: one row per version with
the numbers of cadexact.metrics (no single pass rate), the exact rate of the must-build
items of each subsystem, and the paired changes from each version to the next (items that
were built exactly and now are not, the reverse, and defects fixed and new), by family.

An item a version has no command for is skipped in that version, so the rows are not
over the same items; the changes between two versions count only items both were asked.
"""
import os
import re
import sys

from . import metrics
from .judge import judge, load_items, read_results
from .metrics import KINDS


def _key(version):
    return tuple(int(p) if p.isdigit() else p for p in re.split(r"[.\-]", str(version)))


def load(paths, items):
    """[(version, {id: (item, verdict dict)})], oldest first."""
    runs = []
    for path in paths:
        results = read_results(path)
        if not results:
            continue
        rows = {}
        for obs in results:
            it = items.get(obs["id"])
            if it is not None:
                rows[obs["id"]] = (it, judge(it, obs))
        runs.append((str(results[0].get("version") or os.path.basename(path)).split()[-1], rows))
    runs.sort(key=lambda r: _key(r[0]))
    return runs


def summary(runs, out):
    w = out.write
    w("| version | must build | exact | | by family | gaps | | defects there | must refuse | defects, all asked | | %s | skipped |\n" % " | ".join(KINDS))
    w("|---|---|---|---|---|---|---|---|---|---|---|%s---|\n" % ("---|" * len(KINDS)))
    for version, rows in reversed(runs):
        t = metrics.tally(rows)
        b, r = t["build"], t["refuse"]
        w("| %s | %s | %s | %.1f%% | %.1f%% | %s | %.1f%% | %d | %d of %d | %d | %.2f%% | %s | %d |\n" % (
            version, format(b["n"], ","), format(b["exact"], ","), metrics.pct(b["exact"], b["n"]),
            t["exact_by_family"], format(b["gaps"], ","), metrics.pct(b["gaps"], b["n"]), b["defects"],
            r["refused"], r["n"], t["defects"], metrics.pct(t["defects"], t["asked"]),
            " | ".join(str(t["kinds"][k]) for k in KINDS), t["skipped"]))


def latitude(runs, out):
    w = out.write
    w("\nWhere more than one answer is right (not scored): what each version chose.\n\n")
    w("| version | class | asked | exact | snapped | split | empty | refused | not accepted | defects |\n|---|---|---|---|---|---|---|---|---|---|\n")
    for version, rows in reversed(runs):
        t = metrics.tally(rows)
        for c in metrics.LATITUDE:
            x = t["latitude"][c]
            w("| %s | %s | %d | %d | %d | %d | %d | %d | %d | %d |\n" % (
                version, c, x["n"], x["exact"], x["snapped"], x["split"], x["empty"], x["refused"],
                x["unaccepted"], x["defects"]))


def by_subsystem(runs, out):
    w = out.write
    subs = sorted({it["subsystem"] for _, rows in runs for it, _ in rows.values()})
    w("\nMust-build items built exactly, by subsystem.\n\n| subsystem | %s |\n" % " | ".join(v for v, _ in runs))
    w("|---|%s\n" % ("---|" * len(runs)))
    tallies = [metrics.tally(rows)["subsystems"] for _, rows in runs]
    for s in subs:
        cells = ["%d/%d" % tuple(t[s]) if s in t else "" for t in tallies]
        w("| %s | %s |\n" % (s, " | ".join(cells)))


def changes(runs, out):
    w = out.write
    w("\n")
    for (v0, r0), (v1, r1) in zip(runs, runs[1:]):
        ch = metrics.changes(r0, r1)
        w("%s to %s, on the %d items both were asked: exact gained %d, exact lost %d; defects fixed %d, new defects %d\n" % (
            v0, v1, ch["both"], len(ch["exact_gained"]), len(ch["exact_lost"]),
            len(ch["defects_fixed"]), len(ch["defects_new"])))
        for label, ids, rows in (("lost", ch["exact_lost"], r1), ("gained", ch["exact_gained"], r0),
                                 ("new defect", ch["defects_new"], r1)):
            fam = {}
            for i in ids:
                it, j = rows[i]
                t = fam.setdefault(it["family"], {})
                t[j["verdict"]] = t.get(j["verdict"], 0) + 1
            for f in sorted(fam, key=lambda f: -sum(fam[f].values())):
                what = ", ".join("%s %d" % kv for kv in sorted(fam[f].items()))
                w("  %-10s %-24s %4d  (%s %s)\n" % (
                    label, f, sum(fam[f].values()), "was" if label == "gained" else "now", what))


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    runs = load(argv, load_items())
    summary(runs, sys.stdout)
    latitude(runs[-1:], sys.stdout)
    by_subsystem(runs, sys.stdout)
    changes(runs, sys.stdout)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
