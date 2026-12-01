const marked = new Map(); // id -> video
let searchResults = [];
const SEARCH_HISTORY_MAX = 20;
const searchHistory = [];

const $ = (id) => document.getElementById(id);

async function api(path, options = {}) {
  const res = await fetch(`/api${path}`, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (!res.ok) {
    const detail = await res.json().catch(() => ({}));
    throw new Error(detail.detail || res.statusText);
  }
  return res.json();
}

function clearTrace() {
  const el = $("status");
  el.hidden = true;
  el.innerHTML = "";
}

function showStatus(text) {
  const el = $("status");
  if (!text) {
    clearTrace();
    return;
  }
  el.hidden = false;
  el.textContent = text;
}

function appendTrace(text, cls = "") {
  const el = $("status");
  el.hidden = false;
  const line = document.createElement("div");
  line.className = "trace" + (cls ? ` ${cls}` : "");
  line.textContent = text;
  el.appendChild(line);
  return line;
}

function setTraceLine(line, text, cls = "") {
  line.textContent = text;
  line.className = "trace" + (cls ? ` ${cls}` : "");
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function applyMode(settings) {
  const mode = settings.mock_mode ? "mock" : "live";
  $("mode-select").value = mode;
  $("mode-badge").textContent = mode;
  return mode;
}

async function loadSettings() {
  const s = await api("/settings");
  $("download-folder").value = s.download_folder;
  $("min-resolution").value = s.min_resolution;
  $("pause-seconds").value = s.pause_between_downloads_seconds;
  applyMode(s);
  return s;
}

async function persistSettings() {
  return api("/settings", {
    method: "PUT",
    body: JSON.stringify({
      download_folder: $("download-folder").value,
      min_resolution: $("min-resolution").value,
      pause_between_downloads_seconds: Number($("pause-seconds").value),
      mock_mode: $("mode-select").value === "mock",
    }),
  });
}

function updateMarkedCount() {
  $("marked-heading").textContent = `${marked.size} marked`;
  $("download-btn").disabled = marked.size === 0;
  $("unmark-all").disabled = marked.size === 0;
}

function visibleResults() {
  return searchResults.filter((v) => !marked.has(v.id));
}

function updateDivider() {
  $("results-divider").hidden = !(marked.size > 0 && visibleResults().length > 0);
}

function escapeHtml(s) {
  return s.replace(/[&<>"']/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]
  ));
}

function rememberSearch(term) {
  const cleaned = term.trim();
  if (!cleaned) return;
  const idx = searchHistory.findIndex((t) => t.toLowerCase() === cleaned.toLowerCase());
  if (idx >= 0) searchHistory.splice(idx, 1);
  searchHistory.unshift(cleaned);
  if (searchHistory.length > SEARCH_HISTORY_MAX) {
    searchHistory.length = SEARCH_HISTORY_MAX;
  }
  renderSearchHistory();
}

function removeSearchHistory(term) {
  const idx = searchHistory.findIndex((t) => t === term);
  if (idx >= 0) searchHistory.splice(idx, 1);
  renderSearchHistory();
}

function renderSearchHistory() {
  const root = $("search-history");
  root.innerHTML = "";
  if (!searchHistory.length) {
    root.hidden = true;
    return;
  }
  for (const term of searchHistory) {
    const row = document.createElement("div");
    row.className = "search-history-item";

    const pick = document.createElement("button");
    pick.type = "button";
    pick.className = "term";
    pick.textContent = term;
    pick.onclick = () => {
      $("query").value = term;
      hideSearchHistory();
      doSearch().catch((e) => showStatus(String(e)));
    };

    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "remove";
    remove.setAttribute("aria-label", `Remove ${term}`);
    remove.textContent = "×";
    remove.onclick = (e) => {
      e.stopPropagation();
      removeSearchHistory(term);
      if (!searchHistory.length) hideSearchHistory();
    };

    row.append(pick, remove);
    root.appendChild(row);
  }
}

function showSearchHistory() {
  if (!searchHistory.length) {
    $("search-history").hidden = true;
    return;
  }
  renderSearchHistory();
  $("search-history").hidden = false;
}

function hideSearchHistory() {
  $("search-history").hidden = true;
}

function makeCard(v, { forceMarked = false } = {}) {
  const isMarked = forceMarked || marked.has(v.id);
  const card = document.createElement("article");
  card.className = "card" + (isMarked ? " marked" : "");
  card.innerHTML = `
    <img src="${v.thumbnail_url}" alt="" />
    <div class="meta">
      <div class="title">${escapeHtml(v.title)}</div>
      <div class="res">${v.resolution_height}p · ${v.aspect_ratio}</div>
      <div class="actions">
        <button type="button" data-act="preview" class="secondary">Preview</button>
        <button type="button" data-act="mark" class="${isMarked ? "danger" : ""}">${
          isMarked ? "Unmark" : "Mark"
        }</button>
      </div>
    </div>`;
  card.querySelector('[data-act="preview"]').onclick = async () => {
    await api(`/open/${encodeURIComponent(v.id)}`, { method: "POST" });
    showStatus(`Opened ${v.page_url}`);
  };
  card.querySelector('[data-act="mark"]').onclick = async () => {
    if (marked.has(v.id)) {
      await api("/unmark", { method: "POST", body: JSON.stringify({ video_id: v.id }) });
      marked.delete(v.id);
    } else {
      const video = await api("/mark", {
        method: "POST",
        body: JSON.stringify({ video_id: v.id }),
      });
      marked.set(video.id, video);
    }
    refreshLists();
  };
  return card;
}

function renderMarked() {
  const panel = $("marked-panel");
  const root = $("marked-grid");
  root.innerHTML = "";
  const videos = [...marked.values()];
  panel.hidden = videos.length === 0;
  for (const v of videos) {
    root.appendChild(makeCard(v, { forceMarked: true }));
  }
  updateMarkedCount();
  updateDivider();
}

function renderResults(videos = searchResults) {
  searchResults = videos;
  const root = $("results");
  root.innerHTML = "";
  const visible = visibleResults();
  if (!videos.length) {
    showStatus("No results");
    updateDivider();
    return;
  }
  clearTrace();
  for (const v of visible) {
    root.appendChild(makeCard(v));
  }
  updateDivider();
}

function refreshLists() {
  renderMarked();
  if (searchResults.length) {
    renderResults(searchResults);
  } else {
    updateDivider();
  }
}

async function doSearch() {
  const query = $("query").value.trim();
  if (!query) return;
  hideSearchHistory();
  rememberSearch(query);

  const btn = $("search-btn");
  btn.disabled = true;
  clearTrace();
  appendTrace("Search started…");

  try {
    const res = await fetch("/api/search/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ query }),
    });
    if (!res.ok) {
      const detail = await res.json().catch(() => ({}));
      throw new Error(detail.detail || res.statusText);
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let enrichLine = null;
    let videos = [];

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const parts = buffer.split("\n");
      buffer = parts.pop() || "";

      for (const raw of parts) {
        if (!raw.trim()) continue;
        const ev = JSON.parse(raw);

        if (ev.event === "start") {
          appendTrace(`Mode ${ev.mode} · min ${ev.min_resolution}`);
          appendTrace(`Query “${ev.query}”`);
        } else if (ev.event === "fetching_listing") {
          appendTrace(ev.url ? `GET ${ev.url}` : `Listing (${ev.source || "remote"})`);
        } else if (ev.event === "listed") {
          appendTrace(`Listed ${ev.count} free candidates`);
        } else if (ev.event === "enriching_start") {
          enrichLine = appendTrace(`Checking resolutions 0/${ev.total}`);
        } else if (ev.event === "enriching") {
          const label = ev.ok
            ? `${ev.done}/${ev.total}: ${ev.title} → ${ev.resolution_height}p`
            : `${ev.done}/${ev.total}: ${ev.title} failed`;
          if (enrichLine) {
            setTraceLine(enrichLine, label, ev.ok ? "" : "err");
          } else {
            enrichLine = appendTrace(label, ev.ok ? "" : "err");
          }
        } else if (ev.event === "enriched") {
          appendTrace(`Resolved ${ev.count}/${ev.total}`);
        } else if (ev.event === "filtering") {
          appendTrace(
            `Filter ≥ ${ev.min_resolution} from ${ev.candidates} candidates`
          );
        } else if (ev.event === "done") {
          appendTrace(`Keep ${ev.count}`);
        } else if (ev.event === "result") {
          videos = ev.videos || [];
          appendTrace(`Done · ${videos.length} shown`);
        } else if (ev.event === "error") {
          appendTrace(ev.message || "Search failed", "err");
          throw new Error(ev.message || "Search failed");
        }
      }
    }

    renderResults(videos);
    renderMarked();
  } finally {
    btn.disabled = false;
  }
}

async function waitWithCountdown(seconds) {
  const total = Number(seconds) || 0;
  if (total <= 0) return;
  let left = Math.ceil(total);
  const line = appendTrace(`Waiting ${left}s…`);
  while (left > 0) {
    await sleep(1000);
    left -= 1;
    setTraceLine(line, left > 0 ? `Waiting ${left}s…` : `Waiting ${total}s done`);
  }
}

async function doDownload() {
  if (!marked.size) {
    showStatus("Nothing marked");
    return;
  }

  const btn = $("download-btn");
  btn.disabled = true;
  clearTrace();

  try {
    const settings = await persistSettings();
    $("download-folder").value = settings.download_folder;
    $("min-resolution").value = settings.min_resolution;
    $("pause-seconds").value = settings.pause_between_downloads_seconds;

    const queue = await api("/marked");
    const pause = Number(settings.pause_between_downloads_seconds) || 0;

    for (let i = 0; i < queue.length; i += 1) {
      const video = queue[i];
      const pending = appendTrace(`Downloading ${video.title}…`);
      await sleep(0);

      let downloaded = false;
      try {
        const job = await api("/downloads/one", {
          method: "POST",
          body: JSON.stringify({ video_id: video.id }),
        });

        if (job.status === "skipped") {
          setTraceLine(
            pending,
            `${video.title}: already exists` +
              (job.output_path ? ` → ${job.output_path}` : ""),
            "warn"
          );
        } else if (job.status === "failed") {
          setTraceLine(
            pending,
            `${video.title}: failed` + (job.error ? ` (${job.error})` : ""),
            "err"
          );
        } else {
          downloaded = true;
          setTraceLine(
            pending,
            `${video.title}: completed` +
              (job.output_path ? ` → ${job.output_path}` : ""),
            "ok"
          );
        }
      } catch (err) {
        setTraceLine(pending, `${video.title}: failed (${err.message || err})`, "err");
      }

      // Wait only after a real download; existing files skip straight to next.
      if (downloaded && i < queue.length - 1) {
        await waitWithCountdown(pause);
      }
    }
  } finally {
    btn.disabled = marked.size === 0;
  }
}

async function openFolder() {
  await persistSettings();
  const res = await api("/settings/open-folder", { method: "POST" });
  showStatus(`Opened ${res.path}`);
}

async function unmarkAll() {
  await api("/unmark-all", { method: "POST" });
  marked.clear();
  refreshLists();
}

$("open-folder").onclick = () => openFolder().catch((e) => showStatus(String(e)));
$("search-btn").onclick = () => doSearch().catch((e) => showStatus(String(e)));
$("download-btn").onclick = () => doDownload().catch((e) => showStatus(String(e)));
$("unmark-all").onclick = () => unmarkAll().catch((e) => showStatus(String(e)));
$("mode-select").onchange = () => {
  persistSettings()
    .then((s) => {
      applyMode(s);
      showStatus(s.mock_mode ? "Mock mode" : "Live mode (Vecteezy network)");
    })
    .catch((e) => showStatus(String(e)));
};

const queryInput = $("query");
queryInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter") {
    e.preventDefault();
    doSearch().catch((err) => showStatus(String(err)));
  } else if (e.key === "Escape") {
    hideSearchHistory();
  }
});
queryInput.addEventListener("focus", () => showSearchHistory());
queryInput.addEventListener("click", () => showSearchHistory());

document.addEventListener("click", (e) => {
  const field = document.querySelector(".search-field");
  if (field && !field.contains(e.target)) hideSearchHistory();
});

loadSettings()
  .then(() => api("/marked"))
  .then((list) => {
    list.forEach((v) => marked.set(v.id, v));
    renderMarked();
  })
  .catch((e) => showStatus(String(e)));
