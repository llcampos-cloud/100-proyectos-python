"""Chunks: pedazos del mundo de TAMANO_CHUNK x TAMANO_CHUNK columnas.

Cada chunk guarda sus bloques en un arreglo de numpy y se dibuja como una
sola malla combinada que solo tiene las caras que se pueden ver.
"""

import numpy as np
from ursina import Entity, Mesh, Shader, destroy
from ursina.shaders import lit_with_shadows_shader

import config
from terreno import GeneradorTerreno

# Las seis direcciones de las caras de un cubo
DIRECCIONES = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1),
               (0, 0, -1)]
# Las cuatro esquinas de cada cara, en el mismo orden que DIRECCIONES. Un
# bloque en (x, y, z) ocupa el cubo de (x, y, z) a (x + 1, y + 1, z + 1).
ESQUINAS = np.array([
    [(1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)],
    [(0, 0, 1), (0, 1, 1), (0, 1, 0), (0, 0, 0)],
    [(0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0)],
    [(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)],
    [(1, 0, 1), (1, 1, 1), (0, 1, 1), (0, 0, 1)],
    [(0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0)],
], dtype=np.float32)
# Brillo de cada cara: la de arriba recibe más luz y la de abajo menos,
# así los bloques se distinguen aunque tengan el mismo color
BRILLO_CARA = [0.82, 0.82, 1.0, 0.55, 0.9, 0.9]
COLORES = np.array(config.COLORES_MATERIAL, dtype=np.float32)
# Entradas del shader que valen lo mismo para todos los chunks. En lugar
# de dárselas a cada uno, se dan una vez a la raíz de la escena y los
# chunks las heredan.
ENTRADAS_DE_ESCENA = ["camera_world_position", "fog_color", "fog_start",
                      "fog_end"]


def crear_shader_terreno() -> Shader:
    """Copia del shader con sombras, sin las entradas de la escena."""
    # Ursina vuelve a mandar la posición de la cámara a cada entidad con
    # este shader en cada cuadro. Con decenas de chunks, el perfil de
    # cProfile mostró que eso costaba varios milisegundos por cuadro.
    shader = Shader(name="terreno", language=Shader.GLSL,
                    vertex=lit_with_shadows_shader.vertex,
                    fragment=lit_with_shadows_shader.fragment)
    for clave, valor in lit_with_shadows_shader.default_input.items():
        if clave not in ENTRADAS_DE_ESCENA:
            shader.default_input[clave] = valor
    shader.default_input["shadow_samples"] = config.MUESTRAS_SOMBRA
    return shader


def generar_bloques(generador: GeneradorTerreno,
                    coordenada: tuple) -> np.ndarray:
    """Crea el arreglo de materiales de un chunk con un borde extra."""
    tamano = config.TAMANO_CHUNK
    cx, cz = coordenada
    # El arreglo mide una columna más por cada lado. Ese borde copia los
    # bloques de los chunks vecinos y sirve para saber si una cara en la
    # orilla queda tapada, sin tener que consultar al vecino.
    ancho = tamano + 2
    alturas = generador.alturas(cx * tamano - 1, cz * tamano - 1, ancho)

    # np.newaxis agrega una dimensión de tamaño 1. Al comparar arreglos de
    # forma (ancho, 1, ancho) con (1, alto, 1), numpy repite cada uno para
    # completar la forma (ancho, alto, ancho): esto se llama broadcasting.
    # Así se decide de una vez, para cada bloque, si está bajo el suelo.
    y = np.arange(config.ALTURA_MUNDO)[np.newaxis, :, np.newaxis]
    altura = alturas[:, np.newaxis, :]
    bloques = np.full((ancho, config.ALTURA_MUNDO, ancho), config.AIRE,
                      dtype=np.uint8)

    # Material de la superficie según la altura de cada columna
    superficie = np.full(alturas.shape, config.NIEVE, dtype=np.uint8)
    superficie[alturas <= config.LIMITE_PIEDRA] = config.PIEDRA
    superficie[alturas <= config.LIMITE_PASTO] = config.PASTO
    superficie[alturas <= config.LIMITE_ARENA] = config.ARENA
    debajo = np.where(superficie == config.PASTO, config.TIERRA, superficie)

    # Cada máscara es un arreglo de True y False; al usarla como índice,
    # solo se cambian los bloques donde vale True. Con arreglos de numpy,
    # & funciona como and, | como or y ~ como not, elemento por elemento.
    profundo = y < altura - config.PROFUNDIDAD_TIERRA
    cerca = (y < altura - 1) & ~profundo
    tope = y == altura - 1
    bloques[profundo] = config.PIEDRA
    bloques[cerca] = np.broadcast_to(debajo[:, np.newaxis, :],
                                     bloques.shape)[cerca]
    bloques[tope] = np.broadcast_to(superficie[:, np.newaxis, :],
                                    bloques.shape)[tope]
    # El agua llena el aire que queda por debajo del nivel del mar
    agua = (y >= altura) & (y < config.NIVEL_AGUA)
    bloques[agua] = config.AGUA
    return bloques


def caras_visibles(centro: np.ndarray, vecino: np.ndarray, numero: int,
                   coordenada: tuple) -> dict:
    """Calcula las caras de una dirección que no tapa ningún vecino."""
    # Una cara se ve si el bloque no es aire y el vecino es aire, o si el
    # vecino es agua y el bloque no lo es
    visible = (centro != config.AIRE) & (
        (vecino == config.AIRE)
        | ((vecino == config.AGUA) & (centro != config.AGUA)))
    # np.argwhere() devuelve las coordenadas de cada True
    posiciones = np.argwhere(visible).astype(np.float32)
    if len(posiciones) == 0:
        return {}
    materiales = centro[visible]

    # Cada cara tiene 4 vértices: la posición del bloque más las esquinas
    # de esa cara. reshape() acomoda los datos en una lista de puntos de 3
    # números.
    esquinas = posiciones[:, np.newaxis, :] + ESQUINAS[numero]

    # Un poco de variación de color por bloque, calculada a partir de su
    # posición global, para que el terreno no se vea plano. ^ es el
    # operador XOR: mezcla los bits de los tres números para obtener un
    # valor que parece al azar pero siempre es el mismo en ese lugar.
    tamano = config.TAMANO_CHUNK
    gx = posiciones[:, 0].astype(np.int64) + coordenada[0] * tamano
    gy = posiciones[:, 1].astype(np.int64)
    gz = posiciones[:, 2].astype(np.int64) + coordenada[1] * tamano
    mezcla = (gx * 73856093) ^ (gy * 19349663) ^ (gz * 83492791)
    variacion = 0.92 + (mezcla % 100) / 100 * 0.12
    brillo = variacion * BRILLO_CARA[numero]
    rgb = COLORES[materiales] * brillo[:, np.newaxis]
    rgba = np.concatenate([rgb, np.ones((len(rgb), 1))], axis=1)
    normal = np.array(DIRECCIONES[numero], dtype=np.float32)
    return {
        "vertices": esquinas.reshape(-1, 3),
        # np.repeat() repite cada color 4 veces, uno por vértice
        "colores": np.repeat(rgba, 4, axis=0),
        # np.tile() copia la normal una vez por vértice
        "normales": np.tile(normal, (len(posiciones) * 4, 1)),
    }


def calcular_malla(bloques: np.ndarray, coordenada: tuple) -> dict:
    """Calcula vértices, colores y triángulos de las caras visibles."""
    tamano = config.TAMANO_CHUNK
    alto = config.ALTURA_MUNDO
    # Se agrega una capa abajo (piedra, para no dibujar el fondo del
    # mundo) y otra arriba (aire) para revisar también las caras en y
    piso = np.full((tamano + 2, 1, tamano + 2), config.PIEDRA, dtype=np.uint8)
    cielo = np.full((tamano + 2, 1, tamano + 2), config.AIRE, dtype=np.uint8)
    completo = np.concatenate([piso, bloques, cielo], axis=1)
    centro = completo[1:-1, 1:-1, 1:-1]

    vertices = []
    colores = []
    normales = []
    for numero, direccion in enumerate(DIRECCIONES):
        dx, dy, dz = direccion
        # El vecino de cada bloque en esta dirección se obtiene recortando
        # el arreglo desplazado una posición: sin ningún for por bloque
        vecino = completo[1 + dx:tamano + 1 + dx, 1 + dy:alto + 1 + dy,
                          1 + dz:tamano + 1 + dz]
        caras = caras_visibles(centro, vecino, numero, coordenada)
        if len(caras) > 0:
            vertices.append(caras["vertices"])
            colores.append(caras["colores"])
            normales.append(caras["normales"])

    if len(vertices) == 0:
        return {}

    vertices = np.concatenate(vertices).astype(np.float32)
    caras = len(vertices) // 4
    # Cada cara se parte en dos triángulos. El orden de sus vértices le
    # dice a la tarjeta de video cuál es el frente; la parte de atrás no
    # se dibuja, así que con el orden al revés la cara no se vería.
    base = np.arange(caras, dtype=np.uint32)[:, np.newaxis] * 4
    triangulos = base + np.array([0, 2, 1, 0, 3, 2], dtype=np.uint32)
    return {
        # ravel() aplana el arreglo en una sola fila de números, el formato
        # que Mesh puede copiar directo a la tarjeta de video
        "vertices": vertices.ravel(),
        "colores": np.concatenate(colores).astype(np.float32).ravel(),
        "normales": np.concatenate(normales).astype(np.float32).ravel(),
        "triangulos": triangulos.ravel(),
    }


def calcular_superficie(bloques: np.ndarray) -> tuple:
    """Devuelve (superficie, con_agua) de las columnas de un chunk.

    superficie dice a qué altura se pisa en cada columna y con_agua si
    encima del suelo hay agua. Los bots buscan caminos sobre este mapa de
    alturas en lugar de revisar bloque por bloque.
    """
    tamano = config.TAMANO_CHUNK
    centro = bloques[1:tamano + 1, :, 1:tamano + 1]
    solido = (centro != config.AIRE) & (centro != config.AGUA)
    # [:, ::-1, :] invierte el eje y; argmax() da la primera posición con
    # True, que al revés es el bloque sólido más alto de la columna
    desde_arriba = np.argmax(solido[:, ::-1, :], axis=1)
    superficie = config.ALTURA_MUNDO - desde_arriba
    # np.indices() da dos arreglos con el número de fila y de columna de
    # cada celda, para leer de una vez el bloque encima del suelo
    filas_x, filas_z = np.indices((tamano, tamano))
    alto = np.minimum(superficie, config.ALTURA_MUNDO - 1)
    con_agua = centro[filas_x, alto, filas_z] == config.AGUA
    return superficie, con_agua


class Chunk:
    """Un pedazo del mundo con sus bloques y su entidad dibujada."""

    def __init__(self, coordenada: tuple, bloques: np.ndarray,
                 shader: Shader, modificado: bool = False):
        self.coordenada = coordenada
        self.bloques = bloques
        self.shader = shader
        # True si el jugador cambió algún bloque, para guardarlo al
        # descargarlo en lugar de volver a generarlo desde el ruido
        self.modificado = modificado
        self.entidad = None

    def construir_entidad(self, datos: dict):
        """Crea o reemplaza la entidad con la malla calculada."""
        self.destruir()
        if len(datos) == 0:
            return
        # Mesh recibe los arreglos de una vez: una sola malla para todo el
        # chunk, en lugar de una entidad por bloque. Dibujar una malla de
        # miles de caras cuesta casi lo mismo que dibujar un cubo, pero
        # miles de entidades sueltas saturan al motor.
        malla = Mesh(vertices=datos["vertices"],
                     triangles=datos["triangulos"],
                     colors=datos["colores"], normals=datos["normales"],
                     static=True)
        x = self.coordenada[0] * config.TAMANO_CHUNK
        z = self.coordenada[1] * config.TAMANO_CHUNK
        # ignore=True saca al chunk del ciclo de Ursina: no tiene update()
        # y sus entradas de shader llegan desde la escena
        self.entidad = Entity(model=malla, position=(x, 0, z),
                              shader=self.shader, ignore=True)

    def destruir(self):
        """Quita la entidad de la escena si existe."""
        # is compara si dos nombres apuntan al mismo objeto. is not None es
        # la forma de revisar que la variable sí tiene un valor.
        if self.entidad is not None:
            destroy(self.entidad)
            self.entidad = None
