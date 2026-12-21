# 60-second demo script — SAT Query

**Golden rule:** demo the query that is most likely to work live,
and have the fallback ready before you need it. Rehearse this
exact sequence out loud with a timer.

## Before the demo (5 minutes)

1. Start the server: `./run.sh` (Linux/macOS) or `run.bat`
   (Windows). Open http://127.0.0.1:8000/ and confirm the
   header says "Server OK".
2. Run the golden-path query once (below) and confirm results
   appear. If they say SAMPLE, check the network — the demo
   still works, but say so out loud (see "If it fails" below).
3. Keep `sample_queries.json` open in a second tab as a backup.

## The 60 seconds (say this, do this)

| Time | Say | Do |
|---|---|---|
| 0–10 s | "Finding the right satellite scene is the hard part — the data is free, discovery isn't. SAT Query asks in plain words: which scenes exist for this place, in these dates, with this much cloud?" | Show the home page. |
| 10–30 s | "Sentinel-2 over Mohali, January 2026, less than 20% cloud —" | Type `sentinel-2 mohali 2026-01-01..2026-01-31 cloud<20` and press Search. |
| 30–45 s | "These are real catalogue results — date, cloud cover, size, download link — from NASA CMR and Copernicus, no account needed to search." | Point at the LIVE badge, a result row, and the download link. |
| 45–55 s | "And the most reliable one for a demo: MODIS is daily, so a narrow window still returns scenes." | Run the MODIS sample query (`modis punjab 2026-01-01..2026-01-10`). |
| 55–60 s | "If the Wi-Fi dies, it falls back to clearly-labelled sample data and says so — we never present sample data as real." | Close: "Search first, download later." |

## The golden-path query (most reliable live)

```
modis punjab 2026-01-01..2026-01-10
```

Why this one: MODIS Terra (MOD09GA) is daily, so almost any
10-day window over Punjab returns granules from NASA CMR —
verified live on 2026-12-21. Sentinel-2 and Landsat revisit
every 5–16 days, so a narrow window can legitimately return
zero scenes; that is correct behaviour, but a bad demo moment.
Use Sentinel-2 second, with a 30-day window.

## If it fails live

1. **Do not debug on stage.** Say: "The live provider is
   unreachable from this network, so here is the labelled
   fallback" — and run the same query with
   `SAT_QUERY_OFFLINE=true` (restart the server) or just let
   the automatic fallback trigger.
2. Point at the **SAMPLE** badge and the warning text. Reviewers
   respect honesty about this far more than a silent fake.
3. Show the raw JSON (`Raw JSON response` toggle) — it says
   `"source": "sample"` in plain text.

## Questions reviewers are likely to ask (and short answers)

- **"Where does the data come from?"** — NASA CMR (Landsat,
  MODIS) and Copernicus (Sentinel). Both keyless for search;
  download needs a free account. ISRO MOSDAC is listed, and
  the README says exactly what credential it needs.
- **"Why not just use Google Earth Engine?"** — Earth Engine
  needs an account and project setup; our search works for a
  first-time user with zero setup.
- **"What if there are no results?"** — That is a correct
  answer, not a bug: no scene may exist for that place and
  window. The UI says so and suggests widening the window or
  trying MODIS.
- **"Can I download the image?"** — The results carry download
  links; downloading needs the relevant free account (Earthdata
  Login / CDSE). The app is a search system, not a downloader —
  that is the stated limitation in the README.
- **"Why is the UI not React?"** — A React build is a failure
  point on a demo machine. The API is framework-agnostic, so a
  React frontend can be added later without touching the backend.
