"""Construcción y destrucción: apuntar, romper, colocar piezas y partículas."""

import random

from ursina import (Entity, Vec3, camera, color, destroy, held_keys, mouse,
                    time)

import config
from interfaz import BarraProgreso
from jugador import Jugador
from mundo import Mundo


class Particula(Entity):
    """Pedacito de bloque que sale volando, cae y se desvanece."""

    def __init__(self, posicion: Vec3, color_particula):
        super().__init__(model="cube", position=posicion, scale=0.14,
                         color=color_particula)
        # random.uniform(a, b) da un decimal al azar entre a y b
        self.velocidad = Vec3(random.uniform(-2, 2), random.uniform(2, 5),
                              random.uniform(-2, 2))
        self.vida = config.VIDA_PARTICULA

    def update(self):
        """Cae por la gravedad, se encoge y desaparece al acabar su vida."""
        self.velocidad.y -= config.GRAVEDAD * time.dt
        self.position += self.velocidad * time.dt
        self.vida -= time.dt
        self.scale = max(0.01, 0.14 * self.vida / config.VIDA_PARTICULA)
        if self.vida <= 0:
            destroy(self)


def sumar(celda: tuple, direccion: tuple, veces: int) -> tuple:
    """Devuelve la celda desplazada veces pasos en una dirección."""
    return (celda[0] + direccion[0] * veces, celda[1] + direccion[1] * veces,
            celda[2] + direccion[2] * veces)


class Constructor(Entity):
    """Rompe el bloque apuntado o coloca piezas en la cara apuntada."""

    def __init__(self, mundo: Mundo, jugador: Jugador):
        super().__init__()
        self.mundo = mundo
        self.jugador = jugador
        # wireframe_cube es un cubo hecho solo de aristas: marca el bloque
        # apuntado sin taparlo
        self.marco = Entity(model="wireframe_cube", color=color.black,
                            scale=1.02, visible=False, ignore=True)
        self.progreso_ui = BarraProgreso()
        # Solo trabaja cuando el jugador tiene elegida una pieza; con un
        # arma en la mano, el clic dispara en lugar de romper
        self.activo = False
        # Conexión con el servidor para avisar de los bloques cambiados
        self.red = None
        self.pieza = 0
        self.indice_material = 0
        self.golpe = None
        self.objetivo = None
        self.progreso = 0.0

    def material_actual(self) -> int:
        """Devuelve el número del material elegido para construir."""
        return config.MATERIALES_CONSTRUCCION[self.indice_material]

    def cambiar_material(self, paso: int):
        """Pasa al material siguiente (paso 1) o al anterior (paso -1)."""
        cantidad = len(config.MATERIALES_CONSTRUCCION)
        self.indice_material = (self.indice_material + paso) % cantidad

    def update(self):
        """Apunta desde la cámara y avanza el progreso para romper."""
        if not self.activo:
            self.marco.visible = False
            self.reiniciar_progreso()
            return
        # El rayo sale de la cámara hacia donde mira, que es el centro de
        # la pantalla, justo donde está la mira
        self.golpe = self.mundo.raycast(camera.world_position, camera.forward,
                                        config.ALCANCE)
        if self.golpe is None:
            self.marco.visible = False
            self.reiniciar_progreso()
            return
        bloque = self.golpe[0]
        self.marco.position = Vec3(bloque[0] + 0.5, bloque[1] + 0.5,
                                   bloque[2] + 0.5)
        self.marco.visible = True
        if held_keys["left mouse"] and mouse.locked:
            self.avanzar_rotura(bloque)
        else:
            self.reiniciar_progreso()

    def reiniciar_progreso(self):
        """Cancela la rotura en curso."""
        self.objetivo = None
        self.progreso = 0.0
        self.progreso_ui.mostrar(0)

    def avanzar_rotura(self, bloque: tuple):
        """Suma tiempo al bloque apuntado y lo rompe al completar."""
        if bloque[1] < config.ALTURA_MINIMA_ROMPIBLE:
            return
        # Si cambia de bloque, el progreso empieza de cero
        if bloque != self.objetivo:
            self.objetivo = bloque
            self.progreso = 0.0
        material = self.mundo.material_en(bloque[0], bloque[1], bloque[2])
        # Cada material tarda distinto en romperse: el metal resiste más
        self.progreso += time.dt / config.RESISTENCIA[material]
        self.progreso_ui.mostrar(self.progreso)
        if self.progreso >= 1:
            self.romper(bloque, material)
            self.reiniciar_progreso()

    def romper(self, bloque: tuple, material: int):
        """Quita el bloque del mundo y suelta partículas de su color."""
        self.mundo.cambiar_bloques([(bloque, config.AIRE)])
        self.avisar([(bloque, config.AIRE)])
        rojo, verde, azul = config.COLORES_MATERIAL[material]
        color_bloque = color.rgb(rojo, verde, azul)
        centro = Vec3(bloque[0] + 0.5, bloque[1] + 0.5, bloque[2] + 0.5)
        for _ in range(config.PARTICULAS_POR_BLOQUE):
            Particula(centro, color_bloque)

    def input(self, key):
        """Coloca la pieza con el clic derecho."""
        if self.activo and key == "right mouse down" and mouse.locked:
            self.colocar()

    def direcciones(self) -> tuple:
        """Devuelve los ejes hacia adelante y hacia el lado del jugador."""
        # Las piezas se alinean con la cuadrícula, así que se toma el eje
        # horizontal más parecido a hacia donde mira el jugador
        frente = self.jugador.forward
        if abs(frente.x) >= abs(frente.z):
            if frente.x > 0:
                return (1, 0, 0), (0, 0, 1)
            return (-1, 0, 0), (0, 0, 1)
        if frente.z > 0:
            return (0, 0, 1), (1, 0, 0)
        return (0, 0, -1), (1, 0, 0)

    def celdas_de_pieza(self, base: tuple) -> list:
        """Lista las celdas que ocupa la pieza elegida desde la base."""
        adelante, lado = self.direcciones()
        arriba = (0, 1, 0)
        nombre = config.PIEZAS[self.pieza]
        celdas = []
        if nombre == "Bloque":
            celdas.append(base)
        elif nombre == "Pared":
            # Tres de ancho y tres de alto, de frente al jugador
            for i in range(-1, 2):
                for j in range(3):
                    celdas.append(sumar(sumar(base, lado, i), arriba, j))
        elif nombre == "Piso":
            # Tres de ancho y tres hacia adelante, para cruzar huecos
            for i in range(-1, 2):
                for k in range(3):
                    celdas.append(sumar(sumar(base, lado, i), adelante, k))
        else:
            # La rampa son escalones de un bloque que suben hacia adelante,
            # rellenos por debajo, y el jugador los sube caminando
            for i in range(-1, 2):
                for k in range(3):
                    escalon = sumar(sumar(base, lado, i), adelante, k)
                    for j in range(k + 1):
                        celdas.append(sumar(escalon, arriba, j))
        return celdas

    def colocar(self):
        """Coloca la pieza elegida en la cara apuntada."""
        if self.golpe is None:
            return
        bloque = self.golpe[0]
        normal = self.golpe[1]
        base = sumar(bloque, normal, 1)
        material = self.material_actual()
        cambios = []
        for x, y, z in self.celdas_de_pieza(base):
            actual = self.mundo.material_en(x, y, z)
            libre = actual == config.AIRE or actual == config.AGUA
            dentro = 0 <= y < config.ALTURA_MUNDO
            # Nunca se coloca un bloque donde está el jugador, o quedaría
            # atrapado dentro de la pared
            if libre and dentro and not self.jugador.ocupa_celda(x, y, z):
                cambios.append(((x, y, z), material))
        if len(cambios) > 0:
            self.mundo.cambiar_bloques(cambios)
            self.avisar(cambios)

    def avisar(self, cambios: list):
        """En red, manda los bloques cambiados al servidor."""
        if self.red is None:
            return
        lista = []
        for posicion, material in cambios:
            lista.append([posicion[0], posicion[1], posicion[2], material])
        self.red.enviar({"tipo": "bloques", "cambios": lista})
