"""El historial: archivos .jsonl.gz con una línea por subasta y hora.

  history/snap-AAAA-MM-DD.jsonl.gz   fotos de Blizzard de ese día (UTC):
      {"t": 1797897600, "h": "pvp-forever-eu/alliance", "i": {"2318": [precio, cantidad], ...}}
  history/baseline.jsonl.gz          base importada de WoWAuctions:
      {"h": "pvp-forever-eu/alliance", "i": 2318, "p": [[t, precio, cantidad], ...]}

Cada hora se añade un bloque gzip nuevo al final del archivo del día (gzip permite concatenarlos).
"""
from __future__ import annotations

import gzip
import json
import pathlib
from datetime import datetime, timezone

from .analysis import Point


def day_of(t: int) -> str:
    return datetime.fromtimestamp(t, tz=timezone.utc).strftime("%Y-%m-%d")


def snapshot_path(folder: pathlib.Path, t: int) -> pathlib.Path:
    return folder / f"snap-{day_of(t)}.jsonl.gz"


def append_snapshot(folder: pathlib.Path, t: int, records: dict[str, dict[int, list[int]]]) -> pathlib.Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = snapshot_path(folder, t)
    with gzip.open(path, "at", encoding="utf-8") as f:
        for key, items in records.items():
            f.write(json.dumps({"t": t, "h": key, "i": {str(k): v for k, v in items.items()}}, separators=(",", ":")) + "\n")
    return path


def snapshot_files(folder: pathlib.Path, since: int) -> list[pathlib.Path]:
    first = day_of(since)
    return sorted(p for p in folder.glob("snap-*.jsonl.gz") if p.name[5:15] >= first)


def load_house(folder: pathlib.Path, key: str, since: int) -> dict[int, dict[int, tuple[int, int]]]:
    """Todo el historial de una subasta: objeto -> {hora -> (precio, cantidad)}. La base de WoWAuctions primero
    y encima nuestras fotos, que mandan si coinciden en la misma hora."""
    series: dict[int, dict[int, tuple[int, int]]] = {}
    marker = f'"h":"{key}"'
    base = folder / "baseline.jsonl.gz"
    if base.exists():
        with gzip.open(base, "rt", encoding="utf-8") as f:
            for line in f:
                if marker not in line[:120]:
                    continue
                r = json.loads(line)
                if r["h"] != key:
                    continue
                s = series.setdefault(int(r["i"]), {})
                for t, p, q in r["p"]:
                    if t >= since and p > 0:
                        s[int(t)] = (int(p), int(q))
    for path in snapshot_files(folder, since):
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for line in f:
                if marker not in line[:80]:
                    continue
                r = json.loads(line)
                t = int(r["t"])
                if r["h"] != key or t < since:
                    continue
                for item, (p, q) in r["i"].items():
                    series.setdefault(int(item), {})[t] = (int(p), int(q))
    return series


def to_points(hours: dict[int, tuple[int, int]]) -> list[Point]:
    return [Point(t, p, q) for t, (p, q) in sorted(hours.items())]


def write_baseline(folder: pathlib.Path, rows) -> pathlib.Path:
    """rows: iterable de (subasta, objeto, [[t, precio, cantidad], ...])"""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "baseline.jsonl.gz"
    with gzip.open(path, "wt", encoding="utf-8") as f:
        for key, item, pts in rows:
            f.write(json.dumps({"h": key, "i": item, "p": pts}, separators=(",", ":")) + "\n")
    return path
