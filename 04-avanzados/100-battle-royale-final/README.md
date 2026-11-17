# 100 Battle royale final

El último proyecto de la ruta y la versión completa de Último Bloque. Abres
el juego y ves la pantalla de carga mientras se genera el mundo. Desde el
menú juegas solo contra bots o te unes a un servidor en tu red local. En la
sala esperas a que todos estén listos; si faltan jugadores, los lugares se
llenan con bots. Al empezar apareces en el aire y bajas planeando. Luego
buscas armas en los cofres, construyes para cubrirte, rompes las defensas
de los demás y te mantienes dentro de la zona, que se cierra por fases.
Gana el último en pie. Al terminar ves si ganaste o perdiste, y después
tus estadísticas de la partida y de toda tu carrera.

## Arquitectura

| Archivo | Responsabilidad |
|---|---|
| `main.py` | Punto de entrada del juego |
| `juego.py` | Máquina de estados: carga, menú, conexión, sala, partida, pausa, fin y estadísticas |
| `menus.py` | Todas las pantallas, incluidas las de fin y estadísticas |
| `partida_red.py` | Lado del cliente de la partida: aplica cada mensaje del servidor |
| `red.py` | Mensajes JSON por TCP y el cliente con su hilo de recepción |
| `remotos.py` | Avatares con interpolación, cohetes, cofres y el muro de la zona |
| `servidor.py` | Servidor dedicado: conexiones, cola de emparejamiento y salas |
| `sala.py` | Una partida: lobby, cuenta regresiva, reglas, zona, cofres y resultados |
| `participantes.py` | Personas y bots, con la IA de los bots |
| `zona.py` | La zona que se cierra por fases |
| `rutas.py` | A* sobre el mapa de alturas |
| `datos_mundo.py` | El mundo del servidor, solo con datos |
| `fisica.py` | Raycast, rayo contra caja y explosiones, sin Ursina |
| `mundo.py`, `chunk.py`, `terreno.py` | El mundo del cliente: chunks en un hilo, mallas y terreno |
| `jugador.py` | Movimiento, planeo, salud y retroceso |
| `armas.py`, `equipo.py`, `construccion.py` | Armas, ranuras y construcción |
| `interfaz.py`, `minimapa.py` | HUD y minimapa |
| `perfil.py`, `ajustes.py` | Perfil y ajustes guardados en la carpeta del usuario |
| `config.py` | Todos los valores ajustables |
| `perfilar.py` | Ejecuta el juego con cProfile y guarda un informe |
| `crear_ejecutable.py` | Crea el ejecutable con PyInstaller |

## Qué se agregó

- La aparición: el servidor te pone en el aire y bajas planeando, con la
  caída limitada a una velocidad lenta y sin daño al aterrizar.
- Las estadísticas: el servidor cuenta el daño que causa cada participante
  y cuánto tiempo sobrevive, y al terminar te manda tu resultado. El
  perfil guarda también el daño total y tu mejor puesto.
- Las pantallas de fin y de estadísticas, y el aviso de "Buscando sala..."
  mientras el servidor te asigna una.
- `perfilar.py` para medir el rendimiento, y una pasada de optimización.
- `crear_ejecutable.py` para crear el ejecutable, con `build/` y `dist/` en
  el `.gitignore`.

## La pasada de optimización

Con `perfilar.py` se midió una partida contra cinco bots, caminando y
disparando. Esto mostró cProfile y esto se cambió:

- Ursina recorre en Python, en cada cuadro, todas las entidades que no
  tienen `ignore=True`, y a cada chunk le volvía a mandar la posición de la
  cámara. Eran más de 100 llamadas a `set_shader_input()` por cuadro. Ahora
  los chunks usan una copia del shader sin esas entradas: la posición de la
  cámara y la niebla se dan una sola vez por cuadro a la raíz de la escena,
  y los chunks las heredan. El tiempo del ciclo de Ursina bajó un 30 % y
  esas llamadas, un 70 %. De paso se corrigió un detalle: los chunks
  nuevos ya no ignoran la distancia de la niebla de los ajustes.
- La función que más tiempo tomaba era el dibujo del cuadro, sobre todo
  las sombras. El shader leía el mapa de sombras 16 veces por píxel; ahora
  lo lee 4 veces (`MUESTRAS_SOMBRA`).
- Los cofres giraban en su propio `update()`, y el texto de información se
  rehacía en cada cuadro. Los cofres quedaron fijos y el texto se actualiza
  cuatro veces por segundo.
- Con vsync, un cuadro que tarda un poco más que un refresco de pantalla
  espera al siguiente y el juego salta de 60 a 30 FPS. `VSYNC = False` en
  `config.py` muestra cada cuadro en cuanto está listo.

En la computadora donde se probó, una partida pasó de 29 a 33 FPS con
sombras y llega a 43 sin ellas. Ahí el límite es la tarjeta de video: si tu
juego va lento, cambia `SOMBRAS` a `False` o baja la distancia en los
ajustes.

## Cómo instalarlo

Desde esta carpeta:

```bash
pip install -r requirements.txt
```

## Cómo jugar

Solo contra bots: `python main.py`, "Jugar solo" y "Estoy listo".

En red local:

1. En una computadora, ejecuta `python servidor.py`; te dirá su IP en la
   red. Para otro puerto: `python servidor.py 5050`.
2. En cada computadora, ejecuta `python main.py`, entra a Multijugador,
   escribe la IP del servidor (o `127.0.0.1` en la misma computadora), el
   puerto y tu nombre, y pulsa Conectar.
3. En la sala, cada persona pulsa "Estoy listo".

Todas las computadoras deben estar en la misma red. La primera vez, el
firewall de Windows puede preguntarte si permites que Python o el juego se
comuniquen: acepta para redes privadas.

Tu perfil y tus ajustes se guardan en la carpeta `.ultimo_bloque` de tu
carpeta de usuario.

## Cómo medir el rendimiento

```bash
python perfilar.py
```

Juega un rato y cierra la ventana. El informe queda en
`perfil_rendimiento.txt`, ordenado por el tiempo total de cada función.

## Cómo crear el ejecutable

```bash
pip install pyinstaller==6.22.3
python crear_ejecutable.py
```

Tarda unos minutos. El juego queda en `dist/UltimoBloque`, con
`UltimoBloque.exe` en Windows. Copia la carpeta completa, no solo el
ejecutable, porque junto a él están Python y todas las bibliotecas. Funciona
en otra computadora con el mismo sistema operativo, sin instalar Python. El
servidor dedicado se sigue ejecutando con `python servidor.py`; "Jugar solo"
funciona dentro del ejecutable.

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

En este proyecto vas a medir antes de optimizar. `cProfile` anota cuántas
veces se llama cada función y cuánto tarda, y `pstats` ordena ese informe.
Optimizar a ciegas suele llevar a trabajar en lo que no importa; con el
informe se ve dónde se va el tiempo de verdad. Y después de cada cambio se
vuelve a medir, porque a veces una mejora casi no se nota, como pasó aquí
mientras el vsync seguía forzando 30 FPS.

También vas a empaquetar el juego para que lo use alguien que no tiene
Python. PyInstaller junta el programa, el intérprete y las bibliotecas en
una carpeta. Ursina y Panda3D cargan modelos, texturas y complementos
mientras el juego corre, y por eso hay que pedir que se copien completos.

Símbolos y sintaxis nuevos: los módulos `cProfile` y `pstats`, `__file__`
para la ruta del archivo actual, PyInstaller con `PyInstaller.__main__.run()`
y la opción `vsync` de Ursina.
