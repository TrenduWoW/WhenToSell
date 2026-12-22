"""Datos de prueba inventados (no son precios reales): ciclo diario, picos semanales y ruido, con semilla fija."""
import json
import math
import pathlib
import random
from datetime import datetime, timedelta, timezone

OUT = pathlib.Path(__file__).parent / "fixtures"
START = datetime(2026, 11, 9, tzinfo=timezone.utc)
ITEMS = {2775: (900, 40), 2318: (80, 900), 2842: (750, 60), 4306: (190, 400)}


def series(item, base, qty):
    rng = random.Random(item)
    pts = []
    for k in range(41 * 24):
        if rng.random() < 0.01:
            continue  # horas perdidas, como en la realidad
        t = START + timedelta(hours=k)
        day = math.cos((t.hour - 11) / 24 * 2 * math.pi)
        price = base * (1 + 0.08 * day + rng.gauss(0, 0.04))
        if t.weekday() == 2 and t.hour in (11, 12, 13) and item != 4306:
            price *= 1.4  # pico de los miercoles
        amount = qty * (1 - 0.25 * day + rng.gauss(0, 0.05))
        pts.append({"time": t.strftime("%Y-%m-%dT%H:%M:%SZ"), "min_buyout": round(price), "quantity": max(1, round(amount))})
    return pts


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for item, (base, qty) in ITEMS.items():
        (OUT / f"{item}.json").write_text(json.dumps(series(item, base, qty)))
