"""Record and read when each data file was really downloaded.

File modification times are unreliable once the repository is cloned (every file then carries the
clone time), so the fetch scripts call ``stamp`` after writing a file and the dashboard reads the
result from ``data/data_manifest.json``. A file without an entry falls back to its modification
time, and the dashboard says so.

No streamlit import here: the fetch scripts use this module too.
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

MANIFEST_FILE = "data_manifest.json"
COSTA_RICA = timezone(timedelta(hours=-6), "CST")
METHOD_DOWNLOAD = "descarga"
METHOD_SNAPSHOT = "instantanea"
METHOD_FILE_TIME = "archivo"
METHOD_TEXT = {
    METHOD_DOWNLOAD: "Registrada al descargar los datos",
    METHOD_SNAPSHOT: "Fecha del archivo, registrada al preparar el repositorio",
    METHOD_FILE_TIME: "Fecha de modificación del archivo local (puede reflejar la copia del repositorio, no la descarga)",
}


def _manifest_path(data_dir: Path) -> Path:
    return Path(data_dir) / MANIFEST_FILE


def load(data_dir: Path) -> dict:
    try:
        with open(_manifest_path(data_dir), encoding="utf-8") as handle:
            content = json.load(handle)
        return content if isinstance(content, dict) else {}
    except (OSError, ValueError):
        return {}


def _write(data_dir: Path, manifest: dict) -> None:
    path = _manifest_path(data_dir)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False), encoding="utf-8")
    os.replace(temporary, path)


def now() -> datetime:
    return datetime.now(COSTA_RICA)


def stamp(paths, method: str = METHOD_DOWNLOAD, when: datetime | None = None) -> None:
    """Record that these files were just written. Never raises: a missing manifest only costs precision."""
    try:
        files = [Path(p) for p in ([paths] if isinstance(paths, (str, Path)) else paths)]
        if not files:
            return
        data_dir = files[0].parent
        manifest = load(data_dir)
        moment = (when or now()).isoformat(timespec="seconds")
        for path in files:
            manifest[path.name] = {"updated_at": moment, "method": method}
        _write(data_dir, manifest)
    except OSError:
        pass


def seed_from_file_times(data_dir: Path) -> list[str]:
    """Register files that have no entry yet, using their modification time (method 'instantanea')."""
    manifest = load(data_dir)
    added = []
    for path in sorted(Path(data_dir).iterdir()):
        if not path.is_file() or path.name == MANIFEST_FILE or path.name in manifest:
            continue
        if path.suffix not in {".parquet", ".csv", ".json"}:
            continue
        stamp_time = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).astimezone(COSTA_RICA)
        manifest[path.name] = {"updated_at": stamp_time.isoformat(timespec="seconds"), "method": METHOD_SNAPSHOT}
        added.append(path.name)
    if added:
        _write(data_dir, manifest)
    return added


def updated(data_dir: Path, filename: str, manifest: dict | None = None) -> tuple[datetime | None, str | None]:
    """(when, method) for one file: manifest entry first, file modification time otherwise."""
    entry = (manifest if manifest is not None else load(data_dir)).get(filename)
    if entry:
        try:
            return datetime.fromisoformat(entry["updated_at"]), entry.get("method", METHOD_SNAPSHOT)
        except (KeyError, ValueError):
            pass
    path = Path(data_dir) / filename
    if path.exists():
        moment = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).astimezone(COSTA_RICA)
        return moment, METHOD_FILE_TIME
    return None, None


if __name__ == "__main__":
    folder = Path(__file__).parent / "data"
    for name in seed_from_file_times(folder):
        print("registrado:", name)
