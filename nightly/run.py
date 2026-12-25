"""Nightly: test each new release of SolidCraft, MitCad, FreeCAD and Fusion, and publish the results.

    python run.py              look for new releases, run both suites on them, publish the results
    python run.py --check      only say what is new and what would run
    python run.py --only mitcad

For each program the newest release is compared with the newest version each suite has
results for (this corpus, and the CAD acid tests), on any branch pushed to GitHub. Where a
suite is behind, the release is downloaded, the suite is run, and the results are committed
to `main` of that suite's repository, which rebuilds its site. nightly/README.md says how it is
installed and what it keeps.

Standard library only, but the acid tests' pictures need numpy and Pillow in the Python that runs this.
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
import traceback
import urllib.request
import zipfile

HOME = os.path.dirname(os.path.abspath(__file__))
REPOS = {"corpus": "theironchef/cads-last-stand", "acid": "theironchef/cad-acid-tests"}
CLONES = {k: os.path.join(HOME, "repos", v.split("/")[1]) for k, v in REPOS.items()}
FUSION_NOTES = "https://help.autodesk.com/cloudhelp/ENU/Fusion-ReleaseNotes/files/FIC-REL-NOTES-INC.htm"
ACID_TESTS = ["acid-%d" % i for i in range(1, 12)]
PROGRAMS = {
    "solidcraft": {"name": "SolidCraft", "repo": "tangency-labs/solidcraft", "prereleases": True, "jobs": 4,
                   "asset": r"^solidcraft-cli.*windows-x64\.(zip|7z)$", "exe": "solidcraft-cli.exe", "flag": "--cli"},
    "mitcad": {"name": "MitCad", "repo": "mitcad/Mitcad", "prereleases": True, "jobs": 4,
               "asset": r"^mitcad-\d[\d.]*-windows-x64\.(zip|7z)$", "exe": "mitcad-cli.exe", "flag": "--cli"},
    "freecad": {"name": "FreeCAD", "repo": "FreeCAD/FreeCAD", "prereleases": False, "jobs": 4,
                "asset": r"^FreeCAD.*Windows-x86_64.*\.(7z|zip)$", "exe": "freecadcmd.exe", "flag": "--cmd"},
    "fusion": {"name": "Fusion"},
}
# a command line holding one of these is a test run of someone else's: this job waits for it
RUNNING = r"adapters[\\/](solidcraft|mitcad|freecad|fusion|solidworks|ferrocad)\.py|[\\/]acid\.py|run_(freecad|fusion|fusion_kernel|solidworks)\.py"
DEFAULTS = {
    "other_runs": "",           # a folder of <program>-<version>-run folders made by hand-started runs
    "wait_hours": 6,            # how long to wait for another test run to end
    "free_memory_mb": 8192,     # a batch of the corpus starts only with this much free
    "batch": 500,
    # the author of the commits: git on the PC may have no identity of its own
    "author": ["theironchef", "6278036+theironchef@users.noreply.github.com"],
}


class Problem(Exception):
    """Something that stops one program's run, in words for the log."""


def log(msg):
    print(time.strftime("%Y-%m-%d %H:%M:%S"), msg, flush=True)


def load(name, default):
    path = os.path.join(HOME, name)
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def save(name, data):
    path = os.path.join(HOME, name)
    with open(path + ".new", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, sort_keys=True)
    os.replace(path + ".new", path)


def sh(args, cwd=None, check=True):
    p = subprocess.run(args, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and p.returncode:
        raise Problem("%s failed: %s" % (" ".join(args[:4]), (p.stderr or p.stdout).strip()[-600:]))
    return p.stdout


def stream(args, cwd):
    """Run a harness, its output going to the log. Returns (exit code, the last lines)."""
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")
    p = subprocess.Popen(args, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, encoding="utf-8", errors="replace")
    tail = []
    for line in p.stdout:
        print("   ", line.rstrip(), flush=True)
        tail = (tail + [line])[-20:]
    return p.wait(), "".join(tail)


def key(version):
    """'v26.3' and '26.3.0' are one version: numbers only, without the zeros that end it."""
    parts = [int(x) for x in re.findall(r"\d+", version)]
    while parts and parts[-1] == 0:
        parts.pop()
    return tuple(parts)


# --- what is new --------------------------------------------------------------------------

def newest_release(prog):
    """{version, tag, released, prerelease, asset} of the newest numbered release with a Windows build."""
    p = PROGRAMS[prog]
    best = None
    for r in json.loads(sh(["gh", "api", "repos/%s/releases?per_page=30" % p["repo"]])):
        if r["draft"] or not re.fullmatch(r"v?\d+(\.\d+){1,3}", r["tag_name"]):
            continue
        if r["prerelease"] and not p["prereleases"]:
            continue
        assets = [a for a in r["assets"] if re.search(p["asset"], a["name"], re.I)]
        if assets and (best is None or key(r["tag_name"]) > key(best["tag"])):
            best = {"version": r["tag_name"].lstrip("v"), "tag": r["tag_name"], "released": r["published_at"][:10],
                    "prerelease": r["prerelease"], "asset": min(assets, key=lambda a: len(a["name"]))}
    if best is None:
        raise Problem("no numbered release of %s has an asset matching %s" % (p["repo"], p["asset"]))
    return best


def fusion_module():
    sys.path.insert(0, os.path.join(CLONES["corpus"], "adapters"))
    import fusion
    return fusion


def installed_fusion(fusion):
    """The version the installed Fusion reports, by starting it and stopping it again."""
    f = fusion.Fusion(fusion.find_exe(), log)
    try:
        f.up()
        return f.version
    finally:
        f.stop()


def newest_fusion(state):
    """The Fusion this PC has, updated where Autodesk's release notes name a newer one. Fusion
    is started only when the notes or its install folder say there may be something new."""
    fusion = fusion_module()
    try:
        req = urllib.request.Request(FUSION_NOTES, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=60) as r:
            page = r.read().decode("utf-8", "replace")
        published = max(re.findall(r"\b2\d{3}\.\d+\.\d+\b", page), key=key, default=None)
    except OSError as e:
        log("Fusion's release notes could not be read (%s); looking at the installed Fusion only" % e)
        published = None
    seen = state.get("fusion", {})
    if fusion.find_exe() == seen.get("exe") and (not published or key(published) <= key(seen["version"])):
        return {"version": seen["version"]}
    version = installed_fusion(fusion)
    if published and key(version) < key(published):
        log("Fusion %s is out and this PC has %s: leaving Fusion open 30 minutes to update itself" % (published, version))
        f = fusion.Fusion(fusion.find_exe(), log)
        try:
            f.up()
            time.sleep(1800)
        finally:
            f.stop()
        version = installed_fusion(fusion)
        if key(version) < key(published):
            log("Fusion is still %s; %s is tried again the next night" % (version, published))
    state["fusion"] = {"exe": fusion.find_exe(), "version": version}
    save("state.json", state)
    return {"version": version}


def recorded(suite, prog):
    """The versions the suite has results for, on any pushed branch."""
    clone, out = CLONES[suite], set()
    refs = sh(["git", "for-each-ref", "--format=%(refname)", "refs/remotes/origin"], clone).split()
    for ref in refs:
        for path in sh(["git", "ls-tree", "--name-only", ref, "results/"], clone, check=False).splitlines():
            m = re.fullmatch(r"results/%s-(\d[\w.]*)\.jsonl" % prog, path)
            if m:
                out.add(m.group(1))
    return out


def in_progress(prog, version, config):
    """The folder of a hand-started run of this version, where one was touched in the last 12 hours."""
    path = os.path.join(config["other_runs"], "%s-%s-run" % (prog, version))
    if not config["other_runs"] or not os.path.isdir(path):
        return None
    newest = max([os.path.getmtime(path)] + [os.path.getmtime(e.path) for e in os.scandir(path)])
    return path if time.time() - newest < 12 * 3600 else None


# --- this PC ------------------------------------------------------------------------------

def other_test_runs():
    ps = "Get-CimInstance Win32_Process | Where-Object {$_.Name -like 'py*'} | ForEach-Object {$_.CommandLine}"
    lines = sh(["powershell", "-NoProfile", "-Command", ps]).splitlines()
    return [l.strip() for l in lines if re.search(RUNNING, l)]


def wait_for_others(hours):
    end, said = time.time() + hours * 3600, False
    while True:
        runs = other_test_runs()
        if not runs:
            return
        if not said:
            log("another test run is going, waiting for it: %s" % runs[0][:200])
            said = True
        if time.time() > end:
            raise Problem("another test run was still going after %g hours" % hours)
        time.sleep(300)


def wait_for_memory(mb):
    free = fusion_module().free_memory_mb
    said = False
    while free() < mb:
        if not said:
            log("free memory %d MB, waiting for %d MB" % (free(), mb))
            said = True
        time.sleep(30)


def download(prog, rel):
    """The path of the release's program, downloaded, checked and unpacked."""
    p, a = PROGRAMS[prog], rel["asset"]
    folder = os.path.join(HOME, "downloads", "%s-%s" % (prog, rel["version"]))
    archive, unpacked = os.path.join(folder, a["name"]), os.path.join(folder, "x")
    if not os.path.isdir(unpacked):
        shutil.rmtree(folder, ignore_errors=True)
        os.makedirs(folder)
        log("downloading %s" % a["name"])
        sh(["gh", "release", "download", rel["tag"], "-R", p["repo"], "-p", a["name"], "-D", folder])
        digest = a.get("digest") or ""
        if digest.startswith("sha256:"):
            h = hashlib.sha256()
            with open(archive, "rb") as f:
                for block in iter(lambda: f.read(1 << 20), b""):
                    h.update(block)
            if h.hexdigest() != digest[7:]:
                raise Problem("%s does not match its published checksum" % a["name"])
        part = unpacked + ".part"
        os.makedirs(part)
        if archive.lower().endswith(".zip"):
            with zipfile.ZipFile(archive) as z:
                z.extractall(part)
        else:                           # Windows' own tar reads 7z; Git's, which may come first on PATH, does not
            sh([os.path.join(os.environ["SystemRoot"], "System32", "tar.exe"), "-xf", archive, "-C", part])
        os.rename(part, unpacked)
        os.remove(archive)
    for base, _, files in os.walk(unpacked):
        for f in files:
            if f.lower() == p["exe"]:
                return os.path.join(base, f)
    raise Problem("%s is not in %s" % (p["exe"], a["name"]))


# --- the repositories ---------------------------------------------------------------------

def fetch(suite):
    clone = CLONES[suite]
    if not os.path.isdir(os.path.join(clone, ".git")):
        os.makedirs(os.path.dirname(clone), exist_ok=True)
        sh(["gh", "repo", "clone", REPOS[suite], clone])
    to_main(suite)


def to_main(suite):
    """Put the clone on the newest main."""
    clone = CLONES[suite]
    sh(["git", "fetch", "--prune", "origin"], clone)
    sh(["git", "checkout", "-f", "--detach", "origin/main"], clone)
    sh(["git", "clean", "-fd"], clone)


def publish(suite, title, body, author):
    """Commit what the run left in the clone and push it to main, on top of anything pushed meanwhile."""
    clone = CLONES[suite]
    sh(["git", "add", "-A"], clone)
    sh(["git", "config", "user.name", author[0]], clone)
    sh(["git", "config", "user.email", author[1]], clone)
    sh(["git", "commit", "-m", title, "-m", body], clone)
    for last in (False, False, True):
        sh(["git", "fetch", "origin"], clone)
        try:
            sh(["git", "rebase", "origin/main"], clone)
        except Problem as e:
            sh(["git", "rebase", "--abort"], clone, check=False)
            raise Problem("main changed while the tests ran, and the results conflict with it: %s" % e)
        try:
            sh(["git", "push", "origin", "HEAD:refs/heads/main"], clone)
            break
        except Problem:                 # main moved between the fetch and the push
            if last:
                raise
    log("%s: published as https://github.com/%s/commit/%s" % (title, REPOS[suite], sh(["git", "rev-parse", "HEAD"], clone).strip()))


# --- the corpus ---------------------------------------------------------------------------

def run_corpus(prog, rel, exe, config):
    """Run the whole corpus, going on from where an interrupted run of this version stopped.
    Returns the finished results file, outside the clone."""
    clone, version = CLONES["corpus"], rel["version"]
    with open(os.path.join(clone, "corpus", "manifest.json"), "rb") as f:
        corpus = hashlib.sha256(f.read()).hexdigest()[:12]
    work = os.path.join(HOME, "work", "%s-%s-%s" % (prog, version, corpus))
    os.makedirs(work, exist_ok=True)
    out, ids_file = os.path.join(work, "results.jsonl"), os.path.join(work, "ids.txt")
    with open(os.path.join(clone, "corpus", "items.jsonl"), encoding="utf-8") as f:
        ids = [json.loads(l)["id"] for l in f]
    adapter = [sys.executable, os.path.join("adapters", prog + ".py"), "--out", out]

    def rows():
        if not os.path.exists(out):
            return {}
        with open(out, encoding="utf-8") as f:
            return {r["id"]: r for r in map(json.loads, f)}

    def go(chosen, *more):
        with open(ids_file, "w", encoding="utf-8") as f:
            f.write("\n".join(chosen))
        code, tail = stream(adapter + ["--ids", ids_file] + list(more), clone)
        if code:
            raise Problem("the corpus run stopped (exit %d): %s" % (code, tail[-600:]))

    if prog == "fusion":                # one Fusion, one item at a time; the adapter watches memory itself
        go(ids, "--missing")
    else:
        adapter += [PROGRAMS[prog]["flag"], exe]
        have = rows()
        todo = [i for i in ids if i not in have]
        for k in range(0, len(todo), config["batch"]):
            wait_for_memory(config["free_memory_mb"])
            go(todo[k:k + config["batch"]], "--missing", "--jobs", str(PROGRAMS[prog]["jobs"]))
        late = [i for i, r in rows().items() if r["status"] == "timeout"]
        if late:
            log("%d items gave no answer in time: running them again two at a time" % len(late))
            go(late, "--merge", "--jobs", "2")
    missing = set(ids) - set(rows())
    if missing:
        raise Problem("%d items of the corpus have no result" % len(missing))
    return out


def add_version(path, prog, rel):
    """Add the version to results/runs.json as the file is laid out, one version a line."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    info = {}
    if rel.get("released"):
        info["released"] = rel["released"]
        if rel.get("prerelease"):
            info["prerelease"] = True
    m = re.search(r'\n  "%s": \{.*?"versions": \{.*?(?=\n    \})' % re.escape(prog), text, re.S)
    if not m:
        raise Problem("results/runs.json has no versions of %s" % prog)
    text = text[:m.end()] + ',\n      "%s": %s' % (rel["version"], json.dumps(info)) + text[m.end():]
    json.loads(text)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def report_corpus(clone, prog, version):
    """Bring README.md's table up to date from the newest file of each program. Returns the
    text of the commit message. The table's columns are defined under it in README.md."""
    sys.path.insert(0, clone)
    from cadexact import judge, metrics, site
    items = judge.load_items()
    if isinstance(items, list):
        items = {i["id"]: i for i in items}
    readme = os.path.join(clone, "README.md")
    with open(readme, encoding="utf-8") as f:
        text = f.read()
    names = {"SolidCraft": "solidcraft", "MitCad": "mitcad", "FreeCAD": "freecad", "Fusion": "fusion",
             "SOLIDWORKS": "solidworks"}
    files = {}
    for f in os.listdir(os.path.join(clone, "results")):
        if f.endswith(".jsonl"):
            p, v = site.split_name(f)
            files.setdefault(p, []).append((site._key(v), v, os.path.join(clone, "results", f)))
    newest = {p: max(v) for p, v in files.items()}
    if newest[prog][1] != version:
        raise Problem("results/ already holds %s %s, newer than %s" % (prog, newest[prog][1], version))
    rows = {p: site.judge_file(newest[p][2], items) for p in names.values()}
    with open(os.path.join(clone, "corpus", "history.json"), encoding="utf-8") as f:
        steps = json.load(f).values()
    added = {x for s in steps for x in s.get("new_items", ())}
    families = {x for s in steps for x in s.get("new_families", ())}
    common = set.intersection(*(set(metrics.asked(r)) for r in rows.values()))
    common = {i for i in common if i not in added and items[i]["family"] not in families}
    with open(os.path.join(clone, "corpus", "manifest.json"), encoding="utf-8") as f:
        corpus_version = json.load(f)["version"]
    notes = []
    if "{:,} scored items".format(len(common)) not in text:
        notes.append("The programs now share {:,} scored items; the prose around the table in README.md gives another "
                     "number.".format(len(common)))
    for name, p in names.items():
        t = metrics.tally(rows[p], common)
        b = t["build"]
        cells = "%.1f%% | %.1f%% | %.1f%% | %.2f%% |" % (
            metrics.headline(rows[p])["by_subsystem"], metrics.pct(b["exact"], b["n"]), metrics.pct(b["gaps"], b["n"]),
            metrics.pct(t["defects"], t["asked"]))

        def line(m):
            label = "%s %s" % (name, version) if p == prog else m.group(1)
            ran_on = " %s " % corpus_version if p == prog else m.group(2)
            return "| %s |%s| %s" % (label, ran_on, cells)
        text, n = re.subn(r"(?m)^\| (%s [^|]*?) \|([^|]*)\| .*$" % name, line, text)
        if n != 1:
            raise Problem("README.md's results table has %d rows for %s" % (n, name))
    with open(readme, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)

    now, own = rows[prog], metrics.tally(rows[prog])
    lines = ["Headline %.1f%%. Of %s must-build items, %s built exactly, %d gaps. %d defects over %s scored items asked, %d skipped."
             % (metrics.headline(now)["by_subsystem"], format(own["build"]["n"], ","), format(own["build"]["exact"], ","),
                own["build"]["gaps"], own["defects"], format(own["asked"], ","), own["skipped"])]
    earlier = sorted(files[prog])[:-1]
    if earlier:
        before = site.judge_file(earlier[-1][2], items)
        ch, was = metrics.changes(before, now), metrics.tally(before)
        lines.append("Against %s, on the %s items both were asked: %d must-build items gained, %d lost, %d defects fixed, %d new."
                     % (earlier[-1][1], format(ch["both"], ","), len(ch["exact_gained"]), len(ch["exact_lost"]),
                        len(ch["defects_fixed"]), len(ch["defects_new"])))
        if len(ch["exact_lost"]) + len(ch["defects_new"]) > 50 or own["kinds"]["crash"] > was["kinds"]["crash"] + 20:
            notes.append("CHECK THIS RUN: it is a large drop. The release may have changed a command the adapter uses.")
        for what in ("exact_lost", "defects_new"):
            if ch[what]:
                lines.append("%s: %s" % (what.replace("_", " ").capitalize(), ", ".join(ch[what][:20])
                                         + (" and %d more" % (len(ch[what]) - 20) if len(ch[what]) > 20 else "")))
    notes.append("README.md's table is updated; the discussion in results/README.md is not rewritten by this job.")
    return "\n\n".join(lines + notes)


def corpus(prog, rel, exe, config):
    to_main("corpus")
    out, clone = run_corpus(prog, rel, exe, config), CLONES["corpus"]
    to_main("corpus")                   # the run takes an hour or more: write the report on today's main
    shutil.copyfile(out, os.path.join(clone, "results", "%s-%s.jsonl" % (prog, rel["version"])))
    add_version(os.path.join(clone, "results", "runs.json"), prog, rel)
    # in a process of its own: a second program tonight must not get an earlier main's modules from memory
    code, body = subprocess_report(clone, prog, rel["version"])
    if code:
        raise Problem("the results could not be summed up: %s" % body[-600:])
    with open(os.path.join(clone, "corpus", "manifest.json"), encoding="utf-8") as f:
        on = json.load(f)["version"]
    publish("corpus", "Results: %s %s on corpus %s" % (PROGRAMS[prog]["name"], rel["version"], on), body, config["author"])
    shutil.rmtree(os.path.dirname(out), ignore_errors=True)


def subprocess_report(clone, prog, version):
    p = subprocess.run([sys.executable, os.path.abspath(__file__), "--report", clone, prog, version],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    return p.returncode, (p.stdout if p.returncode == 0 else p.stderr or p.stdout).strip()


# --- the acid tests -----------------------------------------------------------------------

def acid(prog, rel, exe, config):
    clone, version = CLONES["acid"], rel["version"]
    to_main("acid")
    if prog == "freecad" and version.count(".") == 1:
        version += ".0"                 # as FreeCAD names itself, and as the results here are named
    out = os.path.join(clone, "results", "%s-%s.jsonl" % (prog, version))
    if prog == "fusion":
        acid_fusion(clone, out)
    else:
        script = {"solidcraft": "solidcraft/acid.py", "mitcad": "mitcad/acid.py", "freecad": "tools/run_freecad.py"}[prog]
        code, tail = stream([sys.executable, script, exe, "--out", out], clone)
        if code:
            raise Problem("the acid tests stopped (exit %d): %s" % (code, tail[-600:]))
    with open(out, encoding="utf-8") as f:
        tested = {json.loads(l)["test"] for l in f}
    if set(ACID_TESTS) - tested:
        raise Problem("no result for %s" % ", ".join(sorted(set(ACID_TESTS) - tested)))
    sh([sys.executable, "tools/site.py"], clone)
    with open(os.path.join(clone, "SCOREBOARD.md"), encoding="utf-8") as f:
        board = f.read()
    label = "%s %s" % (PROGRAMS[prog]["name"], version)
    scores = re.findall(r"(?m)^\| (%s \S+) \| (\d+/\d+) \|$" % PROGRAMS[prog]["name"], board)
    score = dict(scores).get(label)
    if score is None:
        raise Problem("%s is not in SCOREBOARD.md" % label)
    older = [s for s in scores if s[0] != label]
    body = "%d stages pass before the first failure of each test, of %s." % tuple(map(int, score.split("/")))
    if older:
        body += " %s had %s." % older[0]
    publish("acid", "Add %s: %s" % (label, score), body, config["author"])


def acid_fusion(clone, out):
    """One test at a time, so that Fusion can be started again after one that hangs it."""
    fusion = fusion_module()
    f = fusion.Fusion(fusion.find_exe(), log)
    try:
        for t in ACID_TESTS:
            f.up()
            code, tail = stream([sys.executable, "tools/run_fusion.py", t, "--out", out], clone)
            if code or "hung" in tail:
                log("%s: starting Fusion again" % t)
                f.stop()
    finally:
        f.stop()


# --- the night ----------------------------------------------------------------------------

def one_program(prog, config, state, check):
    have = {suite: recorded(suite, prog) for suite in REPOS}
    if prog == "fusion":
        if check:
            log("Fusion: a check does not start it; last seen %s, tested %s"
                % (state.get("fusion", {}).get("version", "never"), {s: max(v, key=key, default=None) for s, v in have.items()}))
            return
        rel = newest_fusion(state)
    else:
        rel = newest_release(prog)
    todo = [s for s in REPOS if not have[s] or key(rel["version"]) > max(map(key, have[s]))]
    busy = in_progress(prog, rel["version"], config)
    if busy and "corpus" in todo:
        log("%s %s: the corpus run is left to the one in %s" % (prog, rel["version"], busy))
        todo.remove("corpus")
    log("%s: newest %s%s; to run: %s" % (prog, rel["version"], " (%s)" % rel["asset"]["name"] if "asset" in rel else "",
                                       ", ".join(todo) or "nothing"))
    if check or not todo:
        return
    exe = None if prog == "fusion" else download(prog, rel)
    problems = []
    for suite in sorted(todo):          # the acid tests first: minutes, where the corpus takes an hour or more
        try:
            if suite == "acid":
                acid(prog, rel, exe, config)
            else:
                corpus(prog, rel, exe, config)
        except (Exception, SystemExit) as e:  # noqa: BLE001  the other suite still runs
            problems.append("%s: %s" % (suite, e))
            if not isinstance(e, Problem):
                traceback.print_exc()
    if problems:
        raise Problem("; ".join(problems))
    if exe:
        shutil.rmtree(os.path.join(HOME, "downloads", "%s-%s" % (prog, rel["version"])), ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="only say what is new")
    ap.add_argument("--only", choices=sorted(PROGRAMS))
    ap.add_argument("--report", nargs=3, help=argparse.SUPPRESS)
    opts = ap.parse_args()
    if opts.report:
        print(report_corpus(*opts.report))
        return 0
    config, state = dict(DEFAULTS, **load("config.json", {})), load("state.json", {})
    result = {"started": datetime.datetime.now().astimezone().isoformat(timespec="seconds"), "problems": {}}
    try:
        if not opts.check:
            wait_for_others(config["wait_hours"])
        for suite in REPOS:
            fetch(suite)
        for prog in [opts.only] if opts.only else PROGRAMS:
            try:
                one_program(prog, config, state, opts.check)
            except (Exception, SystemExit) as e:  # noqa: BLE001  the other programs still run
                log("%s: PROBLEM: %s" % (prog, e))
                if not isinstance(e, Problem):
                    traceback.print_exc()
                result["problems"][prog] = str(e)
    except Problem as e:
        log("PROBLEM: %s" % e)
        result["problems"]["all"] = str(e)
    result["ended"] = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    if not opts.check:
        save("last-run.json", result)
    log("done, %d problems" % len(result["problems"]))
    return 1 if result["problems"] else 0


if __name__ == "__main__":
    sys.exit(main())
