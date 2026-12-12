import os

from fastapi.testclient import TestClient

from app.main import create_app


def _client(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    return TestClient(create_app())


def _group(client, people=None):
    people = people or ["Asha", "Dev"]
    return client.post(
        "/groups",
        json={"name": "Trip", "participants": people},
    ).json()["id"]


def test_stores_an_expense(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    group_id = _group(client)
    response = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "50.00", "description": "cab"},
    )
    assert response.status_code == 201
    assert response.json()["payer"] == "Asha"
    assert response.json()["participants"] == ["Asha", "Dev"]


def test_settlement_matches_spec_example(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    group_id = _group(client, ["Dev", "Rhea", "Asha"])
    client.post(
        f"/groups/{group_id}/expenses",
        json={
            "payer": "Asha",
            "amount": "100.00",
            "description": "dinner",
            "participants": ["Dev", "Rhea", "Asha"],
        },
    )
    transfers = client.get(f"/groups/{group_id}/settlement").json()["transfers"]
    assert transfers == [
        {"from": "Dev", "to": "Asha", "amount": "34.00"},
        {"from": "Rhea", "to": "Asha", "amount": "33.00"},
    ]


def test_three_decimal_amount_is_400(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    group_id = _group(client)
    response = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "10.999", "description": "bad"},
    )
    assert response.status_code == 400


def test_unknown_payer_is_400(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    group_id = _group(client)
    response = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Rhea", "amount": "10.00", "description": "x"},
    )
    assert response.status_code == 400


def test_self_only_expense_has_no_transfer(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    group_id = _group(client)
    client.post(
        f"/groups/{group_id}/expenses",
        json={
            "payer": "Asha",
            "amount": "20.00",
            "description": "self",
            "participants": ["Asha"],
        },
    )
    transfers = client.get(f"/groups/{group_id}/settlement").json()["transfers"]
    assert transfers == []


def test_summary_endpoint(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_CURRENCY", "Rs")
    client = _client(tmp_path, monkeypatch)
    group_id = _group(client, ["Dev", "Asha"])
    client.post(
        f"/groups/{group_id}/expenses",
        json={
            "payer": "Asha",
            "amount": "10.00",
            "description": "tea",
            "participants": ["Dev", "Asha"],
        },
    )
    response = client.get(f"/groups/{group_id}/summary")
    assert response.status_code == 200
    assert "pays" in response.json()["summary"]


def test_missing_expense_group_is_404(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    response = client.post(
        "/groups/999/expenses",
        json={"payer": "Asha", "amount": "10.00", "description": "x"},
    )
    assert response.status_code == 404


def test_missing_settlement_and_summary_are_404(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    assert client.get("/groups/999/settlement").status_code == 404
    assert client.get("/groups/999/summary").status_code == 404


def test_expense_validation_edges(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    group_id = _group(client)
    base = f"/groups/{group_id}/expenses"
    assert client.post(base, json=["nope"]).status_code in (400, 422)
    assert client.post(
        base,
        json={"payer": "  ", "amount": "10.00", "description": "x"},
    ).status_code == 400
    assert client.post(
        base,
        json={
            "payer": "Asha",
            "amount": "10.00",
            "description": "x",
            "participants": [],
        },
    ).status_code == 400
    assert client.post(
        base,
        json={
            "payer": "Asha",
            "amount": "10.00",
            "description": "x",
            "participants": ["Rhea"],
        },
    ).status_code == 400
    assert client.post(
        base,
        json={
            "payer": "Asha",
            "amount": "10.00",
            "description": "x",
            "participants": ["Asha", "Asha"],
        },
    ).status_code == 400
    assert client.post(
        base,
        json={"payer": "Asha", "amount": "10.00", "description": 1},
    ).status_code == 400
