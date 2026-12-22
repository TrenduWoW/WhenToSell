# Textos para la página de CurseForge

Cópialos tal cual al crear el proyecto. CurseForge pide el nombre en inglés y que el inglés vaya **antes**
que cualquier otro idioma en el resumen y la descripción.

---

## Name / Nombre

    WhenToSell

(Sin "WoW", "Forever", "addon" ni números de versión: la moderación los rechaza en el nombre.)

## Summary / Resumen (una frase)

    Shows in each item's tooltip whether now is a good time to sell it at the auction house, the best time in the next 48 hours, and why.

## Categories / Categorías

- Principal: **Auction & Economy**
- Flavor / versión del juego al subir archivos: **Forever – 1.60.1**

## License / Licencia

**MIT License** (está en el archivo LICENSE).

## Logo

`docs/logo.png` (400×400).

## Description / Descripción (Markdown)

```markdown
**WhenToSell** tells you *when* to sell each item at the auction house, and *why*, using the hour-by-hour
price history of the last 30 days on your own auction house (realm type and faction). For WoW Forever.

### What it does
- **Item tooltip:** a verdict for right now — **SELL NOW**, **Good time**, **Normal** or **Wait** — with how much
  the price usually rises or falls at this hour, the **best moment in the next 48 hours**, and the usual price.
- **Hold Shift** on the tooltip to see the reasons: daily peak hours, repeating weekly spikes
  (for example "Wednesdays at 13:00 it rises in 5 of 5 weeks"), the weekly reset, and whether there are
  fewer or more listings than usual at that time.
- **/wts** — the items in your bags, sorted from best to worst moment to sell right now.
- **/wts [item]** — the whole week for one item: its 5 best moments and its worst one.
- **/wts info** — where and when the data comes from.
- All times are shown in **your computer's local time**.
- If you use **Auctionator**, the tooltip also compares your last scan with the usual price.

### How it works
Every hour the full auction house of every WoW Forever realm type is read from the **Blizzard API**.
Once a week the last 30 days are turned into hour-by-hour averages and shipped with the addon
(the `WhenToSell_Data` folder, loaded only when you log in). Keep the addon updated in the CurseForge app
to get fresh data; data older than 30 days is not used.

A weekly moment only counts when it repeats in at least 2 of every 3 weeks. Otherwise the average for that
hour of the day is used. Price spikes are short (2–3 hours), so the addon tells you to sell during the spike.

### Supported auction houses
Normal, PvP, RP and RP-PvP, Alliance, Horde and Blackwater (neutral), EU and US.
Hardcore is not supported (no data).

### Language
The in-game text is currently in **Spanish**. English is planned.

### Data source
Price data: **Blizzard Entertainment API**. WhenToSell is not made, endorsed or supported by Blizzard.

---

**WhenToSell** te dice *cuándo* vender cada objeto en la subasta, y *por qué*, a partir del precio hora a hora
de los últimos 30 días en tu propia subasta (tipo de reino y facción). Para WoW Forever.

### Qué hace
- **Tooltip del objeto:** veredicto para ahora mismo — **VENDE AHORA**, **Buen momento**, **Normal** o **Espera** —,
  cuánto suele subir o bajar a esta hora, el **mejor momento de las próximas 48 horas** y el precio normal.
- **Mantén Mayús** para ver el porqué: horas punta, picos semanales que se repiten
  (por ejemplo "los miércoles a las 13 h sube en 5 de 5 semanas"), el reinicio semanal y si hay más o menos
  anuncios de lo normal a esa hora.
- **/wts** — tus objetos de las bolsas, de mejor a peor momento para vender ahora.
- **/wts [objeto]** — la semana entera de un objeto: sus 5 mejores momentos y el peor.
- **/wts info** — de dónde y de cuándo son los datos.
- Las horas salen en la **hora de tu PC**.
- Con **Auctionator**, el tooltip compara también tu último escaneo con el precio normal.

### Cómo funciona
Cada hora se lee la subasta entera de cada tipo de reino de WoW Forever con la **API de Blizzard**.
Una vez por semana, los últimos 30 días se convierten en medias hora a hora y se publican con el addon
(la carpeta `WhenToSell_Data`, que solo se carga al entrar al juego). Actualiza el addon desde la app de
CurseForge para tener datos nuevos; los datos de más de 30 días no se usan.

### Fuente de los datos
Precios: **API de Blizzard Entertainment**. WhenToSell no está hecho, avalado ni apoyado por Blizzard.
```

## Lo que NO hay que poner en la página

- **Enlaces de descarga** a otros sitios (por ejemplo, a la versión con Actualizar.bat en GitHub): CurseForge
  los prohíbe. Un enlace al código fuente en GitHub (sin descargas) sí se puede poner en el campo "Source".
- **Donaciones** (Ko-fi, Patreon…): las condiciones de la API de Blizzard prohíben monetizar sus datos.
  Por lo mismo, no actives los premios de autor (Rewards) de CurseForge para este proyecto.
- Comparaciones del tipo "como el addon X".
