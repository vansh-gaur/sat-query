"""API tests — run against the app with the test client, offline mode
forced on so no network is needed. Live behaviour is covered by the
``live`` test in test_providers.py."""
import os

os.environ["SAT_QUERY_OFFLINE"] = "true"

from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert "sentinel-2" in r.json()["datasets"]


def test_list_datasets():
    r = client.get("/api/datasets")
    assert r.status_code == 200
    keys = {d["key"] for d in r.json()}
    assert {"sentinel-2", "sentinel-1", "landsat-8-9", "modis-terra", "insat-3d"} <= keys
    # Every dataset says what auth it needs — no hidden keys.
    assert all(d["auth_required"] for d in r.json())


def test_unknown_dataset_404():
    assert client.get("/api/datasets/nope").status_code == 404


def test_post_query_offline_returns_sample():
    r = client.post("/api/query", json={
        "dataset": "sentinel-2",
        "start_date": "2026-01-01",
        "end_date": "2026-01-31",
        "bbox": {"west": 76.6, "south": 30.6, "east": 76.85, "north": 30.8},
        "max_cloud_cover": 20,
        "limit": 10,
    })
    assert r.status_code == 200
    body = r.json()
    assert body["source"] == "sample"
    assert body["count"] >= 1
    assert all(g["source"] == "sample" for g in body["results"])


def test_post_query_text_query_parses():
    r = client.post("/api/query", json={
        "dataset": "modis-terra",
        "start_date": "2026-01-01",
        "end_date": "2026-01-31",
        "bbox": {"west": 76.6, "south": 30.6, "east": 76.85, "north": 30.8},
        "text_query": "sentinel-2 mohali 2026-01-01..2026-01-10 cloud<20",
    })
    assert r.status_code == 200
    assert r.json()["dataset"] == "sentinel-2"


def test_bad_bbox_returns_422_not_500():
    r = client.post("/api/query", json={
        "dataset": "sentinel-2",
        "start_date": "2026-01-01",
        "end_date": "2026-01-31",
        "bbox": {"west": 77.0, "south": 30.6, "east": 76.0, "north": 30.8},
    })
    assert r.status_code == 422


def test_reversed_dates_return_422():
    r = client.post("/api/query", json={
        "dataset": "sentinel-2",
        "start_date": "2026-02-01",
        "end_date": "2026-01-01",
        "bbox": {"west": 76.6, "south": 30.6, "east": 76.85, "north": 30.8},
    })
    assert r.status_code == 422


def test_get_query_endpoint():
    r = client.get(
        "/api/query?dataset=modis-terra&start_date=2026-01-01"
        "&end_date=2026-01-10&west=76&south=30.5&east=77&north=31"
    )
    assert r.status_code == 200
    assert r.json()["dataset"] == "modis-terra"


def test_frontend_serves_index():
    r = client.get("/")
    assert r.status_code == 200
    assert "SAT Query" in r.text


def test_unknown_provider_returns_422():
    r = client.post("/api/query", json={
        "dataset": "sentinel-2",
        "start_date": "2026-01-01",
        "end_date": "2026-01-31",
        "bbox": {"west": 76.6, "south": 30.6, "east": 76.85, "north": 30.8},
        "provider": "no-such-provider",
    })
    assert r.status_code == 422


def test_provider_sample_forces_labelled_sample():
    r = client.post("/api/query", json={
        "dataset": "sentinel-2",
        "start_date": "2026-01-01",
        "end_date": "2026-01-31",
        "bbox": {"west": 76.6, "south": 30.6, "east": 76.85, "north": 30.8},
        "provider": "sample",
    })
    assert r.status_code == 200
    body = r.json()
    assert body["source"] == "sample"
    assert body["provider_used"] == "sample"
    assert "SAMPLE" in (body["warning"] or "")


def test_bad_text_query_never_500s():
    # Invalid date, reversed dates, bad bbox and out-of-range limit
    # in a text query must be reported, not crash the request.
    for text in [
        "sentinel-2 mohali 2026-13-45",
        "sentinel-2 mohali 2026-02-01..2026-01-01",
        "sentinel-2 bbox=77.0,30.6,76.0,30.8 2026-01-05",
        "sentinel-2 mohali 2026-01-01..2026-01-31 limit=999",
        "sentinel-2 mohali 2026-01-01..2026-01-31 cloud<200",
    ]:
        r = client.post("/api/query", json={
            "dataset": "sentinel-2",
            "start_date": "2026-01-01",
            "end_date": "2026-01-31",
            "bbox": {"west": 76.6, "south": 30.6, "east": 76.85, "north": 30.8},
            "text_query": text,
        })
        assert r.status_code == 200, text
        assert r.json()["warning"], text  # the bad token is reported


def test_repeated_query_marks_second_response_cached():
    body = {
        "dataset": "modis-terra",
        "start_date": "2026-01-02",
        "end_date": "2026-01-09",
        "bbox": {"west": 75.5, "south": 30.0, "east": 76.0, "north": 30.5},
    }
    first = client.post("/api/query", json=body).json()
    second = client.post("/api/query", json=body).json()
    assert first["cached"] is False
    assert second["cached"] is True
    assert first["results"] == second["results"]
