import tempfile
import unittest
from pathlib import Path

from generation.nuclear_escalation import northern_islands
from tooling.blk import load
from tooling.build import Context, Registry


class NorthernIslandsTests(unittest.TestCase):
    def test_native_rank_missions_build_in_temporary_directory(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            registry = Registry()
            northern_islands.register(registry)
            registry.run_many(["ne.northern-islands.rank-37.normal", "ne.northern-islands.rank-37.peaceful"], Context(root / "sources", Path(tmp) / "missions"))
            directory = Path(tmp) / "missions/multiplayer/sandbox/northern-islands-rank-37"
            normal, peaceful = load(directory / "normal.blk"), load(directory / "peaceful.blk")
            northern_islands.validate(normal, peaceful=False)
            northern_islands.validate(peaceful, peaceful=True)
            self.assertIsNone(normal.get("ecs_templates_rank_tables"))
            self.assertIsNone(peaceful.get("ecs_templates_rank_tables"))
            self.assertIn("coastal", (directory / "peaceful.blk").read_text())
