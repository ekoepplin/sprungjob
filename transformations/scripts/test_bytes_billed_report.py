"""Tests for bytes_billed_report.py (#198). Run: python3 -m unittest discover -s transformations/scripts"""
import unittest

from bytes_billed_report import GIB, collect, report


def node(uid, status="success", **resp):
    return {"unique_id": uid, "status": status, "adapter_response": resp}


class CollectTest(unittest.TestCase):
    def test_bytes_billed_from_adapter_response(self):
        rows, unknown = collect({"results": [node("model.p.a", bytes_billed="1024")]})
        self.assertEqual(rows, [(1024, "model.p.a", "success")])
        self.assertEqual(unknown, 0)

    def test_job_id_looked_up(self):
        # dbt 2.0.19 on BigQuery: job_id, no bytes_billed
        seen = []

        def fetch(project, job_id, location):
            seen.append((project, job_id, location))
            return 2 * GIB

        rows, _ = collect({"results": [node("model.p.a", job_id="j1", project_id="pr",
                                            location="europe-west3", bytes_processed=0)]}, fetch)
        self.assertEqual(seen, [("pr", "j1", "europe-west3")])
        self.assertEqual(rows, [(2 * GIB, "model.p.a", "success")])

    def test_no_token_or_duckdb_is_unknown(self):
        rows, unknown = collect({"results": [node("model.p.a", job_id="j1"), node("model.p.b")]})
        self.assertEqual((rows, unknown), ([], 2))

    def test_failed_lookup_is_unknown(self):
        def fetch(*_):
            raise OSError("403")

        rows, unknown = collect({"results": [node("model.p.a", job_id="j1")]}, fetch)
        self.assertEqual((rows, unknown), ([], 1))


class ReportTest(unittest.TestCase):
    def test_sums_and_sorts_by_bytes(self):
        md, total = report([(GIB, "model.p.small", "success"), (3 * GIB, "test.p.big", "pass")],
                           unknown=1, warn_gib=8)
        self.assertEqual(total, 4 * GIB)
        self.assertIn("**Total: 4.00 GiB** over 2 nodes", md)
        self.assertIn("1 nodes without a figure", md)
        self.assertIn("model: 1.00 GiB · test: 3.00 GiB", md)
        self.assertLess(md.index("test.p.big"), md.index("model.p.small"))

    def test_nothing_known(self):
        md, total = report([], unknown=3, warn_gib=8)
        self.assertIsNone(total)
        self.assertIn("3 without a figure", md)


if __name__ == "__main__":
    unittest.main()
