"""Ajustes que el jugador cambia desde el menú y que se aplican al momento."""

from dataclasses import asdict, dataclass

from ursina import camera, scene

import config
from jugador import Jugador
from mundo import Mundo
from perfil import ARCHIVO_AJUSTES, guardar_json, leer_json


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
        # Los chunks leen la niebla desde la raíz de la escena
        scene.set_shader_input("fog_start", fin * 0.6)
        scene.set_shader_input("fog_end", fin)

    def guardar(self):
        """Guarda los ajustes en la carpeta del usuario."""
        guardar_json(ARCHIVO_AJUSTES, asdict(self))


def cargar_ajustes() -> Ajustes:
    """Lee los ajustes guardados, o usa los de config si no hay."""
    datos = leer_json(ARCHIVO_AJUSTES)
    ajustes = Ajustes()
    if "sensibilidad" in datos:
        ajustes.sensibilidad = float(datos["sensibilidad"])
    if "campo_vision" in datos:
        ajustes.campo_vision = float(datos["campo_vision"])
    if "distancia" in datos:
        # La distancia se recorta a los límites por si el archivo trae un
        # valor que el juego no acepta
        ajustes.distancia = max(config.DISTANCIA_MINIMA,
                                min(int(datos["distancia"]),
                                    config.DISTANCIA_MAXIMA))
    return ajustes
