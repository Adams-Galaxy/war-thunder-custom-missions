"""Compare ordered BLK structures without treating formatting as gameplay data."""
from __future__ import annotations

from dataclasses import dataclass

from tooling.blk import Block


@dataclass(frozen=True)
class Difference:
    path: str
    reason: str
    before: object = None
    after: object = None


def _entries(block):
    counters = {}
    result = []
    for name, kind, value in block.entries():
        # Named mission entities can move without matching the wrong sibling.
        identity = None
        if isinstance(value, Block):
            matches = value.select(("name",)).all()
            if len(matches) == 1 and isinstance(matches[0], str):
                identity = matches[0]
        key = (name, kind, identity)
        count = counters.get(key, 0)
        counters[key] = count + 1
        result.append(((name, kind, identity, count), value))
    return result


def compare(before: Block, after: Block) -> list[Difference]:
    """Report type, value, ordering, and presence differences recursively."""
    differences = []

    def walk(left, right, path):
        old, new = _entries(left), _entries(right)
        old_map, new_map = dict(old), dict(new)
        common = set(old_map) & set(new_map)
        if [k for k, _ in old if k in common] != [k for k, _ in new if k in common]:
            differences.append(Difference(path or "/", "order"))
        for key, value in old:
            name, kind, identity, index = key
            label = f"{name}[{identity if identity is not None else index}]"
            child_path = f"{path}/{label}"
            if key not in new_map:
                differences.append(Difference(child_path, "removed", kind))
                continue
            other = new_map[key]
            if isinstance(value, Block) and isinstance(other, Block):
                walk(value, other, child_path)
            elif value != other:
                differences.append(Difference(child_path, "value", value, other))
        for key, _ in new:
            if key not in old_map:
                name, kind, identity, index = key
                label = f"{name}[{identity if identity is not None else index}]"
                differences.append(Difference(f"{path}/{label}", "added", after=kind))

    walk(before, after, "")
    return differences
