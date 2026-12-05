"""Run: python3 -m unittest discover -s infra/report   (Python >= 3.11)"""

import unittest

import gcp_report as r

STATE = {"values": {"root_module": {"resources": [
    {"type": "google_storage_bucket", "values": {"id": "sprungjob-prod", "name": "sprungjob-prod"}},
    {"type": "google_service_account", "values": {
        "email": "sprungjob-pipeline@dbt-bigquery-core.iam.gserviceaccount.com",
        "id": "projects/dbt-bigquery-core/serviceAccounts/sprungjob-pipeline@dbt-bigquery-core.iam.gserviceaccount.com"}},
    {"type": "google_bigquery_dataset", "values": {
        "id": "projects/dbt-bigquery-core/datasets/ingest_newsapi_v1",
        # Access lists mention other SAs; that must not count as "managed".
        "access": [{"user_by_email": "legacy@dbt-bigquery-core.iam.gserviceaccount.com"}],
        "description": "unmanaged-bucket"}},
    {"type": "google_cloudfunctions2_function", "values": {
        "id": "projects/dbt-bigquery-core/locations/europe-west3/functions/billing-killswitch",
        "service_config": [{"service": "projects/dbt-bigquery-core/locations/europe-west3/services/billing-killswitch"}]}},
    {"type": "google_project_iam_member", "values": {
        "role": "roles/bigquery.jobUser",
        "member": "serviceAccount:sprungjob-pipeline@dbt-bigquery-core.iam.gserviceaccount.com"}},
]}}}

ALLOW = {
    "asset_types": [{"type": "bigquery.googleapis.com/Table", "reason": "data"}],
    "assets": [{"pattern": "^//storage\\.googleapis\\.com/gcf-v2-", "reason": "gcf"}],
    "iam": [{"member": "^user:owner@x$", "role": "^roles/owner$", "reason": "owner"},
            {"member": "^serviceAccount:service-\\d+@", "reason": "agents"}],
}


def asset(t, name, **attrs):
    return {"assetType": t, "name": name, "additionalAttributes": attrs}


def unmanaged(assets):
    return [a["name"] for a in r.unmanaged_assets(assets, r.state_strings(STATE), ALLOW)]


class Assets(unittest.TestCase):
    def test_managed_resources_match_the_state(self):
        self.assertEqual(unmanaged([
            asset("storage.googleapis.com/Bucket", "//storage.googleapis.com/sprungjob-prod"),
            asset("iam.googleapis.com/ServiceAccount",
                  "//iam.googleapis.com/projects/dbt-bigquery-core/serviceAccounts/sprungjob-pipeline@dbt-bigquery-core.iam.gserviceaccount.com",
                  email="sprungjob-pipeline@dbt-bigquery-core.iam.gserviceaccount.com"),
            asset("bigquery.googleapis.com/Dataset", "//bigquery.googleapis.com/projects/dbt-bigquery-core/datasets/ingest_newsapi_v1"),
            # created by the managed function → counts as managed
            asset("run.googleapis.com/Service", "//run.googleapis.com/projects/dbt-bigquery-core/locations/europe-west3/services/billing-killswitch"),
        ]), [])

    def test_unknown_resources_are_reported(self):
        names = ["//storage.googleapis.com/unmanaged-bucket",
                 "//bigquery.googleapis.com/projects/dbt-bigquery-core/datasets/scratch"]
        self.assertEqual(unmanaged([asset("storage.googleapis.com/Bucket", names[0]),
                                    asset("bigquery.googleapis.com/Dataset", names[1])]), names)

    def test_email_in_an_access_list_does_not_hide_a_service_account(self):
        name = "//iam.googleapis.com/projects/dbt-bigquery-core/serviceAccounts/legacy@dbt-bigquery-core.iam.gserviceaccount.com"
        self.assertEqual(unmanaged([asset("iam.googleapis.com/ServiceAccount", name,
                                          email="legacy@dbt-bigquery-core.iam.gserviceaccount.com")]), [name])

    def test_allowlist_by_type_and_pattern(self):
        self.assertEqual(unmanaged([
            asset("bigquery.googleapis.com/Table", "//bigquery.googleapis.com/projects/p/datasets/d/tables/t"),
            asset("storage.googleapis.com/Bucket", "//storage.googleapis.com/gcf-v2-sources-1-europe-west3"),
        ]), [])


class Keys(unittest.TestCase):
    def test_asset_index_keys_are_ignored_live_keys_are_reported(self):
        stale = asset(r.KEY_TYPE, "//iam.googleapis.com/projects/p/serviceAccounts/1/keys/deleted")
        self.assertEqual(unmanaged([stale]), [])
        live = r.key_findings([{"name": "projects/p/serviceAccounts/a@p.iam.gserviceaccount.com/keys/abc"}])
        self.assertEqual(r.label(live[0]), "projects/p/serviceAccounts/a@p.iam.gserviceaccount.com/keys/abc")


class Iam(unittest.TestCase):
    def test_only_unmanaged_and_not_allowlisted_bindings(self):
        policy = {"bindings": [
            {"role": "roles/bigquery.jobUser", "members": [
                "serviceAccount:sprungjob-pipeline@dbt-bigquery-core.iam.gserviceaccount.com",
                "serviceAccount:legacy@dbt-bigquery-core.iam.gserviceaccount.com"]},
            {"role": "roles/owner", "members": ["user:owner@x", "user:someone@x"]},
            {"role": "roles/pubsub.serviceAgent", "members": ["serviceAccount:service-123@gcp-sa-pubsub.iam.gserviceaccount.com"]},
        ]}
        self.assertEqual(r.unmanaged_iam(policy, r.state_iam(STATE), ALLOW), [
            ("roles/bigquery.jobUser", "serviceAccount:legacy@dbt-bigquery-core.iam.gserviceaccount.com"),
            ("roles/owner", "user:someone@x"),
        ])


class Render(unittest.TestCase):
    def test_drift_section_only_on_exit_2(self):
        self.assertIn("## Drift", r.render(2, "Plan: 0 to add, 1 to change", [], [], "url"))
        self.assertNotIn("## Drift", r.render(0, "No changes.", [], [], "url"))


if __name__ == "__main__":
    unittest.main()
