"""Textos de la interfaz: contador de FPS e información del mundo."""

from ursina import Text, color, time, window

import config


class ContadorFPS(Text):
    """Texto en una esquina que muestra los cuadros por segundo."""

    def __init__(self):
        # Los textos no reciben update() a menos que se indique
        # ignore=False, porque casi nunca lo necesitan
        super().__init__(text="FPS: --", position=window.top_left,
                         origin=(-0.5, 0.5), scale=1.1, color=color.white,
                         ignore=False)
        self.tiempo = 0.0
        self.cuadros = 0

    def update(self):
        """Cuenta cuadros y actualiza el texto cada medio segundo."""
        self.cuadros += 1
        self.tiempo += time.dt
        if self.tiempo >= config.INTERVALO_FPS:
            fps = round(self.cuadros / self.tiempo)
            self.text = f"FPS: {fps}"
            self.tiempo = 0.0
            self.cuadros = 0


class InfoMundo(Text):
    """Texto con la semilla, la posición y los chunks cargados."""

    def __init__(self, semilla: int):
        super().__init__(text="", position=window.top_left + (0, -0.04),
                         origin=(-0.5, 0.5), scale=0.9,
                         color=color.light_gray)
        self.semilla = semilla

    def mostrar(self, posicion, chunk: tuple, cargados: int):
        """Actualiza el texto con los datos recibidos."""
        x = round(posicion.x)
        y = round(posicion.y)
        z = round(posicion.z)
        lugar = f"Semilla {self.semilla}  |  Posición {x}, {y}, {z}"
        self.text = f"{lugar}  |  Chunk {chunk}  |  Chunks cargados {cargados}"
