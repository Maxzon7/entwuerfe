"""
Local saved-scenarios library filesystem helpers
(`ui_sandbox/Combined_sandbox/scenarios/library_io.py`).
"""

from __future__ import annotations

import json
import os
import re
from typing import Any, Dict, List, Optional
import zipfile


SCENARIO_BUNDLE_FORMAT = "drac_combined_scenario_bundle"
SCENARIO_BUNDLE_VERSION = "1.0"
SCENARIO_FILE_EXT = ".dracscen"
DEFAULT_SAVED_SCENARIOS_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "saved_scenarios",
)


def sanitize_scenario_filename(name: str) -> str:
    """Converts a human scenario name into a safe `.dracscen` filename."""
    clean = re.sub(r"[^a-zA-Z0-9._-]+", "_", (name or "").strip()).strip("._-")
    if not clean:
        clean = "combined_scenario"
    if not clean.lower().endswith(SCENARIO_FILE_EXT):
        clean += SCENARIO_FILE_EXT
    return clean


def list_library_scenarios(library_dir: Optional[str] = None) -> List[Dict[str, Any]]:
    """Lists saved `.dracscen` files by reading only `manifest.json` from each archive."""
    target_dir = library_dir or DEFAULT_SAVED_SCENARIOS_DIR
    if not os.path.isdir(target_dir):
        return []
    entries: List[Dict[str, Any]] = []
    for fname in os.listdir(target_dir):
        if not fname.lower().endswith(SCENARIO_FILE_EXT):
            continue
        fpath = os.path.join(target_dir, fname)
        if not os.path.isfile(fpath):
            continue
        meta: Dict[str, Any] = {}
        try:
            with zipfile.ZipFile(fpath, mode="r") as zf:
                if "manifest.json" in zf.namelist():
                    meta = json.loads(zf.read("manifest.json").decode("utf-8"))
        except Exception:
            continue
        entries.append(
            {
                "filename": fname,
                "path": fpath,
                "name": str(meta.get("scenario_name") or os.path.splitext(fname)[0]),
                "created_at": str(meta.get("created_at") or ""),
                "load_label": str(meta.get("load_label") or ""),
                "size_kb": round(os.path.getsize(fpath) / 1024.0, 1),
                "mtime": os.path.getmtime(fpath),
            }
        )
    entries.sort(key=lambda item: (item["created_at"], item["mtime"]), reverse=True)
    return entries


def save_bundle_to_library(
    bundle_bytes: bytes,
    scenario_name: str,
    library_dir: Optional[str] = None,
) -> str:
    """Writes `.dracscen` bundle bytes into `library_dir` and returns the saved filename."""
    target_dir = library_dir or DEFAULT_SAVED_SCENARIOS_DIR
    os.makedirs(target_dir, exist_ok=True)
    fname = sanitize_scenario_filename(scenario_name)
    fpath = os.path.join(target_dir, fname)
    with open(fpath, "wb") as handle:
        handle.write(bundle_bytes)
    return fname


def load_bundle_from_library(filename: str, library_dir: Optional[str] = None) -> bytes:
    """Reads `.dracscen` bytes for `filename` safely from `library_dir`."""
    target_dir = os.path.abspath(library_dir or DEFAULT_SAVED_SCENARIOS_DIR)
    safe_name = os.path.basename(filename)
    fpath = os.path.abspath(os.path.join(target_dir, safe_name))
    if os.path.commonpath([target_dir, fpath]) != target_dir or not os.path.isfile(fpath):
        raise FileNotFoundError(f"Saved scenario not found: {safe_name}")
    with open(fpath, "rb") as handle:
        return handle.read()


def delete_bundle_from_library(filename: str, library_dir: Optional[str] = None) -> bool:
    """Deletes `filename` from `library_dir`; returns True if deleted."""
    target_dir = os.path.abspath(library_dir or DEFAULT_SAVED_SCENARIOS_DIR)
    safe_name = os.path.basename(filename)
    fpath = os.path.abspath(os.path.join(target_dir, safe_name))
    if os.path.commonpath([target_dir, fpath]) == target_dir and os.path.isfile(fpath):
        os.remove(fpath)
        return True
    return False
