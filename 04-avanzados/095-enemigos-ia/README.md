# 095 Enemigos con IA

Quinto paso de Último Bloque. Ya no estás solo: cuatro bots aparecen a unos
40 bloques de ti y patrullan su zona. Si te ven, te persiguen rodeando
colinas y lagos; cuando te tienen cerca, se detienen y te disparan, aunque
de lejos fallan más. Si los hieres mucho, huyen para recuperarse y luego
vuelven a patrullar. El color de su visor te dice qué están haciendo:
verde patrulla, amarillo persigue, rojo ataca y azul huye. Puedes
esconderte detrás de los bloques o construir una pared: si no te ven, no te
disparan.

## Arquitectura

| Archivo | Responsabilidad |
|---|---|
| `config.py` | Valores ajustables, ahora con la configuración de los bots |
| `terreno.py` | Altura del suelo con ruido simplex y numpy |
| `chunk.py` | Bloques, malla y, ahora, el mapa de alturas de la superficie |
| `mundo.py` | Chunks en un hilo, cambios de bloques, raycast, explosiones y alturas |
| `rutas.py` | Búsqueda de caminos A* sobre el mapa de alturas |
| `ia.py` | Bots con su máquina de estados y el planificador de rutas |
| `jugador.py` | Movimiento, vida, escudo, caída y retroceso |
| `armas.py` | Rifle, lanzacohetes y cohete; ahora dañan a cualquier objetivo |
| `munecos.py` | Muñecos de práctica |
| `equipo.py` | Ranura elegida: disparar o construir |
| `construccion.py` | Romper y colocar piezas |
| `interfaz.py` | FPS, información, barras, HUD y contador de derribos |
| `main.py` | Punto de entrada |

## Qué se agregó

- `ia.py` y `rutas.py`.
- Cada chunk guarda la altura de su superficie en un arreglo de numpy,
  calculado al crearlo y al cambiar sus bloques. A* lee ese mapa en lugar de
  revisar bloque por bloque.
- Las armas ya no hablan de muñecos sino de objetivos. Muñecos y bots tienen
  `vida`, `centro()` y `recibir_dano()`, así que el rifle y los cohetes los
  tratan igual: es polimorfismo.
- El HUD cuenta tus derribos.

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
`py main.py`, y en macOS o Linux `python3 main.py`. Si va lento, cambia
`SOMBRAS` a `False` en `config.py`.

## Controles

| Acción | Control |
|---|---|
| Moverte | W, A, S, D |
| Mirar y apuntar | Mouse |
| Saltar o nadar | Espacio |
| Elegir arma o pieza | 1 Rifle, 2 Lanzacohetes, 3 a 6 piezas |
| Disparar | Clic izquierdo (mantener con el rifle) |
| Recargar | R |
| Romper con una pieza elegida | Mantener clic izquierdo |
| Construir | Clic derecho |
| Cambiar material | Q y E, o la rueda del mouse |
| Liberar el mouse | Esc |

## Qué vas a practicar

En este proyecto cada bot es una máquina de estados, como la del Pong del
proyecto 084, pero con cuatro estados y reglas para pasar de uno a otro. Al
patrullar camina a puntos al azar cerca de su casa. Si te ve, persigue. Si
estás a tiro, ataca. Si deja de verte un rato, vuelve a patrullar. Y si su
vida baja demasiado, huye en la dirección contraria a ti.

Para saber si te ve, el bot lanza un raycast de sus ojos a los tuyos: si
toca un bloque antes de llegar, hay algo en medio. Para llegar hasta ti usa
A*, que explora primero las celdas con menor costo total (lo recorrido más
lo que estima que falta) y por eso rodea los obstáculos sin revisar todo el
mapa. Solo pasa a una columna vecina si el desnivel es de un bloque o
menos, y evita el agua.

La IA cuida el rendimiento de dos formas. Los bots piensan 5 veces por
segundo y no en cada cuadro, cada uno en un momento distinto. Y las
búsquedas A* hacen fila en un planificador que resuelve una por cuadro, para
que varios bots pidiendo camino a la vez no provoquen un tirón.

Símbolos y sintaxis nuevos: el módulo `heapq` con `heappush()` y
`heappop()`, la búsqueda de caminos A*, `np.argmax()`, `np.indices()` y
`np.minimum()`, `math.atan2()` y `math.degrees()`, y el método `reverse()`
de las listas.
