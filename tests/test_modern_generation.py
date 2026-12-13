import tempfile
import unittest
from pathlib import Path

from generation.nuclear_escalation import modern
from tooling.blk import load
from tooling.build import Context, Registry


class ModernGenerationTests(unittest.TestCase):
    def test_all_refreshed_maps_build_to_temporary_directory(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            registry = Registry()
            modern.register(registry)
            outputs = registry.run_many([target.id for target in registry.list()], Context(root / "sources", Path(tmp) / "missions"))
            self.assertEqual(len(outputs), 18)
            for name, config in modern.MAPS.items():
              for era in (tuple(modern.ERAS) if name != "kamchatka" else ("2018",)):
                for mode in ("normal", "peaceful"):
                    file = Path(tmp) / "missions/multiplayer/nuclear-escalation" / name / era / (mode + ".blk")
                    doc = load(file)
                    previous = load(root / "missions/multiplayer/nuclear-escalation" / name / era / (mode + ".blk"))
                    self.assertEqual(doc["mission_settings.mission.level"], config["level"])
                    for setting in ("afterRespawnDelaySec", "allowedUnitTypes.isAirplanesAllowed",
                                    "allowedUnitTypes.isHelicoptersAllowed", "allowedUnitTypes.isShipsAllowed",
                                    "allowedUnitTypes.isTanksAllowed"):
                        path = "mission_settings.mission." + setting
                        self.assertEqual(doc.get(path), previous.get(path), (name, era, mode, setting))
                    self.assertTrue(doc["triggers.create_spawns.is_enabled"])
                    self.assertTrue(doc["triggers.set_up_airfields.is_enabled"])
                    self.assertEqual(doc.select("triggers.create_spawns.actions.missionMarkAsRespawnPoint.target").all(),
                                     previous.select("triggers.create_spawns.actions.missionMarkAsRespawnPoint.target").all())
                    sites = [site for template in modern.ERAS[era][1] for site in doc.select(("units", "objectGroups", "additionalEcsTemplates", template))]
                    self.assertEqual(len(sites), 16)
                    if mode == "peaceful":
                        self.assertTrue(all(site["sam_site__missile_channels_max"] == 0 for site in sites))
                        self.assertTrue(doc["triggers.debug_in_multiplayer.is_enabled"])
                    else:
                        self.assertTrue(all(site.get("sam_site__missile_channels_max") is None for site in sites))
