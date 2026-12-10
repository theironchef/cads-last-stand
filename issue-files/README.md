# Files for filed issues

SolidCraft documents (`.sc`) and command scripts (`.json`) of corpus items that an issue on
tangency-labs/solidcraft links to. One folder per release the failure was reproduced on.

- `<id>.json`: the script the CLI runs (`solidcraft-cli eval <id>.json`).
- `<id>.sc`: the document at the last state that builds (the steps before the failing step),
  or the whole build where every step runs.
