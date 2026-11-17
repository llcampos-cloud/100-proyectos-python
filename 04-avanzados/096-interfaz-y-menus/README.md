# 096 Interfaz y menús

Sexto paso de Último Bloque. El juego ya no arranca directo en el mundo:
primero ves una pantalla de carga con una barra que avanza de verdad
mientras se genera el terreno, luego el menú principal, y desde ahí los
ajustes o el lobby, donde tu personaje gira esperando que pulses Jugar. En
la partida te enfrentas a cuatro bots: ganas si los derribas a todos y
pierdes si caes. Esc pausa el juego, y al terminar ves tu resultado y tus
estadísticas.

## Arquitectura

| Archivo | Responsabilidad |
|---|---|
| `config.py` | Valores ajustables, ahora con colores de la interfaz y límites de los ajustes |
| `ajustes.py` | Sensibilidad, campo de visión y distancia, y cómo se aplican |
| `juego.py` | La máquina de estados que activa cada parte según la pantalla |
| `menus.py` | Pantallas de carga, menú, ajustes, lobby, pausa y fin |
| `mundo.py` | Chunks en un hilo, con una cola de progreso para la carga |
| `jugador.py` | Movimiento, salud y retroceso; ahora se puede pausar |
| `ia.py` y `rutas.py` | Bots con máquina de estados y A* |
| `armas.py`, `equipo.py`, `construccion.py` | Armas, ranuras y construcción |
| `terreno.py`, `chunk.py` | Generación de bloques y mallas |
| `interfaz.py` | FPS, información, barras y HUD |
| `main.py` | Punto de entrada: lee la semilla y crea el juego |

## Qué se agregó

- `juego.py`, `menus.py` y `ajustes.py`. La clase `Juego` salió de `main.py`
  y ahora es una máquina de estados con siete estados: carga, menú,
  ajustes, lobby, partida, pausa y fin.
- `mundo.py` tiene una segunda cola, `progreso`, donde el hilo de trabajo
  avisa cada chunk terminado. La distancia de carga ya no es fija: viene de
  los ajustes.
- El jugador, el equipo, las armas, el HUD y los bots se pueden pausar y
  reiniciar entre partidas. En la partida los bots no reaparecen y tú
  tampoco.
- Los muñecos de práctica se quitaron; ahora practicas contra los bots.

## Cómo instalarlo

Desde esta carpeta:

```bash
pip install -r requirements.txt
```

## Cómo ejecutarlo

```bash
python main.py
```

Para otra semilla: `python main.py 1234`. En Windows también puedes usar
`py main.py`, y en macOS o Linux `python3 main.py`.

## Controles

| Acción | Control |
|---|---|
| Navegar los menús | Clic en los botones y controles |
| Moverte | W, A, S, D |
| Mirar y apuntar | Mouse |
| Saltar o nadar | Espacio |
| Elegir arma o pieza | 1 Rifle, 2 Lanzacohetes, 3 a 6 piezas |
| Disparar / recargar | Clic izquierdo / R |
| Romper / construir | Mantener clic izquierdo / clic derecho, con una pieza elegida |
| Cambiar material | Q y E |
| Pausa / continuar | Esc |

## Qué vas a practicar

En este proyecto vuelves a usar `threading` y `queue`, que conociste en el
proyecto 092, ahora para comunicar el hilo con la interfaz. El hilo que
genera el mundo deja un aviso en una cola cada vez que termina un chunk, y
la pantalla de carga los saca y los cuenta en cada cuadro. Así la barra
muestra el avance real, no una animación que finge cargar. La cola es lo
que permite pasar datos entre hilos sin que se pisen.

Todo el juego es una máquina de estados, como el Pong del proyecto 084 pero
con siete estados. `ir_a()` es el único lugar que cambia de estado, y ahí se
decide qué pantalla se ve, si el mouse queda atrapado y qué partes del juego
trabajan. La pausa usa `application.pause()`, que detiene el `update()` de
todas las entidades; los botones siguen respondiendo porque llevan
`ignore_paused=True`.

Los ajustes se aplican al momento: cada control deslizante llama a una
función al moverse, que cambia la sensibilidad del jugador, el campo de
visión de la cámara o la distancia de carga del mundo, junto con la niebla.

Símbolos y sintaxis nuevos: `Button` con `on_click`, `Slider` con
`dynamic` y `on_value_changed`, `application.pause()` y `resume()`,
`ignore_paused`, `window.aspect_ratio`, `list.clear()` y `list.extend()`.
