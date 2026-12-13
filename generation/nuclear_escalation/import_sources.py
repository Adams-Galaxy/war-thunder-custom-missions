"""Create versioned decoded mission snapshots from a pinned datamine commit."""
from __future__ import annotations

import argparse
import json
import os
import re
import tempfile
from pathlib import Path

from tooling.blk import dumps_data, loads
from tooling.build import Context, _atomic_bytes
from tooling.sources import GitDatamine


MISSIONS = {
    "archipelago": "air_archipelago_nuclear_escalation_tdm",
    "southeastern-city": "air_south_eastern_city_nuclear_escalation_tdm",
    "kamchatka": "air_kamchatka_nuclear_escalation_tdm",
    "northern-islands": "northern_islands_nuclear_escalation_tdm",
}
MISSION_ROOT = "missions/cta/planes/nuclear_escalation"


def import_snapshots(datamine, revision, version, output, *, rank, maps=None):
    if not isinstance(version, str) or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)*", version):
        raise ValueError("Version must contain numeric components separated by dots")
    mine = GitDatamine(datamine, revision)
    chosen = list(MISSIONS) if maps is None else list(maps)
    if not chosen or len(chosen) != len(set(chosen)) or any(name not in MISSIONS for name in chosen):
        raise ValueError("Choose distinct known maps")
    if not isinstance(rank, int) or isinstance(rank, bool) or not 0 <= rank <= 100:
        raise ValueError("Rank must be an integer between 0 and 100")
    destination = Path(output) / version / f"rank-{rank}"
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".source-import-", dir=destination.parent) as temporary:
        staged = Path(temporary) / "snapshot"
        context = Context(Path(datamine), staged)
        results = {}
        for label in chosen:
            stem = MISSIONS[label]
            document = mine.materialize(mine.missions / MISSION_ROOT / (stem + ".blkx"), rank=rank)
            parsed = loads(dumps_data(document))
            level = parsed["mission_settings.mission.level"]
            if not level.startswith("levels/") or len(parsed.select("mission_settings.player.wing")) != 32:
                raise ValueError(f"Unexpected source mission: {label}")
            context.emit(label + ".blk", parsed)
            results[label] = {"source": f"{MISSION_ROOT}/{stem}.blkx", "level": level}
        rank_path = mine.missions / MISSION_ROOT / "ecs_templates_rank_tables.blkx"
        context.emit("rank-tables.blk", loads(dumps_data(json.loads(mine.read(rank_path)))))
        manifest = {"datamine": "https://github.com/gszabi99/War-Thunder-Datamine", "commit": mine.revision,
                    "version": version, "rank": rank, "missions": results, "rank_tables": f"{MISSION_ROOT}/ecs_templates_rank_tables.blkx"}
        _atomic_bytes(staged / "provenance.json", (json.dumps(manifest, indent=2) + "\n").encode())
        if destination.exists():
            existing = {p.name: p.read_bytes() for p in destination.iterdir() if p.is_file()}
            replacement = {p.name: p.read_bytes() for p in staged.iterdir() if p.is_file()}
            if existing != replacement or any(not p.is_file() for p in destination.iterdir()):
                raise ValueError(f"Snapshot already exists with different contents: {destination}")
        else:
            os.replace(staged, destination)
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datamine", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--rank", required=True, type=int)
    parser.add_argument("--map", choices=tuple(MISSIONS), action="append", dest="maps")
    parser.add_argument("--output", default="sources/nuclear-escalation/upstream")
    args = parser.parse_args()
    print(import_snapshots(args.datamine, args.revision, args.version, args.output, rank=args.rank, maps=args.maps))


if __name__ == "__main__":
    main()
