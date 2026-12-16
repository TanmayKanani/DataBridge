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
    assert len(book.sheetnames) == 10 and book["Exceptions"].max_row == 151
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


def test_changed_candidate(client):
    client.post("/api/run")
    assert decision(client, 2, "Approve") == 200
    (store.ROOT / "run-2.csv").write_bytes(b"changed")
    assert decision(client, 2, "Publish", "Release manager") == 422


def test_uploaded_workbook_and_ledger(client):
    from openpyxl import Workbook

    b = Workbook()
    b.active.append("order_id sku quantity price discount revenue".split())
    b.active.append(["X", "A", 100, 10, "=IF(C2>=100,10,0)", "=C2*D2-E2"])
    file = BytesIO()
    b.save(file)
    assert client.post(
        "/api/upload", files={"files": ("Custom.xlsx", file.getvalue())}
    ).is_success
    source = client.get("/api").json()["files"]["Custom.xlsx"]
    source.update(actor="Data steward", meta=dict.fromkeys(source["meta"], "sample"))
    assert client.post("/api/catalog", json=source).is_success
    url = "/api/run?name=Custom.xlsx"
    assert client.post(url).status_code == 422
    ledger = b"order_id,quantity,discount,revenue\nX,100,10,990\n"
    assert client.post(url, files={"ledger": ("ref.csv", ledger)}).is_success
    assert client.get("/api").json()["runs"][0]["passed"]


def test_review_workbook(client):
    assert client.post("/api/repeat?id=1").is_success
    book = load_workbook(BytesIO(client.get("/api/report").content))
    overview = book.worksheets[0]
    assert overview.title == "Overview"
    assert [overview[f"{col}6"].value for col in "EFGHI"] == [
        "12 / 12",
        0,
        5000000,
        5000000,
        0,
    ]
    assert overview["I7"].value == -150000
    assert overview["B11"].hyperlink.location == "Checks!A1"
    assert book["Exceptions"]["F2"].value == 9000
    assert book["Exceptions"]["I2"].value == 8000
    assert all(c.data_type != "f" for sheet in book for row in sheet for c in row)
