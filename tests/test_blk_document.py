import unittest
from pathlib import Path

from tooling.blk import AmbiguousPath, ParseError, load, loads


class BlkDocumentTests(unittest.TestCase):
    def test_insertion_and_removal_respect_statement_terminators(self):
        doc = loads('root { a:i=1 ; b:i=2; child{}; c:i=3; }')
        root = doc.block('root')
        root.insert_block('added', after='a')
        root.insert('extra', 4, after='child')
        output = doc.dumps()
        self.assertIn('a:i=1 ;\nadded{', output)
        self.assertIn('child{};\nextra:i=4', output)
        self.assertEqual(loads(output).block('root').names(), ('a', 'added', 'b', 'child', 'extra', 'c'))
        other = loads('root { a:i=1; b:i=2; }')
        other.select('root.a').remove()
        self.assertEqual(other.dumps(), 'root {  b:i=2; }')

    def test_paths_and_targeted_edit_preserve_original_text(self):
        source = '// heading\nouter { "literal.name" { value:r=1 } } // tail\n'
        doc = loads(source)
        self.assertEqual(doc[("outer", "literal.name", "value")], 1.0)
        doc[("outer", "literal.name", "value")] = 2
        self.assertEqual(doc.dumps(), source.replace("value:r=1", "value:r=2.0"))
        self.assertEqual(loads(doc.dumps())[("outer", "literal.name", "value")], 2.0)

    def test_duplicates_interleaving_and_selection(self):
        source = 'root { item { name:t="a" } flag:b=yes item { name:t="b" } }'
        doc = loads(source)
        with self.assertRaises(AmbiguousPath):
            doc["root.item.name"]
        self.assertEqual(doc.select("root.item.name").all(), ["a", "b"])
        self.assertEqual(doc.select("root.item").where(name="b").first()["name"], "b")
        self.assertEqual(doc.select("root.item.name").last(), "b")
        self.assertEqual(doc.dumps(), source)

    def test_invalid_and_missing_values_fail(self):
        for source in ('outer{ value:i=1', 'outer{ value:b=maybe }', 'value:z=5', 'value:t="unterminated'):
            with self.subTest(source=source), self.assertRaises(ParseError):
                loads(source)
        doc = loads('outer{ value:i=1 }')
        with self.assertRaises(KeyError):
            doc["outer.missing"] = 1
        with self.assertRaises(ParseError):
            doc["outer.value"] = "bad"

    def test_includes_and_comments_are_retained(self):
        source = 'include "file.blk"\n/* nested /* comment */ end */\nunit:i=3\n'
        doc = loads(source)
        self.assertEqual(doc["include"], "file.blk")
        doc["unit"] = 4
        self.assertEqual(doc.dumps(), source.replace("unit:i=3", "unit:i=4"))

    def test_text_with_backslashes_and_quotes(self):
        doc = loads('value:t="initial"')
        value = 'path\\"quoted"\\tail'
        doc["value"] = value
        self.assertEqual(loads(doc.dumps())["value"], value)

    def test_append_keeps_order_and_explicit_types(self):
        doc = loads("root{}")
        root = doc.block("root")
        root.add("number", 1)
        root.append("point", (1, 2, 3), type="p3")
        root.add("number", 2)
        result = loads(doc.dumps()).block("root")
        self.assertEqual(result.select("number").all(), [1, 2])
        self.assertEqual(result["point"], (1.0, 2.0, 3.0))
        self.assertLess(doc.dumps().index("point:p3"), doc.dumps().rindex("number:i"))

    def test_add_nested_blocks_and_edit_them(self):
        doc = loads("root{}")
        node = doc.block("root").add_block("item").add_block("child")
        node.add("name", "one")
        node["name"] = "two"
        self.assertEqual(loads(doc.dumps())["root.item.child.name"], "two")

    def test_remove_block_and_inserted_entry(self):
        doc = loads('root { old { x:i=1 } keep:i=2 }')
        root = doc.block("root")
        root.remove("old")
        root.add("temporary", 3)
        root.remove("temporary")
        self.assertEqual(loads(doc.dumps())["root.keep"], 2)
        self.assertNotIn("old", doc.dumps())
        self.assertNotIn("temporary", doc.dumps())

    def test_insert_and_replace_copied_blocks_keep_order_and_types(self):
        donor = loads('template{ a:r=1 include "other.blk" a:r=2 }')
        doc = loads('root{ before:i=1 old{ a:i=9 } after:i=2 }')
        root = doc.block("root")
        root.insert_block("copy", donor.block("template"), before="old")
        root.replace_block("old", donor.block("template"))
        result = loads(doc.dumps()).block("root")
        self.assertEqual(result.select("copy.a").all(), [1.0, 2.0])
        self.assertEqual(result.select("old.a").all(), [1.0, 2.0])
        self.assertEqual(result["copy.include"], "other.blk")
        text = doc.dumps()
        self.assertLess(text.index("before:i"), text.index("copy{"))
        self.assertLess(text.index("copy{"), text.index("old{"))
        self.assertLess(text.index("old{"), text.index("after:i"))

    def test_replacement_rejects_repeated_names(self):
        doc = loads('root{ item{} item{} }')
        with self.assertRaises(AmbiguousPath):
            doc.block("root").replace_block("item", loads("x{}").block("x"))

    def test_rename_fields_and_blocks_without_changing_values(self):
        doc = loads('root { old { value:r=1 } count:i=2 }')
        root = doc.block("root")
        root.rename("old", "new name")
        root.rename("count", "total")
        root["total"] = 3
        parsed = loads(doc.dumps())
        self.assertEqual(parsed[("root", "new name", "value")], 1.0)
        self.assertEqual(parsed["root.total"], 3)

    def test_real_missions_round_trip_unchanged(self):
        root = Path(__file__).resolve().parents[1] / "missions/multiplayer/nuclear-escalation"
        paths = sorted(root.glob("*/*/*.blk"))
        self.assertGreaterEqual(len(paths), 18)
        for path in paths:
            with self.subTest(path=path):
                text = path.read_text(encoding="utf-8")
                self.assertEqual(load(path).dumps(), text)

    def test_editing_real_mission_titles_changes_only_the_value(self):
        root = Path(__file__).resolve().parents[1] / "missions/multiplayer/nuclear-escalation"
        for path in sorted(root.glob("*/*/*.blk")):
            with self.subTest(path=path):
                original = path.read_text(encoding="utf-8")
                doc = loads(original)
                old = doc["mission_settings.mission.locName"]
                doc["mission_settings.mission.locName"] = "Temporary test title"
                output = doc.dumps()
                self.assertEqual(output, original.replace(f'locName:t="{old}"', 'locName:t="Temporary test title"', 1))
                self.assertEqual(loads(output)["mission_settings.mission.locName"], "Temporary test title")

    def test_real_sources_round_trip_unchanged(self):
        root = Path(__file__).resolve().parents[1] / "sources/nuclear-escalation"
        paths = sorted(root.rglob("*.blk"))
        self.assertGreaterEqual(len(paths), 6)
        for path in paths:
            with self.subTest(path=path):
                self.assertEqual(load(path).dumps(), path.read_text(encoding="utf-8"))
