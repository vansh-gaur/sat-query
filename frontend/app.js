/* SAT Query frontend — no build step, no framework, no map library.
   It only talks to the FastAPI backend on the same origin. */
const $ = (id) => document.getElementById(id);

const SAMPLE_QUERIES = [
  { label: "Sentinel-2 over Mohali, Jan 2026, cloud < 20%", text: "sentinel-2 mohali 2026-01-01..2026-01-31 cloud<20" },
  { label: "MODIS Terra over Punjab, Jan 2026", text: "modis punjab 2026-01-01..2026-01-10" },
  { label: "Landsat 8–9 over Delhi, Dec 2025", text: "landsat-8-9 delhi 2025-12-01..2025-12-31 cloud<10" },
];

async function loadCatalogue() {
  const [datasets, places] = await Promise.all([
    fetch("/api/datasets").then((r) => r.json()),
    fetch("/api/places").then((r) => r.json()),
  ]);
  const ds = $("dataset");
  datasets.forEach((d) => {
    const opt = document.createElement("option");
    opt.value = d.key;
    opt.textContent = `${d.name} — ${d.provider_name}${d.live_search ? "" : " (catalogue only)"}`;
    ds.appendChild(opt);
  });
  ds.value = "sentinel-2";
  const pl = $("place");
  Object.entries(places).forEach(([name, info]) => {
    const opt = document.createElement("option");
    opt.value = name;
    opt.textContent = name.charAt(0).toUpperCase() + name.slice(1);
    opt.dataset.bbox = JSON.stringify(info.bbox);
    pl.appendChild(opt);
  });
  pl.value = "mohali";
  setBboxFromPlace();
  pl.addEventListener("change", setBboxFromPlace);
  const today = new Date();
  const monthAgo = new Date(today);
  monthAgo.setDate(today.getDate() - 30);
  $("end-date").value = today.toISOString().slice(0, 10);
  $("start-date").value = monthAgo.toISOString().slice(0, 10);

  const sq = $("sample-queries");
  SAMPLE_QUERIES.forEach((s, i) => {
    const a = document.createElement("a");
    a.href = "#";
    a.textContent = s.label;
    a.addEventListener("click", (e) => { e.preventDefault(); runTextQuery(s.text); });
    sq.appendChild(a);
    if (i < SAMPLE_QUERIES.length - 1) sq.appendChild(document.createTextNode(" · "));
  });
}

function setBboxFromPlace() {
  const opt = $("place").selectedOptions[0];
  if (!opt || !opt.dataset.bbox) return;
  const [w, s, e, n] = JSON.parse(opt.dataset.bbox);
  $("west").value = w; $("south").value = s; $("east").value = e; $("north").value = n;
}

function readForm() {
  const cloud = $("cloud").value ? Number($("cloud").value) : null;
  return {
    dataset: $("dataset").value,
    start_date: $("start-date").value,
    end_date: $("end-date").value,
    bbox: {
      west: Number($("west").value), south: Number($("south").value),
      east: Number($("east").value), north: Number($("north").value),
    },
    max_cloud_cover: cloud,
    limit: Number($("limit").value) || 10,
    provider: "auto",
    text_query: $("text-query").value || null,
  };
}

async function runQuery(body) {
  $("status").textContent = "Searching… (live provider first; sample data only if it fails)";
  $("warning").hidden = true;
  $("results").innerHTML = "";
  try {
    const resp = await fetch("/api/query", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!resp.ok) {
      const err = await resp.json().catch(() => ({}));
      throw new Error(err.detail || `Server returned ${resp.status}`);
    }
    const data = await resp.json();
    renderResults(data);
  } catch (err) {
    $("status").textContent = `Search failed: ${err.message}. Check the server is running (uvicorn backend.main:app --port 8000).`;
  }
}

function runTextQuery(text) {
  $("text-query").value = text;
  runQuery(readForm());
}

function renderResults(data) {
  const badge = data.source === "live"
    ? '<span class="badge live">LIVE</span>'
    : '<span class="badge sample">SAMPLE</span>';
  $("status").innerHTML =
    `${badge} ${data.count} result(s) via <strong>${data.provider_used}</strong>` +
    ` for <strong>${data.dataset}</strong>` +
    (data.total_hits != null ? ` (catalogue total: ${data.total_hits})` : "") +
    (data.cached ? " · served from cache" : "");
  if (data.warning) {
    $("warning").hidden = false;
    $("warning").textContent = data.warning;
  }
  if (!data.results.length) {
    $("results").innerHTML = "<p>No scenes matched. Widen the date range or bounding box, raise the cloud-cover limit, or try MODIS Terra (daily coverage).</p>";
  } else {
    const rows = data.results.map((g) => `<tr>
      <td><strong>${escapeHtml(g.title)}</strong><br><small>${escapeHtml(g.id)}</small></td>
      <td>${escapeHtml((g.acquisition_start || "").slice(0, 10))}</td>
      <td>${g.cloud_cover == null ? "—" : g.cloud_cover + "%"}</td>
      <td>${g.size_mb == null ? "—" : g.size_mb.toFixed(1) + " MB"}</td>
      <td>${g.download_url ? `<a href="${escapeHtml(g.download_url)}" target="_blank" rel="noopener">download</a>` : "—"}</td>
    </tr>`).join("");
    $("results").innerHTML = `<table><thead><tr><th>Scene</th><th>Date</th><th>Cloud</th><th>Size</th><th>Link</th></tr></thead><tbody>${rows}</tbody></table>`;
  }
  $("json-details").hidden = false;
  $("raw-json").textContent = JSON.stringify(data, null, 2);
}

function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

document.addEventListener("DOMContentLoaded", async () => {
  try {
    const health = await fetch("/health").then((r) => r.json());
    $("health").textContent = `Server OK · ${health.datasets.length} datasets · offline mode: ${health.offline}`;
  } catch {
    $("health").textContent = "Server not reachable — start it with: uvicorn backend.main:app --reload --port 8000";
  }
  await loadCatalogue();
  $("query-form").addEventListener("submit", (e) => { e.preventDefault(); runQuery(readForm()); });
  $("sample-btn").addEventListener("click", () => runTextQuery(SAMPLE_QUERIES[0].text));
});
