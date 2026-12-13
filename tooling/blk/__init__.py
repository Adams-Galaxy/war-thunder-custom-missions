"""Ordered, source-preserving access to text BLK documents."""
from .document import AmbiguousPath, Block, Document, ParseError, Selection, load, loads
from .decoded import dumps_data

__all__ = ["AmbiguousPath", "Block", "Document", "ParseError", "Selection", "load", "loads", "dumps_data"]
