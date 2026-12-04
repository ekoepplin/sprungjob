"""Unit tests for the kill switch with mocked Google clients.

Run: uv run --no-project --with-requirements requirements.txt --with pytest pytest -q
"""

import base64
import importlib
import json
from types import SimpleNamespace
from unittest import mock

import pytest


def load(monkeypatch, dry_run: str):
    monkeypatch.setenv("TARGET_PROJECT_ID", "test-project")
    monkeypatch.setenv("DRY_RUN", dry_run)
    import main

    return importlib.reload(main)


def event(cost: float, budget: float = 10.0):
    data = json.dumps({"costAmount": cost, "budgetAmount": budget, "currencyCode": "EUR"})
    return SimpleNamespace(data={"message": {"data": base64.b64encode(data.encode())}})


@pytest.fixture
def billing():
    client = mock.MagicMock()
    client.get_project_billing_info.return_value = SimpleNamespace(billing_enabled=True)
    return client


def run(main, billing, cost):
    with mock.patch.object(main.billing_v1, "CloudBillingClient", return_value=billing), \
         mock.patch.object(main, "can_unlink_billing", return_value=True):
        main.handle(event(cost))


def test_under_budget_does_nothing(monkeypatch, billing):
    main = load(monkeypatch, "false")
    run(main, billing, cost=9.99)
    billing.get_project_billing_info.assert_not_called()
    billing.update_project_billing_info.assert_not_called()


def test_over_budget_dry_run_only_logs(monkeypatch, billing):
    main = load(monkeypatch, "true")
    run(main, billing, cost=10.0)
    billing.update_project_billing_info.assert_not_called()


def test_over_budget_live_unlinks_billing(monkeypatch, billing):
    main = load(monkeypatch, "false")
    run(main, billing, cost=10.0)
    billing.update_project_billing_info.assert_called_once()
    kwargs = billing.update_project_billing_info.call_args.kwargs
    assert kwargs["name"] == "projects/test-project"
    assert kwargs["project_billing_info"].billing_account_name == ""


def test_billing_already_disabled_does_nothing(monkeypatch, billing):
    billing.get_project_billing_info.return_value = SimpleNamespace(billing_enabled=False)
    main = load(monkeypatch, "false")
    run(main, billing, cost=12.0)
    billing.update_project_billing_info.assert_not_called()


def test_dry_run_defaults_to_true(monkeypatch):
    monkeypatch.delenv("DRY_RUN", raising=False)
    monkeypatch.setenv("TARGET_PROJECT_ID", "test-project")
    import main

    assert importlib.reload(main).DRY_RUN is True
