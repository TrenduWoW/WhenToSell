"""Actualizar.ps1 (versión local) y collector/wts/analysis.py (GitHub) deben dar exactamente lo mismo.

python -m pytest tests  (solo en Windows: necesita PowerShell)
"""
import json
import pathlib
import subprocess
import sys
from datetime import datetime

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "collector"))
from wts.analysis import Point, analyze, encode  # noqa: E402

FIXTURES = sorted((ROOT / "tests" / "fixtures").glob("*.json"))
PS1 = ROOT / "WhenToSell" / "Actualizar.ps1"


def load(path):
    pts = []
    for p in json.loads(path.read_text()):
        t = int(datetime.fromisoformat(p["time"].replace("Z", "+00:00")).timestamp())
        pts.append(Point(t, p["min_buyout"], p["quantity"]))
    return pts


@pytest.mark.skipif(sys.platform != "win32", reason="necesita PowerShell de Windows")
@pytest.mark.parametrize("fixture", FIXTURES, ids=lambda p: p.stem)
def test_powershell_and_python_agree(fixture):
    py = encode(analyze(load(fixture)))
    ps = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(PS1), "-Probar", str(fixture)],
        capture_output=True, text=True, check=True).stdout.strip()
    assert ps == py


@pytest.mark.parametrize("fixture", FIXTURES, ids=lambda p: p.stem)
def test_shape(fixture):
    a = analyze(load(fixture))
    assert len(a["h"]) == 24 and len(a["hp"]) == 24 and len(a["hq"]) == 24 and len(a["d"]) == 7
    assert all(0 <= s < 168 for s in a["s"])
    assert a["m"] > 0
    line = encode(a)
    assert ";" not in line and "]]" not in line and line.count("|") == 5


def test_too_little_data():
    assert analyze([Point(3600 * i, 100, 5) for i in range(24 * 7 - 1)]) is None
