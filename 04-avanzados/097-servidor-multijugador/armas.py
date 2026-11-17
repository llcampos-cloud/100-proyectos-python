"""Armas organizadas con herencia: un rifle de raycast y un lanzacohetes."""

import math
import random
from abc import ABC, abstractmethod
from dataclasses import dataclass

from ursina import Entity, Vec3, camera, color, destroy, raycast, time

import config
from construccion import Particula
from interfaz import Hud
from jugador import Jugador
from mundo import Mundo


@dataclass
class Contexto:
    """Todo lo que un arma necesita conocer del juego para hacer daño."""

    mundo: Mundo
    jugador: Jugador
    # Todo lo que puede recibir disparos. Basta con que tenga vida,
    # centro() y recibir_dano(), sin importar su clase.
    objetivos: list
    contenedor_objetivos: Entity
    hud: Hud
    # Conexión con el servidor, o None cuando se juega solo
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
        """Llena el cargador y la reserva para una partida nueva."""
        self.balas = self.cargador
        self.reserva = self.reserva_inicial
        self.recargando = 0.0
        self.espera = 0.0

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
        """La bala llega al instante a lo primero que toque."""
        mundo = self.contexto.mundo
        alcance = config.RIFLE_ALCANCE
        if self.contexto.red is not None:
            # En red, el cliente solo avisa del disparo; el servidor decide
            # si le dio a alguien. Aquí solo se dibuja el trazo.
            self.contexto.red.enviar({
                "tipo": "disparo",
                "origen": [origen.x, origen.y, origen.z],
                "direccion": [direccion.x, direccion.y, direccion.z]})
            golpe = mundo.raycast(origen, direccion, alcance)
            if golpe is not None:
                alcance = golpe[2]
            inicio = self.modelo.world_position + direccion * 0.4
            Trazo(inicio, origen + direccion * alcance)
            return
        # Dos raycasts: uno por la cuadrícula de bloques y otro, el de
        # Ursina, solo contra los bots. Gana el que toque más
        # cerca, así un blanco detrás de una pared no recibe el tiro.
        golpe_bloque = mundo.raycast(origen, direccion, alcance)
        distancia_bloque = alcance
        if golpe_bloque is not None:
            distancia_bloque = golpe_bloque[2]
        golpe = raycast(origen, direccion, distance=distancia_bloque,
                        traverse_target=self.contexto.contenedor_objetivos)
        if golpe.hit:
            parte = golpe.entity
            dano = config.RIFLE_DANO * parte.multiplicador
            derribado = parte.objetivo.recibir_dano(dano)
            self.contexto.hud.marcar_impacto(derribado)
            fin = golpe.world_point
        else:
            fin = origen + direccion * distancia_bloque
        inicio = self.modelo.world_position + direccion * 0.4
        Trazo(inicio, fin)


class Cohete(Entity):
    """Proyectil que vuela en línea recta y estalla al chocar."""

    def __init__(self, contexto: Contexto, origen: Vec3, direccion: Vec3):
        super().__init__(model="cube", position=origen,
                         scale=(0.15, 0.15, 0.5),
                         color=color.rgb(0.55, 0.6, 0.3))
        self.look_at(origen + direccion)
        self.contexto = contexto
        self.velocidad = direccion * config.COHETE_VELOCIDAD
        self.vida = config.COHETE_VIDA

    def update(self):
        """Avanza en pasos cortos para no atravesar paredes delgadas."""
        self.vida -= time.dt
        movimiento = self.velocidad * time.dt
        # Si en un cuadro recorre más de medio bloque, se divide el avance
        # en pasos más pequeños y se revisa el choque en cada uno
        pasos = max(1, math.ceil(movimiento.length() / 0.5))
        for _ in range(pasos):
            self.position += movimiento / pasos
            if self.choca():
                self.estallar()
                return
        if self.vida <= 0:
            self.estallar()

    def choca(self) -> bool:
        """Revisa si tocó un bloque sólido o un muñeco de pie."""
        x = math.floor(self.x)
        y = math.floor(self.y)
        z = math.floor(self.z)
        if self.contexto.mundo.es_solido(x, y, z):
            return True
        for objetivo in self.contexto.objetivos:
            cerca = (objetivo.centro() - self.position).length() < 0.8
            if objetivo.vida > 0 and cerca:
                return True
        return False

    def estallar(self):
        """Rompe bloques, hace daño por distancia y se destruye."""
        centro = Vec3(self.position)
        contexto = self.contexto
        rotos = contexto.mundo.romper_esfera(centro, config.RADIO_EXPLOSION)
        # Solo unas pocas partículas, aunque se rompan muchos bloques
        for posicion, _ in rotos[:12]:
            punto = Vec3(posicion[0] + 0.5, posicion[1] + 0.5,
                         posicion[2] + 0.5)
            Particula(punto, color.rgb(0.45, 0.4, 0.35))
        Explosion(centro)

        tocados = 0
        derribos = 0
        for objetivo in contexto.objetivos:
            fuerza = self.fuerza_en(objetivo.centro())
            if fuerza > 0 and objetivo.vida > 0:
                tocados += 1
                if objetivo.recibir_dano(config.COHETE_DANO * fuerza):
                    derribos += 1
        if tocados > 0:
            contexto.hud.marcar_impacto(derribos > 0)

        jugador = contexto.jugador
        fuerza = self.fuerza_en(jugador.position + Vec3(0, 0.9, 0))
        if fuerza > 0:
            # Recibes menos daño de tus propios cohetes, y el empuje permite
            # saltar más alto disparando al suelo
            jugador.recibir_dano(config.COHETE_DANO * fuerza
                                 * config.FACTOR_AUTODANO)
            jugador.empujar(config.EMPUJE_EXPLOSION * fuerza)
        destroy(self)

    def fuerza_en(self, punto: Vec3) -> float:
        """Fuerza de la explosión en un punto: 1 en el centro, 0 afuera."""
        distancia = (punto - self.position).length()
        return max(0, 1 - distancia / config.RADIO_EXPLOSION)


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
        if self.contexto.red is not None:
            # En red, el servidor crea y mueve el cohete para todos
            self.contexto.red.enviar({
                "tipo": "cohete", "origen": [salida.x, salida.y, salida.z],
                "direccion": [sentido.x, sentido.y, sentido.z]})
            return
        Cohete(self.contexto, salida, sentido)
