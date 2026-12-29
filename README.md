# cads-last-stand

**CAD's last stand.** A stress corpus for CAD programs in which every answer is known
exactly: 12,473 items in 184 families, each with its volume as a closed form or between
proven bounds. Nothing in it was produced by a CAD program. 5,515 of the items are the core
set: at most four of each design and 48 of each family, chosen by a fixed rule, never by
results.

## Results: **[theironchef.github.io/cads-last-stand](https://theironchef.github.io/cads-last-stand/)**

**The one number to read is the Last Stand score:** the share of buildable shapes a program
builds exactly right, averaged so that every kind of work counts the same. 100% is perfect.

| program | corpus | Last Stand score |
|---|---|---|
| SolidCraft 0.76.0 | 0.11.0 | 97.3% |
| MitCad 0.98.0 | 0.11.0 | 96.2% |
| FreeCAD 26.3 | 0.11.0 | 87.1% |
| Fusion 2707.1.23 | 0.11.0 | 97.8% |
| SOLIDWORKS 2027 SP0.0 | 0.7.0 | 94.7% |
| CivilKit kernel 0.8.56 | 0.7.0 | 95.6% |
| FerroCAD 0.1.7 | 0.7.0 | 93.2% |
| Claude 3D Builds 62feb9d57f9f | 0.7.0 | 90.7% |

A score covers only the shapes its program was asked, because an adapter leaves out what it has
no command for. Corpus 0.11.0 has 4,251 such shapes, 0.10.0 had 4,069, 0.9.0 had 3,979, 0.8.0 had 3,514 and 0.7.0 had 3,336. Most programs were asked
over 3,000; FerroCAD was asked 2,749 and Claude 3D Builds 2,317, so their scores say less. Scores
on different corpora are not over the same shapes: 0.8.0 added free-form outlines and large
parts, 0.9.0 angled work and rounds of mixed sizes, 0.10.0 surfaces that curve in two directions, and 0.11.0 text and sheet metal with several bends. This is not a ranking: every adapter
was written by the corpus's author, and a weak adapter can look like a weak program.

Wrong answers, refusals, results by kind of work and every release's history are detail behind the
score. They are on the site, with a viewer that draws every shape, and in
[results/README.md](results/README.md). DESIGN.md, section 12, says how the score is worked out.

## Use

Python 3.10 or later, standard library only.

```
python -m cadexact.gen --check                 # the corpus files are what the generator writes
python -m cadexact.verify                      # closed forms against reference solids
python -m unittest discover -s tests
python -m cadexact.judge results/FILE.jsonl    # judge one program's results
python -m cadexact.site                        # build the site into _site/
```

To run a program, write an adapter: [adapters/README.md](adapters/README.md) is the whole
contract. To add a result, commit `results/<program>-<version>.jsonl`; the site rebuilds on
every push to `main`.

## More

- [DESIGN.md](DESIGN.md): why the corpus is built this way, and what is and is not verified
- [results/README.md](results/README.md): the full breakdown and what each program fails on
- [docs/DERIVATIONS.md](docs/DERIVATIONS.md): where each closed form comes from
- [docs/REPOSITORY.md](docs/REPOSITORY.md): the files, the shape of an item, adding a family

## Licence

Apache-2.0.
