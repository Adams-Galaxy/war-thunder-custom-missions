import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MISSIONS = ROOT / "missions/multiplayer/nuclear-escalation"


class MaintainedVariantTests(unittest.TestCase):
    def test_2018_missions_and_player_protection(self):
        for name in ("archipelago", "southeastern-city", "kamchatka"):
            with self.subTest(map=name):
                normal = (MISSIONS / name / "2018/normal.blk").read_text()
                peaceful = (MISSIONS / name / "2018/peaceful.blk").read_text()
                self.assertEqual(normal.count("{"), normal.count("}"))
                self.assertEqual(peaceful.count("{"), peaceful.count("}"))
                self.assertEqual(peaceful.count("sam_site__missile_channels_max:i=0"), 16)
                self.assertIn('object:t="all_players_squad"', peaceful)
                self.assertIn("targetableByAi:b=no", peaceful)
                self.assertIn("isImmortal:b=yes", peaceful)
                self.assertIn("time:r=0.25", peaceful)

    def test_kamchatka_source(self):
        text = (ROOT / "sources/nuclear-escalation/kamchatka/2018.blk").read_text()
        self.assertIn('level:t="levels/air_kamchatka.bin"', text)
        self.assertNotIn("import_record{", text)
        self.assertEqual(len(re.findall(r'name:t="t1_player\d+"', text)), 32)
        self.assertEqual(len(re.findall(r'name:t="t2_player\d+"', text)), 32)
