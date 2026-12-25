# Nightly run

`run.py` looks for a new release of SolidCraft, MitCad, FreeCAD and Fusion, runs this corpus
and the [CAD acid tests](https://github.com/theironchef/cad-acid-tests) on it, and pushes the
results to `main` of each repository, which rebuilds the sites. Nobody reviews them first.

- **What counts as new.** The newest numbered release (GitHub's releases; for Fusion, Autodesk's
  release notes and the installed Fusion), where a suite has no result as new on any pushed
  branch. Releases in between are not run. Prereleases count for SolidCraft and MitCad, not for
  FreeCAD. Fusion updates itself: when the notes name a newer one, the job leaves it open for 30
  minutes, and tries again the next night if the update has not come.
- **What it publishes.** One commit per release and suite. This repository's brings `results/`,
  `runs.json` and the table in the main README up to date; the discussion in `results/README.md`
  stays as it was. A large drop against the version before is published too, with "CHECK THIS RUN"
  in the commit message, since a release that changes a command looks the same as one that fails.
- **Other runs.** The job waits up to 6 hours for a test run someone else started on the PC, and
  leaves a version's corpus run alone while its folder in `other_runs` was touched in the last
  12 hours. It does not use or stop a Fusion it did not start.
- **Interrupted.** The corpus goes on where it stopped, the next night.

## Install

On Windows, with Python 3.10 or later, git and a signed-in `gh`:

```
powershell -ExecutionPolicy Bypass -File nightly\install.ps1 -At 22:00
```

This copies `run.py` to `%USERPROFILE%\sc_dev\nightly` (`-Dest` to change it), with its own clones
and Python environment, and schedules it daily as "CAD nightly tests". Run it again after changing
`run.py`. `-At` is in the PC's time zone. Fusion needs the user signed in and its MCP server on.

There, `logs\` has a log a night, `last-run.json` says how the last one went, and
`run.cmd --check` says what is new without running anything.
