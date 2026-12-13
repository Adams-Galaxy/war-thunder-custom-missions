"""Serialize decoded datamine JSON into textual BLK.

Decoded data does not preserve every original BLK type, so vectors and
matrices follow the datamine conventions used by the existing importer.
"""
from __future__ import annotations

import re
from .document import ParseError, _encode


def dumps_data(data: dict) -> str:
    if not isinstance(data, dict):
        raise ParseError("Decoded BLK must be an object")
    lines = []

    def write(name, value, indent):
        if not isinstance(name, str) or not name or '"' in name or "\n" in name:
            raise ParseError(f"Invalid BLK name: {name!r}")
        key = name if re.fullmatch(r"[A-Za-z0-9_.@#$-]+", name) else f'"{name}"'
        prefix = "  " * indent
        if isinstance(value, dict):
            if not value:
                lines.append(f"{prefix}{key}{{}}")
            else:
                lines.append(f"{prefix}{key}{{")
                for child, item in value.items():
                    write(child, item, indent + 1)
                lines.append(f"{prefix}}}")
            return
        if isinstance(value, list):
            numeric = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)
            if len(value) == 4 and all(isinstance(row, list) and len(row) == 3 and all(numeric(x) for x in row) for row in value):
                kind = "m"
            elif name == "tm":
                raise ParseError("Invalid matrix in decoded data")
            elif 2 <= len(value) <= 4 and all(numeric(x) for x in value):
                if name.lower().startswith("color") and len(value) == 4 and all(isinstance(x, int) for x in value):
                    kind = "c"
                else:
                    kind = ("ip" if all(isinstance(x, int) for x in value) else "p") + str(len(value))
            else:
                for item in value:
                    write(name, item, indent)
                return
        elif isinstance(value, bool): kind = "b"
        elif isinstance(value, int): kind = "i"
        elif isinstance(value, float): kind = "r"
        elif isinstance(value, str): kind = "t"
        else:
            raise ParseError(f"Unsupported decoded value for {name}: {value!r}")
        lines.append(f"{prefix}{key}:{kind}={_encode(kind, value)}")

    for name, value in data.items():
        write(name, value, 0)
    return "\n".join(lines) + "\n"
