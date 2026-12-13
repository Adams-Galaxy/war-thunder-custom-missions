import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from generation.nuclear_escalation.import_sources import import_snapshots
from tooling.sources import Datamine, ImportError
from tooling.blk import dumps_data, loads


class SourceImportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.missions = self.root / "mis.vromfs.bin_u/gamedata/missions"
        self.missions.mkdir(parents=True)
        self.mine = Datamine(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, document):
        path = self.missions / (name + ".blkx")
        path.write_text(json.dumps(document), encoding="utf-8")
        return path

    def test_nested_imports_and_flags(self):
        self.write("base", {"units": {"wing": [{"name": "first"}]}, "areas": {"area": "base"}})
        self.write("middle", {"imports": {"import_record": {"file": "gamedata/missions/base.blk", "importAreas": False}}, "units": {"wing": [{"name": "second"}]}})
        top = self.write("top", {"imports": {"import_record": {"file": "gameData/missions/middle.blk"}}, "units": {"wing": [{"name": "third"}]}})
        result = self.mine.materialize(top)
        self.assertNotIn("areas", result)
        self.assertEqual([x["name"] for x in result["units"]["wing"]], ["first", "second", "third"])
        self.assertEqual(result["imports"], {})

    def test_cycle_missing_and_unsafe_paths(self):
        a = self.write("a", {"imports": {"import_record": {"file": "gamedata/missions/b.blk"}}})
        self.write("b", {"imports": {"import_record": {"file": "gamedata/missions/a.blk"}}})
        with self.assertRaisesRegex(ImportError, "Circular"):
            self.mine.materialize(a)
        with self.assertRaises(ImportError):
            self.mine.resolve("gamedata/missions/../../escape.blk")
        with self.assertRaises(ImportError):
            self.mine.materialize(self.missions / "missing.blkx")

    def test_ranked_imports_require_a_rank_and_only_include_matching_set(self):
        self.write("old", {"units": {"ships": [{"name": "old"}]}})
        self.write("new", {"units": {"ships": [{"name": "new"}]}})
        source = self.write("source", {"imports": {"import_record": [
            {"file": "gamedata/missions/old.blk", "rankRange": [0, 30]},
            {"file": "gamedata/missions/new.blk", "rankRange": [31, 50]},
        ]}})
        with self.assertRaisesRegex(ImportError, "explicit rank"):
            self.mine.materialize(source)
        result = self.mine.materialize(source, rank=37)
        self.assertEqual([ship["name"] for ship in result["units"]["ships"]], ["new"])

    def test_decoded_writer_keeps_repeated_values_and_types(self):
        source = {"root": {"unit": [{"name": "a"}, {"name": "b"}], "count": 1,
                           "speed": 1.0, "position": [1.0, 2.0, 3.0]}}
        document = loads(dumps_data(source))
        self.assertEqual(document.select("root.unit.name").all(), ["a", "b"])
        self.assertEqual(document["root.count"], 1)
        self.assertEqual(document["root.speed"], 1.0)
        self.assertEqual(document["root.position"], (1.0, 2.0, 3.0))
        self.assertIn("speed:r=", document.dumps())

    def test_versioned_snapshot_has_each_map_and_rank_tables(self):
        root = Path(__file__).resolve().parents[1] / "sources/nuclear-escalation/upstream/2.62.0.33/rank-37"
        metadata = json.loads((root / "provenance.json").read_text())
        self.assertEqual(set(metadata["missions"]), {"archipelago", "southeastern-city", "kamchatka", "northern-islands"})
        self.assertEqual(len(metadata["commit"]), 40)
        self.assertEqual(metadata["rank"], 37)
        for name in metadata["missions"]:
            doc = loads((root / (name + ".blk")).read_text())
            self.assertEqual(len(doc.select("mission_settings.player.wing")), 32)
            expected_carriers = 0 if name == "kamchatka" else 1
            self.assertEqual(len(doc.select("units.ships").where(name="t1_aircraftcarrier_01")), expected_carriers)
        ranks = loads((root / "rank-tables.blk").read_text())
        self.assertEqual(ranks["nuclear_escalation_sam_site_long_t1.sam_site_s300.rankRange"], (31, 39))

    def test_failed_snapshot_import_preserves_existing_snapshot(self):
        class BrokenMine:
            def __init__(self, root, revision):
                self.missions = Path(root)
                self.revision = revision
                self.calls = 0

            def materialize(self, path, rank):
                self.calls += 1
                if self.calls == 2:
                    raise ValueError("broken second source")
                return {"mission_settings": {"mission": {"level": "levels/test.bin"},
                                             "player": {"wing": [{"name": str(i)} for i in range(32)]}}}

        destination = self.root / "output/1.2.3/rank-37"
        destination.mkdir(parents=True)
        (destination / "existing.blk").write_text("original", encoding="utf-8")
        with patch("generation.nuclear_escalation.import_sources.GitDatamine", BrokenMine):
            with self.assertRaisesRegex(ValueError, "broken second source"):
                import_snapshots(self.root, "revision", "1.2.3", self.root / "output", rank=37,
                                 maps=["archipelago", "southeastern-city"])
        self.assertEqual([p.name for p in destination.iterdir()], ["existing.blk"])
        self.assertEqual((destination / "existing.blk").read_text(), "original")

    def test_invalid_versions_cannot_escape_snapshot_directory(self):
        for version in ("", ".", "..", ".1", "1.", "1..2", "../other", 12):
            with self.subTest(version=version), self.assertRaisesRegex(ValueError, "Version"):
                import_snapshots(self.root, "unused", version, self.root / "output", rank=37)
        self.assertFalse((self.root / "output").exists())
