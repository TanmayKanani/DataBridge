from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook

from bridge import store
from bridge.api import DEMO, app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "ROOT", tmp_path)
    for key in ("DATABASE_URL", "REVIEW_KEY", "PUBLISH_KEY"):
        monkeypatch.delenv(key, raising=False)
    with TestClient(app) as c:
        yield c


def decision(c, id, action, actor="Owner", key=""):
    return c.post(
        "/api/decision",
        params=dict(id=id, actor=actor, action=action),
        headers={"X-Role-Key": key},
    ).status_code


def test_full_release(client):
    c = client
    first = c.get("/api").json()["runs"][0]
    assert len(first["exceptions"]) == 150 and first["variance"] == "-150000.00"
    assert decision(c, 1, "Approve") == 422
    assert c.get("/api/live").status_code == 404
    for i in (2, 3):
        assert c.post("/api/repeat?id=1").is_success
        run = c.get("/api").json()["runs"][0]
        assert run["passed"] and not run["exceptions"]
        assert decision(c, i, "Publish", "Publisher") == 422
        assert decision(c, i, "Approve") == 200
        assert decision(c, i, "Publish") == 422
        assert decision(c, i, "Publish", "Publisher") == 200
        assert len(c.get("/api/live").text.splitlines()) == 881
    assert decision(c, 3, "Rollback", "Publisher") == 200
    assert c.get("/api").json()["live"][DEMO] == [2]
    assert decision(c, 2, "Rollback", "Publisher") == 422
    book = load_workbook(BytesIO(c.get("/api/report").content))
    assert len(book.sheetnames) == 9 and book["Exceptions"].max_row == 151
    assert book["Logic"]["D2"].data_type == "s"


def test_stale_approval(client):
    client.post("/api/run")
    parent = client.get("/api").json()["files"]["Product_Master.xlsx"]
    parent["actor"] = "Steward"
    parent["meta"]["refresh"] = "Monthly"
    assert client.post("/api/catalog", json=parent).is_success
    assert decision(client, 2, "Approve") == 422


def test_roles_and_rejection(client, monkeypatch):
    monkeypatch.setenv("REVIEW_KEY", "test-review")
    monkeypatch.setenv("PUBLISH_KEY", "test-release")
    client.post("/api/run")
    assert decision(client, 2, "Reject", key="test-release") == 403
    assert decision(client, 2, "Reject", key="test-review") == 200
    assert decision(client, 2, "Publish", "Publisher", "test-release") == 422


def test_batch_dedup(client):
    files = [("files", ("A.csv", b"id\n1")), ("files", ("B.csv", b"sku\nb"))]
    for _ in range(2):
        assert client.post("/api/upload", files=files).is_success
    assert client.post("/api/upload", files={"files": ("A.csv", b"id\n2")}).is_success
    versions = client.get("/api").json()["versions"]
    assert len(versions["A.csv"]) == 2 and len(versions["B.csv"]) == 1
