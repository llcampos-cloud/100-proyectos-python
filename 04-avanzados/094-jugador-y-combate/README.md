# 094 Jugador y combate

Cuarto paso de Último Bloque. Ahora tienes vida y escudo, y una caída desde
muy alto te hace daño. Llevas dos armas: un rifle automático que acierta al
instante y un lanzacohetes cuyos cohetes estallan y abren cráteres en el
terreno. Alrededor de donde apareces hay muñecos de práctica con barra de
vida: un tiro en la cabeza hace el doble de daño y, cuando caen, vuelven a
levantarse a los pocos segundos. Si tu vida llega a cero, reapareces en el
punto de inicio.

## Arquitectura

| Archivo | Responsabilidad |
|---|---|
| `config.py` | Valores ajustables, ahora con salud, armas, explosiones y muñecos |
| `terreno.py` | Altura del suelo con ruido simplex y numpy |
| `chunk.py` | Bloques de un chunk y su malla con solo las caras visibles |
| `mundo.py` | Chunks en un hilo, cambios de bloques, raycast y explosiones |
| `jugador.py` | Movimiento, vida, escudo, daño por caída, retroceso y reaparición |
| `armas.py` | Clase base `Arma`, el rifle, el lanzacohetes y su cohete |
| `munecos.py` | Muñecos de práctica |
| `equipo.py` | Ranura elegida: decide si el clic dispara o construye |
| `construccion.py` | Romper y colocar piezas |
| `interfaz.py` | FPS, información, barra de ranuras, barra de progreso y HUD |
| `main.py` | Punto de entrada |

Las armas siguen una jerarquía de herencia. `Arma` es una clase abstracta
que se encarga de lo común: munición, espera entre disparos, recarga y
retroceso. `Rifle` y `Lanzacohetes` solo escriben lo que las distingue: su
modelo y qué pasa al disparar. `Equipo` las trata a las dos igual, sin
saber cuál tiene en la mano.

## Qué se agregó

- `armas.py`, `munecos.py` y `equipo.py`.
- En `jugador.py`: vida, escudo, daño por caída, muerte y reaparición, y el
  retroceso que levanta la mira al disparar y regresa poco a poco.
- En `mundo.py`: el raycast ahora devuelve también la distancia, y
  `romper_esfera()` rompe los bloques que alcanza una explosión según su
  resistencia: la madera cede fácil y el metal casi nunca.
- En `interfaz.py`: el HUD con barras de vida y escudo, munición, avisos,
  marca de impacto y un velo rojo al recibir daño. La barra de abajo ahora
  tiene las dos armas y las cuatro piezas.
- Para cuidar el rendimiento, las entidades que no necesitan `update()`
  llevan `ignore=True`, la distancia de carga bajó a 4 chunks y los textos
  solo se reescriben cuando cambian.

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

En este proyecto la herencia y las clases abstractas del proyecto 060
organizan algo grande. `Arma` no es una `Entity`: Ursina usa una metaclase
propia que no se puede mezclar con `ABC`, así que cada arma tiene su modelo
como atributo, que es composición, y el equipo llama a su `actualizar()` en
cada cuadro.

El rifle dispara dos raycasts: uno por la cuadrícula de bloques y otro, el
de Ursina, solo contra los muñecos, que sí tienen collider. Gana el que toca
más cerca, así un muñeco detrás de una pared no recibe el tiro. El cohete,
en cambio, es un proyectil: avanza un poco en cada cuadro y, si en un cuadro
recorre más de medio bloque, divide el avance en pasos para no atravesar
paredes delgadas.

Símbolos y sintaxis nuevos: `raycast()` de Ursina con `traverse_target`,
`HitInfo` con `hit`, `entity`, `distance` y `world_point`, `look_at()`,
`billboard`, `ignore=True`, `collision` para apagar un collider,
`math.dist()`, `id()` y el operador `+` para unir listas.
