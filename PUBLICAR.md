# Cómo publicar WhenToSell en CurseForge

Todo está preparado: lo que queda son cuentas y claves que solo puedes crear tú.
Sigue los pasos en orden. Tiempo: una tarde, más lo que tarde la moderación de CurseForge.

## Cómo funciona

```
Cada hora    GitHub Actions ──► API de Blizzard ──► foto de todas las subastas ──► release "history" del repo
Cada semana  GitHub Actions ──► últimos 30 días ──► medias hora a hora ──► WhenToSell + WhenToSell_Data ──► CurseForge
Jugador      app de CurseForge ──► actualiza el addon ──► el addon lee los datos al entrar al juego
```

Un addon de WoW no puede conectarse a internet, así que los datos tienen que llegar dentro del propio addon.

## Las normas que marcan el diseño

| Norma | De dónde | Cómo se cumple |
|---|---|---|
| Datos de la API guardados **30 días como mucho** y refrescados al menos cada 30 días | Condiciones de la API de Blizzard | Se analizan los últimos 30 días; las fotos más antiguas se borran cada hora; el addon ignora datos de más de 30 días; se publica cada semana |
| **Decir que los datos son de Blizzard**, sin parecer oficial ni usar sus marcas en el nombre | API de Blizzard | En la descripción, en `/wts info` y en el `.toc` de los datos. Nombre: "WhenToSell" |
| **Nada de cobrar ni monetizar** con datos de la API (ni versiones de pago, ni anuncios, ni donaciones) | API de Blizzard | Gratis, sin donaciones, sin activar los premios (Rewards) de CurseForge |
| 36 000 llamadas por hora como mucho | API de Blizzard | Unas 30 por hora |
| Nombre en inglés, sin versiones ni "addon"; resumen de una frase; descripción funcional; **inglés antes** que otros idiomas | CurseForge | `docs/CURSEFORGE.md` |
| Logo de 400×400, no de un color liso, no .webp | CurseForge | `docs/logo.png` |
| **Nada de subidas sin cambios** reales para salir arriba; cada archivo con su registro de cambios | CurseForge | Una subida por semana, solo si los datos cambiaron, con registro de cambios automático |
| Variantes de lo mismo = un solo proyecto | CurseForge | Un solo proyecto; el archivo lleva las dos carpetas |
| Sin enlaces de descarga externos | CurseForge | La versión con Actualizar.bat no se enlaza desde CurseForge |
| Tener derecho a distribuir todo lo que subes | Condiciones de autor de CurseForge | Código propio (MIT). La base de WoWAuctions solo con su permiso (paso 2) |
| El `.toc` se llama igual que su carpeta | WoW | `WhenToSell/WhenToSell.toc`, `WhenToSell_Data/WhenToSell_Data.toc` |
| Sin programas que se ejecuten fuera del juego (.bat, .ps1, .exe) | CurseForge (revisión automática) | El paquete de CurseForge no los lleva; hay una prueba que lo comprueba |

Esto es lo que dicen las normas tal como están escritas, no un consejo legal. El punto más gris es el de Blizzard:
sus condiciones hablan de datos "disponibles dinámicamente". Este proyecto solo publica **medias por hora**
(no anuncios ni vendedores), las renueva cada semana y deja de usarlas a los 30 días. Si algún día Blizzard o
CurseForge piden otra cosa, se puede bajar la frecuencia o quitar los datos.

## 1. Cuenta de desarrollador de Blizzard

1. Entra en <https://develop.battle.net> con tu cuenta de Battle.net y acepta las condiciones de la API.
2. **API Access → Create Client**. Nombre: `WhenToSell`. Redirect URL: déjalo vacío o pon `https://localhost`.
   Marca que **no** es un servicio de pago.
3. Guarda el **Client ID** y el **Client Secret**. No los pongas nunca en el código ni los compartas.

## 2. Permiso de WoWAuctions (opcional)

La configuración trae la base de WoWAuctions **desactivada**. Sin ella, el addon empieza vacío y va teniendo
patrones a medida que se acumulan las fotos: los picos semanales necesitan unas 4 semanas.

Si quieres arrancar con datos desde el primer día, pide permiso a WoWAuctions para usar su historial en un addon
gratuito de CurseForge. Si te lo dan, pon `"enabled": true` en `baseline` de `collector/config.json` y lanza el
workflow **Importar base de WoWAuctions** una vez. Como todo, solo cuentan los últimos 30 días, así que al mes
deja de usarse por sí solo.

## 3. Repositorio en GitHub

1. Crea una cuenta en <https://github.com> si no tienes y un repositorio **público** llamado `WhenToSell`
   (en los públicos, GitHub Actions es gratis).
2. Sube esta carpeta (si usas GitHub Desktop: *Add existing repository* → *Publish*).
3. En el repositorio: **Settings → Secrets and variables → Actions**:
   - *Secrets*: `BLIZZARD_CLIENT_ID`, `BLIZZARD_CLIENT_SECRET` (paso 1). Más tarde `CF_API_TOKEN` (paso 5).
   - *Variables*: `WTS_AUTHOR` (tu nombre de autor). Más tarde `CF_PROJECT_ID` (paso 5).
4. **Actions → Foto cada hora → Run workflow**. Si sale en verde, ya se están guardando datos.

## 4. Comprobar el mapa de subastas (importante, una vez)

Los números de cada subasta (110 = Alianza JcJ, etc.) salen de un hilo del foro de Blizzard, no de una
documentación oficial. Compruébalo antes de publicar, en tu PC:

Haz doble clic en `Comprobar-Blizzard.bat` y pega las dos claves. No se ven ni se guardan;
el resultado queda en `comprobacion.log`.

Compara los precios de Blizzard con los de WoWAuctions. Si una subasta sale mal, corrige su número en
`house_map` de `collector/config.json`. Si **todos** salen divididos por el tamaño del montón, cambia
`buyout_is_total` a `false`.

## 5. Proyecto en CurseForge

1. Crea una cuenta en <https://www.curseforge.com> y entra en la consola de autores: <https://authors.curseforge.com>.
2. **Create Project → World of Warcraft → Addon**. Rellénalo con `docs/CURSEFORGE.md` y sube `docs/logo.png`.
3. Espera a que lo aprueben (varios días). No borres ni vuelvas a subir el proyecto si te piden cambios:
   contesta al mensaje de moderación.
4. Apunta el **Project ID** (sale en la página del proyecto) y crea un token en
   <https://authors.curseforge.com/#/settings/api-tokens>.
5. En GitHub añade el secreto `CF_API_TOKEN` y la variable `CF_PROJECT_ID`.

**Primer archivo:** espera a tener al menos una semana de fotos (o la base de WoWAuctions). Después:
**Actions → Publicar en CurseForge → Run workflow**, primero con *Solo probar* marcado (revisa el registro) y
después desmarcado. A partir de ahí se publica solo cada miércoles.

## 6. Versiones nuevas del código

1. Cambia `## Version:` en `WhenToSell/WhenToSell.toc` (por ejemplo `2.1.0`).
2. Añade una entrada arriba del todo en `CHANGELOG.md`.
3. Crea la etiqueta `v2.1.0` y súbela (GitHub Desktop: *History → botón derecho → Create Tag*, y *Push*).

El workflow pasa las pruebas, sube a CurseForge y crea una release de GitHub con la versión local (Actualizar.bat).

## Cosas a vigilar

- **GitHub desactiva los workflows programados** de un repositorio sin actividad durante 60 días. Si te llega un
  correo de GitHub avisándolo, entra en Actions y vuelve a activarlos (o haz cualquier commit).
- Si Blizzard cambia la API de Forever, la foto de cada hora fallará y GitHub te avisará por correo.
- El tamaño del addon: el registro del workflow dice cuántos MB ocupa `Data.lua`. Si pasa de unos 15 MB,
  baja `max_items_per_house` en `collector/config.json`.

## Comandos (en la carpeta `collector`)

| Comando | Qué hace |
|---|---|
| `python -m wts snapshot` | Una foto de todas las subastas |
| `python -m wts baseline` | Importa la base de WoWAuctions (si está activada) |
| `python -m wts build` | Genera `dist/WhenToSell_Data` |
| `python -m wts package` | Crea los .zip: el de CurseForge y el local |
| `python -m wts upload --dry-run` | Muestra lo que subiría a CurseForge |
| `python -m wts verify` | Compara Blizzard con WoWAuctions |
| `python -m pytest ../tests` | Pruebas |
