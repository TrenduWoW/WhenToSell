"""Configuración (collector/config.json) y nombres de las subastas."""
from __future__ import annotations

import json
import pathlib

CONFIG_PATH = pathlib.Path(__file__).resolve().parents[1] / "config.json"


def load(path: pathlib.Path | None = None) -> dict:
    return json.loads((path or CONFIG_PATH).read_text(encoding="utf-8"))


def house_key(mode_faction: str, region: str) -> str:
    """'pvp/alliance', 'eu' -> 'pvp-forever-eu/alliance' (el mismo nombre que usan WoWAuctions y el addon)."""
    mode, faction = mode_faction.split("/")
    return f"{mode}-forever-{region}/{faction}"


def all_house_keys(cfg: dict) -> list[str]:
    return [house_key(mf, r) for r in cfg["regions"] for mf in cfg["house_map"].values()]


def safe_name(key: str) -> str:
    """Nombre de archivo para una subasta: 'pvp-forever-eu/alliance' -> 'pvp-forever-eu_alliance'."""
    return key.replace("/", "_")
