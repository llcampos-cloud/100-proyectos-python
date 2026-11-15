# 093 Construcción y destrucción

Tercer paso de Último Bloque. Ahora el mundo se puede cambiar: apuntas a un
bloque, mantienes el clic y lo rompes, y con el clic derecho construyes con
madera, piedra o metal. Además de bloques sueltos tienes piezas de
construcción rápida: una pared de 3 x 3, un piso de 3 x 3 para cruzar huecos
y una rampa de escalones para subir. Cada material resiste distinto: la
madera se rompe rápido y el metal tarda bastante más.

## Arquitectura

| Archivo | Responsabilidad |
|---|---|
| `config.py` | Valores ajustables, ahora con los materiales de construcción, su resistencia y las piezas |
| `terreno.py` | Calcula la altura del suelo con ruido simplex y numpy |
| `chunk.py` | Bloques de un chunk y su malla con solo las caras visibles |
| `mundo.py` | Carga de chunks en un hilo, cambios de bloques y raycast por la cuadrícula |
| `jugador.py` | Movimiento con choques contra los bloques |
| `construccion.py` | Apuntar, romper, colocar piezas y partículas |
| `interfaz.py` | FPS, información del mundo, barra de selección y barra de progreso |
| `main.py` | Punto de entrada |

## Qué se agregó

- `construccion.py`, con el constructor que apunta desde la cámara y las
  partículas que saltan al romper un bloque.
- En `mundo.py`: el raycast, el cambio de bloques que reconstruye solo los
  chunks necesarios, y la memoria de los chunks editados para que lo que
  construyes no desaparezca al alejarte.
- Tres materiales nuevos (madera, piedra de construcción y metal) con su
  resistencia en `config.py`.
- La barra de selección de piezas y la barra de progreso al romper, en
  `interfaz.py`.
- En `jugador.py`, un método para saber si una celda choca con el jugador,
  así nunca quedas atrapado dentro de lo que construyes.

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
| Moverte | W, A, S, D |
| Mirar alrededor | Mouse |
| Saltar o nadar | Espacio |
| Romper el bloque apuntado | Mantener clic izquierdo |
| Construir | Clic derecho |
| Elegir pieza | 1 Bloque, 2 Pared, 3 Piso, 4 Rampa |
| Cambiar material | Q y E, o la rueda del mouse |
| Liberar el mouse | Esc |
| Volver a atrapar el mouse | Clic sobre la ventana |

## Qué vas a practicar

En este proyecto vas a usar un raycast: un rayo invisible que sale de la
cámara hacia donde miras y averigua qué toca primero. El `raycast()` de
Ursina necesita colliders, y darle collider a cada chunk sería caro, así que
aquí el rayo recorre la cuadrícula de bloques con el algoritmo DDA. En cada
paso avanza hasta el siguiente borde de celda que tenga más cerca, así no se
salta ningún bloque y nunca revisa uno de más. Además del bloque, el rayo
devuelve la cara por la que entró, y ahí es donde se construye.

Cambiar un bloque no rehace todo el mundo: solo se recalcula la malla de su
chunk. Si el bloque está en la orilla, también la del chunk vecino, porque
cada chunk guarda una copia del borde de sus vecinos para decidir qué caras
dibujar. Las piezas grandes cambian muchos bloques de una vez, pero cada
chunk se reconstruye una sola vez.

Símbolos y sintaxis nuevos: el raycast por la cuadrícula con el algoritmo
DDA, `math.inf`, `random.uniform()`, `dict.pop()` con valor por defecto,
`set.update()`, `np.array_equal()` y `np.copyto()`, el modelo
`wireframe_cube`, `held_keys` para el mouse y entidades hijas de
`camera.ui` para la interfaz.
