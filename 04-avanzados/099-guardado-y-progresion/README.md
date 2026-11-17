# 099 Guardado y progresión

Noveno paso de Último Bloque. La partida ya es un battle royale: nadie
reaparece y gana quien quede en pie. Empiezas sin armas y las consigues en
los cofres repartidos por el mapa, que abres con la tecla F y que traen un
arma o munición al azar. Una zona segura se cierra por fases, y fuera de
ella pierdes vida cada segundo, cada vez más rápido. En una esquina, un
minimapa te muestra el terreno, la zona actual, la siguiente y los cofres.

Tu perfil guarda tus partidas, victorias, eliminaciones, experiencia y
nivel, y tus ajustes se recuerdan de una vez para otra.

## Arquitectura

| Archivo | Responsabilidad |
|---|---|
| `perfil.py` | Perfil del jugador y lectura y escritura de JSON en la carpeta del usuario |
| `ajustes.py` | Ajustes, ahora guardados junto al perfil |
| `zona.py` | La zona del servidor: fases, centro y radio |
| `minimapa.py` | La imagen del minimapa, hecha con numpy y Pillow |
| `sala.py` | La partida en el servidor, ahora con zona, cofres y reglas de battle royale |
| `participantes.py` | Personas y bots; los bots patrullan dentro de la zona |
| `servidor.py` | Conexiones y emparejamiento |
| `partida_red.py` | Lado del cliente: estado, cofres, zona, botín y fin |
| `remotos.py` | Avatares, cohetes, cofres y el muro de la zona |
| `juego.py`, `menus.py` | Estados y pantallas; el menú muestra tu perfil |
| `armas.py`, `equipo.py` | Armas que se consiguen en los cofres |
| `interfaz.py` | HUD con zona, vivos y pistas |
| `mundo.py`, `chunk.py`, `terreno.py`, `datos_mundo.py`, `fisica.py`, `rutas.py`, `red.py` | Mundo, física, rutas y red |
| `jugador.py`, `construccion.py`, `config.py` | Jugador, construcción y valores ajustables |
| `main.py` | Punto de entrada del juego |

## Qué se agregó

- `perfil.py`, `zona.py` y `minimapa.py`.
- Reglas de battle royale en la sala: sin reaparición, puesto al caer y
  victoria para el último en pie. El servidor solo acepta disparos de las
  armas que cada jugador sacó de un cofre.
- Los cofres: el servidor los reparte y sortea el botín; el cliente los
  dibuja y avisa con F.
- El muro transparente de la zona, el aviso cuando estás fuera y el
  contador de vivos.
- Al terminar, la pantalla muestra tu puesto y la experiencia ganada, y el
  perfil se guarda.

## Dónde se guardan tus datos

En la carpeta `.ultimo_bloque` dentro de tu carpeta de usuario:

- Windows: `C:\Users\TuNombre\.ultimo_bloque`
- macOS y Linux: `~/.ultimo_bloque`

Ahí están `perfil.json` y `ajustes.json`. Si quieres empezar de cero, borra
esa carpeta.

## Cómo instalarlo

Desde esta carpeta:

```bash
pip install -r requirements.txt
```

## Cómo jugar

Para jugar solo: `python main.py`, "Jugar solo" y "Estoy listo".

Para jugar en red local, ejecuta `python servidor.py` en una computadora y
conéctate desde Multijugador en todas. Revisa el README del proyecto 097 si
el firewall no deja conectarse.

## Controles

| Acción | Control |
|---|---|
| Moverte | W, A, S, D |
| Mirar y apuntar | Mouse |
| Saltar o nadar | Espacio |
| Abrir un cofre cercano | F |
| Elegir arma o pieza | 1 Rifle, 2 Lanzacohetes, 3 a 6 piezas |
| Disparar / recargar | Clic izquierdo / R |
| Romper / construir | Mantener clic izquierdo / clic derecho, con una pieza elegida |
| Cambiar material | Q y E |
| Menú de pausa | Esc |

## Qué vas a practicar

En este proyecto vas a usar `pathlib` para trabajar con rutas de archivos.
`Path.home()` te da la carpeta del usuario, y el operador `/` une partes de
una ruta igual en Windows que en macOS o Linux. Los datos del jugador se
guardan ahí y no en la carpeta del juego, para que no se mezclen con el
código ni se suban al repositorio. Con `mkdir(parents=True,
exist_ok=True)` creas la carpeta si falta, y con `read_text()` y
`write_text()` lees y escribes el archivo completo.

La zona vive en el servidor, que es quien decide el daño. Cada fase espera
un rato, elige un círculo nuevo dentro del actual y se cierra hacia él poco
a poco. El minimapa, en cambio, es solo del cliente: un arreglo de numpy
con el color de la superficie de cada columna, sobre el que se marcan la
zona y los cofres, convertido en imagen con Pillow y usado como textura.

Símbolos y sintaxis nuevos: el módulo `pathlib` con `Path`, `Path.home()`,
el operador `/` para unir rutas, `exists()`, `mkdir()`, `read_text()` y
`write_text()`; `json.dumps()` con `indent` y `ensure_ascii`;
`dataclasses.asdict()`; la biblioteca Pillow con `Image.fromarray()`;
`Texture` y el modelo `Cylinder` de Ursina; y `double_sided`.
