"""Resolve decoded datamine mission imports without depending on WTFTD."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import re
import subprocess


IMPORT_FLAGS = {
    "areas": "importAreas", "units": "importUnits", "triggers": "importTriggers",
    "mission_objectives": "importMissionObjectives", "wayPoints": "importWayPoints",
    "dialogs": "importDialogs",
}


class ImportError(ValueError):
    pass


def _many(value):
    return value if isinstance(value, list) else ([] if value is None else [value])


def merge(existing, incoming):
    if isinstance(existing, dict) and isinstance(incoming, dict):
        out = copy.deepcopy(existing)
        for key, value in incoming.items():
            out[key] = merge(out[key], value) if key in out else copy.deepcopy(value)
        return out
    if isinstance(existing, list) and isinstance(incoming, list):
        return copy.deepcopy(existing) + copy.deepcopy(incoming)
    return copy.deepcopy(incoming)


class Datamine:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.missions = (self.root / "mis.vromfs.bin_u" / "gamedata").resolve()

    def resolve(self, path):
        value = str(path).replace("\\", "/").lower()
        if not value.startswith("gamedata/missions/") or not value.endswith(".blk"):
            raise ImportError(f"Unsupported mission import: {path}")
        relative = Path(value[len("gamedata/"):-4] + ".blkx")
        if ".." in relative.parts:
            raise ImportError(f"Unsafe mission import: {path}")
        target = (self.missions / relative).resolve()
        if not target.is_relative_to(self.missions):
            raise ImportError(f"Mission import escapes datamine: {path}")
        return target

    def materialize(self, path, stack=(), *, rank=None):
        path = Path(path).resolve()
        if not path.is_relative_to(self.missions):
            raise ImportError(f"Mission outside datamine: {path}")
        if path in stack:
            raise ImportError(f"Circular mission import: {path}")
        try:
            document = json.loads(self.read(path))
        except (OSError, ValueError, subprocess.CalledProcessError) as exc:
            raise ImportError(f"Cannot read mission import {path}: {exc}") from exc
        if not isinstance(document, dict):
            raise ImportError(f"Mission is not an object: {path}")
        result = {}
        for record in _many((document.get("imports") or {}).get("import_record")):
            if not isinstance(record, dict) or not isinstance(record.get("file"), str):
                raise ImportError(f"Invalid import record in {path}")
            if record.get("excludes"):
                raise ImportError(f"Import exclusions require explicit support: {path}")
            limits = record.get("rankRange")
            if limits is not None:
                if not isinstance(limits, list) or len(limits) != 2 or not all(isinstance(x, int) and not isinstance(x, bool) for x in limits) or limits[0] > limits[1]:
                    raise ImportError(f"Invalid import rank range in {path}: {limits!r}")
                if rank is None:
                    raise ImportError(f"Ranked import requires an explicit rank in {path}: {record['file']}")
                if not limits[0] <= rank <= limits[1]:
                    continue
            imported = self.materialize(self.resolve(record["file"]), (*stack, path), rank=rank)
            for category, flag in IMPORT_FLAGS.items():
                if record.get(flag, True) and category in imported:
                    result[category] = merge(result.get(category, {}), imported[category])
        for key, value in document.items():
            if key != "imports":
                result[key] = merge(result[key], value) if key in result else copy.deepcopy(value)
        result["imports"] = {}
        return result

    def read(self, path):
        return Path(path).read_text(encoding="utf-8")


class GitDatamine(Datamine):
    """Read a pinned commit without switching or changing the cache checkout."""

    def __init__(self, root, revision):
        super().__init__(root)
        self.revision = subprocess.run(
            ["git", "-C", str(self.root), "rev-parse", "--verify", revision + "^{commit}"],
            check=True, text=True, capture_output=True,
        ).stdout.strip()
        if not re.fullmatch(r"[0-9a-f]{40,64}", self.revision):
            raise ImportError("Invalid resolved datamine commit")

    def read(self, path):
        relative = Path(path).resolve().relative_to(self.root).as_posix()
        result = subprocess.run(
            ["git", "-C", str(self.root), "show", f"{self.revision}:{relative}"],
            check=True, text=True, capture_output=True,
        )
        return result.stdout
