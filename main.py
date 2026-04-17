"""IngestSync — Obsidian Wiki Ingest incremental management tool"""

import json
import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"
HISTORY_PATH = BASE_DIR / "scan_history.json"
FRONTEND_DIR = BASE_DIR / "frontend"

# ---------------------------------------------------------------------------
# Source → .raw/ mapping (defaults, overridable via config.json)
# ---------------------------------------------------------------------------
DEFAULT_SOURCE_MAP: dict[str, str] = {}

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def load_config() -> dict:
    if not CONFIG_PATH.exists():
        cfg = {}
    else:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg = json.load(f)
    # Environment variable overrides file
    env_vault = os.environ.get("VAULT_ROOT")
    if env_vault:
        cfg["vault_root"] = env_vault
    return cfg


def get_source_map() -> dict[str, str]:
    """Return source map from config, falling back to defaults."""
    cfg = load_config()
    user_map = cfg.get("source_map")
    if user_map and isinstance(user_map, dict):
        return user_map
    return DEFAULT_SOURCE_MAP


def save_config(data: dict) -> None:
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def load_history() -> list:
    if not HISTORY_PATH.exists():
        return []
    with open(HISTORY_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def save_history(history: list) -> None:
    with open(HISTORY_PATH, "w", encoding="utf-8") as f:
        json.dump(history, f, indent=2, ensure_ascii=False)


def _relative_parts(path: Path, base: Path) -> str:
    """Return forward-slash relative path from *base* to *path*."""
    return str(path.relative_to(base)).replace("\\", "/")


def _ci_exists(raw_dir: Path, rel: str) -> bool:
    """Case-insensitive existence check for a file under *raw_dir*."""
    target = raw_dir / rel.replace("/", os.sep)
    if target.exists():
        return True
    # Fallback: walk and compare lowercased filenames
    name = Path(rel).name.lower()
    parent_str = str(Path(rel).parent).replace("/", os.sep)
    parent = raw_dir / parent_str
    if parent.exists():
        for entry in parent.iterdir():
            if entry.name.lower() == name:
                return True
    return False


def scan_source(vault: Path, source_name: str, raw_sub: str) -> list[dict]:
    """Scan one source directory and return pending (not in .raw/) files."""
    source_dir = vault / source_name
    raw_dir = vault / ".raw" / raw_sub
    if not source_dir.exists():
        return []
    if not raw_dir.exists():
        raw_dir.mkdir(parents=True, exist_ok=True)

    pending: list[dict] = []
    for root, _dirs, files in os.walk(source_dir):
        root_path = Path(root)
        for fname in files:
            if not fname.endswith(".md"):
                continue
            if fname.startswith("."):
                continue
            full = root_path / fname
            rel = _relative_parts(full, source_dir)
            if not _ci_exists(raw_dir, rel):
                pending.append({
                    "path": f"{source_name}/{rel}",
                    "relative": rel,
                })
    # Sort by relative path for stable output
    pending.sort(key=lambda f: f["relative"].lower())
    return pending


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------

class ConfigPayload(BaseModel):
    vault_root: Optional[str] = None
    source_map: Optional[dict[str, str]] = None


class GeneratePayload(BaseModel):
    files: Optional[list[str]] = None


# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

app = FastAPI(title="IngestSync")


@app.get("/", response_class=HTMLResponse)
async def index():
    html_path = FRONTEND_DIR / "index.html"
    if not html_path.exists():
        raise HTTPException(404, "frontend/index.html not found")
    return HTMLResponse(html_path.read_text(encoding="utf-8"))


# ---- Config ---------------------------------------------------------------

@app.get("/api/config")
async def get_config():
    cfg = load_config()
    return {
        "vault_root": cfg.get("vault_root", ""),
        "source_map": get_source_map(),
    }


@app.post("/api/config")
async def set_config(payload: ConfigPayload):
    cfg = load_config()
    if payload.vault_root is not None:
        p = Path(payload.vault_root)
        if not p.exists():
            raise HTTPException(400, f"Directory not found: {payload.vault_root}")
        cfg["vault_root"] = str(p)
    if payload.source_map is not None:
        cfg["source_map"] = payload.source_map
    save_config(cfg)
    return {"ok": True}


# ---- Scan -----------------------------------------------------------------

@app.post("/api/scan")
async def scan():
    cfg = load_config()
    vault = Path(cfg["vault_root"])
    if not vault.exists():
        raise HTTPException(400, f"Vault 目录不存在: {cfg['vault_root']}")

    by_source: dict = {}
    total = 0
    for src_name, raw_sub in get_source_map().items():
        files = scan_source(vault, src_name, raw_sub)
        if files:
            by_source[src_name] = {"count": len(files), "files": files}
            total += len(files)
        else:
            by_source[src_name] = {"count": 0, "files": []}

    return {
        "total_pending": total,
        "by_source": by_source,
        "scanned_at": datetime.now().isoformat(timespec="seconds"),
    }


# ---- Generate -------------------------------------------------------------

@app.post("/api/generate")
async def generate(payload: GeneratePayload):
    cfg = load_config()
    vault = Path(cfg["vault_root"])

    # If files list is provided, use it directly
    if payload.files:
        selected = payload.files
    else:
        # Re-scan to get all pending
        all_pending: list[str] = []
        for src_name, raw_sub in get_source_map().items():
            for f in scan_source(vault, src_name, raw_sub):
                all_pending.append(f["path"])
        selected = all_pending

    lines = [f"ingest {p}" for p in selected]
    suffix = cfg.get("prompt_suffix", "")
    if suffix:
        lines.append(suffix)
    prompt = "\n".join(lines)

    # Save to history
    history = load_history()
    now = datetime.now()
    entry = {
        "id": now.strftime("%Y%m%d-%H%M%S"),
        "scanned_at": now.isoformat(timespec="seconds"),
        "total_pending": len(selected),
        "generated_count": len(selected),
        "files": selected,
    }
    history.insert(0, entry)
    # Keep last 100 entries
    history = history[:100]
    save_history(history)

    return {"prompt": prompt, "count": len(selected)}


# ---- History ---------------------------------------------------------------

@app.get("/api/history")
async def get_history():
    return load_history()


# ---- Organize .raw/ --------------------------------------------------------

def _organize_raw_sub(raw_dir: Path, source_dir: Path, raw_sub: str, src_name: str):
    """Organize one .raw/ subdirectory to mirror its source."""
    organized: list[dict] = []
    ambiguous: list[dict] = []
    skipped = 0

    if not raw_dir.exists() or not source_dir.exists():
        return organized, ambiguous, skipped

    # Build source filename → [relative paths] index
    source_index: dict[str, list[str]] = {}
    for root, _dirs, files in os.walk(source_dir):
        for f in files:
            if not f.endswith(".md") or f.startswith("."):
                continue
            full = Path(root) / f
            rel = _relative_parts(full, source_dir)
            source_index.setdefault(f, []).append(rel)

    # Scan ALL .md files recursively in .raw/ subdirectory
    for root, _dirs, files in os.walk(raw_dir):
        for f in files:
            if not f.endswith(".md") or f.startswith("."):
                continue

            current = Path(root) / f
            current_rel = _relative_parts(current, raw_dir)

            matches = source_index.get(f)
            if matches is None:
                # No source match → skip
                skipped += 1
                continue

            if len(matches) > 1:
                # Multiple matches → ambiguous
                ambiguous.append({
                    "filename": f,
                    "current": f".raw/{raw_sub}/{current_rel}",
                    "candidates": [f"{src_name}/{m}" for m in matches],
                })
                continue

            # Unique match → check if already at correct path
            correct_rel = matches[0]
            if current_rel.lower() == correct_rel.lower():
                # Already in correct location
                skipped += 1
                continue

            # Move to correct location
            dest = raw_dir / correct_rel.replace("/", os.sep)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(current), str(dest))
            organized.append({
                "from": f".raw/{raw_sub}/{current_rel}",
                "to": f".raw/{raw_sub}/{correct_rel}",
            })

    return organized, ambiguous, skipped


@app.post("/api/organize-raw")
async def organize_raw():
    cfg = load_config()
    vault = Path(cfg["vault_root"])
    if not vault.exists():
        raise HTTPException(400, f"Vault 目录不存在: {cfg['vault_root']}")

    all_organized: list[dict] = []
    all_ambiguous: list[dict] = []
    total_skipped = 0

    for src_name, raw_sub in get_source_map().items():
        raw_dir = vault / ".raw" / raw_sub
        source_dir = vault / src_name
        organized, ambiguous, skipped = _organize_raw_sub(
            raw_dir, source_dir, raw_sub, src_name
        )
        all_organized.extend(organized)
        all_ambiguous.extend(ambiguous)
        total_skipped += skipped

    return {
        "organized": all_organized,
        "organized_count": len(all_organized),
        "ambiguous": all_ambiguous,
        "ambiguous_count": len(all_ambiguous),
        "skipped": total_skipped,
        "all_clean": len(all_organized) == 0 and len(all_ambiguous) == 0,
    }
