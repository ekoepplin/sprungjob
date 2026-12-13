"""Unlink billing from the project once the budget is reached.

Triggered by the budget's Pub/Sub notifications (every ~20-30 min). Set DRY_RUN=true to log the
decision without changing anything.

Every under-budget notification also runs a self-test of the kill path (billing API reachable,
billing enabled, unlink permission, armed) and logs `selftest: ok` or an ERROR. Cloud Monitoring
alerts when the `ok` heartbeat goes missing or anything logs ERROR or above (infra/monitoring.tf).

Logs are structured JSON lines; Cloud Run maps `severity` and keeps the other fields in jsonPayload.
"""

import base64
import json
import os

import functions_framework
from google.cloud import billing_v1, resourcemanager_v3
from google.iam.v1 import iam_policy_pb2

PROJECT_ID = os.environ["TARGET_PROJECT_ID"]
DRY_RUN = os.environ.get("DRY_RUN", "true").lower() != "false"
PROJECT_NAME = f"projects/{PROJECT_ID}"
UNLINK_PERMISSION = "resourcemanager.projects.deleteBillingAssignment"


def log(severity: str, message: str, **fields) -> None:
    print(json.dumps({"severity": severity, "message": message, **fields}), flush=True)


def over_budget(notification: dict) -> bool:
    return notification["costAmount"] >= notification["budgetAmount"]


def can_unlink_billing() -> bool:
    resp = resourcemanager_v3.ProjectsClient().test_iam_permissions(
        request=iam_policy_pb2.TestIamPermissionsRequest(
            resource=PROJECT_NAME, permissions=[UNLINK_PERMISSION]
        )
    )
    return UNLINK_PERMISSION in resp.permissions


def selftest() -> list[str]:
    """Problems that would stop the kill switch from working; empty = ready."""
    problems = []
    if DRY_RUN:
        problems.append("not armed: DRY_RUN is not 'false'")
    try:
        if not billing_v1.CloudBillingClient().get_project_billing_info(name=PROJECT_NAME).billing_enabled:
            problems.append("billing is disabled for the project")
        if not can_unlink_billing():
            problems.append(f"missing permission {UNLINK_PERMISSION}")
    except Exception as e:  # any API failure means the kill path is broken too
        problems.append(f"API error: {e!r}")
    return problems


@functions_framework.cloud_event
def handle(cloud_event):
    notification = json.loads(base64.b64decode(cloud_event.data["message"]["data"]))
    cost, budget = notification["costAmount"], notification["budgetAmount"]
    fields = {"cost": cost, "budget": budget, "currency": notification.get("currencyCode"), "dry_run": DRY_RUN}

    if not over_budget(notification):
        problems = selftest()
        if problems:
            log("ERROR", "Under budget; kill switch self-test FAILED", selftest="failed", problems=problems, **fields)
        else:
            log("INFO", "Under budget, no action; self-test ok", selftest="ok", **fields)
        return

    client = billing_v1.CloudBillingClient()
    if not client.get_project_billing_info(name=PROJECT_NAME).billing_enabled:
        log("WARNING", "Over budget; billing already disabled, no action", **fields)
        return

    if DRY_RUN:
        log("ALERT", f"Over budget; DRY_RUN: would disable billing (can_unlink_billing={can_unlink_billing()})", **fields)
        return

    client.update_project_billing_info(
        name=PROJECT_NAME,
        project_billing_info=billing_v1.ProjectBillingInfo(billing_account_name=""),
    )
    log("ALERT", f"Over budget; billing disabled for {PROJECT_ID}", **fields)
