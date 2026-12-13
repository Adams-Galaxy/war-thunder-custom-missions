import unittest

from tooling.blk import loads
from tooling.validation.compare import compare


class ComparisonTests(unittest.TestCase):
    def test_formatting_does_not_change_structure(self):
        self.assertEqual(compare(loads('root{ a:i=1 b:t="x" }'), loads('root {\n a:i=1\n b:t="x"\n}')), [])

    def test_order_types_repetition_and_values_are_reported(self):
        before = loads('root { item { name:t="a" value:i=1 } item { name:t="b" value:i=2 } x:r=1 }')
        after = loads('root { item { name:t="b" value:i=3 } item { name:t="a" value:i=1 } x:i=1 }')
        differences = compare(before, after)
        self.assertIn("order", [d.reason for d in differences])
        self.assertTrue(any(d.reason == "value" and "item[b]" in d.path for d in differences))
        self.assertTrue(any(d.reason == "removed" and "/x[" in d.path for d in differences))
        self.assertTrue(any(d.reason == "added" and "/x[" in d.path for d in differences))
