"""El análisis de WhenToSell: de una serie hora a hora de precios mínimos a los números que usa el addon.

Es el mismo cálculo que Actualizar.ps1 (la versión local del addon), y los dos deben dar exactamente lo mismo:
tests/test_parity.py lo comprueba. Todo va en UTC; el addon lo pasa a la hora del PC de cada jugador.

Por objeto:
  m, t, dias  precio normal (mediana de los últimos 7 días), tendencia (%, 7 días frente a los 7 anteriores),
              días con datos
  h[24]       por hora UTC: mediana de lo que sube o baja el precio mínimo frente a las 24 h de alrededor (%)
  hp[24]      por hora: % de días en los que está por encima
  hq[24]      por hora: mediana de cómo cambia el número de anuncios frente a las 24 h de alrededor (%)
  d[7]        por día de la semana (0 = domingo): mediana del día frente a los 7 días de alrededor (%)
  s           solo las horas de un día de la semana que se repiten de verdad (el addon solo usa esas):
              índice día*24+hora -> (mediana %, semanas > +3 %, semanas < -3 %, semanas, semanas > +15 %, anuncios %)
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timezone

MIN_POINTS = 24 * 7          # menos de una semana de datos: no se analiza
MIN_WEEKS = 4                # una hora de un día de la semana necesita al menos 4 semanas
RELIABLE = 0.66              # y repetirse en 2 de cada 3


def median(values):
    """Mediana "alta" (el elemento central tras ordenar), igual que Actualizar.ps1."""
    if not values:
        return math.nan
    s = sorted(values)
    return s[len(s) // 2]


def rnd(x: float) -> int:
    """Redondeo al par más cercano, como [math]::Round y [int] en PowerShell."""
    return int(round(x))


@dataclass
class Point:
    t: int        # inicio de la hora, segundos UTC
    price: float  # precio mínimo por unidad, en cobre
    qty: float    # unidades a la venta


def analyze(points: list[Point]):
    """Devuelve un dict con el análisis, o None si no hay datos suficientes."""
    pts = sorted((p for p in points if p.price > 0), key=lambda p: p.t)
    n = len(pts)
    if n < MIN_POINTS:
        return None
    vals = [float(p.price) for p in pts]
    cant = [float(p.qty) for p in pts]
    hora, dia, fecha = [], [], []
    for p in pts:
        dt = datetime.fromtimestamp(p.t, tz=timezone.utc)
        hora.append(dt.hour)
        dia.append((dt.weekday() + 1) % 7)        # 0 = domingo
        fecha.append(dt.date())

    rel, relq = [0.0] * n, [0.0] * n
    for k in range(n):
        lo, hi = max(0, k - 12), min(n - 1, k + 12)
        mv, mq = median(vals[lo:hi + 1]), median(cant[lo:hi + 1])
        rel[k] = (vals[k] / mv - 1) * 100 if mv > 0 else 0.0
        relq[k] = (cant[k] / mq - 1) * 100 if mq > 0 else 0.0

    # Cada día frente a los 7 días de alrededor
    por_fecha: dict = {}
    for k in range(n):
        por_fecha.setdefault(fecha[k], []).append(vals[k])
    fechas = list(por_fecha)
    med_dia = [median(por_fecha[f]) for f in fechas]
    por_dia_semana: dict[int, list] = {}
    for i, f in enumerate(fechas):
        if len(por_fecha[f]) < 12:
            continue
        lo, hi = max(0, i - 3), min(len(fechas) - 1, i + 3)
        ref = median(med_dia[lo:hi + 1])
        wd = (f.weekday() + 1) % 7
        lst = por_dia_semana.setdefault(wd, [])
        if ref > 0:
            lst.append((med_dia[i] / ref - 1) * 100)

    g_h, g_hq, g_s, g_sq = {}, {}, {}, {}
    for k in range(n):
        h, s = hora[k], dia[k] * 24 + hora[k]
        g_h.setdefault(h, []).append(rel[k]); g_hq.setdefault(h, []).append(relq[k])
        g_s.setdefault(s, []).append(rel[k]); g_sq.setdefault(s, []).append(relq[k])

    h_md = {h: median(a) for h, a in g_h.items()}
    hp = {h: rnd(100 * sum(1 for x in a if x > 0) / len(a)) for h, a in g_h.items()}
    hq = {h: median(a) for h, a in g_hq.items()}
    d = {w: median(a) for w, a in por_dia_semana.items() if a}

    slots = {}
    for s, a in g_s.items():
        if len(a) < MIN_WEEKS:
            continue
        md = median(a)
        pos = sum(1 for x in a if x > 3)
        neg = sum(1 for x in a if x < -3)
        big = sum(1 for x in a if x > 15)
        hourly = h_md.get(s % 24, 0.0)
        reliable = (md > hourly and pos / len(a) >= RELIABLE) or (md < hourly and neg / len(a) >= RELIABLE)
        if reliable and abs(rnd(md) - rnd(hourly)) >= 2:
            slots[s] = (rnd(md), pos, neg, len(a), big, rnd(median(g_sq[s])))

    ult = min(n, 168)
    m7 = median(vals[n - ult:])
    tend = 0.0
    if n >= 336:
        mp = median(vals[n - 336:n - 168])
        if mp > 0:
            tend = (m7 / mp - 1) * 100
    return {
        "m": rnd(m7), "t": rnd(tend), "dias": len(fechas),
        "h": [rnd(h_md.get(h, 0.0)) for h in range(24)],
        "hp": [hp.get(h, 0) for h in range(24)],
        "hq": [rnd(hq.get(h, 0.0)) for h in range(24)],
        "d": [rnd(d.get(w, 0.0)) for w in range(7)],
        "s": dict(sorted(slots.items())),
    }


def encode(a: dict) -> str:
    """Una línea del formato compacto que lee el addon:
    m,t,dias|h0..h23|hp0..hp23|hq0..hq23|d0..d6|idx:md:pos:neg:n:big:q,...
    """
    j = lambda xs: ",".join(str(x) for x in xs)
    slots = ",".join(f"{s}:{':'.join(str(v) for v in vals)}" for s, vals in a["s"].items())
    return f"{a['m']},{a['t']},{a['dias']}|{j(a['h'])}|{j(a['hp'])}|{j(a['hq'])}|{j(a['d'])}|{slots}"
