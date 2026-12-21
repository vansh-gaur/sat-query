# Research — satellite data sources & APIs (verified 2026-12-21)

All findings below were checked against live provider endpoints or
official documentation on 2026-12-21. Where a source was only
secondary (a guide, not the provider), that is noted. No API or
dataset in this project was invented.

## Verdict first

| Rank | Provider | Use for | Search auth | Download auth |
|---|---|---|---|---|
| **1 — default** | **NASA CMR** | Landsat 8–9, MODIS, many others | **None — keyless** | Free Earthdata Login |
| **2** | **Copernicus Data Space Ecosystem** | Sentinel-1 (radar), Sentinel-2 (optical) | **None — keyless** | Free CDSE account + 10-min token |
| 3 — catalogue only | **ISRO MOSDAC / Bhuvan / Bhoonidhi** | INSAT-3D weather, Indian IRS imagery | SSO required | MOSDAC SSO `[TO FILL]` |
| 4 — not implemented | **USGS EarthExplorer M2M** | Landsat archive (alternative route) | ERS account + M2M grant | ERS account + M2M token |

**Why CMR is the default:** it is the only provider where a
first-time user can search with zero setup, zero waiting. Copernicus
is second because Sentinel-2 is the best optical data for India,
and its search is also keyless — but its OData cloud-cover filter
is fragile, so we filter cloud cover client-side.

## 1. NASA CMR — Common Metadata Repository

- **What it is:** the catalogue behind NASA Earthdata Search.
  Collections (datasets) and granules (individual data files).
- **Base URL:** `https://cmr.earthdata.nasa.gov/search`
- **Endpoints used:**
  - `GET /collections.json?keyword=...&page_size=...`
  - `GET /granules.json?short_name=...&temporal=...&bounding_box=...&page_size=...&sort_key=-start_date`
- **Auth:** none for metadata search. Downloading files needs a
  free Earthdata Login (https://urs.earthdata.nasa.gov/).
- **Formats:** JSON, UMM-JSON, ATOM, CSV, STAC, KML.
- **Rate limits:** not documented by NASA. We send a `Client-Id`
  header, keep `page_size` ≤ 50, and honour HTTP 429.
- **Verified live 2026-12-21 (this machine):**
  - `granules.json?short_name=MOD09GA&temporal=2026-01-01..2026-01-05&bounding_box=76,30.5,77,31`
    → 2 granules (`MOD09GA.A2026001.h24v05...`).
  - `collections.json?keyword=Landsat 8` → includes
    `LANDSAT_SURFACE_REFLECTANCE_L8_OLI_TIRS` and
    `Landsat89OLITIRSworldwidedataproducts0`.
  - A guessed short name `LANDSAT_8_C2_L2` returned **zero**
    results — this is why short names are pinned in
    `backend/catalog.py` and never guessed.
- **Docs:** https://cmr.earthdata.nasa.gov/search/site/docs/search/api.html
- **Licence:** NASA open-data policy (CC0 for NASA-led missions
  unless marked otherwise).

## 2. Copernicus Data Space Ecosystem (CDSE)

- **What it is:** the official home of Sentinel-1/-2/-3/-5P/-6
  data. Sentinel data is free, full and open.
- **Search (keyless):**
  - OData: `GET https://catalogue.dataspace.copernicus.eu/odata/v1/Products?$filter=Collection/Name eq 'SENTINEL-2' ...&$top=...`
  - STAC: `POST https://stac.dataspace.copernicus.eu/v1/search`
    (a new host `stac.opensearch.dataspace.copernicus.eu/v1` was
    published 2026-10-16; the old host was to be replaced in
    January 2027 — we use OData, the stable documented path).
- **Auth:** none for search. Download needs a free CDSE account;
  a token from `identity.dataspace.copernicus.eu` lasts 10 minutes.
- **Quotas (CDSE docs, secondary sources):** ~60 requests/min per
  IP unauthenticated for STAC; 12 TB download per rolling 30 days
  for general users, then throttled. Stay well under these.
- **Verified live 2026-12-21 (this machine):**
  - `GET .../odata/v1/Products?$filter=Collection/Name eq 'SENTINEL-2'&$top=1`
    → 1 product, `@odata.nextLink` present.
  - A date-filtered Sentinel-2 query returned AUX products as
    well as scenes — hence we filter by collection + date +
    footprint and let the UI show the product name, rather than
    assuming every result is an L2A scene.
- **Docs:** https://documentation.dataspace.copernicus.eu/APIs/OData.html
- **Gotcha:** always specify the collection name and a date range
  first — those two filters dominate search performance (CDSE docs).

## 3. ISRO — MOSDAC, Bhuvan, Bhoonidhi

- **Bhuvan** (https://bhuvan.nrsc.gov.in): ISRO geoportal —
  visualisation, thematic layers, base maps, APIs. Free
  registration required.
- **Bhoonidhi** (https://bhoonidhi.nrsc.gov.in): NRSC data hub —
  Resourcesat, Cartosat, Oceansat, EOS-04 imagery. Indian Space
  Policy 2023: IRS data coarser than 5 m GSD is free and open to
  all; finer than 5 m is free to government users. Bhoonidhi has
  a beta STAC/API for machine-to-machine access.
- **MOSDAC** (https://mosdac.gov.in): ISRO's meteorological and
  oceanographic archive — INSAT-3D/3DR/3DS, rainfall estimates,
  sea-surface temperature, cyclone imagery. It has an
  API-based download service (Python 3 + `requests` client,
  `mdapi.zip`) that **requires MOSDAC SSO credentials and a
  DatasetId** (manual: https://mosdac.gov.in/downloadapi-manual).
- **Why not live in this build:** there is no keyless
  machine-to-machine search. MOSDAC needs SSO credentials the
  team does not yet have, and Bhoonidhi's API is beta. Adding a
  half-working ISRO path would be worse than an honest catalogue
  entry. **To enable it:** create a free MOSDAC account, put the
  credentials in `.env` (`MOSDAC_USERNAME` / `MOSDAC_PASSWORD`),
  and implement a provider in `backend/providers.py` following
  the MOSDAC download-API manual.
- **Why it still matters:** ISRO guidance (including ISRO
  Space Tutor material, Nov 2026) notes reviewers value Indian data.
  The dataset is therefore listed, described and linked — with
  its auth requirement stated, not hidden.

## 4. USGS EarthExplorer / M2M API

- **What it is:** USGS portal for Landsat and 50+ datasets;
  the M2M API (`https://m2m.cr.usgs.gov/api/api/json/stable/`)
  is its machine-readable sibling.
- **Auth:** free ERS account (https://ers.cr.usgs.gov/register)
  **plus** a separate M2M access grant, requested at
  `ers.cr.usgs.gov/profile/access` and reviewed within
  24–48 business hours; then an application token (shown once,
  for 60 seconds).
- **Why not implemented:** the access grant cannot be obtained
  inside a short demo window, and even the M2M API
  documentation sits behind the ERS login. NASA CMR already
  covers Landsat, so USGS adds friction without adding data.
- **To enable it later:** put `USGS_USERNAME` / `USGS_TOKEN`
  in `.env` and add a provider following the `usgsxplore`
  client pattern.

## 5. What we deliberately did not use

- **Microsoft Planetary Computer STAC** — real and free, and a
  good future addition (Landsat/Sentinel STAC, keyless search),
  but adding a third live provider before the demo was proven
  would have spread testing thin. Noted as a roadmap item.
- **Google Earth Engine** — powerful, but needs a (free) account
  and project setup, and its data is accessed through its own
  processing model rather than a simple catalogue search.
- **Any scraped or unofficial mirror** — no.

## Sources

- NASA CMR Search API docs: https://cmr.earthdata.nasa.gov/search/site/docs/search/api.html
- NASA Earthdata: https://www.earthdata.nasa.gov/
- Copernicus OData docs: https://documentation.dataspace.copernicus.eu/APIs/OData.html
- Copernicus Data Space Ecosystem: https://dataspace.copernicus.eu/
- MOSDAC download API: https://mosdac.gov.in/downloadapi-manual (and https://www.mosdac.gov.in/sites/default/files/docs/MOSDAC_Satellite_Data_Download_API.pdf)
- ISRO / Department of Space, Lok Sabha answer (Aug 2026) on free and open EO data under Indian Space Policy 2023
- USGS M2M / ERS: https://ers.cr.usgs.gov/ , https://m2m.cr.usgs.gov/
- Live verification on 2026-12-21 is recorded in the notes above
  (exact queries and result counts).
