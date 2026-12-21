"""SAT Query — FastAPI backend.

Run:  uvicorn backend.main:app --reload --port 8000
Then open http://127.0.0.1:8000/ in a browser.

Design notes (see README.md / ARCHITECTURE.md for the full picture):
* One process, no database. The only state is a small in-memory TTL
  cache of provider responses (backend/cache.py).
* All provider calls go through backend/providers.py, which returns
  live granules or, on any failure, clearly-labelled sample data.
  The API response always says which source was used.
* ``POST /api/query`` is the main endpoint. ``GET /api/query`` is
  the same thing with query-string parameters, so a demo can be
  driven from a browser address bar or curl.
"""
from __future__ import annotations

import logging
import os
from datetime import date
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .cache import TTLCache
from .catalog import DATASETS
from .models import BoundingBox, DatasetInfo, Granule, QueryRequest, QueryResponse
from .providers import search_with_fallback
from .query import PLACES, parse_text_query

load_dotenv()

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("sat-query")

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

OFFLINE = os.getenv("SAT_QUERY_OFFLINE", "false").lower() in ("1", "true", "yes")
CACHE_TTL = int(os.getenv("SAT_QUERY_CACHE_TTL_SECONDS", "300"))
HTTP_TIMEOUT = float(os.getenv("SAT_QUERY_HTTP_TIMEOUT_SECONDS", "20"))
DEFAULT_LIMIT = int(os.getenv("SAT_QUERY_DEFAULT_LIMIT", "10"))

cache = TTLCache(ttl_seconds=CACHE_TTL)

app = FastAPI(
    title="SAT Query",
    description=(
        "Query satellite data by satellite, date, place and cloud cover. "
        "Default provider is NASA CMR (keyless metadata search); "
        "Sentinel data comes from the Copernicus Data Space Ecosystem. "
        "When a live provider is unavailable the API returns clearly "
        "labelled sample data instead of failing."
    ),
    version="1.0.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # demo app; same-origin in normal use
    allow_methods=["*"],
    allow_headers=["*"],
)


def _run_query(query: QueryRequest) -> QueryResponse:
    cache_key = cache.key(query.model_dump())
    cached = cache.get(cache_key)
    if cached is not None:
        # Copy: mutating the stored dict would corrupt the cache
        # entry (a later hit would already say cached=True, and a
        # stored response must stay identical to the first one).
        cached = dict(cached)
        cached["cached"] = True
        return QueryResponse(**cached)

    granules, provider_used, source, warning, total = search_with_fallback(
        query, timeout=HTTP_TIMEOUT, offline=OFFLINE
    )
    response = QueryResponse(
        dataset=query.dataset,
        provider_used=provider_used,
        source=source,  # type: ignore[arg-type]
        count=len(granules),
        total_hits=total,
        query=query,
        results=granules,
        warning=warning,
        cached=False,
    )
    cache.set(cache_key, response.model_dump())
    return response


@app.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "offline": OFFLINE,
        "datasets": sorted(DATASETS),
        "default_provider": "NASA CMR (keyless) / Copernicus (keyless search)",
    }


@app.get("/api/datasets", response_model=list[DatasetInfo])
def list_datasets() -> list[DatasetInfo]:
    return [DatasetInfo(**info) for info in DATASETS.values()]


@app.get("/api/datasets/{key}", response_model=DatasetInfo)
def get_dataset(key: str) -> DatasetInfo:
    info = DATASETS.get(key.lower())
    if not info:
        raise HTTPException(status_code=404, detail=f"unknown dataset {key!r}")
    return DatasetInfo(**info)


@app.get("/api/places")
def list_places() -> dict:
    return {
        name: {"bbox": bbox.as_list()}
        for name, bbox in PLACES.items()
    }


@app.post("/api/query", response_model=QueryResponse)
def post_query(body: QueryRequest) -> QueryResponse:
    query = body
    unparsed: list[str] = []
    if body.text_query:
        try:
            query, unparsed = parse_text_query(body.text_query, base=body)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        if unparsed:
            log.info("unparsed tokens in text query: %s", unparsed)
    response = _run_query(query)
    if unparsed:
        hint = f"Unrecognised in text query (ignored): {', '.join(unparsed)}."
        response.warning = (response.warning + " " if response.warning else "") + hint
    return response


@app.get("/api/query", response_model=QueryResponse)
def get_query(
    dataset: str = "sentinel-2",
    start_date: date = Query(...),
    end_date: date = Query(...),
    west: float = 76.6,
    south: float = 30.6,
    east: float = 76.85,
    north: float = 30.8,
    max_cloud_cover: Optional[float] = Query(default=None, ge=0, le=100),
    limit: int = Query(default=DEFAULT_LIMIT, ge=1, le=50),
    provider: str = "auto",
    q: Optional[str] = None,
) -> QueryResponse:
    """Same as POST /api/query, via query-string parameters.

    Example:
    /api/query?dataset=modis-terra&start_date=2026-01-01
        &end_date=2026-01-10&west=76&south=30.5&east=77&north=31
    """
    try:
        query = QueryRequest(
            dataset=dataset,
            start_date=start_date,
            end_date=end_date,
            bbox=BoundingBox(west=west, south=south, east=east, north=north),
            max_cloud_cover=max_cloud_cover,
            limit=limit,
            provider=provider,
            text_query=q,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if q:
        try:
            query, unparsed = parse_text_query(q, base=query)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        response = _run_query(query)
        if unparsed:
            hint = f"Unrecognised in text query (ignored): {', '.join(unparsed)}."
            response.warning = (response.warning + " " if response.warning else "") + hint
        return response
    return _run_query(query)


# --- Frontend (static, no build step) -----------------------------------
# Served last so /api/* and /health are matched first.
if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/")
def index():
    index_file = FRONTEND_DIR / "index.html"
    if not index_file.exists():
        return {"message": "SAT Query API is running. See /docs for the API."}
    return FileResponse(str(index_file))
