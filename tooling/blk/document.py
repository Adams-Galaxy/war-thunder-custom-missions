"""A small ordered BLK document. Existing text is retained unless edited.

This initial parser deliberately rejects syntax it cannot safely interpret.
It handles textual BLK, not compiled game archives.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import math
import re


class ParseError(ValueError):
    pass


class AmbiguousPath(ParseError):
    pass


@dataclass
class _Entry:
    name: str
    kind: str | None
    value: object
    start: int = 0
    end: int = 0
    changed: bool = False
    inserted: bool = False
    full_start: int = 0
    full_end: int = 0
    removed: bool = False
    name_end: int = 0
    renamed: bool = False


def _segments(path):
    parts = path.split(".") if isinstance(path, str) else tuple(path)
    if not parts or any(not isinstance(p, str) or not p for p in parts):
        raise ParseError("A path must contain non-empty names")
    return parts


def _decode(kind, raw):
    value = raw.strip()
    try:
        if kind == "t":
            if len(value) < 2 or value[0] not in "\"'" or value[-1] != value[0]:
                raise ValueError("expected quoted text")
            inner = value[1:-1]
            chars = []
            index = 0
            while index < len(inner):
                if inner[index] == "\\" and index + 1 < len(inner) and inner[index + 1] in ("\\", value[0]):
                    index += 1
                chars.append(inner[index])
                index += 1
            return "".join(chars)
        if kind in ("i", "i64"):
            return int(value)
        if kind == "r":
            return float(value)
        if kind == "b":
            if value.lower() not in ("yes", "no", "true", "false", "on", "off", "1", "0"):
                raise ValueError("invalid boolean")
            return value.lower() in ("yes", "true", "on", "1")
        if kind in ("p2", "p3", "p4", "ip2", "ip3", "ip4", "c"):
            conv = int if kind.startswith("ip") or kind == "c" else float
            result = tuple(conv(x.strip()) for x in value.split(","))
            _encode(kind, result)
            return result
        if kind == "m":
            result = tuple(tuple(float(x) for x in row.replace(",", " ").split())
                           for row in re.findall(r"\[([^\[\]]+)\]", value))
            _encode(kind, result)
            return result
    except ValueError as exc:
        raise ParseError(f"Invalid {kind} value {raw!r}: {exc}") from exc
    raise ParseError(f"Unsupported BLK type: {kind}")


def _encode(kind, value):
    if kind == "t" and isinstance(value, str):
        return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'
    if kind == "b" and isinstance(value, bool):
        return "yes" if value else "no"
    if kind in ("i", "i64") and isinstance(value, int) and not isinstance(value, bool):
        return str(value)
    if kind == "r" and isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value):
        return repr(float(value))
    if kind in ("p2", "p3", "p4", "ip2", "ip3", "ip4", "c") and isinstance(value, (list, tuple)):
        length = 4 if kind == "c" else int(kind[-1])
        integer = kind.startswith("ip") or kind == "c"
        if len(value) == length and all(isinstance(x, int if integer else (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in value):
            return ", ".join(str(x) if integer else repr(float(x)) for x in value)
    if kind == "m" and isinstance(value, (list, tuple)) and len(value) == 4 and all(isinstance(row, (list, tuple)) and len(row) == 3 and all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in row) for row in value):
        return "[" + " ".join("[" + ", ".join(repr(float(x)) for x in row) + "]" for row in value) + "]"
    raise ParseError(f"Invalid value for BLK type {kind}: {value!r}")


class Selection:
    def __init__(self, entries):
        self._entries = list(entries)

    def all(self):
        return [entry.value for entry in self._entries]

    def first(self):
        if not self._entries:
            raise KeyError("Selection is empty")
        return self._entries[0].value

    def last(self):
        if not self._entries:
            raise KeyError("Selection is empty")
        return self._entries[-1].value

    def where(self, **fields):
        def matches(entry):
            if not isinstance(entry.value, Block):
                return False
            return all(entry.value.get(k, object()) == v for k, v in fields.items())
        return Selection(e for e in self._entries if matches(e))

    def filter(self, predicate):
        return Selection(e for e in self._entries if not e.removed and predicate(e.value))

    def remove(self):
        """Remove all selected entries; the explicit selection defines the scope."""
        for entry in self._entries:
            entry.removed = True
        return len(self._entries)

    def __iter__(self):
        return iter(self.all())

    def __len__(self):
        return len(self._entries)


class Block:
    def __init__(self, document, entries=None):
        self._document = document
        self._entries = entries if entries is not None else []
        self._close = None

    def select(self, path):
        blocks = [self]
        parts = _segments(path)
        for index, part in enumerate(parts):
            entries = [e for block in blocks for e in block._entries if e.name == part and not e.removed]
            if index == len(parts) - 1:
                return Selection(entries)
            blocks = [e.value for e in entries if isinstance(e.value, Block)]
        return Selection([])

    def _one(self, path):
        found = self.select(path)._entries
        if not found:
            raise KeyError(path)
        if len(found) != 1:
            raise AmbiguousPath(f"{path!r} matches {len(found)} entries; use select()")
        return found[0]

    def __getitem__(self, path):
        return self._one(path).value

    def __setitem__(self, path, value):
        entry = self._one(path)
        if entry.kind is None:
            raise ParseError("Cannot replace a block with a value")
        _encode(entry.kind, value)
        entry.value = value
        entry.changed = True

    def get(self, path, default=None):
        try:
            return self[path]
        except KeyError:
            return default

    def set(self, path, value):
        self[path] = value

    def remove(self, path):
        """Remove exactly one matching entry; repeated matches are ambiguous."""
        entry = self._one(path)
        entry.removed = True

    def rename(self, path, name):
        """Rename exactly one entry without changing its type or contents."""
        if not isinstance(name, str) or not name or '"' in name or "\n" in name:
            raise ParseError("Invalid entry name")
        entry = self._one(path)
        if entry.kind == "include":
            raise ParseError("Cannot rename an include directive")
        entry.name = name
        entry.renamed = True

    def block(self, path):
        value = self[path]
        if not isinstance(value, Block):
            raise ParseError(f"{path!r} is not a block")
        return value

    def add(self, name, value, *, type=None):
        """Append a scalar entry. Supply type for vectors and other ambiguous values."""
        if not isinstance(name, str) or not name or '"' in name or "\n" in name:
            raise ParseError("Invalid entry name")
        if type is None:
            if isinstance(value, bool): type = "b"
            elif isinstance(value, int): type = "i"
            elif isinstance(value, float): type = "r"
            elif isinstance(value, str): type = "t"
            else: raise ParseError("An explicit BLK type is required for this value")
        _encode(type, value)
        entry = _Entry(name, type, value, self._close, self._close, True, True)
        self._entries.append(entry)
        return value

    append = add

    def names(self):
        """Return the names of this block's entries in document order."""
        return tuple(entry.name for entry in self._entries if not entry.removed)

    def entries(self):
        """Return ordered (name, type, value) tuples, including repeated names."""
        return tuple((entry.name, entry.kind, entry.value) for entry in self._entries if not entry.removed)

    def insert(self, name, value, *, before=None, after=None, type=None):
        """Insert a scalar before or after a unique, existing direct child."""
        if (before is None) == (after is None):
            raise ParseError("Choose exactly one of before or after")
        anchor = self._one(before if before is not None else after)
        if anchor not in self._entries or anchor.inserted:
            raise ParseError("Insertion anchor must be an existing direct child")
        self.add(name, value, type=type)
        entry = self._entries.pop()
        entry.start = entry.end = anchor.full_start if before is not None else anchor.full_end
        index = self._entries.index(anchor) + (1 if after is not None else 0)
        self._entries.insert(index, entry)
        return value

    def add_block(self, name):
        """Append a new child block, even when the name already exists."""
        if not isinstance(name, str) or not name or '"' in name or "\n" in name:
            raise ParseError("Invalid block name")
        child = Block(self._document)
        child._close = self._close
        self._entries.append(_Entry(name, None, child, self._close, self._close, True, True))
        return child

    def insert_block(self, name, source=None, *, before=None, after=None):
        """Insert a new block, optionally copying a block, at a unique sibling."""
        if not isinstance(name, str) or not name or '"' in name or "\n" in name:
            raise ParseError("Invalid block name")
        if before is not None and after is not None:
            raise ParseError("Choose either before or after")
        if source is not None and not isinstance(source, Block):
            raise ParseError("Source must be a block")
        anchor = self._one(before if before is not None else after) if before is not None or after is not None else None
        if anchor is not None and anchor not in self._entries:
            raise ParseError("Insertion anchor must be a direct child")
        if anchor is not None and anchor.inserted:
            raise ParseError("Cannot anchor to a newly inserted entry")
        position = anchor.full_start if before is not None else anchor.full_end if anchor else self._close
        child = Block(self._document)
        child._close = position

        def copy_into(src, dst):
            for item in src._entries:
                if item.removed:
                    continue
                if isinstance(item.value, Block):
                    nested = dst.add_block(item.name)
                    copy_into(item.value, nested)
                elif item.kind == "include":
                    dst._entries.append(_Entry("include", "include", item.value, position, position, True, True))
                else:
                    dst.add(item.name, item.value, type=item.kind)
        if source is not None:
            copy_into(source, child)
        entry = _Entry(name, None, child, position, position, True, True)
        index = self._entries.index(anchor) + (1 if after is not None else 0) if anchor else len(self._entries)
        self._entries.insert(index, entry)
        return child

    def replace_block(self, path, source):
        """Replace exactly one direct child block with a copy of source."""
        entry = self._one(path)
        if entry not in self._entries or not isinstance(entry.value, Block):
            raise ParseError("Replacement target must be a direct child block")
        child = self.insert_block(entry.name, source, before=(entry.name,))
        entry.removed = True
        return child


class Document(Block):
    def __init__(self, text):
        self._source = text
        super().__init__(self)
        self._close = len(text)

    def dumps(self):
        changes = []
        def render_name(name):
            return name if re.fullmatch(r"[A-Za-z0-9_.@#$-]+", name) else '"' + name + '"'

        def render_block(block):
            lines = []
            for entry in block._entries:
                if entry.removed:
                    continue
                name = render_name(entry.name)
                if isinstance(entry.value, Block):
                    lines.append(f"{name}{{\n{render_block(entry.value)}}}\n")
                elif entry.kind == "include":
                    lines.append(f"include {_encode('t', entry.value)}\n")
                else:
                    lines.append(f"{name}:{entry.kind}={_encode(entry.kind, entry.value)}\n")
            return "".join(lines)

        def collect(block):
            for entry in block._entries:
                if entry.removed:
                    if not entry.inserted:
                        changes.append((entry.full_start, entry.full_end, ""))
                elif entry.inserted and isinstance(entry.value, Block):
                    changes.append((entry.start, entry.end, f"\n{render_name(entry.name)}{{\n{render_block(entry.value)}}}\n"))
                elif isinstance(entry.value, Block):
                    if entry.renamed:
                        changes.append((entry.full_start, entry.name_end, render_name(entry.name)))
                    collect(entry.value)
                elif entry.inserted:
                    name = render_name(entry.name)
                    changes.append((entry.start, entry.end, f"\n{name}:{entry.kind}={_encode(entry.kind, entry.value)}\n"))
                elif entry.changed:
                    if entry.renamed:
                        changes.append((entry.full_start, entry.name_end, render_name(entry.name)))
                    changes.append((entry.start, entry.end, _encode(entry.kind, entry.value)))
                elif entry.renamed:
                    changes.append((entry.full_start, entry.name_end, render_name(entry.name)))
        collect(self)
        result = self._source
        for _, (start, end, replacement) in sorted(enumerate(changes), key=lambda item: (item[1][0], item[0]), reverse=True):
            result = result[:start] + replacement + result[end:]
        return result


_NAME = re.compile(r'''"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|[^\s:{}=;]+''')
_TYPE = re.compile(r":\s*([a-zA-Z0-9]+)\s*=\s*")
_NEXT = re.compile(r'''\s+(?:(?:"[^"\n]+"|'[^'\n]+'|[A-Za-z_@][\w.\-@]*)\s*(?::\s*[a-zA-Z0-9]+\s*=|\{)|include\s+["'])''')


class _Parser:
    def __init__(self, text):
        self.text = text
        self.i = 0
        self.doc = Document(text)

    def skip(self):
        s = self.text
        while self.i < len(s):
            if s[self.i].isspace() or s[self.i] == ";":
                self.i += 1
            elif s.startswith("//", self.i):
                end = s.find("\n", self.i)
                self.i = len(s) if end < 0 else end
            elif s.startswith("/*", self.i):
                depth = 1
                self.i += 2
                while depth and self.i < len(s):
                    if s.startswith("/*", self.i):
                        depth += 1
                        self.i += 2
                    elif s.startswith("*/", self.i):
                        depth -= 1
                        self.i += 2
                    else:
                        self.i += 1
                if depth:
                    raise ParseError("Unterminated block comment")
            else:
                break

    def quoted(self):
        s, start, quote = self.text, self.i, self.text[self.i]
        self.i += 1
        while self.i < len(s):
            if s[self.i] == "\\":
                self.i += 2
            elif s[self.i] == quote:
                self.i += 1
                return s[start:self.i]
            else:
                self.i += 1
        raise ParseError(f"Unterminated string at {start}")

    def statement_end(self):
        """Include an optional same-line terminator in the entry's extent."""
        end = self.i
        while end < len(self.text) and self.text[end] in " \t":
            end += 1
        if end < len(self.text) and self.text[end] == ";":
            self.i = end + 1
        return self.i

    def block(self, block, nested=False):
        s = self.text
        while True:
            self.skip()
            if self.i >= len(s):
                if nested:
                    raise ParseError("Unclosed block")
                return
            if s[self.i] == "}":
                if not nested:
                    raise ParseError(f"Unexpected closing brace at {self.i}")
                block._close = self.i
                self.i += 1
                return
            entry_start = self.i
            match = _NAME.match(s, self.i)
            if not match:
                raise ParseError(f"Expected name at {self.i}")
            raw_name = match.group()
            name = raw_name[1:-1] if raw_name[0] in "\"'" else raw_name
            self.i = match.end()
            while self.i < len(s) and s[self.i].isspace():
                self.i += 1
            if name == "include" and self.i < len(s) and s[self.i] in "\"'":
                start = self.i
                raw = self.quoted()
                value_end = self.i
                block._entries.append(_Entry("include", "include", raw[1:-1], start, value_end, full_start=entry_start, full_end=self.statement_end()))
                continue
            if self.i < len(s) and s[self.i] == "{":
                self.i += 1
                child = Block(self.doc)
                entry = _Entry(name, None, child, full_start=entry_start, name_end=match.end())
                block._entries.append(entry)
                self.block(child, True)
                entry.full_end = self.statement_end()
                continue
            match = _TYPE.match(s, self.i)
            if not match:
                raise ParseError(f"Expected type or block after {name!r} at {self.i}")
            kind = match.group(1)
            self.i = match.end()
            start = self.i
            if self.i < len(s) and s[self.i] in "\"'":
                self.quoted()
            elif kind == "m" and self.i < len(s) and s[self.i] == "[":
                depth = 0
                while self.i < len(s):
                    if s[self.i] == "[": depth += 1
                    if s[self.i] == "]":
                        depth -= 1
                        if not depth:
                            self.i += 1
                            break
                    self.i += 1
                if depth:
                    raise ParseError(f"Unclosed matrix at {start}")
            else:
                end = self.i
                while end < len(s) and s[end] not in "\n;}" and not s.startswith("//", end) and not s.startswith("/*", end):
                    end += 1
                next_entry = _NEXT.search(s, self.i, end)
                if next_entry:
                    end = next_entry.start()
                self.i = end
                while self.i > start and s[self.i - 1].isspace():
                    self.i -= 1
            raw = s[start:self.i]
            value_end = self.i
            block._entries.append(_Entry(name, kind, _decode(kind, raw), start, value_end, full_start=entry_start, full_end=self.statement_end(), name_end=entry_start + len(raw_name)))


def loads(text: str) -> Document:
    parser = _Parser(text)
    parser.block(parser.doc)
    return parser.doc


def load(path) -> Document:
    return loads(Path(path).read_text(encoding="utf-8"))
