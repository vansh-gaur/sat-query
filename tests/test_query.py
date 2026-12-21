"""Tests for the query parser and filter logic — no network needed."""
from datetime import date

import pytest

from backend.models import BoundingBox, QueryRequest
from backend.query import PLACES, filter_granules, parse_text_query


def base_query(**overrides):
    data = {
        "dataset": "sentinel-2",
        "start_date": date(2026, 1, 1),
        "end_date": date(2026, 1, 31),
        "bbox": PLACES["mohali"],
    }
    data.update(overrides)
    return QueryRequest(**data)


def test_parse_dataset_place_dates_cloud():
    q, unparsed = parse_text_query(
        "sentinel-2 mohali 2026-01-01..2026-01-31 cloud<20"
    )
    assert q.dataset == "sentinel-2"
    assert q.start_date == date(2026, 1, 1)
    assert q.end_date == date(2026, 1, 31)
    assert q.max_cloud_cover == 20
    assert q.bbox.west == PLACES["mohali"].west
    assert unparsed == []


def test_parse_aliases_and_to_syntax():
    q, _ = parse_text_query("landsat delhi 2025-12-01 to 2025-12-31 cloud < 10")
    assert q.dataset == "landsat-8-9"
    assert q.bbox.west == PLACES["delhi"].west
    assert q.max_cloud_cover == 10


def test_parse_single_date_and_bbox_and_limit():
    q, _ = parse_text_query("modis bbox=76.0,30.5,77.0,31.0 2026-01-05 limit=5")
    assert q.dataset == "modis-terra"
    assert q.start_date == q.end_date == date(2026, 1, 5)
    assert q.bbox.as_list() == [76.0, 30.5, 77.0, 31.0]
    assert q.limit == 5


def test_parse_unknown_tokens_are_reported_not_dropped():
    _, unparsed = parse_text_query("sentinel-2 mohali frobnicate 2026-01-01..2026-01-02")
    assert "frobnicate" in unparsed


def test_parse_invalid_date_is_reported_not_a_crash():
    q, unparsed = parse_text_query("sentinel-2 mohali 2026-13-45")
    assert "2026-13-45" in unparsed
    # Base dates survive: the request still works.
    assert q.start_date <= q.end_date


def test_parse_reversed_dates_fall_back_to_base():
    q, unparsed = parse_text_query(
        "sentinel-2 mohali 2026-02-01..2026-01-01", base=base_query()
    )
    assert q.start_date == date(2026, 1, 1)
    assert q.end_date == date(2026, 1, 31)
    assert unparsed  # the bad dates are reported


def test_parse_invalid_bbox_and_limit_are_reported():
    q, unparsed = parse_text_query(
        "sentinel-2 bbox=77.0,30.6,76.0,30.8 2026-01-05 limit=999"
    )
    assert q.bbox.as_list() == [76.6, 30.6, 76.85, 30.8]  # base box kept
    assert q.limit == 10  # base limit kept
    assert unparsed


def test_parse_cloud_over_100_is_reported():
    q, unparsed = parse_text_query("sentinel-2 mohali 2026-01-01 cloud<200")
    assert q.max_cloud_cover is None
    assert unparsed


def test_invalid_bbox_is_rejected():
    with pytest.raises(ValueError):
        BoundingBox(west=77.0, south=30.0, east=76.0, north=31.0)


def test_reversed_dates_are_rejected():
    with pytest.raises(ValueError):
        base_query(start_date=date(2026, 2, 1), end_date=date(2026, 1, 1))


def test_date_range_over_a_year_is_rejected():
    with pytest.raises(ValueError):
        base_query(start_date=date(2025, 1, 1), end_date=date(2026, 6, 1))


def test_unknown_dataset_is_rejected():
    with pytest.raises(ValueError):
        base_query(dataset="no-such-satellite")


def test_filter_granules_cloud_and_dates():
    granules = [
        {"cloud_cover": 5.0, "acquisition_start": "2026-01-05T00:00:00Z"},
        {"cloud_cover": 50.0, "acquisition_start": "2026-01-06T00:00:00Z"},
        {"cloud_cover": None, "acquisition_start": "2026-01-07T00:00:00Z"},
        {"cloud_cover": 5.0, "acquisition_start": "2025-12-01T00:00:00Z"},
    ]
    out = filter_granules(
        granules, max_cloud_cover=20,
        start=date(2026, 1, 1), end=date(2026, 1, 31),
    )
    # Cloudy scene and out-of-range scene are dropped; a scene with
    # unknown cloud cover is kept (absence of data is not a failure).
    assert len(out) == 2
    assert out[0]["acquisition_start"].startswith("2026-01-05")
    assert out[1]["acquisition_start"].startswith("2026-01-07")


def test_filter_does_not_mutate_input():
    granules = [{"cloud_cover": 99.0, "acquisition_start": "2026-01-05T00:00:00Z"}]
    filter_granules(granules, max_cloud_cover=10)
    assert granules[0]["cloud_cover"] == 99.0
