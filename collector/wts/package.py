"""Empaqueta el addon y lo sube a CurseForge.

En CurseForge va UN solo proyecto, "WhenToSell", y cada archivo lleva dos carpetas:
  WhenToSell/        el addon (sin Actualizar.bat ni .ps1)
  WhenToSell_Data/   los datos, que solo se cargan al entrar al juego (LoadOnDemand)
Así no hay que justificar dos proyectos ante la moderación, y el jugador instala una sola cosa.

Subida: API de autores de CurseForge, POST https://wow.curseforge.com/api/projects/{id}/upload-file
con la cabecera X-Api-Token (el token se crea en https://authors.curseforge.com/#/settings/api-tokens).
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import re
import zipfile

import requests

CF_API = "https://wow.curseforge.com/api"

# Lo que no va en CurseForge: programas que se ejecutan fuera del juego y archivos personales
LOCAL_ONLY = {"Actualizar.ps1", "Actualizar.bat", "Config.txt", "Actualizar.log", "LEEME.txt"}

EMPTY_LOCAL_DATA = ("-- Datos locales (Actualizar.bat). En la version de CurseForge van vacios:\n"
                    "-- los datos llegan en la carpeta WhenToSell_Data.\n"
                    "WhenToSell_Houses = WhenToSell_Houses or {}\n")


def addon_version(folder: pathlib.Path) -> str:
    toc = next(folder.glob("*.toc")).read_text(encoding="utf-8")
    m = re.search(r"^## Version:\s*(.+)$", toc, re.M)
    return m.group(1).strip() if m else "0"


def add_folder(z: zipfile.ZipFile, folder: pathlib.Path, exclude=frozenset(), replace=None):
    replace = replace or {}
    for f in sorted(folder.rglob("*")):
        if f.is_dir() or f.name in exclude or "__pycache__" in f.parts:
            continue
        arc = f"{folder.name}/{f.relative_to(folder).as_posix()}"
        if f.name in replace:
            z.writestr(arc, replace[f.name])
        else:
            z.write(f, arc)


def zip_curseforge(root: pathlib.Path, data: pathlib.Path, dist: pathlib.Path) -> pathlib.Path:
    """El archivo para CurseForge: WhenToSell/ + WhenToSell_Data/."""
    if not (data / "Data.lua").exists():
        raise FileNotFoundError(f"no hay datos en {data}: ejecuta antes 'python -m wts build'")
    name = f"WhenToSell-{addon_version(root / 'WhenToSell')}-data-{addon_version(data)}.zip"
    dist.mkdir(parents=True, exist_ok=True)
    dest = dist / name
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        add_folder(z, root / "WhenToSell", exclude=LOCAL_ONLY, replace={"Datos.lua": EMPTY_LOCAL_DATA})
        add_folder(z, data)
    return dest


def zip_local(root: pathlib.Path, dist: pathlib.Path) -> pathlib.Path:
    """La versión con Actualizar.bat, para pasar a amigos o publicar en GitHub (no en CurseForge)."""
    folder = root / "WhenToSell"
    dist.mkdir(parents=True, exist_ok=True)
    dest = dist / f"WhenToSell-{addon_version(folder)}-local.zip"
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        add_folder(z, folder, exclude={"Config.txt", "Actualizar.log"},
                   replace={"Datos.lua": "-- Sin datos todavia: ejecuta Actualizar.bat\nWhenToSell_Houses = WhenToSell_Houses or {}\n"})
    return dest


def data_fingerprint(data: pathlib.Path) -> str:
    """Huella de los datos sin las fechas: si no cambia, no se sube (CurseForge prohíbe subir sin cambios)."""
    text = (data / "Data.lua").read_text(encoding="utf-8")
    text = re.sub(r"updated = \d+", "", text)
    text = "\n".join(l for l in text.splitlines() if not l.startswith("--"))
    return hashlib.sha256(text.encode()).hexdigest()


def changelog(stats: dict, code_changes: str = "") -> str:
    houses = {k: v for k, v in stats["houses"].items() if v}
    items = sum(houses.values())
    lines = [f"**Price data updated** ({stats['version']}): {len(houses)} auction houses, {items} item entries, "
             f"last {stats['days']} days. Prices from the Blizzard API.",
             "",
             f"**Datos de precios actualizados** ({stats['version']}): {len(houses)} subastas, {items} objetos, "
             f"últimos {stats['days']} días. Precios de la API de Blizzard."]
    if code_changes.strip():
        lines += ["", code_changes.strip()]
    return "\n".join(lines)


def game_version_ids(token: str, cfg: dict) -> list[int]:
    ids = cfg["curseforge"].get("game_version_ids") or []
    if ids:
        return ids
    name = cfg["curseforge"]["game_version_name"]
    r = requests.get(f"{CF_API}/game/versions", headers={"X-Api-Token": token}, timeout=30)
    r.raise_for_status()
    found = [v["id"] for v in r.json() if v.get("name") == name]
    if len(found) != 1:
        raise RuntimeError(f"CurseForge tiene {len(found)} versiones del juego llamadas {name!r}: "
                           "pon el id correcto en curseforge.game_version_ids de config.json")
    return found


def upload(token: str, project_id: str, zip_path: pathlib.Path, cfg: dict, log_text: str,
           release_type: str = "release", dry_run: bool = False, log=print) -> dict:
    meta = {"changelog": log_text, "changelogType": "markdown", "displayName": zip_path.stem,
            "releaseType": release_type}
    if dry_run:
        log(f"(prueba) subiría {zip_path.name} al proyecto {project_id}:\n{json.dumps(meta, ensure_ascii=False, indent=1)}")
        return meta
    meta["gameVersions"] = game_version_ids(token, cfg)
    with zip_path.open("rb") as f:
        r = requests.post(f"{CF_API}/projects/{project_id}/upload-file", headers={"X-Api-Token": token},
                          data={"metadata": json.dumps(meta)}, files={"file": (zip_path.name, f, "application/zip")},
                          timeout=300)
    if r.status_code != 200:
        raise RuntimeError(f"CurseForge rechazó la subida ({r.status_code}): {r.text[:500]}")
    log(f"Subido {zip_path.name} a CurseForge (archivo {r.json().get('id')})")
    return r.json()
