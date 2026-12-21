"""Live providers — real APIs only, with a labelled sample fallback.

Provider 1 — NASA CMR (default, keyless)
    Base: https://cmr.earthdata.nasa.gov/search
    GET /granules.json?short_name=...&temporal=...&bounding_box=...
        &page_size=...&sort_key=-start_date
    Metadata search needs no key and no account. Downloading the
    files themselves needs a free Earthdata Login ([TO FILL] token).
    Verified live 2026-12-21: MOD09GA granules returned for a
    Punjab bounding box; Landsat short name
    LANDSAT_SURFACE_REFLECTANCE_L8_OLI_TIRS verified in the
    collections catalogue. Rate limits are not documented by NASA;
    we send a Client-Id header, keep page_size small, and honour
    HTTP 429 (httpx raises, caller falls back to sample data).

Provider 2 — Copernicus Data Space Ecosystem (Sentinel-1 / -2)
    Base: https://catalogue.dataspace.copernicus.eu/odata/v1
    GET /Products?$filter=Collection/Name eq 'SENTINEL-2' and
        ContentDate/Start gt ... and ContentDate/Start lt ...
        and OData.CSC.Intersects(area=geography'SRID=4326;POLYGON((...))')
        &$orderby=ContentDate/Start desc&$top=...
    Catalogue search is keyless; download needs a free CDSE account
    and a 10-minute token ([TO FILL] credentials). Cloud cover is
    filtered client-side (see filter_granules) because the OData
    cloud-cover attribute filter is fragile across product types.
    Verified live 2026-12-21: OData returned products for
    SENTINEL-2. Quotas (CDSE docs): ~60 req/min unauthenticated
    for STAC; OData search is keyless — stay well under that.

Providers NOT implemented live (catalogue entries only):
    * ISRO MOSDAC / Bhuvan / Bhoonidhi — real and free, but access
      needs MOSDAC SSO credentials and the Bhoonidhi API is beta;
      there is no keyless machine-to-machine search we could rely
      on in a short demo window. See RESEARCH.md.
    * USGS EarthExplorer M2M — real, but needs a free ERS account
      PLUS a separate M2M access grant (reviewed in 24–48 h) and an
      application token. Documented in .env.example.

If a live call fails for any reason (no network, 429, 5xx, timeout)
the caller falls back to clearly-labelled sample data — the demo
never dies, and the response always says which source it used.
"""
from __future__ import annotations

import logging
import os
from typing import Optional

import httpx

from .catalog import DATASETS, get_dataset
from .models import Granule, QueryRequest
from .query import filter_granules
from .sample_data import sample_for

log = logging.getLogger("sat-query.providers")

CMR_BASE = "https://cmr.earthdata.nasa.gov/search"
CDSE_BASE = "https://catalogue.dataspace.copernicus.eu/odata/v1"
CLIENT_ID = "sat-query"


class ProviderError(Exception):
    """A live provider call failed; the caller may fall back to sample."""


def _http_client(timeout: float) -> httpx.Client:
    """Build an HTTP client without httpx's env-proxy parsing.

    Rationale: some environments set NO_PROXY to values httpx cannot
    parse (e.g. bare IPv6 literals such as ``[::1]``), which makes
    ``httpx.Client()`` raise ``InvalidURL`` before any request is
    made. We therefore read the proxy URL ourselves (if one is set)
    and pass it explicitly with ``trust_env=False``. On a normal
    machine with no proxy env vars this is a plain direct client.
    The proxy URL is read at runtime only and is never logged.
    """
    proxy = (
        os.environ.get("HTTPS_PROXY")
        or os.environ.get("https_proxy")
        or os.environ.get("HTTP_PROXY")
        or os.environ.get("http_proxy")
    )
    # TLS: prefer the operating system's CA bundle when it exists.
    # Some networks (corporate / sandboxed egress proxies) terminate
    # TLS with a locally-trusted CA that is in the system store but
    # not in Python's bundled certifi store; using the system bundle
    # keeps verification ON instead of disabling it. On machines
    # without that file (e.g. a normal Windows laptop) this falls
    # back to httpx's default verification.
    import ssl

    verify: object = True
    cert_file = os.environ.get("SSL_CERT_FILE")
    if cert_file and os.path.exists(cert_file):
        verify = ssl.create_default_context(cafile=cert_file)
    elif os.path.exists("/etc/ssl/certs/ca-certificates.crt"):
        verify = ssl.create_default_context(
            cafile="/etc/ssl/certs/ca-certificates.crt"
        )
    if proxy:
        return httpx.Client(timeout=timeout, proxy=proxy, trust_env=False, verify=verify)
    return httpx.Client(timeout=timeout, trust_env=False, verify=verify)


# ---------------------------------------------------------------- CMR

def normalise_cmr_entry(entry: dict, dataset: str) -> Granule:
    links = entry.get("links") or []
    download = browse = None
    for link in links:
        rel = (link.get("rel") or "")
        href = link.get("href")
        if not href:
            continue
        if "data#" in rel and download is None:
            download = href
        elif "browse#" in rel and browse is None:
            browse = href
    try:
        cloud = float(entry["cloud_cover"]) if entry.get("cloud_cover") not in (None, "") else None
    except (TypeError, ValueError):
        cloud = None
    try:
        size_mb = float(entry["data_size"]) if entry.get("data_size") else None
    except (TypeError, ValueError):
        size_mb = None
    return Granule(
        id=entry.get("producer_granule_id") or entry.get("id") or "unknown",
        title=entry.get("title") or entry.get("producer_granule_id") or "Untitled granule",
        dataset=dataset,
        provider="nasa-cmr",
        source="live",
        acquisition_start=entry.get("time_start"),
        acquisition_end=entry.get("time_end"),
        cloud_cover=cloud,
        size_mb=size_mb,
        download_url=download,
        browse_url=browse,
        detail_url=entry.get("id"),
    )


def search_cmr(query: QueryRequest, timeout: float, client: Optional[httpx.Client] = None) -> tuple[list[Granule], Optional[int]]:
    ds = get_dataset(query.dataset)
    short_name = ds.get("cmr_short_name")
    if not short_name:
        raise ProviderError(f"dataset {query.dataset!r} has no CMR short name")
    params = {
        "short_name": short_name,
        "temporal": (
            f"{query.start_date.isoformat()}T00:00:00Z,"
            f"{query.end_date.isoformat()}T23:59:59Z"
        ),
        "bounding_box": query.bbox.as_cmr(),
        # Fetch extra rows so client-side cloud filtering still
        # leaves enough results; CMR caps page_size at 2000.
        "page_size": min(query.limit * 3, 50),
        "sort_key": "-start_date",
    }
    headers = {"Client-Id": CLIENT_ID, "Accept": "application/json"}
    own_client = client is None
    try:
        client = client or _http_client(timeout)
        resp = client.get(f"{CMR_BASE}/granules.json", params=params, headers=headers)
        if resp.status_code == 429:
            raise ProviderError("NASA CMR rate-limited us (HTTP 429); try again shortly")
        resp.raise_for_status()
        payload = resp.json()
    except ProviderError:
        raise
    except (httpx.HTTPError, ValueError) as exc:
        # ValueError covers a non-JSON error body (json.JSONDecodeError).
        raise ProviderError(f"NASA CMR request failed: {exc}") from exc
    finally:
        if own_client and client is not None:
            client.close()
    entries = (payload.get("feed") or {}).get("entry") or []
    total = resp.headers.get("CMR-Hits")
    granules = [normalise_cmr_entry(e, query.dataset) for e in entries]
    # Cloud filtering is done client-side for consistency across
    # providers (CMR's cloud_cover parameter format varies by
    # collection and a bad value returns 400).
    filtered = filter_granules(
        [g.model_dump() for g in granules],
        max_cloud_cover=query.max_cloud_cover,
        start=query.start_date, end=query.end_date,
    )
    return [Granule(**g) for g in filtered[: query.limit]], (
        int(total) if total and total.isdigit() else None
    )


# ---------------------------------------------------------- Copernicus

def _cloud_cover_from_attributes(attrs: list) -> Optional[float]:
    for attr in attrs or []:
        if attr.get("Name") == "cloudCover":
            try:
                return float(attr.get("Value"))
            except (TypeError, ValueError):
                return None
    return None


def normalise_copernicus_product(
    product: dict, dataset: str, lat: float = 30.7, lng: float = 76.7
) -> Granule:
    """Normalise one OData product. ``lat``/``lng`` centre the browser
    link on the queried area (defaults to Mohali when not given)."""
    content_date = product.get("ContentDate") or {}
    length = product.get("ContentLength")
    return Granule(
        id=product.get("Id") or product.get("Name") or "unknown",
        title=product.get("Name") or "Untitled product",
        dataset=dataset,
        provider="copernicus",
        source="live",
        acquisition_start=content_date.get("Start"),
        acquisition_end=content_date.get("End"),
        cloud_cover=_cloud_cover_from_attributes(product.get("Attributes")),
        size_mb=(float(length) / 1_000_000) if length else None,
        footprint=(product.get("GeoFootprint") or {}).get("coordinates"),
        download_url=(
            f"{CDSE_BASE}/Products({product.get('Id')})/$value"
            if product.get("Id") else None
        ),
        detail_url=(
            f"https://dataspace.copernicus.eu/browser/"
            f"?zoom=8&lat={lat:.2f}&lng={lng:.2f}"
            if product.get("Id") else None
        ),
    )


def search_copernicus(query: QueryRequest, timeout: float, client: Optional[httpx.Client] = None) -> tuple[list[Granule], Optional[int]]:
    ds = get_dataset(query.dataset)
    collection = ds.get("copernicus_collection")
    if not collection:
        raise ProviderError(f"dataset {query.dataset!r} is not a Copernicus collection")
    polygon = query.bbox.wkt_polygon()
    product_type = ds.get("copernicus_product_type")
    odata_filter = (
        f"Collection/Name eq '{collection}'"
        f" and ContentDate/Start gt {query.start_date.isoformat()}T00:00:00.000Z"
        f" and ContentDate/Start lt {query.end_date.isoformat()}T23:59:59.000Z"
        f" and OData.CSC.Intersects(area=geography'SRID=4326;{polygon}')"
    )
    if product_type:
        # Without this, AUX / POD files (orbit data, not imagery)
        # match the same collection + date + footprint.
        odata_filter += (
            " and Attributes/OData.CSC.StringAttribute/any("
            "att:att/Name eq 'productType' and "
            f"att/OData.CSC.StringAttribute/Value eq '{product_type}')"
        )
    params = {
        "$filter": odata_filter,
        "$orderby": "ContentDate/Start desc",
        # $expand=Attributes is what makes cloudCover actually
        # present in the response (verified live 2026-12-21:
        # an S2MSI2A product carries cloudCover=57.98).
        "$expand": "Attributes",
        "$top": min(query.limit * 3, 50),
    }
    own_client = client is None
    try:
        client = client or _http_client(timeout)
        resp = client.get(f"{CDSE_BASE}/Products", params=params)
        if resp.status_code == 429:
            raise ProviderError("Copernicus rate-limited us (HTTP 429); try again shortly")
        resp.raise_for_status()
        payload = resp.json()
    except ProviderError:
        raise
    except (httpx.HTTPError, ValueError) as exc:
        # ValueError covers a non-JSON error body (json.JSONDecodeError).
        raise ProviderError(f"Copernicus request failed: {exc}") from exc
    finally:
        if own_client and client is not None:
            client.close()
    products = payload.get("value") or []
    lat = (query.bbox.south + query.bbox.north) / 2
    lng = (query.bbox.west + query.bbox.east) / 2
    granules = [
        normalise_copernicus_product(p, query.dataset, lat=lat, lng=lng)
        for p in products
    ]
    filtered = filter_granules(
        [g.model_dump() for g in granules],
        max_cloud_cover=query.max_cloud_cover,
        start=query.start_date, end=query.end_date,
    )
    return [Granule(**g) for g in filtered[: query.limit]], None


# -------------------------------------------------------------- dispatcher

def search_live(
    query: QueryRequest, timeout: float = 20.0
) -> tuple[list[Granule], str, Optional[int]]:
    """Run the live provider for ``query.dataset``.

    Returns ``(granules, provider_used, total_hits)``. Raises
    ProviderError on any failure; the caller decides the fallback.
    ``query.provider`` may force "cmr" or "copernicus" — forcing a
    provider the dataset does not use is a ProviderError, so the
    caller falls back to labelled sample data with a warning that
    names the mismatch (it is never silently treated as live).
    """
    provider = get_dataset(query.dataset)["provider"]
    forced = query.provider if query.provider != "auto" else None
    if forced and forced != provider:
        raise ProviderError(
            f"dataset {query.dataset!r} is served by {provider}, "
            f"not {forced!r}"
        )
    if provider == "cmr":
        granules, total = search_cmr(query, timeout)
        return granules, "nasa-cmr", total
    if provider == "copernicus":
        granules, total = search_copernicus(query, timeout)
        return granules, "copernicus", total
    raise ProviderError(
        f"dataset {query.dataset!r} has no live provider "
        f"({get_dataset(query.dataset)['provider_name']}); "
        "use the catalogue link in /api/datasets"
    )


def _sample_results(
    query: QueryRequest, warning: str
) -> tuple[list[Granule], str, str, Optional[str], Optional[int]]:
    """Clearly-labelled sample results for ``query`` (never live)."""
    results = filter_granules(
        sample_for(query.dataset),
        max_cloud_cover=query.max_cloud_cover,
        start=query.start_date, end=query.end_date,
    )
    return (
        [Granule(**g) for g in results[: query.limit]],
        "sample", "sample", warning, None,
    )


def search_with_fallback(
    query: QueryRequest, timeout: float = 20.0, offline: bool = False
) -> tuple[list[Granule], str, str, Optional[str], Optional[int]]:
    """Search live, falling back to labelled sample data.

    Returns ``(granules, provider_used, source, warning, total_hits)``.
    ``source`` is ``"live"`` only when the granules really came from a
    live provider. Sample results are always labelled in every record
    and in the warning string.
    """
    if offline:
        return _sample_results(
            query,
            "Offline mode: showing clearly-labelled SAMPLE data, "
            "not real satellite scenes.",
        )
    if query.provider == "sample":
        return _sample_results(
            query,
            "Provider 'sample' requested: showing clearly-labelled "
            "SAMPLE data, not real satellite scenes.",
        )
    try:
        # A forced provider the dataset does not use is a provider
        # error, not a silent live result: the fallback below then
        # returns labelled sample data with a warning naming it.
        if query.provider not in ("auto", "sample"):
            ds_provider = get_dataset(query.dataset)["provider"]
            if query.provider != ds_provider:
                raise ProviderError(
                    f"dataset {query.dataset!r} is served by "
                    f"{ds_provider}, not {query.provider!r}"
                )
        granules, provider_used, total = search_live(query, timeout)
        return granules, provider_used, "live", None, total
    except ProviderError as exc:
        log.warning("live search failed (%s); using sample data", exc)
        return _sample_results(
            query,
            f"Live provider unavailable ({exc}); showing clearly-labelled "
            "SAMPLE data, not real satellite scenes.",
        )
