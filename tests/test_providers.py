"""Tests for provider normalisers and the sample fallback.

Normaliser tests use recorded response shapes (no network). The live
CMR test is marked live and skipped by default — run it explicitly
with ``pytest -m live`` when you have network, e.g. before a demo.
"""
import httpx
import pytest

from backend.models import QueryRequest
from backend.providers import (
    normalise_cmr_entry,
    normalise_copernicus_product,
    search_with_fallback,
)
from backend.query import PLACES

CMR_ENTRY = {
    "id": "C1234567890-LPDAAC_ECS",
    "producer_granule_id": "MOD09GA.A2026001.h24v05.061.2026005215812",
    "title": "MOD09GA.A2026001.h24v05.061.2026005215812",
    "time_start": "2026-01-01T00:00:00.000Z",
    "time_end": "2026-01-01T23:59:59.000Z",
    "cloud_cover": "12.5",
    "data_size": "48.2",
    "links": [
        {"rel": "http://esipfed.org/ns/fedsearch/1.1/data#", "href": "https://example.invalid/data.hdf"},
        {"rel": "http://esipfed.org/ns/fedsearch/1.1/browse#", "href": "https://example.invalid/browse.jpg"},
    ],
}

COPERNICUS_PRODUCT = {
    "Id": "abc-123",
    "Name": "S2B_MSIL2A_20260105T050701_N0511_R019_T43SFR_20260105T080000",
    "ContentDate": {"Start": "2026-01-05T05:07:01.000Z", "End": "2026-01-05T05:07:01.000Z"},
    "ContentLength": 620_000_000,
    "Attributes": [
        {"Name": "cloudCover", "Value": 8.5},
        {"Name": "productType", "Value": "S2MSI2A"},
    ],
    "GeoFootprint": {"type": "Polygon", "coordinates": [[[76.0, 30.5]]]},
}


def test_normalise_cmr_entry():
    g = normalise_cmr_entry(CMR_ENTRY, "modis-terra")
    assert g.source == "live" and g.provider == "nasa-cmr"
    assert g.cloud_cover == 12.5
    assert g.size_mb == 48.2
    assert g.download_url == "https://example.invalid/data.hdf"
    assert g.browse_url == "https://example.invalid/browse.jpg"
    assert g.acquisition_start.startswith("2026-01-01")


def test_normalise_cmr_entry_tolerates_missing_fields():
    g = normalise_cmr_entry({"title": "x"}, "modis-terra")
    assert g.cloud_cover is None and g.download_url is None


def test_normalise_copernicus_product():
    g = normalise_copernicus_product(COPERNICUS_PRODUCT, "sentinel-2")
    assert g.source == "live" and g.provider == "copernicus"
    assert g.cloud_cover == 8.5
    assert g.size_mb == 620.0
    assert g.download_url.endswith("/Products(abc-123)/$value")


def test_offline_fallback_is_labelled_sample():
    from datetime import date

    q = QueryRequest(
        dataset="sentinel-2",
        start_date=date(2026, 1, 1), end_date=date(2026, 1, 31),
        bbox=PLACES["mohali"], max_cloud_cover=10,
    )
    granules, provider, source, warning, _ = search_with_fallback(q, offline=True)
    assert source == "sample" and provider == "sample"
    assert all(g.source == "sample" for g in granules)
    assert "SAMPLE" in warning
    # Cloud filter applies to sample data too: the 22% scene is out.
    assert all((g.cloud_cover or 0) <= 10 for g in granules)


def test_live_failure_falls_back_to_sample_not_an_exception(monkeypatch):
    from datetime import date

    import backend.providers as providers

    q = QueryRequest(
        dataset="sentinel-2",
        start_date=date(2026, 1, 1), end_date=date(2026, 1, 31),
        bbox=PLACES["mohali"],
    )
    # Simulate a provider outage at the dispatcher level: any live
    # failure must become labelled sample data, never an exception.
    def _failing(*args, **kwargs):
        raise providers.ProviderError("simulated provider outage")

    monkeypatch.setattr(providers, "search_live", _failing)
    granules, provider, source, warning, _ = search_with_fallback(q, offline=False)
    assert source == "sample"
    assert warning and "SAMPLE" in warning


def test_forced_provider_mismatch_falls_back_to_labelled_sample(monkeypatch):
    """provider=cmr for a Copernicus dataset must not pretend to be live."""
    from datetime import date

    import backend.providers as providers

    q = QueryRequest(
        dataset="sentinel-2",
        start_date=date(2026, 1, 1), end_date=date(2026, 1, 31),
        bbox=PLACES["mohali"], provider="cmr",
    )
    called = {"live": False}

    def _live(*args, **kwargs):
        called["live"] = True
        raise AssertionError("live search must not run on a mismatch")

    monkeypatch.setattr(providers, "search_live", _live)
    granules, provider, source, warning, _ = search_with_fallback(q, offline=False)
    assert source == "sample" and provider == "sample"
    assert "cmr" in (warning or "")


def test_provider_sample_never_calls_live(monkeypatch):
    from datetime import date

    import backend.providers as providers

    q = QueryRequest(
        dataset="modis-terra",
        start_date=date(2026, 1, 1), end_date=date(2026, 1, 5),
        bbox=PLACES["mohali"], provider="sample",
    )

    def _live(*args, **kwargs):
        raise AssertionError("live search must not run for provider=sample")

    monkeypatch.setattr(providers, "search_live", _live)
    granules, provider, source, warning, _ = search_with_fallback(q, offline=False)
    assert source == "sample"
    assert "SAMPLE" in (warning or "")


def test_copernicus_detail_url_centres_on_queried_bbox():
    from datetime import date

    from backend.query import PLACES as _PLACES

    product = dict(COPERNICUS_PRODUCT)
    q = QueryRequest(
        dataset="sentinel-2",
        start_date=date(2026, 1, 1), end_date=date(2026, 1, 31),
        bbox=_PLACES["delhi"],
    )
    # search path centres the link on the bbox; the normaliser takes
    # the centre explicitly too.
    g = normalise_copernicus_product(product, "sentinel-2", lat=28.65, lng=77.1)
    assert "lat=28.65" in (g.detail_url or "")
    assert "lng=77.10" in (g.detail_url or "")


@pytest.mark.live
def test_live_cmr_modis_returns_granules():
    """Live check — skipped in normal runs. Run: pytest -m live -s"""
    from datetime import date

    q = QueryRequest(
        dataset="modis-terra",
        start_date=date(2026, 1, 1), end_date=date(2026, 1, 5),
        bbox=PLACES["mohali"], limit=2,
    )
    granules, provider, source, _, _ = search_with_fallback(q, offline=False)
    assert source == "live", "expected live CMR data; check network"
    assert provider == "nasa-cmr"
    assert len(granules) >= 1


@pytest.mark.live
def test_live_copernicus_sentinel2_returns_products():
    """Live check — skipped in normal runs. Run: pytest -m live -s"""
    from datetime import date

    q = QueryRequest(
        dataset="sentinel-2",
        start_date=date(2026, 1, 1), end_date=date(2026, 1, 31),
        bbox=PLACES["mohali"], max_cloud_cover=20, limit=5,
    )
    granules, provider, source, _, _ = search_with_fallback(q, offline=False)
    assert source == "live", "expected live Copernicus data; check network"
    assert provider == "copernicus"
    assert len(granules) >= 1
    assert all(g.cloud_cover is None or g.cloud_cover <= 20 for g in granules)
