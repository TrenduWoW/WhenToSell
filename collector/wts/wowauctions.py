"""La base de WoWAuctions: su historial hora a hora, para no empezar de cero mientras se acumulan nuestras fotos.

Usa la misma API que su web (api.wowauctions.net). Antes de publicar datos sacados de aquí, pide permiso a
WoWAuctions (ver PUBLICAR.md), o desactívalo con "baseline": {"enabled": false} en config.json.
"""
from __future__ import annotations

import time
from datetime import datetime, timedelta, timezone

import requests

API = "https://api.wowauctions.net/v2/ah/{realm}/{faction}/items/{item}/history"


def fetch(key: str, item: int, days: int, session: requests.Session | None = None, pause: float = 0.3):
    """[[t, precio, cantidad], ...] de un objeto en una subasta ('pvp-forever-eu/alliance'), o None."""
    http = session or requests.Session()
    realm, faction = key.split("/")
    since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")
    for attempt in range(3):
        try:
            r = http.get(API.format(realm=realm, faction=faction, item=item),
                         params={"bucket": "hour", "from": since},
                         headers={"User-Agent": "WhenToSell-collector"}, timeout=30)
        except requests.RequestException:
            time.sleep(2 ** attempt)
            continue
        time.sleep(pause)
        if r.status_code == 404:
            return None
        if r.status_code != 200:
            time.sleep(2 ** attempt)
            continue
        out = []
        for p in r.json().get("points", []):
            if not p.get("min_buyout"):
                continue
            t = int(datetime.fromisoformat(p["time"].replace("Z", "+00:00")).timestamp())
            out.append([t, int(p["min_buyout"]), int(p.get("quantity") or 0)])
        return out
    return None
