# Tooling

`blk` reads and edits text BLK. `build` runs explicitly registered targets and writes validated outputs.

Build candidates with `python3 -m generation.nuclear_escalation`. Add `--list` to see targets or `--target ID` to build one. Candidates go into `build/ne-candidates` by default.

The existing generator still builds the published missions while the new outputs are tested. If a build is interrupted during promotion, use `python3 -m generation.nuclear_escalation --recover`.
