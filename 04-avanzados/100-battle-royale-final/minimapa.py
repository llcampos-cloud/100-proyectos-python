"""Minimapa: una imagen del terreno alrededor del jugador, hecha con numpy."""

import math

import numpy as np

# PIL (Pillow) es la biblioteca de imágenes que Ursina ya instala. Aquí
# convierte un arreglo de numpy en una imagen para usarla como textura.
from PIL import Image
from ursina import Entity, Texture, camera, color, time

import config
from chunk import calcular_superficie
from mundo import Mundo

COLORES = (np.array(config.COLORES_MATERIAL) * 255).astype(np.uint8)
COLOR_VACIO = (20, 22, 30)


class Minimapa(Entity):
    """Cuadro en una esquina con el terreno, la zona y los cofres."""

    def __init__(self):
        super().__init__(parent=camera.ui, position=(0.72, 0.28))
        tamano = 0.3
        Entity(parent=self, model="quad", scale=tamano + 0.01,
               color=color.black66, z=0.01, ignore=True)
        self.mapa = Entity(parent=self, model="quad", scale=tamano,
                           ignore=True)
        self.tiempo = 0.0
        # Colores ya calculados de cada chunk, con la entidad que tenía al
        # calcularlos: si el chunk se reconstruye, su entidad cambia y se
        # vuelven a calcular
        self.cache = {}

    def colores_de(self, chunk) -> np.ndarray:
        """Color de la superficie de cada columna de un chunk."""
        guardado = self.cache.get(chunk.coordenada)
        if guardado is not None and guardado[0] is chunk.entidad:
            return guardado[1]
        tamano = config.TAMANO_CHUNK
        superficie, con_agua = calcular_superficie(chunk.bloques)
        filas_x, filas_z = np.indices((tamano, tamano))
        alto = np.clip(superficie - 1, 0, config.ALTURA_MUNDO - 1)
        material = chunk.bloques[filas_x + 1, alto, filas_z + 1]
        material = np.where(con_agua, config.AGUA, material)
        colores = COLORES[material]
        self.cache[chunk.coordenada] = (chunk.entidad, colores)
        return colores

    def actualizar(self, mundo: Mundo, posicion, zona: dict, cofres: list):
        """Rehace la imagen cada INTERVALO_MINIMAPA segundos."""
        self.tiempo -= time.dt
        if self.tiempo > 0:
            return
        self.tiempo = config.INTERVALO_MINIMAPA
        lado = config.TAMANO_MINIMAPA
        tamano = config.TAMANO_CHUNK
        x0 = math.floor(posicion.x) - lado // 2
        z0 = math.floor(posicion.z) - lado // 2
        # La imagen es un arreglo de alto x ancho x 3 (rojo, verde, azul).
        # El índice [x, z] guarda la columna del mundo (x0 + x, z0 + z).
        imagen = np.zeros((lado, lado, 3), dtype=np.uint8)
        imagen[:, :] = COLOR_VACIO
        for coordenada, chunk in mundo.chunks.items():
            # Posición del chunk dentro de la imagen; se recorta lo que
            # queda fuera del cuadro
            desde_x = coordenada[0] * tamano - x0
            desde_z = coordenada[1] * tamano - z0
            ix0 = max(0, desde_x)
            iz0 = max(0, desde_z)
            ix1 = min(lado, desde_x + tamano)
            iz1 = min(lado, desde_z + tamano)
            if ix0 < ix1 and iz0 < iz1:
                colores = self.colores_de(chunk)
                imagen[ix0:ix1, iz0:iz1] = colores[ix0 - desde_x:ix1 - desde_x,
                                                   iz0 - desde_z:iz1 - desde_z]
        self.dibujar_zona(imagen, x0, z0, zona)
        for cofre in cofres:
            cx = math.floor(cofre[0]) - x0
            cz = math.floor(cofre[2]) - z0
            if 1 <= cx < lado - 1 and 1 <= cz < lado - 1:
                imagen[cx - 1:cx + 2, cz - 1:cz + 2] = (255, 214, 0)
        centro = lado // 2
        imagen[centro - 1:centro + 2, centro - 1:centro + 2] = (255, 60, 60)
        # En la pantalla, x va a la derecha y z hacia arriba: se transpone
        # para que las filas sean z y se voltea para que z crezca hacia
        # arriba
        pixeles = np.flipud(imagen.transpose(1, 0, 2))
        # fromarray() hace la imagen a partir del arreglo; Texture() la
        # convierte en textura, y filtering=None la deja pixelada
        self.mapa.texture = Texture(Image.fromarray(pixeles),
                                    filtering=None)

    def dibujar_zona(self, imagen: np.ndarray, x0: int, z0: int,
                     zona: dict):
        """Marca el borde de la zona actual y el de la siguiente."""
        if zona is None:
            return
        lado = config.TAMANO_MINIMAPA
        columnas_x, columnas_z = np.indices((lado, lado))
        mundo_x = columnas_x + x0 + 0.5
        mundo_z = columnas_z + z0 + 0.5
        circulos = [(zona["c"], zona["r"], (255, 255, 255)),
                    (zona["sc"], zona["sr"], (80, 200, 255))]
        for centro, radio, color_borde in circulos:
            distancia = np.sqrt((mundo_x - centro[0]) ** 2
                                + (mundo_z - centro[1]) ** 2)
            borde = np.abs(distancia - radio) < 0.8
            imagen[borde] = color_borde
