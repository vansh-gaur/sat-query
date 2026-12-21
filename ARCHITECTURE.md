# Architecture

## Diagram

```mermaid
flowchart TB
    User([User]) --> UI[Web UI<br/>frontend/index.html + app.js<br/>static, no build step]
    UI -->|POST /api/query<br/>JSON| API[FastAPI app<br/>backend/main.py]
    API --> Val[Pydantic validation<br/>backend/models.py<br/>422 on bad input]
    Val --> Cache{TTL cache<br/>backend/cache.py<br/>5 min, keyed by query}
    Cache -- hit --> Resp[QueryResponse<br/>cached=true]
    Cache -- miss --> Parse[Text-query parser<br/>backend/query.py<br/>dataset / place / dates / cloud]
    Parse --> Dispatch[Provider dispatcher<br/>backend/providers.py]
    Dispatch -->|sentinel-1 / -2| CDSE[Copernicus OData<br/>catalogue.dataspace.copernicus.eu<br/>keyless search]
    Dispatch -->|landsat / modis| CMR[NASA CMR<br/>cmr.earthdata.nasa.gov<br/>keyless search]
    Dispatch -->|insat-3d| MOSDAC[MOSDAC — catalogue only<br/>needs SSO credentials]
    CDSE --> Norm[Normalise to Granule<br/>title, date, cloud, size, links]
    CMR --> Norm
    Norm --> Filter[Client-side filter<br/>cloud cover, date range]
    Filter --> Resp
    Dispatch -- "live call fails<br/>or offline mode" --> Sample[Sample data<br/>backend/sample_data.py<br/>labelled SAMPLE]
    Sample --> Resp
    Resp --> UI
```

## Data flow (one query)

1. **Input.** The user fills the form or types free text
   (`sentinel-2 mohali 2026-01-01..2026-01-31 cloud<20`).
   `backend/query.py` parses the text on top of the structured
   fields; anything unrecognised is returned as a hint, never
   silently dropped.
2. **Validation.** Pydantic (`backend/models.py`) checks the
   dataset key, the date order and range (≤ 366 days), the
   bounding box (west < east, south < north, in range) and the
   cloud-cover range (0–100). Bad input → HTTP 422 with a
   readable message.
3. **Cache.** The canonical JSON of the query is hashed; a hit
   returns immediately with `cached=true`.
4. **Provider.** The dataset's provider is looked up in the
   catalogue (`backend/catalog.py`):
   - Sentinel → Copernicus OData (`$filter` on collection,
     date range and footprint polygon; `$orderby` newest first).
   - Landsat / MODIS → NASA CMR (`granules.json`, `short_name`,
     `temporal`, `bounding_box`, `sort_key=-start_date`).
   - INSAT-3D → no live call; the API explains why and links out.
5. **Normalisation.** Each provider's response shape is converted
   to the same `Granule` model (id, title, dataset, provider,
   source, dates, cloud cover, size, download/browse links).
   This is the seam that makes a second provider cheap: only the
   normaliser changes.
6. **Filtering.** Cloud cover and dates are filtered client-side
   (see README — the providers' server-side cloud filters are
   fragile). Extra rows are fetched (`limit × 3`, capped at 50)
   so filtering still leaves results.
7. **Fallback.** Any provider failure (network, timeout, 429,
   5xx) — or `SAT_QUERY_OFFLINE=true` — returns the labelled
   sample records instead of an error page. The response always
   carries `source: "live" | "sample"`, `provider_used`, and a
   `warning` when sample data is used.
8. **Response.** `QueryResponse` (dataset, provider, count,
   optional catalogue total, results, warning, cached flag) is
   cached and returned. The UI renders a table plus the raw JSON.

## Decisions and their reasons

| Decision | Reason | Cost / alternative |
|---|---|---|
| FastAPI, one process, no DB | Demo must start with one command; catalogue search is read-only | No persistence; saved queries are a roadmap item |
| Static UI, no React build | A React build can fail on a demo machine; the API contract (`/api/query`) is framework-agnostic, so React can be added later | Less component reuse; acceptable for one form + one table |
| In-memory TTL cache (5 min) | Repeated demo queries are instant; polite to free providers | Cache clears on restart; fine for a demo |
| Client-side cloud filtering | CMR's cloud parameter varies by collection; Copernicus OData cloud filtering is fragile | Fetches up to 3× rows; still small (≤ 50) |
| Sample fallback, always labelled | A demo must not die on venue Wi-Fi | Sample data must never be mistaken for real data — labelling is enforced in the model, the API and the UI |
| Pydantic everywhere on the boundary | Bad queries fail fast with 422s, not 500s halfway through a provider call | Slightly more code up front |
| `provider: auto` | The dataset decides the provider; the user never has to know which portal a satellite lives in | Less control for power users (they can still force `cmr` / `copernicus` / `sample` via the API) |

## Failure modes

| Failure | What happens |
|---|---|
| No network / provider down / 429 / timeout | Sample data, with a warning naming the cause |
| Bad bbox / reversed dates / unknown dataset | HTTP 422, readable message, no provider call |
| Provider returns zero results | Empty table + the hint to widen dates / bbox or try MODIS (daily coverage) |
| Dataset with no live provider (INSAT-3D) | `ProviderError` → sample fallback (empty) + warning; the dataset record links to MOSDAC |
| Slow provider | 20 s timeout (configurable), then fallback |

## Security notes

- Credentials live only in `.env` (never committed — see
  `.gitignore`); the app never logs them and never returns them.
- No user input is ever interpolated into a URL without encoding
  (httpx `params=`); the OData filter is built from validated
  numbers and dates, not raw text.
- CORS is open (`*`) for the demo; tighten it to the frontend
  origin before any public deployment.
