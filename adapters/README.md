# Adapters

An adapter runs the corpus on one CAD program. It is the only program-specific code in
this repository, and it is deliberately dumb:

1. read `corpus/items.jsonl`;
2. for each item, turn `build` (the neutral recipe) into that program's commands and run them;
3. write down what the program did, one JSON line per item, in `results/<program>-<version>.jsonl`.

An adapter **never reads** `expected`, `accept`, `class`, `alts`, `traps` or `reference`, and
**never decides** whether a result is right. Verdicts are worked out afterwards by
`python -m cadexact.judge`, from the corpus as it is that day. So a results file stays valid
when the corpus's rules change, and nobody can tune an adapter to the answers.

Anything that can drive a CAD program can be an adapter: a Python script, a macro in the
program's own language that reads the JSON, or a person with a spreadsheet. `solidcraft.py`
drives a command-line tool; `freecad.py` starts the program's own Python console on
`freecad_worker.py`, which is handed the recipe and nothing else.

## The recipe

`build` is a list of steps, run in order. All numbers are decimal strings: read them with
a decimal or rational type if the program takes one, otherwise as 64-bit floats.
Lengths are millimetres. The frame is right-handed.

Steps that make a shape take `name`, and `mode`: `new` (a new body called `name`), or
`join`, `cut`, `intersect` against the body `target`.

| `op` | fields | meaning |
|---|---|---|
| `box` | `min` [x,y,z], `size` [x,y,z] | an axis-aligned block |
| `cylinder` | `base`, `axis`, `r`, `h` | from the centre of its base along the axis: `+x`, `+y`, `+z`, or a unit vector [x,y,z] whose components are exact decimals |
| `cone` | `base`, `axis`, `r0`, `r1`, `h` | radius `r0` at the base and `r1` at the top; `r1` may be 0 |
| `sphere` | `center`, `r` | |
| `torus` | `center`, `axis`, `R`, `r` | centre-circle radius `R`, tube radius `r` |
| `fillet` | `body`, `edges`, `r` | a constant-radius round on each picked edge |
| `chamfer` | `body`, `edges`, `d1`, `d2`, `d1_face` | setback `d1` on the picked face `d1_face`, `d2` on the other; `d1_face` is absent when they are equal |
| `shell` | `body`, `open`, `t` | hollow to wall thickness `t`, inward; `open` lists the faces removed (may be empty: a sealed void) |
| `offset_face` | `body`, `face`, `d` | move one face along its outward normal by `d` (negative: inward) |
| `draft` | `body`, `faces`, `slope`, `neutral` {`point`, `normal`} | tilt the faces inward by `slope` (the tangent of the draft angle) per unit of distance along `normal` from the neutral plane, which stays fixed |
| `pattern_linear` | `feature`, `dir`, `count`, `pitch` | `count` copies in all (the original included) of the named earlier step |
| `pattern_circular` | `feature`, `axis` {`point`, `dir`}, `count` | `count` copies in all, evenly around the axis |
| `mirror` | `body`, `plane` {`point`, `normal`}, `join` | mirror the body; `join` says whether to unite the copy with the original |
| `split` | `body`, `plane` | cut the body in two along the plane, keeping both pieces |
| `move` | `rotation` (3 rows), `translation` | apply `x -> R x + t` to every body; always the last step |

An edge or face is picked by a **point that lies exactly on it**: `{"point": [x,y,z],
"margin": m}`. `margin` is a lower bound on the distance from that point to every other
entity of the same kind, so a program that picks by nearest entity cannot pick the wrong
one, and a program that selects by name or index can use the point to find which.

If a program has no command for a step, the adapter reports the item as `unsupported`.
It must not build the shape some other way: a fillet made by sweeping a profile tests the
sweep, not the fillet.

## The observation

One JSON object per item:

| field | |
|---|---|
| `id` | the item's id |
| `adapter`, `version` | the program and its version, as it reports itself |
| `status` | `built`, `refused`, `crash`, `timeout` or `unsupported` |
| `message` | the program's own words when it refused or crashed |
| `seconds` | wall time |
| `bodies` | how many solid bodies exist at the end |
| `volume`, `area` | totals over all bodies, as the program reports them |
| `centroid` | centre of mass of all bodies together |
| `bbox` | `{"min": [...], "max": [...]}` |
| `valid` | the result of the program's own body check, if it has one |
| `stage_volumes` | total volume after each step (optional, but it is what locates a fault) |
| `mesh` | `{"volume", "watertight", "triangles", "chord"}` of an exported mesh, measured by `cadexact.mesh` (optional) |

`status` rules:

- `built`: the program finished every step and says it succeeded, whatever it built.
- `refused`: the program stopped with an error it raised on purpose and left no result.
  A program that reports success and changes nothing has **not** refused; report `built`
  and the judge will find the unchanged volume.
- `crash`: the process died, panicked, or raised an internal error.
- `timeout`: no answer inside the time limit (state the limit in the results' notes).
- `unsupported`: the adapter cannot express the item. Not a result of the program.

Report numbers exactly as the program gives them. Do not round, and do not replace a
missing measure with zero: leave the field out.

## Running

Both adapters take `--only PREFIX` (the items whose id starts with it), `--ids FILE` (the
ids listed in a file), `--merge` (replace those items in an existing results file) and
`--missing` (run only what the results file does not have yet). Each observation is
appended to `<out>.partial` as it arrives, so a run that is interrupted loses nothing:
start it again with `--missing`.

```
python adapters/solidcraft.py --cli PATH/solidcraft-cli --stages --mesh
python adapters/freecad.py --cmd PATH/freecadcmd
python -m cadexact.judge results/solidcraft-0.55.0.jsonl
python -m cadexact.judge results/a.jsonl results/b.jsonl     # also lists corpus disputes
```
