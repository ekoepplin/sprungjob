"""Unlink billing from the project once the budget is reached.

Triggered by the budget's Pub/Sub notifications. Set DRY_RUN=true to log the
decision without changing anything.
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


def over_budget(notification: dict) -> bool:
    return notification["costAmount"] >= notification["budgetAmount"]


def can_unlink_billing() -> bool:
    resp = resourcemanager_v3.ProjectsClient().test_iam_permissions(
        request=iam_policy_pb2.TestIamPermissionsRequest(
            resource=PROJECT_NAME,
            permissions=["resourcemanager.projects.deleteBillingAssignment"],
        )
    )
    return "resourcemanager.projects.deleteBillingAssignment" in resp.permissions


@functions_framework.cloud_event
def handle(cloud_event):
    notification = json.loads(base64.b64decode(cloud_event.data["message"]["data"]))
    cost, budget = notification["costAmount"], notification["budgetAmount"]
    print(f"cost={cost} budget={budget} {notification.get('currencyCode')} dry_run={DRY_RUN}")

    if not over_budget(notification):
        print("Under budget, no action.")
        return

    client = billing_v1.CloudBillingClient()
    if not client.get_project_billing_info(name=PROJECT_NAME).billing_enabled:
        print("Billing already disabled, no action.")
        return

    if DRY_RUN:
        print(f"DRY_RUN: would disable billing. can_unlink_billing={can_unlink_billing()}")
        return

    client.update_project_billing_info(
        name=PROJECT_NAME,
        project_billing_info=billing_v1.ProjectBillingInfo(billing_account_name=""),
    )
    print(f"Billing disabled for {PROJECT_ID}.")
