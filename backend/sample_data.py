"""Sample data — ONLY for offline/demo fallback, clearly labelled.

These granules are *not* real satellite scenes. They are hand-written
records in the same shape as a real provider response, so the UI, the
query parser and the tests can run with no network at all. Every
record carries ``source="sample"`` and the API marks the whole
response ``source="sample"`` with a warning. Never present sample
results as real data — to a reviewer, to a user, or in a screenshot.

Why sample data exists: a live demo must not die because the
venue Wi-Fi does. The app tries the live provider first, and only
uses these records when the live call fails or when
``SAT_QUERY_OFFLINE=true``.
"""
from __future__ import annotations

SAMPLE_GRANULES: dict[str, list[dict]] = {
    "sentinel-2": [
        {
            "id": "SAMPLE-S2-MOHALI-20260105",
            "title": "SAMPLE — Sentinel-2 L2A tile over Mohali (sample data)",
            "dataset": "sentinel-2",
            "provider": "sample",
            "source": "sample",
            "acquisition_start": "2026-01-05T05:30:00Z",
            "acquisition_end": "2026-01-05T05:30:00Z",
            "cloud_cover": 8.5,
            "size_mb": 620.0,
            "download_url": None,
            "browse_url": None,
            "detail_url": None,
        },
        {
            "id": "SAMPLE-S2-MOHALI-20260110",
            "title": "SAMPLE — Sentinel-2 L2A tile over Mohali (sample data)",
            "dataset": "sentinel-2",
            "provider": "sample",
            "source": "sample",
            "acquisition_start": "2026-01-10T05:30:00Z",
            "acquisition_end": "2026-01-10T05:30:00Z",
            "cloud_cover": 22.0,
            "size_mb": 640.0,
            "download_url": None,
            "browse_url": None,
            "detail_url": None,
        },
    ],
    "modis-terra": [
        {
            "id": "SAMPLE-MOD09GA-20260101",
            "title": "SAMPLE — MODIS Terra MOD09GA granule (sample data)",
            "dataset": "modis-terra",
            "provider": "sample",
            "source": "sample",
            "acquisition_start": "2026-01-01T00:00:00Z",
            "acquisition_end": "2026-01-01T23:59:59Z",
            "cloud_cover": 12.0,
            "size_mb": 48.0,
            "download_url": None,
            "browse_url": None,
            "detail_url": None,
        },
    ],
    "landsat-8-9": [
        {
            "id": "SAMPLE-LANDSAT-20260103",
            "title": "SAMPLE — Landsat 8–9 surface reflectance scene (sample data)",
            "dataset": "landsat-8-9",
            "provider": "sample",
            "source": "sample",
            "acquisition_start": "2026-01-03T05:00:00Z",
            "acquisition_end": "2026-01-03T05:00:00Z",
            "cloud_cover": 5.0,
            "size_mb": 980.0,
            "download_url": None,
            "browse_url": None,
            "detail_url": None,
        },
    ],
    "sentinel-1": [
        {
            "id": "SAMPLE-S1-20260106",
            "title": "SAMPLE — Sentinel-1 GRD radar scene (sample data)",
            "dataset": "sentinel-1",
            "provider": "sample",
            "source": "sample",
            "acquisition_start": "2026-01-06T00:00:00Z",
            "acquisition_end": "2026-01-06T00:00:00Z",
            "cloud_cover": None,
            "size_mb": 1200.0,
            "download_url": None,
            "browse_url": None,
            "detail_url": None,
        },
    ],
    "insat-3d": [],
}


def sample_for(dataset: str) -> list[dict]:
    """Return a copy of the sample granules for a dataset."""
    return [dict(g) for g in SAMPLE_GRANULES.get(dataset, [])]
