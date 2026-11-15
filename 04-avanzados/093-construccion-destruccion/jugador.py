"""Jugador en primera persona que choca contra los bloques del mundo.

En el proyecto 091 se usaba FirstPersonController, que detecta el suelo con
raycasts contra colliders. Darle collider a cada chunk obligaría al motor a
revisar miles de triángulos, así que aquí el jugador consulta directamente
la cuadrícula de bloques: saber si una celda es sólida es solo leer un
número del arreglo.
"""

import math

from ursina import Entity, Vec3, camera, color, held_keys, mouse, time

import config
from mundo import Mundo

# Si un cuadro tarda mucho (por ejemplo al arrastrar la ventana), el delta
# time se limita para que el jugador no atraviese paredes de un salto
DT_MAXIMO = 0.05


class Jugador(Entity):
    """Cámara con movimiento, salto, gravedad y nado."""

    def __init__(self, mundo: Mundo, posicion: Vec3):
        super().__init__(position=posicion)
        self.mundo = mundo
        self.velocidad_y = 0.0
        self.en_suelo = False
        self.en_agua = False
        # La cámara cuelga de un pivote a la altura de los ojos. El
        # jugador gira a los lados (eje y) y el pivote arriba y abajo.
        self.pivote = Entity(parent=self, y=config.ALTURA_OJOS)
        camera.parent = self.pivote
        camera.position = (0, 0, 0)
        camera.rotation = (0, 0, 0)
        camera.fov = config.CAMPO_VISION
        # La mira es un rombo pequeño en el centro de la interfaz
        self.mira = Entity(parent=camera.ui, model="quad", color=color.white,
                           scale=0.008, rotation_z=45)
        mouse.locked = True

    def update(self):
        """Gira con el mouse y se mueve sin atravesar bloques."""
        # Mientras el chunk de abajo no existe, el jugador espera quieto
        if not self.mundo.chunk_cargado(self.x, self.z):
            return
        dt = min(time.dt, DT_MAXIMO)
        if mouse.locked:
            sensibilidad = config.SENSIBILIDAD_MOUSE
            self.rotation_y += mouse.velocity[0] * sensibilidad
            self.pivote.rotation_x -= mouse.velocity[1] * sensibilidad
            self.pivote.rotation_x = max(-89, min(self.pivote.rotation_x, 89))

        # forward y right son las direcciones hacia donde mira el jugador
        direccion = (self.forward * (held_keys["w"] - held_keys["s"])
                     + self.right * (held_keys["d"] - held_keys["a"]))
        direccion.y = 0
        if direccion.length() > 0:
            direccion = direccion.normalized()

        self.en_agua = self.mundo.material_en(
            math.floor(self.x), math.floor(self.y + 0.5),
            math.floor(self.z)) == config.AGUA
        if self.en_agua:
            velocidad = config.VELOCIDAD_EN_AGUA
            # En el agua la gravedad pesa menos y Espacio sirve para nadar
            self.velocidad_y -= config.GRAVEDAD * 0.3 * dt
            if held_keys["space"]:
                self.velocidad_y = config.IMPULSO_NADO
            self.velocidad_y = max(self.velocidad_y, -3)
        else:
            velocidad = config.VELOCIDAD_JUGADOR
            self.velocidad_y -= config.GRAVEDAD * dt

        self.mover_horizontal(direccion * velocidad * dt)
        self.mover_vertical(self.velocidad_y * dt)

    def input(self, key):
        """Salta con Espacio si está pisando suelo."""
        if key == "space" and self.en_suelo and not self.en_agua:
            self.velocidad_y = config.IMPULSO_SALTO
            self.en_suelo = False

    def choca_en(self, x: float, y: float, z: float) -> bool:
        """Revisa si la caja del jugador en esa posición toca un bloque."""
        # La caja del jugador mide 2 radios de ancho y ALTURA_JUGADOR de
        # alto. Se revisan todas las celdas que toca esa caja.
        radio = config.RADIO_JUGADOR
        desde_x = math.floor(x - radio)
        hasta_x = math.floor(x + radio)
        desde_y = math.floor(y)
        hasta_y = math.floor(y + config.ALTURA_JUGADOR - 0.01)
        desde_z = math.floor(z - radio)
        hasta_z = math.floor(z + radio)
        for bx in range(desde_x, hasta_x + 1):
            for by in range(desde_y, hasta_y + 1):
                for bz in range(desde_z, hasta_z + 1):
                    if self.mundo.es_solido(bx, by, bz):
                        return True
        return False

    def ocupa_celda(self, x: int, y: int, z: int) -> bool:
        """Devuelve True si la celda se cruza con el cuerpo del jugador."""
        # Dos cajas se cruzan si se enciman en los tres ejes a la vez
        radio = config.RADIO_JUGADOR
        en_x = x < self.x + radio and x + 1 > self.x - radio
        en_y = y < self.y + config.ALTURA_JUGADOR and y + 1 > self.y
        en_z = z < self.z + radio and z + 1 > self.z - radio
        return en_x and en_y and en_z

    def mover_horizontal(self, movimiento: Vec3):
        """Avanza en x y en z por separado, y sube escalones de un bloque."""
        # Moverse un eje a la vez permite deslizarse junto a una pared en
        # lugar de quedarse pegado a ella
        for eje in ["x", "z"]:
            # getattr(objeto, "x") lee el atributo cuyo nombre está en el
            # texto, igual que objeto.x; setattr() lo cambia. Así un mismo
            # código sirve para los dos ejes.
            paso = getattr(movimiento, eje)
            if paso != 0:
                self.mover_en_eje(eje, paso)

    def mover_en_eje(self, eje: str, paso: float):
        """Intenta moverse en un eje; si choca, prueba subir un bloque."""
        nueva = Vec3(self.x, self.y, self.z)
        setattr(nueva, eje, getattr(nueva, eje) + paso)
        if not self.choca_en(nueva.x, nueva.y, nueva.z):
            self.position = nueva
        elif self.en_suelo and not self.choca_en(nueva.x, nueva.y + 1,
                                                  nueva.z):
            # Un desnivel de un bloque se sube caminando, sin saltar
            self.position = Vec3(nueva.x, nueva.y + 1, nueva.z)

    def mover_vertical(self, paso: float):
        """Cae o sube; al tocar suelo o techo, se detiene."""
        nueva_y = self.y + paso
        if not self.choca_en(self.x, nueva_y, self.z):
            self.y = nueva_y
            self.en_suelo = False
            return
        if paso < 0:
            # Se apoya justo encima del bloque que tocó
            self.y = math.floor(nueva_y) + 1
            self.en_suelo = True
        self.velocidad_y = 0
