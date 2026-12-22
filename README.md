# WhenToSell

**English** — A World of Warcraft: Forever addon that tells you when to sell each item at the auction house,
and why, from the hour-by-hour price history of the last 30 days on your auction house.
Price data comes from the Blizzard API. WhenToSell is not made or endorsed by Blizzard.

**Español** — Addon de WoW: Forever que te dice cuándo vender cada objeto en la subasta, y por qué, a partir
del precio hora a hora de los últimos 30 días en tu subasta. Los precios salen de la API de Blizzard.

## Carpetas

| Carpeta | Qué es |
|---|---|
| `WhenToSell/` | El addon. `Actualizar.bat` y `Actualizar.ps1` son la versión local (sin CurseForge): descargan los datos de WoWAuctions en tu PC. No van en CurseForge. |
| `collector/` | El recolector en Python: fotos de la API de Blizzard, análisis, generación de `WhenToSell_Data` y subida a CurseForge. |
| `.github/workflows/` | La automatización: foto cada hora, publicación cada semana, pruebas. |
| `tests/` | Pruebas: el addon en un Lua simulado, el recolector, y que `Actualizar.ps1` y el recolector calculan lo mismo. |
| `docs/` | Textos y logo para CurseForge. |

Para publicar: [PUBLICAR.md](PUBLICAR.md).

## El análisis

Para cada objeto y subasta, con los precios mínimos de compra directa de cada hora (en UTC):

- Cada hora se compara con la mediana de las 24 horas a su alrededor, así la tendencia de fondo no cuenta.
- **Hora del día:** la mediana de esa diferencia en todos los días, y en qué % de días está por encima.
- **Hora de un día de la semana:** solo se usa si se repite en al menos 2 de cada 3 semanas (con 4 semanas o más);
  si no, se usa la hora del día.
- **Anuncios:** cuánto cambia el número de unidades a la venta a esa hora: explica casi siempre el porqué
  (por la noche hay más anuncios y el precio baja).
- **Precio normal:** mediana de los últimos 7 días; **tendencia:** últimos 7 días frente a los 7 anteriores.

El formato de los datos está explicado al principio de `WhenToSell/WhenToSell.lua` y en `collector/wts/analysis.py`.

## Pruebas

```powershell
pip install -r collector/requirements.txt pytest lupa
python -m pytest tests
```

## Licencia

MIT. Ver [LICENSE](LICENSE).
