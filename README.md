# SAT Query — Satellite Data Query System

> A query-based system that lets anyone ask, in plain words or a form,
> *"which satellite scenes exist for this place, in this date range, with
> this much cloud?"* — and get real, verifiable answers from real
> satellite catalogues, not a mock dataset.

## The problem

Satellite data is free and enormous, but finding the *right* scene is
hard. A student, researcher, farmer-adviser or disaster-response
volunteer has to know which satellite, which product, which portal,
which login — and then wait for a download before knowing whether the
scene even covers their area or is cloud-free. Most people give up
before the first image.

SAT Query flips that around: **search first, download later.** Ask a
question, see the scenes that match (with date, cloud cover, size and
a download link), and only then decide what to fetch.

## Who it is for

- **Students / researchers** — find Landsat / Sentinel / MODIS scenes for a study area and date range.
- **Agriculture / water teams** — find the clearest recent optical scene for a district (e.g. Punjab).
- **Disaster response** — find the newest radar scene (Sentinel-1 works through cloud) for a flood area.
- **Reviewers** — see the demo in 60 seconds (see `DEMO.md`).

## What it does

- Query by **satellite/dataset, date range, place or bounding box,
  max cloud cover, and result limit** — as a form or as free text,
  e.g. `sentinel-2 mohali 2026-01-01..2026-01-31 cloud<20`.
- Returns **real catalogue results** from NASA CMR and the Copernicus
  Data Space Ecosystem, normalised into one shape (title, date,
  cloud cover, size, download/browse links).
- Every response says its source: **LIVE** (real provider) or
  **SAMPLE** (clearly-labelled fallback data, used only offline or
  when a provider fails). Sample data is never presented as real.
- Results are cached for 5 minutes (TTL) so repeated demo queries
  are instant and polite to the free providers.
- A clean web UI (no build step) plus a JSON API (`/docs` for the
  interactive Swagger UI).

## Architecture

```
┌──────────────────┐      POST /api/query       ┌──────────────────────┐
│  Web UI (static) │ ─────────────────────────► │  FastAPI (backend/)  │
│  HTML/CSS/JS     │ ◄───────────────────────── │  main.py — routes,   │
│  no build step   │      JSON: Granule[]        │  validation, cache   │
└──────────────────┘                             └──────┬───────┬───────┘
                                                        │       │
                                        ┌───────────────┘       └──────────────┐
                                        ▼                                      ▼
                              ┌───────────────────┐                  ┌──────────────────┐
                              │ Query parser      │                  │ Providers        │
                              │ query.py: text →  │                  │ providers.py:    │
                              │ QueryRequest,     │                  │  • NASA CMR      │
                              │ validation,       │                  │  • Copernicus    │
                              │ filtering         │                  │  • sample fallback│
                              └───────────────────┘                  └──────────────────┘
```

Full diagram and data flow: see [`ARCHITECTURE.md`](ARCHITECTURE.md).
Research behind every provider choice: see [`RESEARCH.md`](RESEARCH.md).

## Tech choices — and why

| Choice | Why |
|---|---|
| **Python + FastAPI** (backend) | Resume stack; async-friendly HTTP client, automatic validation (Pydantic) and interactive docs (`/docs`). A bad query returns a clear 422, not a crash. |
| **Static HTML/CSS/JS frontend, no framework, no build step** | The resume lists React, but a React build (npm, 200 MB of `node_modules`, a build step that can fail on a demo machine) is a liability in a short demo. The UI is served by the same FastAPI process, so `run.sh` / `run.bat` is the whole setup. The API is framework-agnostic — a React frontend can be dropped in front of `/api/query` later without touching the backend. |
| **NASA CMR as the default live provider** | Metadata search is **keyless** — no account, no token, no 24–48 h access grant. Verified live 2026-12-21 (MOD09GA granules returned for Punjab). |
| **Copernicus Data Space Ecosystem for Sentinel** | Sentinel-2/-1 are the best optical/radar data for India; catalogue search is keyless, download needs a free account. Verified live 2026-12-21 (OData returned products). |
| **No database** | Catalogue search is read-only; a 5-minute in-memory TTL cache is enough, and there is nothing to install, migrate or lose. |
| **httpx** | One HTTP client for both providers, with timeouts and explicit 429 handling. |
| **pytest** | Query parsing, filtering, provider normalisation and the API are all tested without network (one live test is opt-in: `pytest -m live`). |

## Datasets (verified, not guessed)

| Key | Data | Provider | Live search? | Auth |
|---|---|---|---|---|
| `sentinel-2` | Sentinel-2 L2A, 10 m optical | Copernicus | Yes | None for search; free CDSE account to download |
| `sentinel-1` | Sentinel-1 GRD radar, 10 m | Copernicus | Yes | None for search; free CDSE account to download |
| `landsat-8-9` | Harmonized Landsat Sentinel-2 (HLSL30), 30 m | NASA CMR | Yes | None for search; free Earthdata Login to download |
| `modis-terra` | MODIS Terra MOD09GA, daily | NASA CMR | Yes | None for search; free Earthdata Login to download |
| `insat-3d` | INSAT-3D/3DR weather (ISRO) | MOSDAC | **No — catalogue entry only** | MOSDAC SSO credentials `[TO FILL]` |

Short names / collection names are pinned in `backend/catalog.py`
and were verified against the live catalogues — a wrong CMR short
name returns zero results silently, which is why this matters.

## How to run (fresh clone)

**Prerequisites:** Python 3.10+ only. No Node, no database, no key.

```bash
# Linux / macOS
bash run.sh
# Windows
run.bat
```

Or manually:

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn backend.main:app --reload --port 8000
```

Then open **http://127.0.0.1:8000/** — the UI — and
**http://127.0.0.1:8000/docs** for the interactive API.

Optional configuration — copy `.env.example` to `.env` and fill in
only what you have. **Nothing is required for the demo.** Keys are
only needed to *download* files, never to search:

| Variable | Needed for |
|---|---|
| `EARTHDATA_TOKEN` | Downloading restricted NASA files |
| `CDSE_USERNAME` / `CDSE_PASSWORD` | Downloading Copernicus products |
| `USGS_USERNAME` / `USGS_TOKEN` | USGS M2M (not implemented live — see RESEARCH.md) |
| `MOSDAC_USERNAME` / `MOSDAC_PASSWORD` | ISRO MOSDAC (not implemented live — see RESEARCH.md) |
| `SAT_QUERY_OFFLINE=true` | Force sample-data mode (no network calls) |

## How to use

**In the UI:** pick a dataset and a place (Mohali, Delhi, Punjab,
…), set dates, optionally set max cloud cover, and search. Or type
a free-text query, for example:

```
sentinel-2 mohali 2026-01-01..2026-01-31 cloud<20
modis punjab 2026-01-01..2026-01-10
landsat-8-9 delhi 2025-12-01..2025-12-31 cloud<10
```

More examples: [`sample_queries.json`](sample_queries.json).

**With curl:**

```bash
curl "http://127.0.0.1:8000/api/query?dataset=modis-terra&start_date=2026-01-01&end_date=2026-01-10&west=76&south=30.5&east=77&north=31"
curl -X POST http://127.0.0.1:8000/api/query \
  -H 'Content-Type: application/json' \
  -d '{"dataset":"sentinel-2","start_date":"2026-01-01","end_date":"2026-01-31",
       "bbox":{"west":76.6,"south":30.6,"east":76.85,"north":30.8},
       "max_cloud_cover":20,"limit":10}'
```

**API reference:** `GET /health`, `GET /api/datasets`,
`GET /api/datasets/{key}`, `GET /api/places`, `POST /api/query`,
`GET /api/query`. Full schemas at `/docs`.

The `provider` field (`auto` | `cmr` | `copernicus` | `sample`,
default `auto`) lets the API force a provider: `sample` returns
clearly-labelled sample data only, and forcing a provider a dataset
does not use (e.g. `cmr` for Sentinel-2) falls back to labelled
sample data with a warning naming the mismatch — it is never
presented as live. An unknown provider value is a 422.

## Tests

```bash
.venv/bin/pytest -v            # offline tests only (default)
.venv/bin/pytest -m live -v    # also the live CMR test (needs network)
```

Tests cover: text-query parsing (including malformed dates, bboxes
and limits, which are reported as unparsed tokens, never a 500),
bbox/date/dataset/provider validation, cloud-cover and date
filtering, provider response normalisation, the sample-data fallback
(including a simulated network failure and forced-provider
mismatch), the TTL cache (expiry, eviction, no mutation of stored
entries), and every API endpoint including 422s for bad input.

## Troubleshooting

- **Live search falls back to sample data on your network:**
  check the warning text in the response — it names the cause.
  Common causes: no internet, or a corporate/sandbox proxy whose
  TLS certificate is not in Python's bundled CA store. The app
  already prefers the system CA bundle (`/etc/ssl/certs/`) when
  present; if your network uses a custom CA file, set
  `SSL_CERT_FILE=/path/to/ca-bundle.crt` in `.env` and restart.
  The app never disables TLS verification.
- **`httpx.InvalidURL` / proxy errors at startup:** the app reads
  `HTTPS_PROXY` itself and ignores unparseable `NO_PROXY` entries;
  if you are behind a proxy, make sure `HTTPS_PROXY` is set in the
  shell that starts the server.
- **Zero results for Sentinel-2 / Landsat:** that is usually a
  correct answer — those satellites revisit every 5–16 days, so a
  narrow window may genuinely contain no scene. Widen the dates
  or try MODIS Terra (daily).
- **Port 8000 already in use:** run
  `uvicorn backend.main:app --port 8001` and open that port instead.

## 60-second demo

See [`DEMO.md`](DEMO.md) — one golden-path query (MODIS Terra over
Punjab, January 2026) that works even on bad venue Wi-Fi, plus what
to say and what to do if the live call fails.

## Limitations — stated honestly

- **Search, not download.** The app finds scenes and gives download
  links; it does not download or process multi-hundred-MB GeoTIFFs
  in the browser. Downloading needs the relevant free account.
- **Metadata, not imagery.** Results are catalogue records (title,
  date, cloud cover, footprint). There is no tile preview / NDVI
  computation in this build — that is the natural next step
  (see Roadmap below).
- **INSAT-3D / USGS are catalogue entries, not live searches.**
  MOSDAC needs SSO credentials and USGS M2M needs a separate access
  grant (24–48 h review). Both are documented in RESEARCH.md with
  exactly what is needed to enable them.
- **Cloud cover is filtered client-side** for Copernicus (the OData
  cloud-cover filter is fragile across product types) and for CMR
  (its parameter format varies by collection). The app fetches
  extra rows so filtering still leaves results.
- **No user accounts, no persistence.** Queries are not saved;
  the cache is in-memory and clears on restart.
- **Sample data is sample data.** It exists only so the demo never
  dies offline. It is labelled `SAMPLE` in every record, in the
  API response, and in the UI.

## Roadmap (what we would build next, in order)

1. **Scene preview** — browse-image thumbnails from CMR/Copernicus
   links, so a reviewer sees the scene, not just its name.
2. **ISRO data, live** — MOSDAC SSO login flow + Bhoonidhi STAC
   search, so Indian data is searchable, not just listed.
3. **A simple index** — NDVI / cloud-mask summary computed from a
   downloaded thumbnail, with the method and source stated.
4. **Saved queries + export** — save a query, export results as CSV.
5. **React frontend** — rebuild the UI in React on top of the same
   `/api/query` contract, once the backend is proven.

## What to say in a demo

- *"The problem is discovery, not data — the data is free, finding
  the right scene is the hard part."*
- *"Search is keyless by design: NASA CMR and Copernicus let anyone
  search without an account, so a student in any college can use
  this on day one."*
- *"We verified every dataset identifier against the live
  catalogues — a wrong CMR short name returns zero results
  silently, so we pinned and tested them."*
- *"If the venue Wi-Fi dies, the demo still works — it falls back
  to clearly-labelled sample data and says so on screen. We never
  present sample data as real."*
- *"Indian data matters to us: INSAT-3D via MOSDAC is in the
  catalogue, and the README says exactly what credential is needed
  to make it live."*

## Project layout

```
sat-query/
├── README.md            this file
├── RESEARCH.md          provider research: sources, auth, limits, verdict
├── ARCHITECTURE.md      architecture diagram, data flow, decisions
├── DEMO.md              60-second demo script + fallback plan
├── requirements.txt     Python dependencies (FastAPI, httpx, pytest)
├── .env.example         optional credentials — all [TO FILL]
├── run.sh / run.bat     one-command start (Linux/macOS / Windows)
├── sample_queries.json  four ready-made queries
├── backend/
│   ├── main.py          FastAPI app, routes, cache wiring
│   ├── models.py        Pydantic models (query, granule, dataset)
│   ├── catalog.py       verified dataset catalogue
│   ├── query.py         text-query parser, places, filtering
│   ├── providers.py     NASA CMR + Copernicus clients, sample fallback
│   ├── cache.py         in-memory TTL cache
│   └── sample_data.py   labelled sample granules (offline fallback)
├── frontend/
│   ├── index.html       query form + results UI
│   ├── styles.css       plain CSS, no framework
│   └── app.js           fetches /api/query, renders results
└── tests/
    ├── test_query.py     parser, validation, filtering
    ├── test_providers.py normalisers, fallback, live CMR (opt-in)
    └── test_api.py       API endpoints, error handling
```

## Credits & licences

- Data: NASA Earthdata / CMR (NASA open-data policy), Copernicus
  Data Space Ecosystem (Sentinel data free, full and open), ISRO
  MOSDAC / Bhuvan (Indian Space Policy 2023 — IRS data coarser
  than 5 m free and open).
- This code is the team's own work. No metrics,
  accuracy numbers or user counts are claimed anywhere in this
  project — anything not yet measured is labelled as such.
