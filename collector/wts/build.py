"""Genera el addon de datos WhenToSell_Data a partir del historial."""
from __future__ import annotations

import pathlib
import time
from datetime import datetime, timezone

from . import store
from .analysis import MIN_POINTS, analyze, encode, median

ROOT = pathlib.Path(__file__).resolve().parents[2]

TOC = """## Interface: 16001
## Title: WhenToSell Data
## Notes: Price data for WhenToSell (source: Blizzard API). Loaded by WhenToSell when you log in.
## Notes-esES: Datos de precios de WhenToSell (fuente: API de Blizzard). Los carga WhenToSell al entrar al juego.
## Author: {author}
## Version: {version}
## LoadOnDemand: 1
## Dependencies: WhenToSell

Data.lua
"""


def select_items(series: dict, max_items: int, always: list[int]) -> list[int]:
    """Los objetos con al menos una semana de datos: primero los de la base, luego los más vendidos
    (mediana de unidades a la venta)."""
    ok = {i: h for i, h in series.items() if len(h) >= MIN_POINTS}
    chosen = [i for i in always if i in ok]
    rest = sorted((i for i in ok if i not in set(chosen)),
                  key=lambda i: median([q for _, q in ok[i].values()]), reverse=True)
    return (chosen + rest)[:max_items]


def house_block(key: str, items: dict[int, str], updated: int, days: int) -> str:
    body = "".join(f"{i}={line};\n" for i, line in sorted(items.items()))
    return (f'WhenToSell_Houses[#WhenToSell_Houses + 1] = {{ key = "{key}", updated = {updated}, '
            f'days = {days}, source = "curseforge", items = [[\n{body}]] }}\n')


def build(cfg: dict, history: pathlib.Path, out: pathlib.Path, keys: list[str], now: int | None = None,
          author: str = "WhenToSell", log=print) -> dict:
    now = now or int(time.time())
    since = now - cfg["days"] * 86400
    always = cfg["baseline"]["items"] if cfg["baseline"].get("enabled") else []
    blocks, stats = [], {}
    for key in keys:
        series = store.load_house(history, key, since)
        items = {}
        for item in select_items(series, cfg["max_items_per_house"], always):
            a = analyze(store.to_points(series[item]))
            if a:
                items[item] = encode(a)
        stats[key] = len(items)
        log(f"{key}: {len(items)} objetos (de {len(series)} con historial)")
        if items:
            blocks.append(house_block(key, items, now, cfg["days"]))
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.fromtimestamp(now, tz=timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    data = ("-- WhenToSell Data, " + stamp + ". Precios: API de Blizzard"
            + (" y base de WoWAuctions" if always else "") + ". Solo medias por hora, no anuncios. No lo edites a mano.\n"
            "-- id=m,t,dias|h0..h23|hp0..hp23|hq0..hq23|d0..d6|dia*24+hora:mediana:pos:neg:semanas:grandes:anuncios,...;\n"
            "WhenToSell_Houses = WhenToSell_Houses or {}\n" + "".join(blocks))
    (out / "Data.lua").write_text(data, encoding="utf-8", newline="\n")
    version = datetime.fromtimestamp(now, tz=timezone.utc).strftime("%Y.%m.%d")
    (out / "WhenToSell_Data.toc").write_text(TOC.format(author=author, version=version), encoding="utf-8", newline="\n")
    size = (out / "Data.lua").stat().st_size
    log(f"Data.lua: {size / 1e6:.1f} MB")
    if size > 15e6:
        log("AVISO: el archivo es muy grande; baja max_items_per_house en config.json")
    return {"version": version, "houses": stats, "bytes": size, "days": cfg["days"]}
