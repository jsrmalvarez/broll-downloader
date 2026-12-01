# B-roll Downloader (MVP)

Hexagonal (ports & adapters) Python app for searching stock b-roll, previewing, marking, and downloading — starting with **Vecteezy** behind a platform port.

**Default mode is mock/offline.** Switch the GUI **Mode** control to **live** to hit Vecteezy over the network (free videos only, isolated session per download).

## Stack

- **Python 3.11+**
- **FastAPI** — REST API + static GUI
- **MCP (Python SDK)** — agent tools
- **pytest** — offline unit/API tests

## Layout

```
src/broll_downloader/
  domain/           # models
  ports/            # interfaces (search, download, media, settings, browser)
  application/      # use cases (BrollService)
  adapters/         # mock/stub implementations, REST, MCP, web GUI
  composition.py    # wiring
fixtures/           # mock Vecteezy catalog + SVG thumbnails
tests/
data/               # runtime settings (gitignored)
```

## Setup

With [uv](https://github.com/astral-sh/uv) (recommended):

```bash
cd /home/jsrmalvarez/trabajo/broll_downloader
uv venv .venv
source .venv/bin/activate
uv pip install -e ".[dev]"
```

Or with stdlib venv + pip (requires `python3-venv` on Debian/Ubuntu):

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Run GUI + REST API

```bash
broll-api
# or: python -m broll_downloader.adapters.rest.app
```

Open http://127.0.0.1:8000

- Search (e.g. `loop cassette`)
- Preview opens the Vecteezy page in your browser
- Mark / unmark results
- Settings: download folder, min resolution (default 1080p), pause between downloads (default 10s; saved on download)
- Download marked (writes mock placeholder files)

### Useful API routes

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/api/search` | `{ "query": "loop cassette" }` |
| POST | `/api/mark` | `{ "video_id": "..." }` |
| GET | `/api/marked` | list queue |
| POST | `/api/downloads` | start downloads |
| GET/PUT | `/api/settings` | global settings |
| GET | `/api/videos/{id}/info` | media info (after download) |
| POST | `/api/videos/{id}/frame` | `{ "percent": 25 }` |

## Run MCP server

```bash
broll-mcp
# or: python -m broll_downloader.adapters.mcp.server
```

Tools: `search_videos`, `get_thumbnail`, `mark_for_download`, `unmark`, `list_marked`, `start_downloads`, `get_video_info`, `get_frame_at_percent`, `get_settings`, `update_settings`, `open_video_in_browser`.

### Cursor wiring

This repo includes [`.cursor/mcp.json`](.cursor/mcp.json) so Cursor can launch the local stdio server:

```json
{
  "mcpServers": {
    "broll-downloader": {
      "command": "${workspaceFolder}/.venv/bin/broll-mcp",
      "args": []
    }
  }
}
```

After install (`uv pip install -e ".[dev]"`), reload MCP / restart Cursor Agents. Confirm under **Customize → MCP** that `broll-downloader` is enabled.

## Tests

```bash
pytest
```

All tests are offline (fixtures + mocks).

## Mocked vs next phase

| Concern | Mock | Live |
|---------|------|------|
| Vecteezy search | `MockVecteezySearch` (fixtures) | `VecteezySearch` (HTML parse + size enrichment) |
| Downloads | `MockDownloader` (`.mp4.mock`) | `VecteezyDownloader` (fresh HTTP session, free tiers) |
| Media info / frames | `MockMediaAnalyzer` | Still mock (ffprobe next) |
| Settings | JSON under `data/` | Same |
| Browser preview | stdlib `webbrowser` | Same |

Toggle mode in the GUI or `PUT /api/settings` with `"mock_mode": false`. Live mode skips Pro-locked assets and only offers free sizes meeting **Min res**.
