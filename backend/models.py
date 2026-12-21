"""SAT Query — shared data models.

Everything that crosses the API boundary is a Pydantic model, so a bad
query fails fast with a clear 422 instead of a 500 halfway through a
provider call. Dates are plain ``date`` objects; the bounding box is
``[west, south, east, north]`` in decimal degrees (WGS-84), matching
NASA CMR and Copernicus conventions.
"""
from __future__ import annotations

from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator


class BoundingBox(BaseModel):
    """A geographic rectangle: [west, south, east, north]."""

    west: float = Field(ge=-180, le=180)
    south: float = Field(ge=-90, le=90)
    east: float = Field(ge=-180, le=180)
    north: float = Field(ge=-90, le=90)

    @model_validator(mode="after")
    def check_order(self) -> "BoundingBox":
        if self.west >= self.east:
            raise ValueError("west must be less than east")
        if self.south >= self.north:
            raise ValueError("south must be less than north")
        return self

    def as_list(self) -> list[float]:
        return [self.west, self.south, self.east, self.north]

    def as_cmr(self) -> str:
        return ",".join(str(v) for v in self.as_list())

    def wkt_polygon(self) -> str:
        w, s, e, n = self.as_list()
        return (
            f"POLYGON(({w} {s},{e} {s},{e} {n},{w} {n},{w} {s}))"
        )


class QueryRequest(BaseModel):
    """One satellite-data query, as submitted by the UI or the API."""

    dataset: str = Field(
        default="sentinel-2",
        description="Dataset key from GET /api/datasets, e.g. sentinel-2",
    )
    start_date: date
    end_date: date
    bbox: BoundingBox
    max_cloud_cover: Optional[float] = Field(
        default=None, ge=0, le=100,
        description="Maximum scene cloud cover in percent, 0-100",
    )
    limit: int = Field(default=10, ge=1, le=50)
    provider: str = Field(
        default="auto",
        description="auto | cmr | copernicus | sample — force a provider, "
        "or auto (dataset default, live first, sample fallback). "
        "sample returns clearly-labelled sample data only.",
    )
    text_query: Optional[str] = Field(
        default=None,
        description="Optional free-text query; if present it is parsed "
        "and any fields it sets override the structured fields.",
    )

    @field_validator("dataset")
    @classmethod
    def dataset_must_be_known(cls, v: str) -> str:
        from .catalog import DATASETS

        key = v.strip().lower().replace(" ", "-").replace("_", "-")
        if key not in DATASETS:
            raise ValueError(
                f"unknown dataset {v!r}; known datasets: "
                + ", ".join(sorted(DATASETS))
            )
        return key

    @field_validator("provider")
    @classmethod
    def provider_must_be_known(cls, v: str) -> str:
        key = v.strip().lower()
        if key not in ("auto", "cmr", "copernicus", "sample"):
            raise ValueError(
                f"unknown provider {v!r}; expected one of "
                "auto, cmr, copernicus, sample"
            )
        return key

    @model_validator(mode="after")
    def check_dates(self) -> "QueryRequest":
        if self.start_date > self.end_date:
            raise ValueError("start_date must be on or before end_date")
        if (self.end_date - self.start_date).days > 366:
            raise ValueError("date range must be at most 366 days")
        return self


class Granule(BaseModel):
    """One satellite scene / data file, normalised across providers."""

    id: str
    title: str
    dataset: str
    provider: str  # e.g. "nasa-cmr", "copernicus", "sample"
    source: Literal["live", "sample"]
    acquisition_start: Optional[str] = None
    acquisition_end: Optional[str] = None
    cloud_cover: Optional[float] = None
    size_mb: Optional[float] = None
    footprint: Optional[list] = None  # GeoJSON-style coordinates, if given
    download_url: Optional[str] = None
    browse_url: Optional[str] = None
    detail_url: Optional[str] = None


class QueryResponse(BaseModel):
    dataset: str
    provider_used: str
    source: Literal["live", "sample"]
    count: int
    total_hits: Optional[int] = None
    query: QueryRequest
    results: list[Granule]
    warning: Optional[str] = None
    cached: bool = False


class DatasetInfo(BaseModel):
    key: str
    name: str
    satellite: str
    provider: str
    provider_name: str
    resolution_m: Optional[float] = None
    revisit_days: Optional[float] = None
    bands: Optional[str] = None
    description: str
    auth_required: str
    live_search: bool
