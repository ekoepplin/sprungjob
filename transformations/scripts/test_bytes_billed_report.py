"""Tests for bytes_billed_report.py (#198). Run: python3 -m unittest discover -s transformations/scripts"""
import unittest

from bytes_billed_report import GIB, report


def node(uid, billed=None, status="success"):
    resp = {} if billed is None else {"bytes_billed": billed}
    return {"unique_id": uid, "status": status, "adapter_response": resp}


class ReportTest(unittest.TestCase):
    def test_sums_and_sorts_by_bytes(self):
        md, total = report({"results": [
            node("model.sprungjob.small", GIB),
            node("test.sprungjob.big", 3 * GIB),
            node("model.sprungjob.duck"),  # no bytes_billed: ignored
        ]}, warn_gib=8)
        self.assertEqual(total, 4 * GIB)
        self.assertIn("**Total: 4.00 GiB** over 2 nodes", md)
        self.assertIn("model: 1.00 GiB · test: 3.00 GiB", md)
        self.assertLess(md.index("test.sprungjob.big"), md.index("model.sprungjob.small"))

    def test_no_bytes_reported(self):
        md, total = report({"results": [node("model.sprungjob.duck")]}, warn_gib=8)
        self.assertIsNone(total)
        self.assertIn("No `bytes_billed`", md)

    def test_string_values_from_adapter(self):
        _, total = report({"results": [node("model.sprungjob.a", "1024")]}, warn_gib=8)
        self.assertEqual(total, 1024)


if __name__ == "__main__":
    unittest.main()
