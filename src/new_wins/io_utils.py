from __future__ import annotations

import csv
import json
import time
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from typing import Iterable, Mapping


USER_AGENT = "new-wins-research/0.1 (public baseball data research)"


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def fetch_bytes(url: str, pause_seconds: float = 0.0) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=120) as response:
        data = response.read()
    if pause_seconds:
        time.sleep(pause_seconds)
    return data


def download(url: str, dest: Path, overwrite: bool = False) -> Path:
    ensure_dir(dest.parent)
    if dest.exists() and not overwrite:
        return dest
    dest.write_bytes(fetch_bytes(url))
    return dest


def url_join(base: str, href: str) -> str:
    return urllib.parse.urljoin(base, href)


def iter_zip_text(zip_path: Path, suffixes: tuple[str, ...]) -> Iterable[tuple[str, str]]:
    with zipfile.ZipFile(zip_path) as zf:
        for name in sorted(zf.namelist()):
            if name.endswith("/") or not name.lower().endswith(suffixes):
                continue
            data = zf.read(name)
            yield name, data.decode("latin-1").replace("\r\n", "\n").replace("\r", "\n")


def write_csv(path: Path, rows: Iterable[Mapping[str, object]], fieldnames: list[str]) -> None:
    ensure_dir(path.parent)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: row.get(field, "") for field in fieldnames})


def read_json(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, value: object) -> None:
    ensure_dir(path.parent)
    path.write_text(json.dumps(value, indent=2, sort_keys=True), encoding="utf-8")
