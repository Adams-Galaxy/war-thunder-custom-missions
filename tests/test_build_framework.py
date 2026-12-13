import tempfile
import unittest
import sys
from pathlib import Path
from unittest.mock import patch

from generation.nuclear_escalation import archipelago
from generation.nuclear_escalation.shared import disable_strategic_sites, protect_players
from generation.nuclear_escalation.spawns import add_quick_start
from tooling.blk import Block, load
from tooling.blk import loads
from tooling.build import Context, Registry, Target, recover


class BuildFrameworkTests(unittest.TestCase):
    def test_real_target_matches_existing_mission(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            registry = Registry()
            archipelago.register(registry)
            registry.run("ne.archipelago.2018.normal", Context(root / "sources", Path(tmp)))
            path = "multiplayer/nuclear-escalation/archipelago/2018/normal.blk"
            self.assertEqual((Path(tmp) / path).read_bytes(), (root / "missions" / path).read_bytes())

    def test_failure_keeps_previous_output_and_rejects_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            context = Context(root, root / "out")
            target = context.emit("mission.blk", loads('value:i=1\n'))
            def reject(_):
                raise ValueError("bad mission")
            with self.assertRaises(ValueError):
                context.emit("mission.blk", loads('value:i=2\n'), validate=reject)
            self.assertEqual(target.read_text(), 'value:i=1\n')
            with self.assertRaises(ValueError):
                context.emit("../escape.blk", loads('value:i=1\n'))

    def test_registry_rejects_duplicate_ids(self):
        registry = Registry()
        registry.register(Target("demo", lambda ctx: None))
        with self.assertRaises(ValueError):
            registry.register(Target("demo", lambda ctx: None))

    def test_structural_peaceful_rules_on_real_archipelago_source(self):
        root = Path(__file__).resolve().parents[1]
        document = Context(root / "sources", root / "build").load_source("nuclear-escalation/archipelago/2018.blk")
        disable_strategic_sites(document, expected=16)
        protect_players(document)
        verified = loads(document.dumps())
        sites = verified.select("units.objectGroups.additionalEcsTemplates.sam_site_s300").all()
        sites += verified.select("units.objectGroups.additionalEcsTemplates.sam_site_sampt").all()
        self.assertEqual(len(sites), 16)
        for site in sites:
            self.assertEqual(site["sam_site__missile_channels_max"], 0)
            self.assertEqual(site["sam_site__target_channels_max"], 0)
        self.assertTrue(verified["triggers.debug_in_multiplayer.is_enabled"])
        self.assertEqual(verified["triggers.debug_in_multiplayer.events.periodicEvent.time"], 0.25)

    def test_structural_archipelago_peaceful_matches_existing_mission(self):
        root = Path(__file__).resolve().parents[1]
        document = load(root / "sources/nuclear-escalation/archipelago/2018.blk")
        expected = load(root / "missions/multiplayer/nuclear-escalation/archipelago/2018/peaceful.blk")
        disable_strategic_sites(document, expected=16)
        protect_players(document)
        add_quick_start(document, {"01": (1500., 6000.), "02": (1500., 6000.), "03": (1500., 6000.),
                                  "04": (3500., 6000.), "05": (3500., 6000.), "main": (7000., 1500.)},
                        ("04", "05"), ("01", "02", "03"))
        document["mission_settings.mission.locName"] = expected["mission_settings.mission.locName"]
        document["mission_settings.mission.locDesc"] = expected["mission_settings.mission.locDesc"]
        def tree(block):
            return [(entry.name, entry.kind, tree(entry.value) if isinstance(entry.value, Block) else entry.value)
                    for entry in block._entries if not entry.removed]
        self.assertEqual(tree(loads(document.dumps())), tree(expected))

    def test_structural_peaceful_rules_match_other_2018_missions(self):
        root = Path(__file__).resolve().parents[1] / "missions/multiplayer/nuclear-escalation"
        def tree(block):
            return [(name, kind, tree(value) if isinstance(value, Block) else value)
                    for name, kind, value in block.entries()]
        for map_name in ("southeastern-city", "kamchatka"):
            with self.subTest(map=map_name):
                document = load(root / map_name / "2018/normal.blk")
                expected = load(root / map_name / "2018/peaceful.blk")
                disable_strategic_sites(document, expected=16)
                protect_players(document)
                if map_name == "southeastern-city":
                    add_quick_start(document, {"01": (1500., 6000.), "02": (1500., 6000.),
                                              "03": (3500., 6000.), "04": (3500., 6000.), "main": (7000., 1500.)},
                                    ("03", "04"), ("01", "02"))
                document["mission_settings.mission.locName"] = expected["mission_settings.mission.locName"]
                document["mission_settings.mission.locDesc"] = expected["mission_settings.mission.locDesc"]
                self.assertEqual(tree(loads(document.dumps())), tree(expected))

    def test_structural_peaceful_rules_match_lower_eras(self):
        from generation.nuclear_escalation.modern import ERAS, MAPS
        root = Path(__file__).resolve().parents[1] / "missions/multiplayer/nuclear-escalation"
        def tree(block):
            return [(name, kind, tree(value) if isinstance(value, Block) else value)
                    for name, kind, value in block.entries()]
        for map_name in ("archipelago", "southeastern-city"):
            config = MAPS[map_name]
            for era in ("1970-early", "1970-late", "1980"):
                with self.subTest(map=map_name, era=era):
                    document = load(root / map_name / era / "normal.blk")
                    expected = load(root / map_name / era / "peaceful.blk")
                    disable_strategic_sites(document, ERAS[era][1], expected=16)
                    protect_players(document)
                    add_quick_start(document, config["aircraft"], config["mids"], config["helis"], ship_range=12000.)
                    document["mission_settings.mission.locName"] = expected["mission_settings.mission.locName"]
                    document["mission_settings.mission.locDesc"] = expected["mission_settings.mission.locDesc"]
                    self.assertEqual(tree(loads(document.dumps())), tree(expected))

    def test_multi_build_stages_before_publishing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            context = Context(root, root / "out")
            context.emit("one.blk", loads("value:i=1\n"))
            registry = Registry()
            registry.register(Target("one", lambda ctx: ctx.emit("one.blk", loads("value:i=2\n"))))
            def fail(ctx):
                raise ValueError("bad build")
            registry.register(Target("fail", fail))
            with self.assertRaises(ValueError):
                registry.run_many(["one", "fail"], context)
            self.assertEqual((root / "out/one.blk").read_text(), "value:i=1\n")
            registry.run_many(["one"], context)
            self.assertEqual((root / "out/one.blk").read_text(), "value:i=2\n")

    def test_failed_promotion_restores_previous_file(self):
        import tooling.build as build
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            context = Context(root, root / "out")
            context.emit("one.blk", loads("value:i=1\n"))
            registry = Registry()
            registry.register(Target("one", lambda ctx: ctx.emit("one.blk", loads("value:i=2\n"))))
            registry.register(Target("two", lambda ctx: ctx.emit("two.blk", loads("value:i=3\n"))))
            original = build.os.replace
            def fail_second(src, dst):
                if Path(dst).name == "two.blk" and Path(dst).parent == root / "out":
                    raise OSError("injected promotion failure")
                return original(src, dst)
            with patch.object(build.os, "replace", side_effect=fail_second), self.assertRaises(OSError):
                registry.run_many(["one", "two"], context)
            self.assertEqual((root / "out/one.blk").read_text(), "value:i=1\n")
            self.assertFalse((root / "out/two.blk").exists())

    def test_interrupted_promotion_can_be_recovered(self):
        import json
        from tooling.build import _digest, _transaction_dir
        with tempfile.TemporaryDirectory() as tmp:
            output = (Path(tmp) / "out").resolve()
            output.mkdir()
            destination = output / "mission.blk"
            destination.write_bytes(b"new")
            transaction = _transaction_dir(output)
            (transaction / "backup").mkdir(parents=True)
            (transaction / "backup/0").write_bytes(b"old")
            journal = {"version": 1, "output": str(output), "entries": [
                {"path": "mission.blk", "backup": "0", "before": _digest(b"old"), "after": _digest(b"new")}
            ]}
            (transaction / "journal.json").write_text(json.dumps(journal))
            destination.write_bytes(b"outside edit")
            with self.assertRaisesRegex(RuntimeError, "outside"):
                recover(output)
            destination.write_bytes(b"new")
            self.assertTrue(recover(output))
            self.assertEqual(destination.read_bytes(), b"old")
            self.assertFalse(transaction.exists())

    def test_promotion_does_not_overwrite_concurrent_edit(self):
        import json
        import tooling.build as build
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            context = Context(root, root / "out")
            destination = context.emit("one.blk", loads("value:i=1\n"))
            registry = Registry()
            registry.register(Target("one", lambda ctx: ctx.emit("one.blk", loads("value:i=2\n"))))
            original = build._atomic_bytes
            def concurrent_edit(path, data):
                original(path, data)
                if path.name == "journal.json" and json.loads(data)["phase"] == "promoting":
                    destination.write_text("value:i=99\n")
            with patch.object(build, "_atomic_bytes", side_effect=concurrent_edit):
                with self.assertRaisesRegex(RuntimeError, "outside"):
                    registry.run_many(["one"], context)
            self.assertEqual(destination.read_text(), "value:i=99\n")
            self.assertTrue(build._transaction_dir(context.output).is_dir())

    def test_complete_existing_generator_reproduces_missions_in_temp(self):
        root = Path(__file__).resolve().parents[1]
        sys.path.insert(0, str(root / "tools"))
        try:
            import build_variants as core
            import build_all_eras as eras
            with tempfile.TemporaryDirectory() as tmp:
                target = Path(tmp)
                arch = target / "archipelago" / "2018"
                city = target / "southeastern-city" / "2018"
                kam = target / "kamchatka" / "2018"
                for path in (arch, city, kam):
                    path.mkdir(parents=True)
                original = {name: config["output"] for name, config in eras.MAPS.items()}
                try:
                    for name, config in eras.MAPS.items():
                        config["output"] = target / name
                    with patch.object(core, "MISSION_DIR", arch), patch.object(core, "SOUTHEASTERN_CITY_DIR", city), patch.object(core, "KAMCHATKA_DIR", kam):
                        core.main()
                finally:
                    for name, output in original.items():
                        eras.MAPS[name]["output"] = output
                expected = root / "missions/multiplayer/nuclear-escalation"
                files = list(expected.glob("*/*/*.blk"))
                self.assertEqual(len(files), 18)
                for file in files:
                    relative = file.relative_to(expected)
                    with self.subTest(mission=relative):
                        self.assertEqual((target / relative).read_bytes(), file.read_bytes())
        finally:
            sys.path.pop(0)
