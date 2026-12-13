from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1] / "missions/multiplayer/nuclear-escalation"
ERAS = {
    "1970-early": ("sam_site_s75", "sam_site_hawk_early"),
    "1970-late": ("sam_site_buk", "sam_site_hawk_1970"),
    "1980": ("sam_site_buk_m1", "sam_site_s300", "sam_site_hawk", "sam_site_patriot"),
}


class AllEraVariantTests(unittest.TestCase):
    def test_missions(self):
        for family in ("archipelago", "southeastern-city"):
            for era, sites in ERAS.items():
                for mode in ("normal", "peaceful"):
                    with self.subTest(map=family, era=era, mode=mode):
                        path = ROOT / family / era / f"{mode}.blk"
                        text = path.read_text()
                        self.assertLess(path.stat().st_size, 512 * 1024)
                        self.assertEqual(text.count("{"), text.count("}"))
                        self.assertNotIn("imports{", text)
                        for site in sites:
                            self.assertIn(f"{site}{{", text)
                        if mode == "peaceful":
                            self.assertEqual(text.count("sam_site__missile_channels_max:i=0"), 16)
                            self.assertIn("targetableByAi:b=no", text)
                            self.assertIn("isImmortal:b=yes", text)
                        else:
                            self.assertNotIn("sam_site__missile_channels_max:i=0", text)
