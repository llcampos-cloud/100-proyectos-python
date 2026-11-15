"""Bots enemigos con una máquina de estados, A* y línea de visión."""

import math
import random

# deque es una cola rápida por los dos extremos, como en el proyecto 072
from collections import deque
from enum import Enum

from ursina import Entity, Vec3, color, time

import config
from armas import Trazo
from jugador import Jugador
from mundo import Mundo
from rutas import buscar_ruta

COLOR_BOT = color.rgb(0.55, 0.18, 0.2)
COLOR_CABEZA = color.rgb(0.3, 0.3, 0.34)


class EstadoBot(Enum):
    """Lo que el bot está haciendo; también da color a su visor."""

    PATRULLAR = "patrullar"
    PERSEGUIR = "perseguir"
    ATACAR = "atacar"
    HUIR = "huir"


COLORES_ESTADO = {
    EstadoBot.PATRULLAR: color.lime,
    EstadoBot.PERSEGUIR: color.yellow,
    EstadoBot.ATACAR: color.red,
    EstadoBot.HUIR: color.azure,
}


class PlanificadorRutas(Entity):
    """Cola de bots que esperan su camino; resuelve pocos por cuadro."""

    def __init__(self, mundo: Mundo):
        super().__init__()
        self.mundo = mundo
        self.pendientes = deque()

    def pedir(self, bot, meta: tuple):
        """Anota que un bot necesita un camino hasta la meta."""
        if bot not in self.pendientes:
            bot.meta = meta
            self.pendientes.append(bot)

    def update(self):
        """Calcula como máximo RUTAS_POR_CUADRO caminos en este cuadro."""
        # Una búsqueda A* revisa cientos de celdas. Si varios bots la
        # pidieran en el mismo cuadro, ese cuadro tardaría de más y el
        # juego daría un tirón. Repartirlas en la cola mantiene estable
        # el tiempo de cada cuadro: un bot espera un poco su camino, pero
        # el jugador no lo nota.
        for _ in range(config.RUTAS_POR_CUADRO):
            if len(self.pendientes) == 0:
                return
            bot = self.pendientes.popleft()
            inicio = (math.floor(bot.x), math.floor(bot.z))
            bot.ruta = buscar_ruta(self.mundo, inicio, bot.meta)


class Bot(Entity):
    """Enemigo que patrulla, persigue, ataca y huye según la situación."""

    def __init__(self, contenedor: Entity, centro: Vec3, angulo: float,
                 mundo: Mundo, jugador: Jugador,
                 planificador: PlanificadorRutas):
        super().__init__(parent=contenedor, position=centro)
        # El bot aparece sobre un círculo alrededor del punto de inicio
        self.centro_anillo = centro
        self.angulo = angulo
        self.casa = centro
        self.mundo = mundo
        self.jugador = jugador
        self.planificador = planificador
        self.vida = config.VIDA_BOT
        self.estado = EstadoBot.PATRULLAR
        self.ruta = []
        self.meta = (0, 0)
        self.listo = False
        self.tiempo_caido = 0.0
        self.tiempo_sin_ver = 0.0
        self.espera_disparo = 0.0
        self.tiempo_ruta = 0.0
        # Cada bot empieza a pensar en un momento distinto, así no
        # piensan todos en el mismo cuadro
        self.tiempo_pensar = random.uniform(0, config.INTERVALO_IA)

        self.cuerpo = Entity(parent=self, model="cube", y=0.75,
                             scale=(0.7, 1.1, 0.45), color=COLOR_BOT,
                             collider="box", ignore=True)
        self.cabeza = Entity(parent=self, model="cube", y=1.55, scale=0.5,
                             color=COLOR_CABEZA, collider="box", ignore=True)
        self.visor = Entity(parent=self, model="cube", y=1.6, z=0.26,
                            scale=(0.4, 0.12, 0.02), ignore=True)
        Entity(parent=self, model="cube", position=(0.32, 1.0, 0.35),
               scale=(0.08, 0.08, 0.6), color=color.dark_gray, ignore=True)
        self.cuerpo.objetivo = self
        self.cuerpo.multiplicador = 1
        self.cabeza.objetivo = self
        self.cabeza.multiplicador = 2
        self.cambiar_estado(EstadoBot.PATRULLAR)

    def centro(self) -> Vec3:
        """Punto medio del cuerpo, para explosiones y choques."""
        return self.world_position + Vec3(0, 1, 0)

    def ojos(self) -> Vec3:
        """Punto desde el que el bot mira y dispara."""
        return self.world_position + Vec3(0, 1.55, 0)

    def cambiar_estado(self, estado: EstadoBot):
        """Cambia de estado, olvida la ruta y colorea el visor."""
        self.estado = estado
        self.ruta = []
        self.tiempo_ruta = 0.0
        self.visor.color = COLORES_ESTADO[estado]

    def recibir_dano(self, cantidad: float) -> bool:
        """Resta vida. Devuelve True si el golpe lo derribó."""
        if self.vida <= 0:
            return False
        self.vida -= cantidad
        # Un bot herido sabe dónde está quien le disparó
        self.tiempo_sin_ver = 0.0
        if self.vida <= 0:
            self.caer()
            return True
        return False

    def caer(self):
        """Lo oculta y lo prepara para reaparecer en su casa."""
        self.vida = 0
        self.tiempo_caido = config.REAPARICION_BOT
        self.visible = False
        self.cuerpo.collision = False
        self.cabeza.collision = False

    def reaparecer(self):
        """Vuelve a su casa con la vida llena."""
        self.position = self.casa
        self.vida = config.VIDA_BOT
        self.visible = True
        self.cuerpo.collision = True
        self.cabeza.collision = True
        self.cambiar_estado(EstadoBot.PATRULLAR)

    def ve_al_jugador(self) -> bool:
        """Revisa distancia y línea de visión hacia el jugador."""
        if self.jugador.muerto:
            return False
        objetivo = self.jugador.position + Vec3(0, config.ALTURA_OJOS, 0)
        diferencia = objetivo - self.ojos()
        distancia = diferencia.length()
        if distancia > config.DISTANCIA_VISION:
            return False
        # Línea de visión: un raycast de los ojos del bot al jugador. Si
        # toca un bloque antes de llegar, hay algo en medio y no lo ve.
        golpe = self.mundo.raycast(self.ojos(), diferencia.normalized(),
                                   distancia)
        return golpe is None

    def distancia_al_jugador(self) -> float:
        """Distancia horizontal y vertical hasta el jugador."""
        return (self.jugador.position - self.position).length()

    def update(self):
        """Se mueve cada cuadro, pero solo piensa cada INTERVALO_IA."""
        if self.vida <= 0:
            self.tiempo_caido -= time.dt
            if self.tiempo_caido <= 0:
                self.reaparecer()
            return
        if not self.listo:
            self.aparecer_en_suelo()
            return
        # Pensar (ver al jugador, decidir el estado) cuesta más que
        # moverse. Hacerlo 5 veces por segundo basta para que el bot
        # reaccione a tiempo, y con varios bots el ahorro es grande.
        self.tiempo_pensar -= time.dt
        if self.tiempo_pensar <= 0:
            self.tiempo_pensar = config.INTERVALO_IA
            self.pensar()
        self.espera_disparo = max(0, self.espera_disparo - time.dt)
        self.tiempo_ruta -= time.dt
        if self.estado == EstadoBot.ATACAR:
            self.mirar_hacia(self.jugador.position)
            self.disparar()
        else:
            self.seguir_ruta()
        if self.estado == EstadoBot.HUIR:
            self.vida = min(config.VIDA_BOT,
                            self.vida + config.REGENERACION_BOT * time.dt)

    def aparecer_en_suelo(self):
        """Busca tierra firme sobre su círculo y se para ahí."""
        # Prueba ángulos cada vez más lejos del suyo, a la misma distancia
        # del inicio, hasta dar con una columna que no sea agua. Así nunca
        # aparece en un lago ni demasiado cerca del jugador.
        distancia = config.DISTANCIA_APARICION_BOTS
        for paso in range(18):
            for signo in [1, -1]:
                angulo = math.radians(self.angulo + signo * paso * 10)
                x = math.floor(self.centro_anillo.x + math.cos(angulo)
                               * distancia)
                z = math.floor(self.centro_anillo.z + math.sin(angulo)
                               * distancia)
                altura = self.mundo.superficie_en(x, z)
                if altura >= 0 and not self.listo:
                    self.position = Vec3(x + 0.5, altura, z + 0.5)
                    self.casa = Vec3(self.position)
                    self.listo = True

    def pensar(self):
        """Máquina de estados: decide qué hacer según lo que ve."""
        ve = self.ve_al_jugador()
        if ve:
            self.tiempo_sin_ver = 0.0
        else:
            self.tiempo_sin_ver += config.INTERVALO_IA
        distancia = self.distancia_al_jugador()
        estado = self.estado

        # Cada estado revisa solo las condiciones que lo hacen cambiar
        if self.vida < config.VIDA_PARA_HUIR and estado != EstadoBot.HUIR:
            self.cambiar_estado(EstadoBot.HUIR)
        elif estado == EstadoBot.PATRULLAR:
            if ve:
                self.cambiar_estado(EstadoBot.PERSEGUIR)
        elif estado == EstadoBot.PERSEGUIR:
            if ve and distancia < config.RANGO_ATAQUE:
                self.cambiar_estado(EstadoBot.ATACAR)
            elif self.tiempo_sin_ver > config.TIEMPO_OLVIDO:
                self.cambiar_estado(EstadoBot.PATRULLAR)
        elif estado == EstadoBot.ATACAR:
            if not ve or distancia > config.RANGO_ATAQUE * 1.2:
                self.cambiar_estado(EstadoBot.PERSEGUIR)
        elif estado == EstadoBot.HUIR:
            if self.vida >= config.VIDA_PARA_VOLVER:
                self.cambiar_estado(EstadoBot.PATRULLAR)

        if self.estado != EstadoBot.ATACAR and self.tiempo_ruta <= 0:
            self.planear()

    def planear(self):
        """Pide una ruta nueva según el estado."""
        self.tiempo_ruta = config.INTERVALO_RUTA
        if self.estado == EstadoBot.PERSEGUIR:
            meta = (math.floor(self.jugador.x), math.floor(self.jugador.z))
        elif self.estado == EstadoBot.HUIR:
            # Se aleja en la dirección contraria a la del jugador
            lejos = self.position - self.jugador.position
            lejos.y = 0
            if lejos.length() > 0:
                lejos = lejos.normalized()
            destino = self.position + lejos * config.DISTANCIA_HUIDA
            meta = (math.floor(destino.x), math.floor(destino.z))
        else:
            if len(self.ruta) > 0:
                return
            radio = config.RADIO_PATRULLA
            meta = (math.floor(self.casa.x) + random.randint(-radio, radio),
                    math.floor(self.casa.z) + random.randint(-radio, radio))
            # Al patrullar no hay prisa: la ruta nueva se pide al llegar
            self.tiempo_ruta = config.INTERVALO_RUTA * 4
        self.planificador.pedir(self, meta)

    def mirar_hacia(self, punto: Vec3):
        """Gira el bot en el eje y para mirar hacia el punto."""
        diferencia = punto - self.position
        if diferencia.x != 0 or diferencia.z != 0:
            # math.atan2() da el ángulo de un punto (x, z) respecto al eje
            # z; math.degrees() lo convierte de radianes a grados
            self.rotation_y = math.degrees(math.atan2(diferencia.x,
                                                      diferencia.z))

    def seguir_ruta(self):
        """Camina hacia la siguiente celda de su ruta."""
        if len(self.ruta) == 0:
            return
        x, y, z = self.ruta[0]
        destino = Vec3(x + 0.5, y, z + 0.5)
        diferencia = destino - self.position
        diferencia.y = 0
        if diferencia.length() < 0.15:
            self.ruta.pop(0)
            return
        if self.estado == EstadoBot.HUIR:
            velocidad = config.VELOCIDAD_HUIDA
        else:
            velocidad = config.VELOCIDAD_BOT
        paso = min(diferencia.length(), velocidad * time.dt)
        self.position += diferencia.normalized() * paso
        # La altura se acerca suave a la del suelo de la celda destino
        self.y += (y - self.y) * min(1, time.dt * 10)
        self.mirar_hacia(destino)

    def disparar(self):
        """Dispara al jugador si ya pasó la espera; puede fallar."""
        if self.espera_disparo > 0 or self.jugador.muerto:
            return
        self.espera_disparo = config.BOT_CADENCIA
        objetivo = self.jugador.position + Vec3(0, 1.2, 0)
        distancia = (objetivo - self.ojos()).length()
        # La puntería empeora con la distancia
        probabilidad = config.BOT_PUNTERIA * (1 - distancia
                                              / (config.RANGO_ATAQUE * 1.5))
        if random.random() < probabilidad:
            self.jugador.recibir_dano(config.BOT_DANO)
            fin = objetivo
        else:
            fin = objetivo + Vec3(random.uniform(-1.5, 1.5),
                                  random.uniform(-1, 1.5),
                                  random.uniform(-1.5, 1.5))
        Trazo(self.ojos(), fin)


def crear_bots(contenedor: Entity, centro: Vec3, mundo: Mundo,
               jugador: Jugador, planificador: PlanificadorRutas) -> list:
    """Crea los bots repartidos en círculo alrededor del inicio."""
    bots = []
    cantidad = config.CANTIDAD_BOTS
    for numero in range(cantidad):
        angulo = 45 + numero * 360 / cantidad
        bots.append(Bot(contenedor, centro, angulo, mundo, jugador,
                        planificador))
    return bots
