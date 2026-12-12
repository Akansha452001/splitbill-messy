import os

from fastapi.testclient import TestClient

from app.main import create_app


def _client(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    return TestClient(create_app())


def test_creates_a_group(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    response = client.post(
        "/groups",
        json={"name": "Friday dinner", "participants": ["Dev", "Rhea", "Asha"]},
    )
    assert response.status_code == 201
    assert response.json()["name"] == "Friday dinner"


def test_reads_a_group(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    created = client.post(
        "/groups",
        json={"name": "Trip", "participants": ["Asha", "Dev"]},
    )
    group_id = created.json()["id"]
    response = client.get(f"/groups/{group_id}")
    assert response.status_code == 200
    assert response.json()["participants"] == ["Asha", "Dev"]


def test_missing_group_is_404(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    assert client.get("/groups/999").status_code == 404


def test_blank_group_name_is_400(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    response = client.post(
        "/groups",
        json={"name": "  ", "participants": ["Asha"]},
    )
    assert response.status_code == 400


def test_blank_participant_is_400(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    response = client.post(
        "/groups",
        json={"name": "Trip", "participants": ["Asha", ""]},
    )
    assert response.status_code == 400


def test_stores_apostrophe_names(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    response = client.post(
        "/groups",
        json={"name": "Trip", "participants": ["O'Brien", "Asha"]},
    )
    assert response.status_code == 201
    assert response.json()["participants"] == ["O'Brien", "Asha"]


def test_group_validation_edges(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    assert client.post("/groups", json=["nope"]).status_code in (400, 422)
    assert client.post(
        "/groups",
        json={"name": "Trip", "participants": []},
    ).status_code == 400
