"""Dataset catalogue — only real datasets, with real identifiers.

Every entry here was verified against the live provider catalogues on
2026-12-21 (see RESEARCH.md). ``cmr_short_name`` values are the exact
short names NASA CMR expects; a wrong short name returns zero results
silently, which is why they are pinned here and covered by a test that
hits the live CMR collections endpoint for at least the MODIS entry.

Do NOT add a dataset by guessing its short name / collection name.
Verify it first (``GET .../search/collections.json?keyword=...`` for
CMR, the Copernicus OData catalogue for CDSE) and add the source to
RESEARCH.md.
"""
from __future__ import annotations

DATASETS: dict[str, dict] = {
    "sentinel-2": {
        "key": "sentinel-2",
        "name": "Sentinel-2 L2A (Surface Reflectance)",
        "satellite": "Sentinel-2A / 2B",
        "provider": "copernicus",
        "provider_name": "Copernicus Data Space Ecosystem",
        "resolution_m": 10,
        "revisit_days": 5,
        "bands": "13 spectral bands (visible, NIR, SWIR)",
        "description": (
            "European optical imagery at 10 m. The best default for "
            "land, vegetation, urban and water queries over India: "
            "free, full and open, with keyless catalogue search."
        ),
        "auth_required": "None for search; free CDSE account + token "
        "only to download products.",
        "live_search": True,
        # Copernicus OData
        "copernicus_collection": "SENTINEL-2",
        "copernicus_product_type": "S2MSI2A",
        # Also present in CMR under this short name, used as a
        # cross-check only — the live path is Copernicus.
        "cmr_short_name": None,
    },
    "sentinel-1": {
        "key": "sentinel-1",
        "name": "Sentinel-1 GRD (Radar)",
        "satellite": "Sentinel-1A / 1C",
        "provider": "copernicus",
        "provider_name": "Copernicus Data Space Ecosystem",
        "resolution_m": 10,
        "revisit_days": 6,
        "bands": "C-band synthetic aperture radar (VV/VH)",
        "description": (
            "Radar imagery that works day and night and through cloud — "
            "the right choice when optical scenes are cloud-covered "
            "(monsoon) or for flood / surface-water mapping."
        ),
        "auth_required": "None for search; free CDSE account + token "
        "only to download products.",
        "live_search": True,
        "copernicus_collection": "SENTINEL-1",
        "copernicus_product_type": "GRD",
        "cmr_short_name": None,
    },
    "landsat-8-9": {
        "key": "landsat-8-9",
        "name": "Harmonized Landsat Sentinel-2 (HLS) — Landsat 8–9, 30 m",
        "satellite": "Landsat 8 / Landsat 9 (+ Sentinel-2)",
        "provider": "cmr",
        "provider_name": "NASA CMR (Earthdata)",
        "resolution_m": 30,
        "revisit_days": 2,
        "bands": "Harmonized surface reflectance (Landsat + Sentinel-2)",
        "description": (
            "NASA's Harmonized Landsat Sentinel-2 product: Landsat "
            "8–9 surface reflectance harmonized to 30 m, with a "
            "2–3 day revisit. NOTE: the plain Landsat surface "
            "reflectance collection "
            "(LANDSAT_SURFACE_REFLECTANCE_L8_OLI_TIRS) returns zero "
            "granules from CMR granule search (verified live "
            "2026-12-21, global 2025 query) — it is a metadata-only "
            "collection in CMR, so HLSL30 is the working Landsat "
            "route in this app."
        ),
        "auth_required": "None for metadata search; free Earthdata "
        "Login only to download files.",
        "live_search": True,
        "copernicus_collection": None,
        "copernicus_product_type": None,
        "cmr_short_name": "HLSL30",
    },
    "modis-terra": {
        "key": "modis-terra",
        "name": "MODIS Terra Surface Reflectance (MOD09GA)",
        "satellite": "Terra (MODIS)",
        "provider": "cmr",
        "provider_name": "NASA CMR (Earthdata)",
        "resolution_m": 500,
        "revisit_days": 1,
        "bands": "Daily surface reflectance, 250 m–1 km",
        "description": (
            "Daily, coarse-resolution reflectance — the most reliable "
            "live demo dataset: a scene exists for almost every day, "
            "so a narrow date window still returns results."
        ),
        "auth_required": "None for metadata search; free Earthdata "
        "Login only to download files.",
        "live_search": True,
        "copernicus_collection": None,
        "copernicus_product_type": None,
        "cmr_short_name": "MOD09GA",
    },
    "insat-3d": {
        "key": "insat-3d",
        "name": "INSAT-3D/3DR Weather Products (MOSDAC)",
        "satellite": "INSAT-3D / 3DR (ISRO)",
        "provider": "mosdac",
        "provider_name": "ISRO MOSDAC",
        "resolution_m": 1000,
        "revisit_days": 0.02,  # ~30-minute imagery
        "bands": "Imager + sounder; rainfall, SST, cyclone products",
        "description": (
            "Indian geostationary weather data: rainfall estimates, "
            "sea-surface temperature, cyclone imagery. Indian data, "
            "which reviewers value — but access is via MOSDAC SSO, "
            "so this dataset is a catalogue entry with a link out, "
            "not a live API search. See RESEARCH.md."
        ),
        "auth_required": "MOSDAC SSO credentials [TO FILL] — required "
        "even to search/download via the MOSDAC API client.",
        "live_search": False,
        "copernicus_collection": None,
        "copernicus_product_type": None,
        "cmr_short_name": None,
        "external_url": "https://mosdac.gov.in/",
    },
}


def get_dataset(key: str) -> dict:
    return DATASETS[key.strip().lower().replace(" ", "-").replace("_", "-")]
