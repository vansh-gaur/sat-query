"""Query parsing and validation.

Two input styles, one validated result:
1. Structured fields (the UI form / JSON API) — validated by Pydantic.
2. A free-text query, e.g.::

       sentinel-2 mohali 2026-01-01..2026-01-31 cloud<20
       landsat-8-9 delhi 2025-12-01 to 2025-12-31 cloud < 10

   Tokens recognised (case-insensitive):
   * dataset alias — sentinel-2, sentinel-1, landsat, modis, insat
   * place name — a preset from PLACES (mohali, chandigarh, delhi, ...)
   * date range — ``YYYY-MM-DD..YYYY-MM-DD`` or ``YYYY-MM-DD to YYYY-MM-DD``,
     or a single ``YYYY-MM-DD`` (treated as that one day)
   * cloud — ``cloud<20``, ``cloud<=20``, ``cloud < 20``
   * bbox — ``bbox=76.0,30.5,77.0,31.0``
   * limit — ``limit=10``

Anything unrecognised is kept in ``unparsed`` and returned to the
caller instead of being silently dropped — the UI shows it as a hint.
"""
from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Optional

from .models import BoundingBox, QueryRequest

# Preset places — city centres with a ~0.5° box around them. These are
# approximate bounding boxes for demo queries, not survey boundaries.
PLACES: dict[str, BoundingBox] = {
    "mohali": BoundingBox(west=76.60, south=30.60, east=76.85, north=30.80),
    "chandigarh": BoundingBox(west=76.70, south=30.65, east=76.90, north=30.80),
    "delhi": BoundingBox(west=76.85, south=28.40, east=77.35, north=28.90),
    "mumbai": BoundingBox(west=72.75, south=18.90, east=73.00, north=19.25),
    "bengaluru": BoundingBox(west=77.45, south=12.85, east=77.75, north=13.15),
    "chennai": BoundingBox(west=80.10, south=12.85, east=80.35, north=13.15),
    "kolkata": BoundingBox(west=88.25, south=22.45, east=88.45, north=22.70),
    "jaipur": BoundingBox(west=75.70, south=26.80, east=75.95, north=27.05),
    "punjab": BoundingBox(west=73.85, south=29.55, east=76.95, north=32.55),
    "india": BoundingBox(west=68.0, south=8.0, east=97.0, north=35.5),
}

DATASET_ALIASES: dict[str, str] = {
    "sentinel-2": "sentinel-2", "sentinel2": "sentinel-2", "s2": "sentinel-2",
    "sentinel-1": "sentinel-1", "sentinel1": "sentinel-1", "s1": "sentinel-1",
    "landsat": "landsat-8-9", "landsat-8": "landsat-8-9",
    "landsat-9": "landsat-8-9", "landsat-8-9": "landsat-8-9",
    "modis": "modis-terra", "modis-terra": "modis-terra", "mod09ga": "modis-terra",
    "insat": "insat-3d", "insat-3d": "insat-3d", "mosdac": "insat-3d",
}

_DATE_RE = re.compile(r"(\d{4}-\d{2}-\d{2})")
_CLOUD_RE = re.compile(r"cloud\s*<=?\s*(\d+(?:\.\d+)?)", re.I)
_BBOX_RE = re.compile(
    r"bbox\s*=\s*(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?),"
    r"(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)", re.I
)
_LIMIT_RE = re.compile(r"limit\s*=\s*(\d+)", re.I)


def _parse_date(s: str) -> date:
    return date.fromisoformat(s)


def parse_text_query(text: str, base: Optional[QueryRequest] = None) -> tuple[QueryRequest, list[str]]:
    """Parse free text on top of ``base`` (defaults: MODIS, last 30 days,
    Mohali). Returns ``(query, unparsed_tokens)``."""
    if base is None:
        today = date.today()
        base = QueryRequest(
            dataset="modis-terra",
            start_date=today - timedelta(days=30),
            end_date=today,
            bbox=PLACES["mohali"],
        )
    data = base.model_dump()
    unparsed: list[str] = []
    lowered = text.lower()

    for alias, key in DATASET_ALIASES.items():
        if re.search(rf"\b{re.escape(alias)}\b", lowered):
            data["dataset"] = key
            break

    for name, bbox in PLACES.items():
        if re.search(rf"\b{re.escape(name)}\b", lowered):
            data["bbox"] = bbox
            break

    dates = _DATE_RE.findall(text)
    parsed_dates: list[date] = []
    for token in dates:
        try:
            parsed_dates.append(_parse_date(token))
        except ValueError:
            # e.g. 2026-13-45 matches the shape but is not a real
            # date — report it instead of crashing the request.
            unparsed.append(token)
    if len(parsed_dates) >= 2:
        data["start_date"] = parsed_dates[0]
        data["end_date"] = parsed_dates[1]
    elif len(parsed_dates) == 1:
        data["start_date"] = parsed_dates[0]
        data["end_date"] = parsed_dates[0]

    m = _CLOUD_RE.search(text)
    if m:
        try:
            cloud = float(m.group(1))
        except ValueError:
            cloud = None
        if cloud is not None and 0 <= cloud <= 100:
            data["max_cloud_cover"] = cloud
        else:
            unparsed.append(m.group(0).strip())

    m = _BBOX_RE.search(text)
    if m:
        try:
            data["bbox"] = BoundingBox(
                west=float(m.group(1)), south=float(m.group(2)),
                east=float(m.group(3)), north=float(m.group(4)),
            )
        except ValueError:
            # Out-of-order or out-of-range box: keep the base box
            # and report the token instead of failing the request.
            unparsed.append(m.group(0).strip())

    m = _LIMIT_RE.search(text)
    if m:
        limit = int(m.group(1))
        if 1 <= limit <= 50:
            data["limit"] = limit
        else:
            unparsed.append(m.group(0).strip())

    # Anything that is not a recognised token is reported, not dropped.
    cleaned = _DATE_RE.sub(" ", text)
    cleaned = _CLOUD_RE.sub(" ", cleaned)
    cleaned = _BBOX_RE.sub(" ", cleaned)
    cleaned = _LIMIT_RE.sub(" ", cleaned)
    cleaned = cleaned.replace("..", " ")
    cleaned = re.sub(r"\bto\b", " ", cleaned, flags=re.I)
    for token in re.split(r"[\s,;]+", cleaned):
        token = token.strip().lower()
        if not token:
            continue
        if token in DATASET_ALIASES or token in PLACES:
            continue
        unparsed.append(token)

    try:
        return QueryRequest(**data), unparsed
    except ValueError:
        # The parsed pieces are individually valid but together
        # invalid (e.g. reversed dates, or a range over 366 days):
        # keep the base dates and report the date tokens instead of
        # failing the whole request.
        data["start_date"] = base.start_date
        data["end_date"] = base.end_date
        unparsed.extend(dates)
        return QueryRequest(**data), unparsed


def filter_granules(
    granules: list[dict],
    max_cloud_cover: Optional[float] = None,
    start: Optional[date] = None,
    end: Optional[date] = None,
) -> list[dict]:
    """Client-side filtering, used for providers that cannot filter
    server-side (Copernicus cloud cover) and in tests. Pure function:
    never mutates its input."""
    out = []
    for g in granules:
        cc = g.get("cloud_cover")
        if max_cloud_cover is not None and cc is not None and cc > max_cloud_cover:
            continue
        acq = (g.get("acquisition_start") or "")[:10]
        if start and acq and acq < start.isoformat():
            continue
        if end and acq and acq > end.isoformat():
            continue
        out.append(g)
    return out
