"""Tests for the FastAPI REST API layer."""

import pytest
import pytest_asyncio

from fastapi.testclient import TestClient

from visipycalc.api.app import create_app


@pytest.fixture
def client():
    app = create_app()
    with TestClient(app) as c:
        yield c


@pytest.fixture
def sheet_id(client):
    resp = client.post("/api/sheets", json={"name": "Test"})
    assert resp.status_code == 201
    return resp.json()["id"]


# ─── Sheet lifecycle ──────────────────────────────────────────────────────────


def test_create_sheet(client):
    resp = client.post("/api/sheets", json={"name": "MySheet"})
    assert resp.status_code == 201
    data = resp.json()
    assert data["name"] == "MySheet"
    assert "id" in data


def test_list_sheets(client, sheet_id):
    resp = client.get("/api/sheets")
    assert resp.status_code == 200
    ids = [s["id"] for s in resp.json()]
    assert sheet_id in ids


def test_get_sheet(client, sheet_id):
    resp = client.get(f"/api/sheets/{sheet_id}")
    assert resp.status_code == 200
    assert resp.json()["id"] == sheet_id


def test_get_sheet_not_found(client):
    resp = client.get("/api/sheets/nonexistent-id")
    assert resp.status_code == 404


def test_delete_sheet(client):
    resp = client.post("/api/sheets", json={"name": "ToDelete"})
    sid = resp.json()["id"]
    resp = client.delete(f"/api/sheets/{sid}")
    assert resp.status_code == 204
    resp = client.get(f"/api/sheets/{sid}")
    assert resp.status_code == 404


# ─── Cell operations ──────────────────────────────────────────────────────────


def test_set_cell_number(client, sheet_id):
    resp = client.put(f"/api/sheets/{sheet_id}/cells/A1", json={"content": "42"})
    assert resp.status_code == 200
    data = resp.json()
    assert data["value"] == 42.0


def test_set_cell_label(client, sheet_id):
    resp = client.put(f"/api/sheets/{sheet_id}/cells/B1", json={"content": '"Hello'})
    assert resp.status_code == 200
    assert resp.json()["cell_type"] == "label"


def test_set_cell_formula(client, sheet_id):
    client.put(f"/api/sheets/{sheet_id}/cells/A1", json={"content": "3"})
    client.put(f"/api/sheets/{sheet_id}/cells/B1", json={"content": "7"})
    resp = client.put(f"/api/sheets/{sheet_id}/cells/C1", json={"content": "+A1+B1"})
    assert resp.status_code == 200
    assert resp.json()["value"] == 10.0


def test_get_cell(client, sheet_id):
    client.put(f"/api/sheets/{sheet_id}/cells/A1", json={"content": "99"})
    resp = client.get(f"/api/sheets/{sheet_id}/cells/A1")
    assert resp.status_code == 200
    assert resp.json()["value"] == 99.0


def test_delete_cell(client, sheet_id):
    client.put(f"/api/sheets/{sheet_id}/cells/A1", json={"content": "5"})
    resp = client.delete(f"/api/sheets/{sheet_id}/cells/A1")
    assert resp.status_code == 204
    resp = client.get(f"/api/sheets/{sheet_id}/cells/A1")
    assert resp.json()["cell_type"] == "empty"


# ─── Export endpoints ─────────────────────────────────────────────────────────


def test_export_vc(client, sheet_id):
    client.put(f"/api/sheets/{sheet_id}/cells/A1", json={"content": "1"})
    resp = client.get(f"/api/sheets/{sheet_id}/export/vc")
    assert resp.status_code == 200
    assert b">A1:1" in resp.content or b">A1:1.0" in resp.content


def test_export_dif(client, sheet_id):
    client.put(f"/api/sheets/{sheet_id}/cells/A1", json={"content": "1"})
    resp = client.get(f"/api/sheets/{sheet_id}/export/dif")
    assert resp.status_code == 200
    assert b"TABLE" in resp.content


def test_export_xlsx(client, sheet_id):
    client.put(f"/api/sheets/{sheet_id}/cells/A1", json={"content": "1"})
    resp = client.get(f"/api/sheets/{sheet_id}/export/xlsx")
    assert resp.status_code == 200
    # XLSX files start with PK (ZIP magic bytes)
    assert resp.content[:2] == b"PK"


def test_export_unknown_format(client, sheet_id):
    resp = client.get(f"/api/sheets/{sheet_id}/export/csv")
    assert resp.status_code == 400


# ─── Import endpoint ──────────────────────────────────────────────────────────


def test_import_vc(client, sheet_id):
    vc_content = b"/C,9\n>A1:55\n>B1:66\n"
    resp = client.post(
        f"/api/sheets/{sheet_id}/import",
        files={"file": ("test.vc", vc_content, "text/plain")},
    )
    assert resp.status_code == 200
    # Verify cell was imported
    resp = client.get(f"/api/sheets/{sheet_id}/cells/A1")
    assert resp.json()["value"] == 55.0


def test_import_dif(client, sheet_id):
    dif_content = (
        b"TABLE\n0,1\n\"\"\nVECTORS\n2,0\n\"\"\nTUPLES\n1,0\n\"\"\n"
        b"DATA\n0,0\n\"\"\n-1,0\nBOT\n0,7\nV\n0,8\nV\n-1,0\nEOD\n"
    )
    resp = client.post(
        f"/api/sheets/{sheet_id}/import",
        files={"file": ("data.dif", dif_content, "text/plain")},
    )
    assert resp.status_code == 200
    resp = client.get(f"/api/sheets/{sheet_id}/cells/A1")
    assert resp.json()["value"] == 7.0


def test_import_unsupported_format(client, sheet_id):
    resp = client.post(
        f"/api/sheets/{sheet_id}/import",
        files={"file": ("data.csv", b"a,b\n1,2", "text/plain")},
    )
    assert resp.status_code == 400
