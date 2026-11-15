# 092 Mundo procedural

Segundo paso de Último Bloque. El escenario de prueba se convierte en un
mundo de bloques generado por código: playas, lagos, colinas de pasto,
montañas de piedra y cimas nevadas. El mundo aparece alrededor de ti
mientras caminas y desaparece a tus espaldas, así que puedes avanzar en
cualquier dirección sin llegar a un borde. Con la misma semilla siempre
obtienes el mismo mundo, y con otra, uno distinto.

## Arquitectura

| Archivo | Responsabilidad |
|---|---|
| `config.py` | Valores ajustables: semilla, tamaño de los chunks, materiales y colores, jugador, luz y niebla |
| `terreno.py` | Calcula la altura del suelo con ruido simplex y numpy |
| `chunk.py` | Llena de bloques un chunk y calcula su malla con solo las caras visibles |
| `mundo.py` | Decide qué chunks cargar y descargar, y los genera en un hilo aparte |
| `jugador.py` | Movimiento en primera persona con choques contra la cuadrícula de bloques |
| `interfaz.py` | Contador de FPS e información del mundo |
| `main.py` | Punto de entrada: lee la semilla y crea el juego |

El mundo se divide en chunks de 16 x 16 columnas. Cada chunk guarda sus
bloques en un arreglo de numpy y se dibuja como una sola malla. Así, en
pantalla hay unas cien entidades en lugar de cientos de miles de cubos.

## Qué se agregó

- El escenario de prueba del 091 se reemplazó por el mundo generado.
- `FirstPersonController` se reemplazó por un jugador propio. Darle collider
  a cada chunk obligaría al motor a revisar miles de triángulos; el jugador
  nuevo solo pregunta al mundo si una celda es sólida, que es leer un número
  del arreglo. De paso puede nadar y sube escalones de un bloque caminando.
- El contador de FPS pasó a `interfaz.py`, junto a un texto con la semilla,
  la posición y los chunks cargados.
- La zona de sombras sigue al jugador, y la niebla oculta el borde del mundo
  cargado.

## Cómo instalarlo

Desde esta carpeta:

```bash
pip install -r requirements.txt
```

## Cómo ejecutarlo

```bash
python main.py
```

Para otra semilla, escríbela después del nombre del archivo:

```bash
python main.py 1234
```

En Windows también puedes usar `py main.py`, y en macOS o Linux `python3 main.py`.

Si tu computadora va lenta, abre `config.py` y cambia `SOMBRAS` a `False` o
baja `DISTANCIA_CARGA`.

## Controles

| Acción | Control |
|---|---|
| Moverte | W, A, S, D |
| Mirar alrededor | Mouse |
| Saltar | Espacio |
| Nadar hacia arriba | Mantener Espacio en el agua |
| Liberar el mouse | Esc |
| Volver a atrapar el mouse | Clic sobre la ventana |
| Salir | Cerrar la ventana |

## Qué vas a practicar

En este proyecto vas a generar terreno con ruido simplex: valores que
cambian de forma suave, así que dos lugares cercanos tienen alturas
parecidas y se forman colinas en lugar de picos al azar. Se suman varias
capas de ruido, llamadas octavas: la primera da las montañas grandes y las
siguientes, más finas, agregan detalle.

Todo el cálculo pesado usa numpy, que aplica una operación a un arreglo
entero de una vez. Para saber qué caras dibujar, el chunk compara su
arreglo de bloques con una copia desplazada un lugar en cada dirección: una
cara se dibuja solo si el vecino es aire. Ninguna cara oculta llega a la
tarjeta de video.

Generar un chunk tarda unos milisegundos, así que se hace en un hilo
aparte con `threading`, y los resultados viajan al juego por una cola de
`queue`. La malla, en cambio, se crea en el hilo principal: la escena de
Panda3D no es segura entre hilos, y si dos hilos la cambian a la vez el
programa puede fallar de formas difíciles de encontrar.

Símbolos y sintaxis nuevos: la biblioteca `numpy` con arreglos,
broadcasting, máscaras y funciones como `np.arange()`, `np.argwhere()` y
`np.repeat()`; los operadores `&`, `|` y `~` sobre arreglos y `^` (XOR);
`opensimplex`; los módulos `threading`, `queue` y `sys` con `sys.argv`;
`Mesh` con arreglos de vértices, colores, normales y triángulos; `getattr()`
y `setattr()`; `is not None`; y `scene.fog_density` para la niebla.
