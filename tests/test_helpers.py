import os

import pytest
from fastapi.testclient import TestClient

from app import config, currency_utils, models
from app.db import get_group, insert_expense, insert_group, list_expenses
from app.exceptions import swallow
from app.main import create_app
from app.notifications import format_summary


def test_config_helpers(monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", "custom.db")
    monkeypatch.setenv("SPLITBILL_CURRENCY", "INR")
    assert config.database_path() == "custom.db"
    assert config.currency_label() == "INR"


def test_parse_amount_accepts_two_decimals():
    assert currency_utils.parse_amount("100.00") == "100.00"
    assert currency_utils.parse_amount(10) == "10.00"
    assert currency_utils.parse_amount(10.5) == "10.50"
    assert currency_utils.as_money(34) == "34.00"
    assert currency_utils.round_rupees("10.50") == 10.5


def test_parse_amount_rejects_bad_values():
    with pytest.raises(ValueError):
        currency_utils.parse_amount("10.999")
    with pytest.raises(ValueError):
        currency_utils.parse_amount(10.999)
    with pytest.raises(ValueError):
        currency_utils.parse_amount("nope")
    with pytest.raises(ValueError):
        currency_utils.parse_amount("0.00")
    with pytest.raises(ValueError):
        currency_utils.parse_amount(None)
    with pytest.raises(ValueError):
        currency_utils.parse_amount(True)
    with pytest.raises(ValueError):
        currency_utils.to_float("abc")


def test_models_payloads():
    assert models.group_payload(1, "Trip", ["A"]) == {
        "id": 1,
        "name": "Trip",
        "participants": ["A"],
    }
    assert models.expense_payload(2, "A", "1.00", "x", ["A"])["amount"] == "1.00"
    assert models.transfer_payload("A", "B", "1.00") == {
        "from": "A",
        "to": "B",
        "amount": "1.00",
    }


def test_db_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "db.sqlite"))
    group_id = insert_group("Trip", ["O'Brien", "Asha"])
    group = get_group(group_id)
    assert group["participants"] == ["O'Brien", "Asha"]
    insert_expense(group_id, "Asha", "5.00", "snack", ["O'Brien", "Asha"])
    expenses = list_expenses(group_id)
    assert len(expenses) == 1
    assert expenses[0]["payer"] == "Asha"
    assert get_group(999) is None


def test_format_summary_settled(monkeypatch):
    monkeypatch.setenv("SPLITBILL_CURRENCY", "Rs")
    assert format_summary("Trip", []) == "Trip is settled"


def test_swallow_maps_errors():
    @swallow
    def missing():
        raise LookupError("missing")

    @swallow
    def bad():
        raise ValueError("amount")

    @swallow
    def boom():
        raise RuntimeError("nope")

    assert missing().status_code == 404
    assert bad().status_code == 400
    assert boom().status_code == 500


def test_duplicate_participant_is_400(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    response = client.post(
        "/groups",
        json={"name": "Trip", "participants": ["Asha", "Asha"]},
    )
    assert response.status_code == 400


def test_route_helpers_reject_bad_bodies():
    from app.routes_expenses import _check_expense
    from app.routes_groups import _require_name

    with pytest.raises(ValueError):
        _require_name(["nope"])
    with pytest.raises(ValueError):
        _require_name({"name": "Trip", "participants": []})
    with pytest.raises(ValueError):
        _check_expense(["nope"], ["Asha"])
    with pytest.raises(ValueError):
        _check_expense(
            {"payer": "Asha", "amount": "1.00", "description": 1},
            ["Asha"],
        )


def test_ledger_raises_when_unbalanced(monkeypatch):
    from app import ledger

    monkeypatch.setattr(
        ledger,
        "_shares",
        lambda journal, total, participants: [0] * len(participants),
    )
    with pytest.raises(RuntimeError, match="ledger does not balance"):
        ledger.net_balances(
            [
                {
                    "payer": "Asha",
                    "amount": "10.00",
                    "participants": ["Asha"],
                }
            ]
        )


def test_settle_breaks_when_paid_is_zero(monkeypatch):
    from app import settlement_engine

    monkeypatch.setattr(settlement_engine, "net_balances", lambda expenses: {})
    monkeypatch.setattr(
        settlement_engine,
        "_by_outstanding",
        lambda balances, group, positive: (
            [(0, "Dev")] if not positive else [(0, "Asha")]
        ),
    )
    assert settlement_engine.settle([], ["Dev", "Asha"]) == []
