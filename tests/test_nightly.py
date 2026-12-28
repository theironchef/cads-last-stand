import importlib.util
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
spec = importlib.util.spec_from_file_location("nightly_run", os.path.join(ROOT, "nightly", "run.py"))
run = importlib.util.module_from_spec(spec)
spec.loader.exec_module(run)


class Nightly(unittest.TestCase):
    def test_versions(self):
        self.assertEqual(run.key("v26.3"), run.key("26.3.0"))
        self.assertGreater(run.key("0.100.0"), run.key("0.99.1"))
        self.assertGreater(run.key("2707.1.23"), run.key("2706.1.17"))

    def test_add_version_keeps_the_layout(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        path = os.path.join(tmp, "runs.json")
        shutil.copyfile(os.path.join(ROOT, "results", "runs.json"), path)
        for prog in ("mitcad", "fusion", "solidcraft"):
            run.add_version(path, prog, {"version": "99.1", "released": "2030-01-02", "prerelease": prog == "mitcad"})
        with open(path) as f:
            text = f.read()
        with open(os.path.join(ROOT, "results", "runs.json")) as f:
            before = f.read()
        self.assertEqual(len(text.splitlines()), len(before.splitlines()) + 3)
        data = json.loads(text)
        self.assertEqual(data["mitcad"]["versions"]["99.1"], {"released": "2030-01-02", "prerelease": True})
        self.assertEqual(data["fusion"]["versions"]["99.1"], {"released": "2030-01-02"})

    def test_the_readme_has_one_score_a_program(self):
        """The rows report_corpus rewrites: each program once, then its corpus and its score. (A
        job installed before the table had one score writes more cells, which GitHub hides.)"""
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            text = f.read()
        with open(os.path.join(ROOT, "results", "runs.json"), encoding="utf-8") as f:
            names = [info["name"] for info in json.load(f).values()]
        for name in names:
            rows = re.findall(r"(?m)^\| %s [^|]*? \|[^|]*\| .*$" % re.escape(name), text)
            self.assertEqual(len(rows), 1, name)
            self.assertRegex(rows[0].split("|")[3], r"^ \d+\.\d% $")

    def test_release_choice(self):
        def rel(tag, pre=False, assets=("mitcad-browser-2026.1220.1-windows-x64.zip", "mitcad-0.1.0-windows-x64.zip"), draft=False):
            return {"tag_name": tag, "prerelease": pre, "draft": draft, "published_at": "2030-01-02T00:00:00Z",
                    "assets": [{"name": a} for a in assets]}
        releases = [rel("nightly-2030"), rel("v0.99.0"), rel("v0.100.0", pre=True), rel("v0.101.0", assets=("source.zip",)),
                    rel("v0.102.0", draft=True)]
        old, run.sh = run.sh, lambda *a, **k: json.dumps(releases)
        self.addCleanup(setattr, run, "sh", old)
        self.assertEqual(run.newest_release("mitcad")["version"], "0.100.0")
        self.assertEqual(run.newest_release("mitcad")["asset"]["name"], "mitcad-0.1.0-windows-x64.zip")

    def test_publish_goes_on_top_of_a_main_that_moved(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)

        def git(where, *args):
            return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com"] + list(args),
                                  cwd=where, check=True, capture_output=True, text=True).stdout

        def write(where, name):
            with open(os.path.join(where, name), "w") as f:
                f.write(name)
        origin, clone, other = (os.path.join(tmp, n) for n in ("origin", "clone", "other"))
        git(tmp, "init", "-q", "--bare", "-b", "main", origin)
        git(tmp, "clone", "-q", origin, other)
        write(other, "first")
        git(other, "add", "-A")
        git(other, "commit", "-qm", "first")
        git(other, "push", "-q", "origin", "HEAD:main")
        git(tmp, "clone", "-q", origin, clone)
        old, run.CLONES = run.CLONES, {"acid": clone}
        self.addCleanup(setattr, run, "CLONES", old)
        run.to_main("acid")
        write(clone, "result")
        write(other, "meanwhile")
        git(other, "add", "-A")
        git(other, "commit", "-qm", "meanwhile")
        git(other, "push", "-q", "origin", "HEAD:main")
        run.publish("acid", "Add a result", "body", ["a", "a@example.com"])
        self.assertEqual(git(origin, "log", "--format=%s", "main").split("\n")[:3], ["Add a result", "meanwhile", "first"])


if __name__ == "__main__":
    unittest.main()
