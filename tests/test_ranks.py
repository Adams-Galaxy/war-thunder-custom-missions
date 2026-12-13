import unittest
from pathlib import Path

from generation.nuclear_escalation.ranks import resolve_templates
from tooling.blk import load, loads


class RankResolutionTests(unittest.TestCase):
    def test_official_tables_select_expected_old_map_templates(self):
        root = Path(__file__).resolve().parents[1] / "sources/nuclear-escalation/upstream/2.62.0.33/rank-37"
        tables = load(root / "rank-tables.blk")
        doc = load(root / "archipelago.blk")
        counts = resolve_templates(doc, tables, 37)
        self.assertEqual(sum(counts[name] for name in counts if "sam_site_" in name), 16)
        parsed = loads(doc.dumps())
        self.assertEqual(len(parsed.select("units.objectGroups.additionalEcsTemplates.sam_site_s300")), 8)
        self.assertEqual(len(parsed.select("units.objectGroups.additionalEcsTemplates.sam_site_sampt")), 8)
        self.assertIsNone(parsed.get("ecs_templates_rank_tables"))

    def test_missing_or_overlapping_rank_range_fails(self):
        doc = loads('ecs_templates_rank_tables{} units{ item{ rank_template{} } }')
        tables = loads('rank_template{ a{rankRange:ip2=1, 10} b{rankRange:ip2=5, 15} }')
        with self.assertRaises(ValueError):
            resolve_templates(doc, tables, 7)
        with self.assertRaises(ValueError):
            resolve_templates(doc, tables, 99)
