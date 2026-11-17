"""Equipo del jugador: elige entre armas y piezas de construcción."""

from ursina import Entity, camera, held_keys, mouse, time

import config
from armas import Contexto, Lanzacohetes, Rifle
from construccion import Constructor
from interfaz import BarraSeleccion


class Equipo(Entity):
    """Reparte el clic entre disparar y construir según la ranura."""

    def __init__(self, contexto: Contexto):
        super().__init__()
        self.contexto = contexto
        # Polimorfismo: el equipo trata a las dos armas igual, porque
        # ambas heredan de Arma y tienen intentar_disparar() y recargar()
        self.armas = [Rifle(contexto), Lanzacohetes(contexto)]
        self.constructor = Constructor(contexto.mundo, contexto.jugador)
        self.barra = BarraSeleccion()
        self.ranura = 0
        self.activo = False
        self.elegir(0)
        self.activar(False)

    def activar(self, activo: bool):
        """Enciende o apaga el equipo: en los menús no se dispara."""
        self.activo = activo
        self.barra.enabled = activo
        if activo:
            self.elegir(self.ranura)
        else:
            for arma in self.armas:
                arma.mostrar(False)
            self.constructor.activo = False

    def reiniciar(self):
        """Deja las armas vacías y elige la primera pieza."""
        for arma in self.armas:
            arma.reiniciar()
        # Sin armas al empezar, la mano lleva la primera pieza
        self.elegir(len(self.armas))

    def recibir_botin(self, nombre: str, balas: int):
        """Entrega al arma correcta lo que salió del cofre."""
        for numero, arma in enumerate(self.armas):
            if arma.nombre == nombre:
                nueva = not arma.obtenida
                arma.recibir(balas)
                self.contexto.hud.avisar(f"Conseguiste {nombre} (+{balas})")
                # Si es un arma nueva, pasa a la mano de inmediato
                if nueva:
                    self.elegir(numero)

    def arma_actual(self):
        """Devuelve el arma en la mano, o None si se eligió una pieza."""
        if self.ranura < len(self.armas):
            return self.armas[self.ranura]
        return None

    def elegir(self, ranura: int):
        """Cambia de ranura y muestra solo lo que corresponde."""
        self.ranura = ranura
        for numero, arma in enumerate(self.armas):
            arma.mostrar(numero == ranura and arma.obtenida)
        construyendo = ranura >= len(self.armas)
        self.constructor.activo = construyendo
        material = None
        if construyendo:
            self.constructor.pieza = ranura - len(self.armas)
            material = self.constructor.material_actual()
        self.barra.mostrar(ranura, material)

    def update(self):
        """Actualiza todas las armas y dispara mientras se mantiene el clic."""
        for arma in self.armas:
            arma.actualizar(time.dt)
        if not self.activo:
            return
        arma = self.arma_actual()
        jugador = self.contexto.jugador
        disparando = held_keys["left mouse"] and mouse.locked
        if arma is not None and disparando and not jugador.muerto:
            # El disparo sale de la cámara hacia donde mira: el centro de
            # la pantalla, donde está la mira
            if arma.intentar_disparar(camera.world_position, camera.forward):
                jugador.patear(arma.retroceso)

    def input(self, key):
        """Números para elegir ranura, R para recargar y Q / E material."""
        if not self.activo:
            return
        numeros = []
        for numero in range(len(config.RANURAS)):
            numeros.append(str(numero + 1))
        if key in numeros:
            self.elegir(int(key) - 1)
        elif key == "r":
            arma = self.arma_actual()
            if arma is not None:
                arma.recargar()
        elif self.constructor.activo and key in ["e", "scroll up"]:
            self.constructor.cambiar_material(1)
            self.elegir(self.ranura)
        elif self.constructor.activo and key in ["q", "scroll down"]:
            self.constructor.cambiar_material(-1)
            self.elegir(self.ranura)
