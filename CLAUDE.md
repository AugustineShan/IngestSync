# IngestSync

> Obsidian Wiki Ingest incremental management tool — a pre-filter layer that generates `ingest` commands for [claude-obsidian](https://github.com/ericpreisler/claude-obsidian).

## Overview

IngestSync assists the claude-obsidian workflow:
- Scans Obsidian vault source directories, compares with `.raw/` archive, finds un-ingested `.md` files
- Frontend displays pending files with grouping, filtering, and selection
- Generates `ingest <path>` command text ready to paste into Claude Code
- Organizes `.raw/` directory structure to mirror source directories

**Core logic**: File exists in `.raw/<mapped-dir>/` → ingested; not found → pending.

## Tech Stack

- **Backend**: Python 3.10+ / FastAPI / Uvicorn
- **Frontend**: Vue 3 CDN + vanilla CSS (single `frontend/index.html`, no build tools)
- **Config**: `config.json` (vault root path, source map, prompt suffix)
- **No database**: filesystem (`.raw/` directory) is the source of truth

## Project Structure

```
IngestSync/
├── main.py              ← FastAPI backend (all APIs)
├── config.example.json  ← Configuration template
├── frontend/
│   └── index.html       ← Vue 3 single-file frontend
├── requirements.txt     ← fastapi, uvicorn
├── start.bat            ← Windows startup script (port 8765)
└── start.sh             ← Linux/Mac startup script
```

## Configuration

Copy `config.example.json` to `config.json` and edit:

```json
{
  "vault_root": "/path/to/your/obsidian/vault",
  "source_map": {
    "Chats": "chats",
    "Diary": "diary",
    "Essay": "essay",
    "Active": "active"
  },
  "prompt_suffix": ""
}
```

- **vault_root**: Absolute path to your Obsidian vault. Also supports `VAULT_ROOT` environment variable.
- **source_map**: Maps vault source directories to `.raw/` subdirectories. Override to match your vault structure. Keys are source directory names, values are the lowercase `.raw/` subdirectory names.
- **prompt_suffix**: Optional text appended to generated ingest commands (e.g., additional instructions).

## Vault Directory Convention

```
<vault_root>/
├── Chats/                    → .raw/chats/
├── Diary/                    → .raw/diary/
├── Essay/                    → .raw/essay/
├── Active/                   → .raw/active/
└── .raw/                     ← claude-obsidian archive directory
```

Mapping rule: source directory name lowercased, subpaths preserved (case-insensitive matching).

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | Serve frontend page |
| GET | `/api/config` | Get current config (vault_root + source_map) |
| POST | `/api/config` | Save vault path (validates directory exists) |
| POST | `/api/scan` | Scan for pending files |
| POST | `/api/generate` | Generate ingest command text |
| GET | `/api/history` | Get scan history |
| POST | `/api/organize-raw` | Organize `.raw/` directory structure |

## Startup

```bash
# Install dependencies
pip install -r requirements.txt

# Configure
cp config.example.json config.json
# Edit config.json with your vault path

# Run (Windows)
start.bat

# Run (Linux/Mac)
chmod +x start.sh && ./start.sh

# Or manually
uvicorn main:app --reload --port 8765
# Open http://localhost:8765
```

## Development Notes

- Scans only `.md` files, ignores files starting with `.`
- Windows path separators `\` and `/` are both supported
- Generated ingest paths use `/` separators (relative to vault root)
- `.raw/` subdirectories are auto-created if missing
- Source directories that don't exist are handled gracefully
- History keeps last 100 entries
- Long file lists use batch loading (20 per batch) + keyword filtering
- UI is in Chinese, minimal style
