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
    {"type": "google_monitoring_alert_policy", "values": {
        "id": "projects/dbt-bigquery-core/alertPolicies/5773323115259406654",
        "name": "projects/dbt-bigquery-core/alertPolicies/5773323115259406654"}},
    {"type": "google_logging_metric", "values": {
        "id": "billing_killswitch/selftest_ok", "name": "billing_killswitch/selftest_ok"}},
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

    def test_project_number_and_encoded_names_match_the_state(self):
        # The asset index names monitoring/logging resources by project number and
        # URL-encodes the metric name; the state uses the project id and plain names (#108).
        self.assertEqual(unmanaged([
            asset("monitoring.googleapis.com/AlertPolicy",
                  "//monitoring.googleapis.com/projects/503049677043/alertPolicies/5773323115259406654"),
            asset("logging.googleapis.com/LogMetric",
                  "//logging.googleapis.com/projects/503049677043/metrics/billing_killswitch%2Fselftest_ok"),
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


def healthy(**over):
    """billing.json as collect_billing.sh writes it, all checks passing."""
    b = {
        "now": "2026-12-13T12:00:00Z",
        "function": {"state": "ACTIVE", "serviceConfig": {"environmentVariables": {"DRY_RUN": "false"}}},
        "selftest_ok": [{"timestamp": "2026-12-13T11:40:00.123Z", "jsonPayload": {"cost": 1.5, "budget": 10.0}}],
        "selftest_failed": [],
        "billing": {"billingEnabled": True},
        "quota": {"quotaConfig": {"preferredValue": "51200", "grantedValue": "51200"}},
    }
    b.update(over)
    return b


class Billing(unittest.TestCase):
    def test_healthy_has_no_findings(self):
        self.assertEqual(r.billing_findings(healthy()), [])

    def test_stale_heartbeat(self):
        b = healthy(selftest_ok=[{"timestamp": "2026-12-13T05:00:00Z", "jsonPayload": {"cost": 0, "budget": 10}}])
        self.assertTrue(any("self-test" in f for f in r.billing_findings(b)))

    def test_no_heartbeat_at_all(self):
        self.assertTrue(any("self-test" in f for f in r.billing_findings(healthy(selftest_ok=[]))))

    def test_failed_selftests(self):
        b = healthy(selftest_failed=[{"timestamp": "2026-12-13T10:00:00Z", "jsonPayload": {"problems": ["missing permission x"]}}])
        self.assertTrue(any("missing permission x" in f for f in r.billing_findings(b)))

    def test_disarmed(self):
        b = healthy(function={"state": "ACTIVE", "serviceConfig": {"environmentVariables": {"DRY_RUN": "true"}}})
        self.assertTrue(any("DRY_RUN" in f for f in r.billing_findings(b)))

    def test_function_not_active(self):
        b = healthy(function={"state": "FAILED", "serviceConfig": {"environmentVariables": {"DRY_RUN": "false"}}})
        self.assertTrue(any("FAILED" in f for f in r.billing_findings(b)))

    def test_billing_disabled(self):
        self.assertTrue(any("billing" in f.lower() for f in r.billing_findings(healthy(billing={"billingEnabled": False}))))

    def test_quota_not_granted(self):
        b = healthy(quota={"quotaConfig": {"preferredValue": "51200", "grantedValue": "102400"}})
        self.assertTrue(any("quota" in f.lower() for f in r.billing_findings(b)))

    def test_spend_from_half_the_budget(self):
        b = healthy(selftest_ok=[{"timestamp": "2026-12-13T11:40:00Z", "jsonPayload": {"cost": 5.0, "budget": 10.0}}])
        self.assertTrue(any("50 %" in f for f in r.billing_findings(b)))

    def test_unreadable_input_is_a_finding(self):
        findings = r.billing_findings(healthy(function=None, quota=None))
        self.assertEqual(len([f for f in findings if "could not read" in f]), 2)

    def test_section_rendered_only_with_findings(self):
        self.assertIn("## Billing guard", r.render(0, "", [], [], "url", billing=["x"]))
        self.assertNotIn("## Billing guard", r.render(0, "", [], [], "url"))


class Render(unittest.TestCase):
    def test_drift_section_only_on_exit_2(self):
        self.assertIn("## Drift", r.render(2, "Plan: 0 to add, 1 to change", [], [], "url"))
        self.assertNotIn("## Drift", r.render(0, "No changes.", [], [], "url"))


if __name__ == "__main__":
    unittest.main()
