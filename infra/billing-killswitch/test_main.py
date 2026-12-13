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


def logs(capsys):
    """Structured log lines the function printed (one JSON object per line)."""
    return [json.loads(line) for line in capsys.readouterr().out.splitlines()]


def run_selftest(main, billing, can_unlink=True):
    with mock.patch.object(main.billing_v1, "CloudBillingClient", return_value=billing), \
         mock.patch.object(main, "can_unlink_billing", return_value=can_unlink):
        main.handle(event(1.0))


def test_under_budget_never_unlinks(monkeypatch, billing):
    main = load(monkeypatch, "false")
    run(main, billing, cost=9.99)
    billing.update_project_billing_info.assert_not_called()


def test_under_budget_selftest_ok(monkeypatch, billing, capsys):
    main = load(monkeypatch, "false")
    run_selftest(main, billing)
    billing.update_project_billing_info.assert_not_called()
    [entry] = logs(capsys)
    assert entry["severity"] == "INFO"
    assert entry["selftest"] == "ok"
    assert entry["cost"] == 1.0 and entry["budget"] == 10.0


def test_selftest_fails_without_unlink_permission(monkeypatch, billing, capsys):
    main = load(monkeypatch, "false")
    run_selftest(main, billing, can_unlink=False)
    [entry] = logs(capsys)
    assert entry["severity"] == "ERROR"
    assert entry["selftest"] == "failed"
    assert any("permission" in p for p in entry["problems"])


def test_selftest_fails_when_not_armed(monkeypatch, billing, capsys):
    main = load(monkeypatch, "true")
    run_selftest(main, billing)
    [entry] = logs(capsys)
    assert entry["selftest"] == "failed"
    assert any("DRY_RUN" in p for p in entry["problems"])


def test_selftest_fails_when_billing_disabled(monkeypatch, billing, capsys):
    billing.get_project_billing_info.return_value = SimpleNamespace(billing_enabled=False)
    main = load(monkeypatch, "false")
    run_selftest(main, billing)
    [entry] = logs(capsys)
    assert entry["selftest"] == "failed"
    assert any("billing" in p for p in entry["problems"])


def test_selftest_api_error_is_logged_not_raised(monkeypatch, billing, capsys):
    billing.get_project_billing_info.side_effect = RuntimeError("403 cloudbilling")
    main = load(monkeypatch, "false")
    run_selftest(main, billing)
    billing.update_project_billing_info.assert_not_called()
    [entry] = logs(capsys)
    assert entry["severity"] == "ERROR"
    assert any("403 cloudbilling" in p for p in entry["problems"])


def test_unlink_is_logged_as_alert(monkeypatch, billing, capsys):
    main = load(monkeypatch, "false")
    run(main, billing, cost=10.0)
    assert logs(capsys)[-1]["severity"] == "ALERT"


def test_over_budget_dry_run_is_logged_as_alert(monkeypatch, billing, capsys):
    main = load(monkeypatch, "true")
    run(main, billing, cost=10.0)
    assert logs(capsys)[-1]["severity"] == "ALERT"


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
