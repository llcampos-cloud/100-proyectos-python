"""Muñecos de práctica que reciben daño y reaparecen."""

import math

from ursina import Entity, Vec3, color, time

import config
from mundo import Mundo

COLOR_CUERPO = color.rgb(0.85, 0.75, 0.55)
COLOR_CABEZA = color.rgb(0.9, 0.82, 0.62)
COLOR_POSTE = color.rgb(0.35, 0.25, 0.18)


class Muneco(Entity):
    """Blanco con cuerpo y cabeza; la cabeza recibe el doble de daño."""

    def __init__(self, contenedor: Entity, posicion: Vec3):
        super().__init__(parent=contenedor, position=posicion)
        self.vida = config.VIDA_MUNECO
        self.tiempo_caido = 0.0
        Entity(parent=self, model="cube", scale=(0.12, 0.6, 0.12), y=0.3,
               color=COLOR_POSTE, ignore=True)
        # Cada parte tiene su propio collider de caja para que el raycast
        # sepa si el tiro dio en el cuerpo o en la cabeza
        self.cuerpo = Entity(parent=self, model="cube", y=1.1,
                             scale=(0.8, 1.0, 0.45), color=COLOR_CUERPO,
                             collider="box", ignore=True)
        self.cabeza = Entity(parent=self, model="cube", y=1.9, scale=0.5,
                             color=COLOR_CABEZA, collider="box", ignore=True)
        # Cada parte guarda a qué muñeco pertenece y cuánto multiplica el
        # daño, así el arma no necesita saber cómo está armado el muñeco
        self.cuerpo.objetivo = self
        self.cuerpo.multiplicador = 1
        self.cabeza.objetivo = self
        self.cabeza.multiplicador = 2
        # billboard=True hace que la barra siempre mire a la cámara
        self.fondo_vida = Entity(parent=self, model="quad", y=2.5,
                                 scale=(1, 0.1), color=color.black66,
                                 billboard=True, ignore=True)
        self.barra_vida = Entity(parent=self.fondo_vida, model="quad",
                                 origin_x=-0.5, x=-0.5, z=-0.01,
                                 color=color.lime, ignore=True)

    def recibir_dano(self, cantidad: float) -> bool:
        """Resta vida. Devuelve True si el golpe lo derribó."""
        if self.vida <= 0:
            return False
        self.vida -= cantidad
        self.barra_vida.scale_x = max(0, self.vida / config.VIDA_MUNECO)
        if self.vida <= 0:
            self.caer()
            return True
        return False

    def caer(self):
        """Lo oculta y desactiva sus colliders hasta que reaparezca."""
        self.vida = 0
        self.tiempo_caido = config.REAPARICION_MUNECO
        self.visible = False
        self.cuerpo.collision = False
        self.cabeza.collision = False

    def update(self):
        """Cuenta el tiempo caído y lo levanta otra vez."""
        if self.vida > 0:
            return
        self.tiempo_caido -= time.dt
        if self.tiempo_caido <= 0:
            self.vida = config.VIDA_MUNECO
            self.barra_vida.scale_x = 1
            self.visible = True
            self.cuerpo.collision = True
            self.cabeza.collision = True

    def centro(self) -> Vec3:
        """Devuelve el punto medio del cuerpo, para medir explosiones."""
        return self.world_position + Vec3(0, 1.2, 0)


def crear_munecos(mundo: Mundo, contenedor: Entity, centro: Vec3) -> list:
    """Coloca muñecos en círculo alrededor de un punto, sobre el suelo."""
    munecos = []
    cantidad = config.CANTIDAD_MUNECOS
    for numero in range(cantidad):
        angulo = math.radians(numero * 360 / cantidad)
        x = math.floor(centro.x + math.cos(angulo) * 10)
        z = math.floor(centro.z + math.sin(angulo) * 10)
        y = max(mundo.altura_superficie(x, z), config.NIVEL_AGUA)
        munecos.append(Muneco(contenedor, Vec3(x + 0.5, y, z + 0.5)))
    return munecos
