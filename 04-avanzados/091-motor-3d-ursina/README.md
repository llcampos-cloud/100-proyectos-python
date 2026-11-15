# 091 Motor 3D con Ursina

Primer proyecto de la serie Último Bloque, un juego 3D que vas a construir
paso a paso hasta el proyecto 100. Aquí todavía no hay juego: hay un
escenario de prueba con un suelo, bloques de colores y una escalera. Te
mueves en primera persona, saltas sobre los bloques, ves el cielo y las
sombras que proyecta el sol, y un contador te dice a cuántos cuadros por
segundo corre todo.

## Arquitectura

| Archivo | Responsabilidad |
|---|---|
| `config.py` | Todos los valores ajustables: ventana, jugador, luz y la lista de bloques del escenario |
| `main.py` | Punto de entrada: crea la ventana, la luz, el escenario, el jugador y el contador de FPS |

Separar la configuración desde el principio va a importar mucho: en los
siguientes proyectos se agregan archivos para el mundo, el jugador, las
armas y la red, y todos leen sus valores de `config.py`.

## Qué se agregó

Es el punto de partida de la serie, así que todo es nuevo.

## Cómo instalarlo

Desde esta carpeta:

```bash
pip install -r requirements.txt
```

Ursina instala también Panda3D, el motor sobre el que está construido.

## Cómo ejecutarlo

```bash
python main.py
```

En Windows también puedes usar `py main.py`, y en macOS o Linux `python3 main.py`.

## Controles

| Acción | Control |
|---|---|
| Moverte | W, A, S, D |
| Mirar alrededor | Mouse |
| Saltar | Espacio |
| Liberar el mouse | Esc |
| Volver a atrapar el mouse | Clic sobre la ventana |
| Salir | Cerrar la ventana |

## Qué vas a practicar

En este proyecto conoces Ursina, un motor de juegos 3D para Python. Todo lo
que hay en la escena es una `Entity`: tiene un modelo (un cubo, un plano),
una posición en tres ejes, una escala y un color. Si además le das un
`collider`, se vuelve sólida y el jugador no la puede atravesar.

`FirstPersonController` junta en una sola entidad la cámara, el movimiento,
el salto y la gravedad. Para saber si está pisando algo lanza un raycast,
un rayo invisible hacia abajo, y por eso el suelo necesita su collider.

La luz es un `DirectionalLight`, que ilumina como el sol: desde una
dirección y con rayos paralelos. Con `shadows=True` calcula un mapa de
sombras, y el shader `lit_with_shadows_shader` usa ese mapa para oscurecer
lo que queda tapado.

A diferencia de pygame, aquí no escribes el ciclo de juego: `app.run()` lo
ejecuta por ti y en cada cuadro llama al método `update()` de cada entidad y
a la función `input()` con cada tecla.

Símbolos y sintaxis nuevos: el motor Ursina con `Ursina()`, `Entity`,
`FirstPersonController`, `collider`, `Sky`, `DirectionalLight` con sombras,
`lit_with_shadows_shader`, `mouse.locked`, los métodos `update()` e
`input()` que llama el motor, `import` con varios nombres entre paréntesis
y los operadores de asignación aumentada `+=` y `-=`.
