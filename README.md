# Italy Islands & North Coast — BeamNG.drive (ALPHA)

> ⚠️ **Versión ALPHA.** El mapa funciona, pero todavía se va a trabajar mucho en él (rendimiento, detalle del terreno, pueblos). Espera fallos.

> ⚠️ **Consume MUCHOS recursos.** Añade 8 terrenos, ~6.000 edificios, ~3.700 farolas y ~400.000 árboles al mapa Italy.
> En una RTX 5060 Ti de **16 GB** con gráficos altos/Ultra **el juego se cierra por falta de memoria de vídeo**.
> **Antes de cargar Italy**, en *Opciones → Gráficos*:
> - baja la **resolución** (1080p o menos),
> - pon la calidad general en **Baja/Media** (sobre todo **texturas**, **terreno**, **sombras** y **mallas**),
> - desactiva los **reflejos dinámicos**,
> - cierra otros programas que usen la GPU (navegador, grabación, IA local…).
>
> Recomendado: 16 GB de VRAM y 32 GB de RAM. Con menos, prueba a bajar todavía más los gráficos.

![Mapa general](docs/overview.png)

Mod para el mapa **Italy** de BeamNG.drive (probado en **0.40.6**) que convierte en zonas jugables las islas que en el mapa original son solo decorado de fondo:

| Zona | Qué tiene |
|---|---|
| **Isola di Levante** (este) | circunvalación costera, carretera interior, 2 pueblos, pistas de tierra |
| **Isola del Sole** (sureste) | circunvalación, carreteras interiores, 3 pueblos |
| **Isola dei Venti** (suroeste, en forma de L) | circunvalación, 2 pueblos |
| **Costa Settentrionale** (continente norte) | ~68 km de carretera costera, 5 pasos de montaña, carreteras de valle a aldeas, 25 pueblos |

Todo sigue la lógica del mapa vanilla:
- **Terreno** con los mismos materiales de Italy (hierba con vegetación, roca en pendientes, arena en la costa, asfalto en carreteras).
- **Carreteras** con las mismas capas de decals que el vanilla: líneas de borde, eje discontinuo, desgaste, bordes de hierba; bordillos y aceras en los pueblos; quitamiedos en terraplenes.
- **Pueblos** con edificios de Italy (incluidos los modulares de varias plantas), farolas con luz por la noche.
- **Árboles y arbustos** con las especies y proporciones de Italy.
- **Red de IA**: tráfico, policía y navegación funcionan en todas las zonas nuevas.
- **21 spawns nuevos** con nombre y vista previa (p. ej. *Isola del Sole - Porto*, *Costa Settentrionale - Belmare*).

| | |
|---|---|
| ![](docs/spawn_north_town3.jpg) | ![](docs/spawn_southeast_town1.jpg) |
| ![](docs/spawn_east_town1.jpg) | ![](docs/spawn_north_town6.jpg) |

## Instalación

1. Descarga `italy_islands.zip` de la [última release](../../releases).
2. Cópialo **sin descomprimir** en tu carpeta de mods:
   `%LOCALAPPDATA%\BeamNG\BeamNG.drive\current\mods\`
3. **Baja los gráficos** (ver aviso arriba) y carga **Italy** en modo libre. Los spawns nuevos aparecen al final de la lista.

La primera carga tarda más: el juego convierte las mallas de colisión a su caché.

## Problemas conocidos (alpha)

- **Memoria de vídeo**: crashea con gráficos altos incluso con 16 GB de VRAM (ver aviso).
- El terreno de las zonas nuevas tiene menos resolución que la isla principal (2–3 m frente a 1 m): el relieve fino es más suave.
- Algunas filas de casas tienen huecos y se ven paredes medianeras sin ventanas.
- Las aldeas de montaña solo aparecen donde el generador encuentra un sitio llano.
- El mod sustituye `info.json`, `map.json`, la lista de grupos del nivel y los archivos de árboles de Italy: **puede chocar con otros mods que modifiquen Italy**, y tras una actualización del juego habrá que regenerarlo.

## Cómo está hecho (detalles técnicos)

El mod se genera con los scripts de `tools/` a partir de los archivos del propio juego (necesitas tener BeamNG.drive instalado):

- `terrain_base.py`, `region.py` — relieve de cada zona partiendo de la malla de fondo original, con ruido en coordenadas de mundo para que no haya costuras entre terrenos.
- `layout.py`, `layout_coast.py`, `roads.py` — trazado de carreteras (caminos de menor pendiente), pueblos en cuadrícula, edificios, farolas, spawns.
- `carve.py` — tallado de carreteras y explanadas con taludes, y pintado de capas del terreno.
- `vegetation.py` — árboles y quitamiedos como *forest items*.
- `collision.py` — mallas de colisión invisibles (RTIN/Martini) con el tipo de suelo de cada capa.
- `export.py`, `build.py`, `build_north.py` — escriben el nivel y empaquetan el zip.

Limitaciones del motor que el mod sortea:
- La física de BeamNG **solo da colisión a un TerrainBlock extra**; el resto se ve pero el coche lo atraviesa. Por eso cada terreno extra lleva una malla de colisión.
- Las DecalRoads se proyectan solo sobre el primer terreno: las de las islas usan `overObjects`, y la red de IA va por `BeamNGWaypoint` + segmentos en `map.json`.
- Unos 20.000 waypoints desbordan la pila de Lua al cargar: la red de IA se simplifica con Douglas-Peucker.

Para regenerar: extrae `levels/italy` del `italy.zip` del juego en `vanilla/levels/italy/` y ejecuta
`python tools/shape_bounds.py` y después `python tools/build.py east southeast southwest north`
(Python 3 con numpy, scipy, Pillow, opencv-python, scikit-image y pymartini).

---

### English

**ALPHA** BeamNG.drive mod for the **Italy** map (tested on 0.40.6): the background islands (east, south-east, south-west) and the northern mainland coast become drivable areas with roads, towns, AI traffic and 21 new spawn points, built the same way as the vanilla map.

**It is very heavy.** On a 16 GB RTX 5060 Ti with high/Ultra graphics the game crashes running out of video memory. **Lower the resolution and the graphics quality (textures, terrain, shadows, meshes) before loading Italy.** Install: drop `italy_islands.zip` (from the Releases page) unextracted into `%LOCALAPPDATA%\BeamNG\BeamNG.drive\current\mods\`. It replaces some Italy files (info.json, map.json, forest data), so it may conflict with other Italy mods.
