"""Quienes juegan en una sala: jugadores conectados y bots del servidor."""

import math
import random
import socket
from enum import Enum

import config
from fisica import recorrer_rayo
from rutas import buscar_ruta


class Participante:
    """Lo común a jugadores y bots: posición, salud y marcador."""

    def __init__(self, id_participante: int, nombre: str):
        self.id = id_participante
        self.nombre = nombre
        self.posicion = [0.0, 0.0, 0.0]
        self.rotacion = 0.0
        self.vida = config.VIDA_MAXIMA
        self.escudo = config.ESCUDO_INICIAL
        self.muerto = False
        self.eliminaciones = 0
        self.listo = False
        # Estadísticas de la partida actual
        self.dano_causado = 0.0
        self.segundos_vivo = 0.0

    def es_bot(self) -> bool:
        """Cada clase hija responde si es un bot."""
        return False

    def ojos(self) -> tuple:
        """Punto desde el que mira y dispara."""
        x, y, z = self.posicion
        return (x, y + config.ALTURA_OJOS, z)

    def caja(self) -> tuple:
        """Esquinas (mínimo, máximo) de su caja de choque."""
        x, y, z = self.posicion
        radio = config.RADIO_JUGADOR + 0.1
        return ((x - radio, y, z - radio),
                (x + radio, y + config.ALTURA_JUGADOR, z + radio))

    def revivir(self, posicion: list):
        """Vuelve con la salud completa en la posición indicada."""
        self.vida = config.VIDA_MAXIMA
        self.escudo = config.ESCUDO_INICIAL
        self.muerto = False
        self.posicion = posicion

    def datos(self) -> dict:
        """Lo que se manda a los clientes en cada estado."""
        x, y, z = self.posicion
        # Se redondea para que el mensaje pese menos
        return {"id": self.id, "nombre": self.nombre, "bot": self.es_bot(),
                "pos": [round(x, 2), round(y, 2), round(z, 2)],
                "rot": round(self.rotacion, 1), "vida": round(self.vida),
                "escudo": round(self.escudo), "muerto": self.muerto,
                "elim": self.eliminaciones}


class JugadorRed(Participante):
    """Una persona conectada por la red."""

    def __init__(self, id_participante: int, nombre: str,
                 conexion: socket.socket):
        super().__init__(id_participante, nombre)
        self.conexion = conexion
        self.ultimo_disparo = 0.0
        self.ultimo_cohete = 0.0
        # Se marca cuando falla un envío; el servidor lo saca después
        self.desconectado = False
        # Armas que sacó de los cofres; el servidor no acepta disparos de
        # un arma que no tiene
        self.armas = set()


class EstadoBot(Enum):
    """Lo que hace un bot; los clientes lo usan para el color del visor."""

    PATRULLAR = "patrullar"
    PERSEGUIR = "perseguir"
    ATACAR = "atacar"
    HUIR = "huir"


class BotRed(Participante):
    """Bot que vive en el servidor: la IA del proyecto 095, sin Ursina."""

    def __init__(self, id_participante: int, nombre: str):
        super().__init__(id_participante, nombre)
        self.listo = True
        self.estado = EstadoBot.PATRULLAR
        self.ruta = []
        self.meta = (0, 0)
        self.objetivo = None
        self.tiempo_sin_ver = 0.0
        self.espera_disparo = 0.0
        self.tiempo_ruta = 0.0
        self.tiempo_pensar = random.uniform(0, config.INTERVALO_IA)

    def es_bot(self) -> bool:
        """Los bots responden que sí."""
        return True

    def datos(self) -> dict:
        """Agrega el estado de la IA a los datos de cualquier participante."""
        datos = super().datos()
        datos["ia"] = self.estado.value
        return datos

    def revivir(self, posicion: list):
        """Además de revivir, empieza patrullando."""
        super().revivir(posicion)
        self.cambiar_estado(EstadoBot.PATRULLAR)

    def cambiar_estado(self, estado: EstadoBot):
        """Cambia de estado y olvida la ruta anterior."""
        self.estado = estado
        self.ruta = []
        self.tiempo_ruta = 0.0

    def actualizar(self, sala, dt: float):
        """Piensa cada INTERVALO_IA, pero se mueve y dispara cada tick."""
        if self.muerto:
            return
        # Pensar (buscar a quién ver, decidir el estado) cuesta más que
        # moverse; cinco veces por segundo basta para reaccionar a tiempo
        self.tiempo_pensar -= dt
        if self.tiempo_pensar <= 0:
            self.tiempo_pensar = config.INTERVALO_IA
            self.pensar(sala)
        self.espera_disparo = max(0, self.espera_disparo - dt)
        self.tiempo_ruta -= dt
        if self.estado == EstadoBot.ATACAR and self.objetivo is not None:
            self.mirar_hacia(self.objetivo.posicion)
            self.disparar(sala)
        else:
            self.seguir_ruta(dt)
        if self.estado == EstadoBot.HUIR:
            self.vida = min(config.VIDA_BOT,
                            self.vida + config.REGENERACION_BOT * dt)

    def ve_a(self, otro: Participante, mundo) -> bool:
        """Revisa distancia y línea de visión hacia otro participante."""
        destino = otro.ojos()
        origen = self.ojos()
        distancia = math.dist(origen, destino)
        if distancia > config.DISTANCIA_VISION or distancia == 0:
            return False
        direccion = ((destino[0] - origen[0]) / distancia,
                     (destino[1] - origen[1]) / distancia,
                     (destino[2] - origen[2]) / distancia)
        # Línea de visión: si el rayo toca un bloque antes de llegar, hay
        # algo en medio y no lo ve
        golpe = recorrer_rayo(mundo.material_en, origen, direccion,
                              distancia)
        return golpe is None

    def buscar_objetivo(self, sala):
        """Elige al participante vivo más cercano que pueda ver."""
        elegido = None
        menor = math.inf
        for otro in sala.participantes.values():
            if otro is not self and not otro.muerto:
                distancia = math.dist(self.posicion, otro.posicion)
                if distancia < menor and self.ve_a(otro, sala.mundo):
                    elegido = otro
                    menor = distancia
        return elegido

    def pensar(self, sala):
        """Máquina de estados: decide qué hacer según lo que ve."""
        visto = self.buscar_objetivo(sala)
        if visto is not None:
            self.objetivo = visto
            self.tiempo_sin_ver = 0.0
        else:
            self.tiempo_sin_ver += config.INTERVALO_IA
        distancia = math.inf
        if self.objetivo is not None:
            distancia = math.dist(self.posicion, self.objetivo.posicion)
        estado = self.estado
        if self.vida < config.VIDA_PARA_HUIR and estado != EstadoBot.HUIR:
            self.cambiar_estado(EstadoBot.HUIR)
        elif estado == EstadoBot.PATRULLAR:
            if visto is not None:
                self.cambiar_estado(EstadoBot.PERSEGUIR)
        elif estado == EstadoBot.PERSEGUIR:
            if visto is not None and distancia < config.RANGO_ATAQUE:
                self.cambiar_estado(EstadoBot.ATACAR)
            elif self.tiempo_sin_ver > config.TIEMPO_OLVIDO:
                self.cambiar_estado(EstadoBot.PATRULLAR)
        elif estado == EstadoBot.ATACAR:
            lejos = distancia > config.RANGO_ATAQUE * 1.2
            if visto is None or lejos or self.objetivo.muerto:
                self.cambiar_estado(EstadoBot.PERSEGUIR)
        elif estado == EstadoBot.HUIR:
            if self.vida >= config.VIDA_PARA_VOLVER:
                self.cambiar_estado(EstadoBot.PATRULLAR)
        if self.estado != EstadoBot.ATACAR and self.tiempo_ruta <= 0:
            self.planear(sala)

    def planear(self, sala):
        """Pide una ruta nueva según el estado."""
        self.tiempo_ruta = config.INTERVALO_RUTA
        x, _, z = self.posicion
        if self.estado == EstadoBot.PERSEGUIR and self.objetivo is not None:
            meta = (math.floor(self.objetivo.posicion[0]),
                    math.floor(self.objetivo.posicion[2]))
        elif self.estado == EstadoBot.HUIR and self.objetivo is not None:
            # Se aleja en la dirección contraria a la del objetivo
            dx = x - self.objetivo.posicion[0]
            dz = z - self.objetivo.posicion[2]
            largo = max(0.01, math.sqrt(dx * dx + dz * dz))
            meta = (math.floor(x + dx / largo * config.DISTANCIA_HUIDA),
                    math.floor(z + dz / largo * config.DISTANCIA_HUIDA))
        else:
            fuera = sala.zona.esta_fuera(self.posicion)
            if len(self.ruta) > 0 and not fuera:
                return
            # Patrulla dentro del próximo círculo de la zona, para no
            # quedarse afuera cuando se cierre
            centro = sala.zona.siguiente_centro
            radio = max(2, min(config.RADIO_PATRULLA,
                               int(sala.zona.siguiente_radio * 0.7)))
            meta = (math.floor(centro[0]) + random.randint(-radio, radio),
                    math.floor(centro[1]) + random.randint(-radio, radio))
            self.tiempo_ruta = config.INTERVALO_RUTA * 4
        sala.pedir_ruta(self, meta)

    def calcular_ruta(self, mundo):
        """Busca con A* el camino hasta la meta pedida."""
        inicio = (math.floor(self.posicion[0]), math.floor(self.posicion[2]))
        self.ruta = buscar_ruta(mundo, inicio, self.meta)

    def mirar_hacia(self, punto: list):
        """Gira para mirar hacia el punto."""
        dx = punto[0] - self.posicion[0]
        dz = punto[2] - self.posicion[2]
        if dx != 0 or dz != 0:
            self.rotacion = math.degrees(math.atan2(dx, dz))

    def seguir_ruta(self, dt: float):
        """Camina hacia la siguiente celda de su ruta."""
        if len(self.ruta) == 0:
            return
        x, y, z = self.ruta[0]
        destino = [x + 0.5, y, z + 0.5]
        dx = destino[0] - self.posicion[0]
        dz = destino[2] - self.posicion[2]
        distancia = math.sqrt(dx * dx + dz * dz)
        if distancia < 0.15:
            self.ruta.pop(0)
            return
        if self.estado == EstadoBot.HUIR:
            velocidad = config.VELOCIDAD_HUIDA
        else:
            velocidad = config.VELOCIDAD_BOT
        paso = min(distancia, velocidad * dt)
        self.posicion[0] += dx / distancia * paso
        self.posicion[2] += dz / distancia * paso
        self.posicion[1] += (y - self.posicion[1]) * min(1, dt * 10)
        self.mirar_hacia(destino)

    def disparar(self, sala):
        """Dispara a su objetivo si ya pasó la espera; puede fallar."""
        objetivo = self.objetivo
        if self.espera_disparo > 0 or objetivo.muerto:
            return
        self.espera_disparo = config.BOT_CADENCIA
        distancia = math.dist(self.ojos(), objetivo.ojos())
        probabilidad = config.BOT_PUNTERIA * (1 - distancia
                                              / (config.RANGO_ATAQUE * 1.5))
        acierta = random.random() < probabilidad
        if acierta:
            sala.danar(objetivo, config.BOT_DANO, self)
        sala.difundir({"tipo": "tiro_bot", "origen": list(self.ojos()),
                       "destino": list(objetivo.ojos()), "acierta": acierta})
