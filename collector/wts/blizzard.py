"""La API de Blizzard para WoW Forever: subastas hora a hora.

Lo que se sabe (foro de Blizzard, noviembre de 2026; no hay documentación oficial de Forever todavía):
  - OAuth "client credentials" en https://oauth.battle.net/token.
  - Host https://{region}.api.blizzard.com, namespace dynamic-forever-{region}.
  - No hay reinos: /data/wow/ruleset/index da los modos (PvP, Normal, RP, RP PvP).
  - /data/wow/ruleset/{id}/auctions/   (con la barra final) da las subastas: { auctions: [{ id, name }] }.
  - /data/wow/ruleset/{id}/auctions/{casa}              -> { auctions: [{ item: { id }, buyout, bid, quantity }] }
  - /data/wow/ruleset/{id}/auctions/{casa}/commodities  -> { auctions: [{ item: { id }, unit_price, quantity }] }
  - Todos los modos devuelven las mismas 15 subastas con los mismos datos: se pide cada subasta una sola vez.
"""
from __future__ import annotations

import time

import requests

TOKEN_URL = "https://oauth.battle.net/token"


class BlizzardError(RuntimeError):
    pass


class Blizzard:
    def __init__(self, client_id: str, client_secret: str, region: str, session: requests.Session | None = None):
        self.region = region
        self.client_id, self.client_secret = client_id, client_secret
        self.http = session or requests.Session()
        self.http.headers["User-Agent"] = "WhenToSell-collector"
        self._token = None
        self._token_expires = 0.0

    def token(self) -> str:
        if not self._token or time.time() > self._token_expires - 60:
            r = self.http.post(TOKEN_URL, data={"grant_type": "client_credentials"},
                               auth=(self.client_id, self.client_secret), timeout=30)
            if r.status_code != 200:
                raise BlizzardError(f"no se pudo conseguir el token de Blizzard ({r.status_code}): revisa el id y la clave")
            j = r.json()
            self._token, self._token_expires = j["access_token"], time.time() + j.get("expires_in", 3600)
        return self._token

    def get(self, path: str, namespace: str = "dynamic", allow_404: bool = False):
        url = f"https://{self.region}.api.blizzard.com{path}"
        params = {"namespace": f"{namespace}-forever-{self.region}"}
        for attempt in range(5):
            r = self.http.get(url, params=params, headers={"Authorization": f"Bearer {self.token()}"}, timeout=120)
            if r.status_code == 200:
                return r.json()
            if r.status_code == 404 and allow_404:
                return None
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(2 ** attempt)
                continue
            raise BlizzardError(f"{path}: HTTP {r.status_code}")
        raise BlizzardError(f"{path}: demasiados reintentos")

    def ruleset_ids(self) -> list[int]:
        j = self.get("/data/wow/ruleset/index")
        ids = []
        for v in j.values():
            if isinstance(v, list):
                ids += [x["id"] for x in v if isinstance(x, dict) and "id" in x]
        if not ids:
            raise BlizzardError("el índice de modos de juego llegó vacío")
        return sorted(set(ids))

    def house_ids(self, ruleset_id: int) -> list[int]:
        j = self.get(f"/data/wow/ruleset/{ruleset_id}/auctions/")
        return [a["id"] for a in j.get("auctions", [])]

    def house(self, ruleset_id: int, house_id: int):
        """Las subastas normales y las de materiales (commodities) de una subasta."""
        base = f"/data/wow/ruleset/{ruleset_id}/auctions/{house_id}"
        auctions = (self.get(base) or {}).get("auctions") or []
        commodities = (self.get(base + "/commodities", allow_404=True) or {}).get("auctions") or []
        return auctions, commodities


def aggregate(auctions, commodities, buyout_is_total: bool = True) -> dict[int, list[int]]:
    """Por objeto: [precio mínimo por unidad en cobre, unidades a la venta]. Las pujas sin compra directa no cuentan."""
    out: dict[int, list] = {}

    def add(item_id, unit, qty):
        cur = out.get(item_id)
        if cur is None:
            out[item_id] = [unit, qty]
        else:
            if unit < cur[0]:
                cur[0] = unit
            cur[1] += qty

    for a in auctions:
        qty = int(a.get("quantity") or 1)
        buyout = a.get("buyout")
        if not buyout or qty <= 0:
            continue
        unit = buyout / qty if buyout_is_total else buyout
        add(int(a["item"]["id"]), unit, qty)
    for a in commodities:
        qty = int(a.get("quantity") or 0)
        unit = a.get("unit_price")
        if not unit or qty <= 0:
            continue
        add(int(a["item"]["id"]), unit, qty)
    return {k: [max(1, int(round(v[0]))), int(v[1])] for k, v in out.items()}
