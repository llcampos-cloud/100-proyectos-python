"""Jugadores remotos y cohetes que llegan por la red."""

# time.perf_counter() es un reloj de alta precisión del sistema; aquí se
# usa para saber cuándo llegó cada estado del servidor
import time as reloj

from collections import deque

from ursina import Entity, Text, Vec3, color, destroy, lerp, time
from ursina.models.procedural.cylinder import Cylinder

import config

COLOR_REMOTO = color.rgb(0.85, 0.55, 0.15)
COLOR_BOT = color.rgb(0.55, 0.18, 0.2)
# Color del visor de los bots según lo que están haciendo
COLORES_IA = {"patrullar": color.lime, "perseguir": color.yellow,
              "atacar": color.red, "huir": color.azure}


class Avatar(Entity):
    """Figura de otro jugador que se mueve suave entre estados."""

    def __init__(self, nombre: str, es_bot: bool):
        super().__init__()
        # Los bots se ven como en el proyecto 095 y las personas en naranja
        if es_bot:
            cuerpo = COLOR_BOT
            cabeza = color.rgb(0.3, 0.3, 0.34)
        else:
            cuerpo = COLOR_REMOTO
            cabeza = color.rgb(0.95, 0.8, 0.65)
        Entity(parent=self, model="cube", y=0.75, scale=(0.7, 1.1, 0.45),
               color=cuerpo, ignore=True)
        Entity(parent=self, model="cube", y=1.55, scale=0.5, color=cabeza,
               ignore=True)
        self.visor = Entity(parent=self, model="cube", y=1.6, z=0.26,
                            scale=(0.4, 0.12, 0.02), color=color.dark_gray,
                            ignore=True)
        # El nombre flota sobre la cabeza y siempre mira a la cámara
        Text(parent=self, text=nombre, y=2.3, scale=8, origin=(0, 0),
             billboard=True, color=color.white)
        # Estados recibidos: (momento de llegada, posición, rotación)
        self.estados = deque()

    def agregar_estado(self, datos: dict):
        """Guarda un estado nuevo del servidor."""
        posicion = datos["pos"]
        rotacion = datos["rot"]
        self.visible = not datos["muerto"]
        if "ia" in datos:
            self.visor.color = COLORES_IA[datos["ia"]]
        destino = Vec3(posicion[0], posicion[1], posicion[2])
        self.estados.append((reloj.perf_counter(), destino, rotacion))
        # Solo hacen falta los últimos; los viejos se tiran
        while len(self.estados) > 10:
            self.estados.popleft()

    def update(self):
        """Coloca el avatar entre los dos estados que rodean al momento."""
        # El servidor manda el estado 20 veces por segundo, pero la
        # pantalla se dibuja unas 60. Si el avatar saltara al último dato
        # recibido, se movería a tirones cada 50 milisegundos, y peor aún
        # cuando un paquete llega tarde. Por eso se dibuja un poco en el
        # pasado, RETRASO_INTERPOLACION segundos atrás: en ese momento casi
        # siempre hay un estado antes y otro después, y se calcula un punto
        # intermedio entre los dos. Eso es interpolar.
        if len(self.estados) == 0:
            return
        momento = reloj.perf_counter() - config.RETRASO_INTERPOLACION
        anterior = self.estados[0]
        for estado in self.estados:
            if estado[0] <= momento:
                anterior = estado
            else:
                # Hay un estado después: se mezcla según qué tan cerca
                # está el momento de cada uno
                duracion = estado[0] - anterior[0]
                avance = 0.0
                if duracion > 0:
                    avance = (momento - anterior[0]) / duracion
                avance = max(0.0, min(avance, 1.0))
                # lerp(a, b, t) da el punto que está t del camino entre a
                # y b: con t = 0 es a, con t = 1 es b
                self.position = lerp(anterior[1], estado[1], avance)
                self.rotation_y = lerp(anterior[2], estado[2], avance)
                return
        # Si todavía no llega uno más nuevo, se queda en el último
        self.position = anterior[1]
        self.rotation_y = anterior[2]


class Remotos:
    """Crea, mueve y quita los avatares según el estado del servidor."""

    def __init__(self):
        self.avatares = {}

    def actualizar(self, jugadores: list, mi_id: int):
        """Pone al día los avatares con la lista de jugadores."""
        vistos = set()
        for datos in jugadores:
            id_jugador = datos["id"]
            if id_jugador != mi_id:
                vistos.add(id_jugador)
                if id_jugador not in self.avatares:
                    self.avatares[id_jugador] = Avatar(datos["nombre"],
                                                       datos["bot"])
                self.avatares[id_jugador].agregar_estado(datos)
        for id_jugador in list(self.avatares):
            if id_jugador not in vistos:
                destroy(self.avatares.pop(id_jugador))

    def limpiar(self):
        """Quita todos los avatares, por ejemplo al desconectarse."""
        for avatar in self.avatares.values():
            destroy(avatar)
        self.avatares = {}


class CoheteVisual(Entity):
    """Cohete que solo se ve: el servidor decide dónde estalla."""

    def __init__(self, origen: list, direccion: list):
        inicio = Vec3(origen[0], origen[1], origen[2])
        sentido = Vec3(direccion[0], direccion[1], direccion[2])
        super().__init__(model="cube", position=inicio,
                         scale=(0.15, 0.15, 0.5),
                         color=color.rgb(0.55, 0.6, 0.3))
        self.look_at(inicio + sentido)
        self.velocidad = sentido * config.COHETE_VELOCIDAD
        self.vida = config.COHETE_VIDA

    def update(self):
        """Avanza en línea recta; se oculta si se le acaba el tiempo."""
        # Solo la partida en red lo destruye, al llegar el aviso de su
        # explosión, así nunca se intenta destruir dos veces
        self.vida -= time.dt
        if self.vida <= 0:
            self.visible = False
            return
        self.position += self.velocidad * time.dt


class CofreVisual(Entity):
    """Cofre que se ve en el mapa; el servidor decide qué trae."""

    def __init__(self, posicion: list):
        x, y, z = posicion
        # Antes giraba en su propio update(); con una docena de cofres, el
        # perfil mostró medio milisegundo por cuadro solo en eso. Ahora es
        # fijo y queda fuera del ciclo de Ursina.
        super().__init__(position=Vec3(x, y, z), ignore=True)
        Entity(parent=self, model="cube", y=0.3, scale=(0.9, 0.6, 0.6),
               color=color.rgb(0.55, 0.33, 0.15), ignore=True)
        Entity(parent=self, model="cube", y=0.65, scale=(0.95, 0.12, 0.65),
               color=color.rgb(0.95, 0.75, 0.2), ignore=True)


class ZonaVisual(Entity):
    """Muro transparente en el borde de la zona segura."""

    def __init__(self):
        # Cylinder es un modelo que Ursina genera por código: un cilindro
        # de radio 0.5 y alto 1. Escalándolo se ajusta al tamaño de la zona
        super().__init__(model=Cylinder(resolution=64),
                         color=color.rgba(0.3, 0.6, 1, 0.25),
                         double_sided=True, ignore=True)
        # double_sided=True dibuja también la cara de adentro del muro,
        # que es la que se ve cuando estás dentro de la zona
        self.visible = False

    def mostrar(self, zona: dict):
        """Ajusta el muro al centro y radio que mandó el servidor."""
        self.visible = zona["r"] > 0
        diametro = max(0.1, zona["r"] * 2)
        self.position = Vec3(zona["c"][0], 0, zona["c"][1])
        self.scale = Vec3(diametro, config.ALTURA_MURO_ZONA, diametro)
