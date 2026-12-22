"""WhenToSell: recolector de datos.

  python -m wts snapshot            una foto de todas las subastas (cada hora, en GitHub Actions)
  python -m wts baseline            importa la base de WoWAuctions (una vez, o cuando quieras renovarla)
  python -m wts build               genera el addon WhenToSell_Data en dist/WhenToSell_Data
  python -m wts verify              compara una foto de Blizzard con WoWAuctions (comprobar el mapa de subastas)
  python -m wts package             crea los .zip en dist/ (el de CurseForge y el local con Actualizar.bat)
  python -m wts upload              sube a CurseForge el addon con los datos nuevos (--dry-run para probar)

Variables de entorno: BLIZZARD_CLIENT_ID, BLIZZARD_CLIENT_SECRET, CF_API_TOKEN, CF_PROJECT_ID.
"""
from __future__ import annotations

import argparse
import json
import os
import pathlib
import sys
import time

from . import build as build_mod
from . import config, package, store, wowauctions
from .blizzard import Blizzard, aggregate

ROOT = pathlib.Path(__file__).resolve().parents[2]


def env(name: str) -> str:
    v = os.environ.get(name, "").strip()
    if not v:
        sys.exit(f"Falta la variable de entorno {name} (en GitHub: Settings > Secrets and variables > Actions)")
    return v


def take_snapshot(cfg: dict, region: str, client: Blizzard) -> dict[str, dict]:
    """Todas las subastas de una región, cada una pedida una sola vez."""
    ruleset = client.ruleset_ids()[0]
    records = {}
    for house_id in client.house_ids(ruleset):
        mf = cfg["house_map"].get(str(house_id))
        if not mf:
            continue
        auctions, commodities = client.house(ruleset, house_id)
        items = aggregate(auctions, commodities, cfg.get("buyout_is_total", True))
        cap = cfg.get("max_items_stored_per_house")
        if cap and len(items) > cap:  # solo los que más se venden: el resto no da para sacar patrones
            items = dict(sorted(items.items(), key=lambda kv: kv[1][1], reverse=True)[:cap])
        if items:
            records[config.house_key(mf, region)] = items
            print(f"  {region} {house_id} {mf}: {len(items)} objetos, {len(auctions) + len(commodities)} subastas")
    return records


def cmd_snapshot(args, cfg):
    t = int(time.time()) // 3600 * 3600
    cid, secret = env("BLIZZARD_CLIENT_ID"), env("BLIZZARD_CLIENT_SECRET")
    total = 0
    for region in cfg["regions"]:
        try:
            recs = take_snapshot(cfg, region, Blizzard(cid, secret, region))
        except Exception as e:  # una región caída no para la otra
            print(f"{region}: ERROR {e}")
            continue
        store.append_snapshot(args.history, t, recs)
        total += len(recs)
    print(f"Foto de las {time.strftime('%Y-%m-%d %H:00 UTC', time.gmtime(t))}: {total} subastas")
    if total == 0:
        sys.exit(1)


def cmd_baseline(args, cfg):
    if not cfg["baseline"].get("enabled"):
        sys.exit("La base de WoWAuctions está desactivada en config.json")
    keys = args.house or config.all_house_keys(cfg)
    rows = []
    for key in keys:
        n = 0
        for item in cfg["baseline"]["items"]:
            pts = wowauctions.fetch(key, item, cfg["days"])
            if pts:
                rows.append((key, item, pts))
                n += 1
        print(f"{key}: {n} objetos")
    store.write_baseline(args.history, rows)


def cmd_build(args, cfg):
    keys = args.house or config.all_house_keys(cfg)
    stats = build_mod.build(cfg, args.history, args.out, keys, author=os.environ.get("WTS_AUTHOR", "WhenToSell"))
    args.dist.mkdir(parents=True, exist_ok=True)
    (args.dist / "build-stats.json").write_text(json.dumps(stats), encoding="utf-8")


def cmd_verify(args, cfg):
    """Para cada subasta del mapa: el precio de Blizzard frente al último de WoWAuctions, en unos cuantos objetos.
    Si el mapa o el precio por unidad están mal, la diferencia salta a la vista."""
    region = args.region
    client = Blizzard(env("BLIZZARD_CLIENT_ID"), env("BLIZZARD_CLIENT_SECRET"), region)
    recs = take_snapshot(cfg, region, client)
    probe = cfg["baseline"]["items"][:6]
    bad = 0
    for key, items in recs.items():
        for item in probe:
            pts = wowauctions.fetch(key, item, 2)
            if not pts or item not in items:
                continue
            ours, theirs = items[item][0], pts[-1][1]
            ratio = ours / theirs if theirs else 0
            flag = "OK" if 0.6 <= ratio <= 1.6 else "MAL"
            bad += flag == "MAL"
            print(f"{key:32} {item:6} Blizzard {ours:7} WoWAuctions {theirs:7}  x{ratio:.2f} {flag}")
    if bad:
        print(f"\n{bad} precios no cuadran. Si son casi todos de la misma subasta, su id está mal en house_map. "
              "Si todos salen divididos por el tamaño del montón, cambia buyout_is_total en config.json.")
        sys.exit(1)
    print("\nTodo cuadra.")


def cmd_package(args, cfg):
    print(package.zip_local(ROOT, args.dist))
    if (args.out / "Data.lua").exists():
        print(package.zip_curseforge(ROOT, args.out, args.dist))


def cmd_upload(args, cfg):
    """Sube el addon con los datos, solo si los datos cambiaron desde la última subida (o si --force)."""
    stats = json.loads((args.dist / "build-stats.json").read_text(encoding="utf-8"))
    if not any(stats["houses"].values()):
        sys.exit("No hay datos de ninguna subasta: no se sube nada.")
    fp = package.data_fingerprint(args.out)
    last = args.history / "last-upload.txt"
    if not args.force and last.exists() and last.read_text().strip() == fp:
        print("Los datos no han cambiado desde la última subida: no se sube (CurseForge no permite subidas sin cambios).")
        return
    code = ""
    notes = ROOT / "CHANGELOG.md"
    if args.with_changelog and notes.exists():
        code = notes.read_text(encoding="utf-8").split("\n## ", 2)
        code = ("## " + code[1]) if len(code) > 1 else ""
    z = package.zip_curseforge(ROOT, args.out, args.dist)
    token = "" if args.dry_run else env("CF_API_TOKEN")
    project = os.environ.get("CF_PROJECT_ID", "?") if args.dry_run else env("CF_PROJECT_ID")
    package.upload(token, project, z, cfg, package.changelog(stats, code), dry_run=args.dry_run)
    if not args.dry_run:
        last.write_text(fp)


def main(argv=None):
    p = argparse.ArgumentParser(prog="wts", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--history", type=pathlib.Path, default=ROOT / "history")
    p.add_argument("--out", type=pathlib.Path, default=ROOT / "dist" / "WhenToSell_Data")
    p.add_argument("--dist", type=pathlib.Path, default=ROOT / "dist")
    p.add_argument("--config", type=pathlib.Path, default=config.CONFIG_PATH)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("snapshot")
    for name in ("baseline", "build"):
        s = sub.add_parser(name)
        s.add_argument("--house", action="append", help="solo esta subasta (se puede repetir)")
    s = sub.add_parser("verify")
    s.add_argument("--region", default="eu")
    sub.add_parser("package")
    s = sub.add_parser("upload")
    s.add_argument("--dry-run", action="store_true")
    s.add_argument("--force", action="store_true", help="subir aunque los datos no hayan cambiado (nueva versión del código)")
    s.add_argument("--with-changelog", action="store_true", help="añadir la última entrada de CHANGELOG.md")
    args = p.parse_args(argv)
    cfg = config.load(args.config)
    {"snapshot": cmd_snapshot, "baseline": cmd_baseline, "build": cmd_build, "verify": cmd_verify,
     "package": cmd_package, "upload": cmd_upload}[args.cmd](args, cfg)


if __name__ == "__main__":
    main()
