"""Build NE candidates with the new generation framework."""
from __future__ import annotations

import argparse
from pathlib import Path

from tooling.build import Context, Registry, recover
from . import modern, northern_islands


ROOT = Path(__file__).resolve().parents[2]


def registry():
    result = Registry()
    modern.register(result)
    northern_islands.register(result)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "build" / "ne-candidates")
    parser.add_argument("--target", action="append", help="Target ID; repeat to build several")
    parser.add_argument("--list", action="store_true", help="Show registered target IDs")
    parser.add_argument("--recover", action="store_true", help="Roll back an interrupted build")
    args = parser.parse_args(argv)
    available = registry()
    if args.list:
        for target in available.list():
            print(target.id)
        return
    if args.recover:
        print("Recovered" if recover(args.output) else "No interrupted build")
        return
    targets = args.target or [target.id for target in available.list()]
    for path in available.run_many(targets, Context(ROOT / "sources", args.output)):
        print(path)


if __name__ == "__main__":
    main()
