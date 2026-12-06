"""One program across its versions.

    python -m cadexact.history results/solidcraft-*.jsonl

Judges each file with today's corpus and prints, as Markdown: one row per version, the
pass rate of each subsystem per version, and what changed from each version to the next
(items that passed and now do not, and the reverse), grouped by family.

An item a version has no command for is skipped in that version, so the rows are not
over the same items; the changes between two versions count only items both were asked.
"""
import os
import re
import sys

from .judge import FAILS, judge, load_items, read_results

KINDS = ("wrong", "invalid-body", "mismeasured", "hang", "crash")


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


def asked(rows):
    """The scored items the version could be asked."""
    return {i: r for i, r in rows.items() if r[1]["pass"] is not None and r[1]["verdict"] != "skipped"}


def summary(runs, out):
    w = out.write
    w("| version | asked | pass | | defects | %s | gaps | skipped |\n" % " | ".join(KINDS))
    w("|---|---|---|---|---|%s---|---|\n" % ("---|" * len(KINDS)))
    for version, rows in reversed(runs):
        a = asked(rows)
        n = len(a)
        p = sum(1 for r in a.values() if r[1]["pass"])
        kinds = [sum(1 for r in a.values() if r[1]["verdict"] == k) for k in KINDS]
        bad = sum(1 for r in a.values() if r[1]["verdict"] in FAILS)
        skipped = sum(1 for it, j in rows.values() if j["verdict"] == "skipped" and it.get("scored"))
        w("| %s | %s | %s | %.1f%% | %d | %s | %d | %d |\n" % (
            version, format(n, ","), format(p, ","), 100.0 * p / max(1, n), bad,
            " | ".join(str(k) for k in kinds), n - p - bad, skipped))


def by_subsystem(runs, out):
    w = out.write
    subs = sorted({it["subsystem"] for _, rows in runs for it, _ in rows.values()})
    w("\n| subsystem | %s |\n" % " | ".join(v for v, _ in runs))
    w("|---|%s\n" % ("---|" * len(runs)))
    for s in subs:
        cells = []
        for _, rows in runs:
            a = [r for r in asked(rows).values() if r[0]["subsystem"] == s]
            cells.append("%d/%d" % (sum(1 for r in a if r[1]["pass"]), len(a)) if a else "")
        w("| %s | %s |\n" % (s, " | ".join(cells)))


def changes(runs, out):
    w = out.write
    w("\n")
    for (v0, r0), (v1, r1) in zip(runs, runs[1:]):
        a0, a1 = asked(r0), asked(r1)
        both = set(a0) & set(a1)
        lost = sorted(i for i in both if a0[i][1]["pass"] and not a1[i][1]["pass"])
        won = sorted(i for i in both if not a0[i][1]["pass"] and a1[i][1]["pass"])
        w("%s to %s: %d items stop passing, %d start passing\n" % (v0, v1, len(lost), len(won)))
        for label, ids, rows in (("stop", lost, a1), ("start", won, a0)):
            fam = {}
            for i in ids:
                it, j = rows[i]
                t = fam.setdefault(it["family"], {})
                t[j["verdict"]] = t.get(j["verdict"], 0) + 1
            for f in sorted(fam, key=lambda f: -sum(fam[f].values())):
                what = ", ".join("%s %d" % kv for kv in sorted(fam[f].items()))
                w("  %-5s %-24s %4d  (%s %s)\n" % (
                    label, f, sum(fam[f].values()), "now" if label == "stop" else "was", what))


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    runs = load(argv, load_items())
    summary(runs, sys.stdout)
    by_subsystem(runs, sys.stdout)
    changes(runs, sys.stdout)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
