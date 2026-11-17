"""Ajustes que el jugador cambia desde el menú y que se aplican al momento."""

from dataclasses import dataclass

from ursina import camera, scene

import config
from jugador import Jugador
from mundo import Mundo


@dataclass
class Ajustes:
    """Sensibilidad del mouse, campo de visión y distancia de dibujo."""

    sensibilidad: float = config.SENSIBILIDAD_MOUSE
    campo_vision: float = config.CAMPO_VISION
    distancia: int = config.DISTANCIA_CARGA

    def aplicar(self, jugador: Jugador, mundo: Mundo):
        """Lleva cada valor al lugar del juego que lo usa."""
        jugador.sensibilidad = self.sensibilidad
        camera.fov = self.campo_vision
        mundo.distancia_carga = self.distancia
        # La niebla se ajusta a la distancia: termina justo antes del
        # borde del mundo cargado, que mide distancia chunks de radio
        fin = self.distancia * config.TAMANO_CHUNK - 2
        scene.fog_density = (fin * 0.6, fin)
