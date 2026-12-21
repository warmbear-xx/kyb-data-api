"""Endpoint tests: happy path, validation, pagination, errors, batch."""
from __future__ import annotations


def test_health_no_auth(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_search_requires_api_key(client):
    resp = client.get("/v1/companies", params={"q": "TEST"})
    assert resp.status_code == 401
    assert resp.json()["code"] == "UNAUTHORIZED"
    assert "request_id" in resp.json()


def test_search_returns_confidence(client, auth_headers):
    resp = client.get(
        "/v1/companies", params={"q": "TEST-001"}, headers=auth_headers
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    assert body["items"][0]["registration_number"] == "TEST-001"
    assert 0.0 <= body["items"][0]["match_confidence"] <= 1.0


def test_search_pagination(client, auth_headers):
    resp = client.get(
        "/v1/companies",
        params={"q": "测试", "page": 1, "page_size": 5},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["page"] == 1 and body["page_size"] == 5


def test_detail_includes_provenance(client, auth_headers):
    search = client.get(
        "/v1/companies", params={"q": "TEST-001"}, headers=auth_headers
    ).json()
    company_id = search["items"][0]["id"]

    resp = client.get(f"/v1/companies/{company_id}", headers=auth_headers)
    assert resp.status_code == 200
    detail = resp.json()
    assert detail["name"] == "深圳测试科技有限公司"
    assert len(detail["sources"]) == 2
    assert all("confidence" in s and "fetched_at" in s for s in detail["sources"])


def test_detail_not_found(client, auth_headers):
    resp = client.get("/v1/companies/999999", headers=auth_headers)
    assert resp.status_code == 404
    assert resp.json()["code"] == "NOT_FOUND"


def test_validation_error_shape(client, auth_headers):
    resp = client.get(
        "/v1/companies", params={"q": "测试", "page": 0}, headers=auth_headers
    )
    assert resp.status_code == 422
    body = resp.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert any(d["field"] == "page" for d in body["details"])


def test_batch_enrich_partial_match(client, auth_headers):
    resp = client.post(
        "/v1/companies/enrich",
        json={"identifiers": ["TEST-001", "NOT-EXIST"], "include_sources": False},
        headers=auth_headers,
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["requested"] == 2
    assert body["matched"] == 1
    assert body["results"][0]["found"] is True
    assert body["results"][1]["found"] is False


def test_batch_enrich_rejects_empty(client, auth_headers):
    resp = client.post(
        "/v1/companies/enrich", json={"identifiers": ["  ", ""]}, headers=auth_headers
    )
    assert resp.status_code == 422


def test_openapi_docs_available(client):
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    spec = resp.json()
    assert "/v1/companies" in spec["paths"]
    assert "/v1/companies/enrich" in spec["paths"]
