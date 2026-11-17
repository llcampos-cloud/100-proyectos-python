"""Armas organizadas con herencia: un rifle y un lanzacohetes."""

import random
from abc import ABC, abstractmethod
from dataclasses import dataclass

from ursina import Entity, Vec3, camera, color, destroy, time

import config
from interfaz import Hud
from jugador import Jugador
from mundo import Mundo


@dataclass
class Contexto:
    """Todo lo que un arma necesita conocer del juego."""

    mundo: Mundo
    jugador: Jugador
    hud: Hud
    # Conexión con el servidor; siempre hay una, aunque se juegue solo
    red: object = None


class Trazo(Entity):
    """Línea breve que marca el recorrido de una bala."""

    def __init__(self, inicio: Vec3, fin: Vec3):
        largo = (fin - inicio).length()
        super().__init__(model="cube", position=(inicio + fin) / 2,
                         scale=(0.03, 0.03, largo), color=color.yellow)
        # look_at() gira la entidad para que su eje z apunte al punto dado
        self.look_at(fin)
        self.vida = 0.06

    def update(self):
        """Desaparece casi de inmediato."""
        self.vida -= time.dt
        if self.vida <= 0:
            destroy(self)


class Explosion(Entity):
    """Esfera que crece y se desvanece donde estalla un cohete."""

    def __init__(self, centro: Vec3):
        super().__init__(model="sphere", position=centro, scale=0.5,
                         color=color.rgba(1, 0.6, 0.15, 0.9))
        self.vida = 0.35

    def update(self):
        """Crece mientras se vuelve transparente."""
        self.vida -= time.dt
        avance = 1 - self.vida / 0.35
        self.scale = 0.5 + avance * config.RADIO_EXPLOSION * 2
        self.alpha = max(0, 0.9 * (1 - avance))
        if self.vida <= 0:
            destroy(self)


class Arma(ABC):
    """Base de todas las armas: munición, cadencia, recarga y retroceso."""

    def __init__(self, contexto: Contexto, cargador: int, reserva: int,
                 cadencia: float, recarga: float, retroceso: float):
        self.contexto = contexto
        self.cargador = cargador
        self.balas = cargador
        self.reserva = reserva
        self.reserva_inicial = reserva
        self.cadencia = cadencia
        self.tiempo_recarga = recarga
        self.retroceso = retroceso
        self.espera = 0.0
        self.recargando = 0.0
        self.empuje_modelo = 0.0
        # En el battle royale las armas se consiguen en los cofres
        self.obtenida = False
        self.modelo = self.crear_modelo()
        # El fogonazo es un cuadro brillante en la punta del arma
        self.fogonazo = Entity(parent=self.modelo, model="quad", z=0.6,
                               scale=1.5, color=color.yellow, billboard=True,
                               visible=False, ignore=True)
        self.posicion_modelo = Vec3(self.modelo.position)

    @abstractmethod
    def crear_modelo(self) -> Entity:
        """Cada arma crea la figura que se ve en la mano."""

    @abstractmethod
    def disparar(self, origen: Vec3, direccion: Vec3):
        """Cada arma decide qué pasa al disparar."""

    def reiniciar(self):
        """Al empezar una partida, el arma todavía no se tiene."""
        self.obtenida = False
        self.balas = 0
        self.reserva = 0
        self.recargando = 0.0
        self.espera = 0.0

    def recibir(self, balas: int):
        """Suma el arma o su munición encontrada en un cofre."""
        if not self.obtenida:
            self.obtenida = True
            self.balas = min(self.cargador, balas)
            self.reserva = balas - self.balas
        else:
            self.reserva += balas

    def mostrar(self, visible: bool):
        """Muestra u oculta el arma en la mano."""
        self.modelo.visible = visible

    def actualizar(self, dt: float):
        """Avanza la espera entre disparos, la recarga y el retroceso."""
        self.espera = max(0, self.espera - dt)
        if self.recargando > 0:
            self.recargando -= dt
            if self.recargando <= 0:
                self.terminar_recarga()
        # El arma se hace hacia atrás al disparar y regresa poco a poco
        self.empuje_modelo = max(0, self.empuje_modelo - dt * 2)
        self.modelo.position = self.posicion_modelo - Vec3(
            0, 0, self.empuje_modelo)
        if self.espera < self.cadencia - 0.05:
            self.fogonazo.visible = False

    def intentar_disparar(self, origen: Vec3, direccion: Vec3) -> bool:
        """Dispara si se puede. Devuelve True si salió el disparo."""
        if not self.obtenida:
            return False
        if self.balas == 0:
            self.recargar()
            return False
        if self.espera > 0 or self.recargando > 0:
            return False
        self.balas -= 1
        self.espera = self.cadencia
        self.empuje_modelo = 0.12
        self.fogonazo.visible = True
        self.disparar(origen, direccion)
        if self.balas == 0:
            self.recargar()
        return True

    def recargar(self):
        """Empieza a recargar si hace falta y queda munición en reserva."""
        lleno = self.balas == self.cargador
        if self.recargando > 0 or lleno or self.reserva == 0:
            return
        self.recargando = self.tiempo_recarga

    def terminar_recarga(self):
        """Pasa balas de la reserva al cargador."""
        tomadas = min(self.cargador - self.balas, self.reserva)
        self.balas += tomadas
        self.reserva -= tomadas
        self.recargando = 0.0


class Rifle(Arma):
    """Arma automática de disparo instantáneo por raycast."""

    nombre = "Rifle"

    def __init__(self, contexto: Contexto):
        super().__init__(contexto, config.RIFLE_CARGADOR,
                         config.RIFLE_RESERVA, config.RIFLE_CADENCIA,
                         config.RIFLE_RECARGA, config.RIFLE_RETROCESO)

    def crear_modelo(self) -> Entity:
        """Un cañón largo y oscuro a la derecha de la vista."""
        # Al ser hijo de la cámara, el arma se mueve y gira con la vista
        return Entity(parent=camera, model="cube", position=(0.32, -0.28, 0.7),
                      scale=(0.07, 0.09, 0.6), color=color.rgb(0.2, 0.2, 0.24),
                      ignore=True)

    def disparar(self, origen: Vec3, direccion: Vec3):
        """Avisa del disparo al servidor y dibuja el trazo de la bala."""
        # El cliente solo dice desde dónde y hacia dónde disparó; el
        # servidor decide si le dio a alguien. Aquí solo se dibuja.
        self.contexto.red.enviar({
            "tipo": "disparo", "origen": [origen.x, origen.y, origen.z],
            "direccion": [direccion.x, direccion.y, direccion.z]})
        alcance = config.RIFLE_ALCANCE
        golpe = self.contexto.mundo.raycast(origen, direccion, alcance)
        if golpe is not None:
            alcance = golpe[2]
        inicio = self.modelo.world_position + direccion * 0.4
        Trazo(inicio, origen + direccion * alcance)


class Lanzacohetes(Arma):
    """Arma lenta que dispara un cohete con explosión."""

    nombre = "Lanzacohetes"

    def __init__(self, contexto: Contexto):
        super().__init__(contexto, config.COHETE_CARGADOR,
                         config.COHETE_RESERVA, config.COHETE_CADENCIA,
                         config.COHETE_RECARGA, config.COHETE_RETROCESO)

    def crear_modelo(self) -> Entity:
        """Un tubo grueso color oliva sobre el hombro."""
        return Entity(parent=camera, model="cube", position=(0.34, -0.24, 0.6),
                      scale=(0.17, 0.17, 0.8),
                      color=color.rgb(0.35, 0.42, 0.22), ignore=True)

    def disparar(self, origen: Vec3, direccion: Vec3):
        """Lanza un cohete un poco por delante de la cámara."""
        # Una pequeña variación al azar hace que no todos los cohetes
        # sigan exactamente la misma línea
        desvio = Vec3(random.uniform(-0.01, 0.01), random.uniform(-0.01, 0.01),
                      0)
        salida = origen + direccion * 0.8
        sentido = direccion + desvio
        # El servidor crea y mueve el cohete para todos
        self.contexto.red.enviar({
            "tipo": "cohete", "origen": [salida.x, salida.y, salida.z],
            "direccion": [sentido.x, sentido.y, sentido.z]})
