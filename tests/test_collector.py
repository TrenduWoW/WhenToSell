"""Recolector sin internet: fotos falsas de Blizzard -> historial -> addon de datos."""
import json
import pathlib
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "collector"))
from wts import build, config, package, store  # noqa: E402
from wts.blizzard import aggregate  # noqa: E402
from wts.__main__ import take_snapshot  # noqa: E402

T0 = 1795000000 // 86400 * 86400  # medianoche UTC


def test_aggregate_per_unit_minimum_and_quantity():
    auctions = [
        {"item": {"id": 2318}, "buyout": 1000, "quantity": 10},   # 100 por unidad
        {"item": {"id": 2318}, "buyout": 90, "quantity": 1},      # 90
        {"item": {"id": 2318}, "bid": 5, "quantity": 20},         # solo puja: no cuenta
        {"item": {"id": 2770}, "buyout": 500, "quantity": 4},
    ]
    commodities = [{"item": {"id": 2770}, "unit_price": 110, "quantity": 3}]
    out = aggregate(auctions, commodities)
    assert out[2318] == [90, 11]
    assert out[2770] == [110, 7]
    assert aggregate(auctions, [], buyout_is_total=False)[2318] == [90, 11]


class FakeBlizzard:
    def __init__(self, base):
        self.base = base

    def ruleset_ids(self):
        return [1, 2, 3, 15]

    def house_ids(self, r):
        return [110, 111, 112, 999]

    def house(self, r, h):
        if h == 112:
            return [], []
        return [{"item": {"id": 2318}, "buyout": self.base + h, "quantity": 1}], []


def test_snapshot_maps_houses_and_skips_unknown(tmp_path):
    cfg = config.load()
    recs = take_snapshot(cfg, "eu", FakeBlizzard(100))
    assert set(recs) == {"pvp-forever-eu/alliance", "pve-forever-eu/alliance"}
    assert recs["pvp-forever-eu/alliance"][2318] == [210, 1]


def test_history_roundtrip_and_build(tmp_path):
    cfg = config.load()
    cfg["baseline"]["items"] = [2318]
    hist = tmp_path / "history"
    key = "pvp-forever-eu/alliance"
    # Base: 3 semanas de WoWAuctions; luego 2 semanas de nuestras fotos. Precio más alto de 10 a 13 h UTC.
    def price(t):
        return 100 + (15 if 10 <= (t // 3600) % 24 <= 13 else 0)
    base_pts = [[T0 + k * 3600, price(T0 + k * 3600), 50] for k in range(21 * 24)]
    store.write_baseline(hist, [(key, 2318, base_pts), ("pve-forever-eu/horde", 2318, base_pts)])
    for k in range(21 * 24, 35 * 24):
        t = T0 + k * 3600
        store.append_snapshot(hist, t, {key: {2318: [price(t), 40], 9999: [5, 1]}})
    now = T0 + 35 * 24 * 3600
    series = store.load_house(hist, key, now - 42 * 86400)
    assert len(series[2318]) == 35 * 24
    assert len(series[9999]) == 14 * 24
    assert "pve-forever-eu/horde" not in json.dumps(list(series))

    out = tmp_path / "WhenToSell_Data"
    res = build.build(cfg, hist, out, [key, "rp-forever-us/horde"], now=now, log=lambda *_: None)
    assert res["houses"] == {key: 2, "rp-forever-us/horde": 0}
    data = (out / "Data.lua").read_text(encoding="utf-8")
    assert data.count("WhenToSell_Houses[#WhenToSell_Houses + 1]") == 1
    assert 'source = "curseforge"' in data and "2318=" in data
    toc = (out / "WhenToSell_Data.toc").read_text(encoding="utf-8")
    assert "## LoadOnDemand: 1" in toc and "## Dependencies: WhenToSell" in toc


def make_data(tmp_path):
    cfg = config.load()
    cfg["baseline"]["items"] = [2318]
    hist = tmp_path / "history"
    key = "pvp-forever-eu/alliance"
    for k in range(29 * 24):
        t = T0 + k * 3600
        store.append_snapshot(hist, t, {key: {2318: [100 + (20 if (t // 3600) % 24 == 12 else 0), 40]}})
    out = tmp_path / "WhenToSell_Data"
    stats = build.build(cfg, hist, out, [key], now=T0 + 29 * 86400, log=lambda *_: None)
    return cfg, out, stats


def test_curseforge_zip_has_both_folders_and_no_scripts(tmp_path):
    _, out, _ = make_data(tmp_path)
    names = zipfile.ZipFile(package.zip_curseforge(ROOT, out, tmp_path / "dist")).namelist()
    assert {n.split("/")[0] for n in names} == {"WhenToSell", "WhenToSell_Data"}
    assert not any(n.endswith((".ps1", ".bat", ".exe", ".py", "Config.txt", ".log")) for n in names)
    for n in ("WhenToSell/WhenToSell.toc", "WhenToSell/Datos.lua", "WhenToSell_Data/WhenToSell_Data.toc", "WhenToSell_Data/Data.lua"):
        assert n in names
    local = zipfile.ZipFile(package.zip_local(ROOT, tmp_path / "dist")).namelist()
    assert "WhenToSell/Actualizar.bat" in local and not any(n.startswith("WhenToSell_Data") for n in local)


def test_old_data_is_dropped(tmp_path):
    """Condiciones de Blizzard: nada de más de 30 días."""
    cfg = config.load()
    assert cfg["days"] <= 30 and cfg["keep_days"] <= 30
    hist = tmp_path / "h"
    store.append_snapshot(hist, T0, {"k/a": {1: [5, 1]}})
    assert store.load_house(hist, "k/a", T0 + 1) == {}


def test_fingerprint_ignores_dates(tmp_path):
    cfg, out, _ = make_data(tmp_path)
    fp = package.data_fingerprint(out)
    text = (out / "Data.lua").read_text(encoding="utf-8").replace(str(T0 + 29 * 86400), "123")
    (out / "Data.lua").write_text(text, encoding="utf-8")
    assert package.data_fingerprint(out) == fp
    (out / "Data.lua").write_text(text.replace("2318=", "2319="), encoding="utf-8")
    assert package.data_fingerprint(out) != fp


def test_changelog_and_upload_dry_run(tmp_path):
    cfg, out, stats = make_data(tmp_path)
    log = package.changelog(stats, "## 2.0.0\n- cosas")
    assert log.startswith("**Price data updated**") and "Blizzard" in log and "cosas" in log
    z = package.zip_curseforge(ROOT, out, tmp_path / "dist")
    meta = package.upload("", "123", z, cfg, log, dry_run=True, log=lambda *_: None)
    assert meta["releaseType"] == "release" and meta["changelogType"] == "markdown"
