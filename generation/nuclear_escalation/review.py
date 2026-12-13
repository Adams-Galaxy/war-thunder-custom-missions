"""Compare refreshed mission candidates with the currently maintained files."""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

from tooling.blk import load
from tooling.validation.compare import compare
from .modern import ERAS, MAPS


ROOT = Path(__file__).resolve().parents[2]


def reports(reference, candidates):
    reference, candidates = Path(reference), Path(candidates)
    for map_name in MAPS:
        for era in (tuple(ERAS) if map_name != "kamchatka" else ("2018",)):
            for mode in ("normal", "peaceful"):
                path = Path("multiplayer/nuclear-escalation") / map_name / era / f"{mode}.blk"
                yield path, compare(load(reference / path), load(candidates / path))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, default=ROOT / "missions")
    parser.add_argument("--candidates", type=Path, default=ROOT / "build/ne-candidates")
    parser.add_argument("--details", type=int, default=0, help="Maximum differences shown per mission")
    args = parser.parse_args(argv)
    if args.details < 0:
        parser.error("--details cannot be negative")
    for path, differences in reports(args.reference, args.candidates):
        print(f"{path}: {len(differences)} differences {dict(Counter(d.reason for d in differences))}")
        for diff in differences[:args.details]:
            print(f"  {diff.reason}: {diff.path}: {diff.before!r} -> {diff.after!r}")


if __name__ == "__main__":
    main()
