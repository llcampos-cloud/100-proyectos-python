"""La zona segura del servidor: un círculo que se cierra por fases."""

import math
import random

import config


class Zona:
    """Círculo seguro; fuera de él se recibe daño cada segundo."""

    def __init__(self):
        # El primer círculo y cada uno de los siguientes; el siguiente
        # siempre cabe dentro del actual, así nadie queda atrapado sin
        # poder llegar a tiempo
        self.centro = [random.uniform(-10, 10), random.uniform(-10, 10)]
        self.radio = config.RADIO_ZONA_INICIAL
        self.fase = 0
        self.esperando = True
        self.tiempo = 0.0
        self.desde_centro = list(self.centro)
        self.desde_radio = self.radio
        self.preparar_fase()

    def datos_fase(self) -> tuple:
        """Devuelve (espera, radio final, duración, daño) de la fase."""
        indice = min(self.fase, len(config.FASES_ZONA) - 1)
        return config.FASES_ZONA[indice]

    def preparar_fase(self):
        """Elige el próximo círculo dentro del actual y empieza a esperar."""
        espera, radio_final, _, _ = self.datos_fase()
        self.esperando = True
        self.tiempo = espera
        self.siguiente_radio = radio_final
        # El nuevo centro queda a una distancia al azar del actual, pero
        # siempre de modo que el círculo nuevo cabe en el viejo
        margen = max(0.0, self.radio - radio_final)
        angulo = random.uniform(0, 2 * math.pi)
        distancia = random.uniform(0, margen)
        self.siguiente_centro = [self.centro[0] + math.cos(angulo) * distancia,
                                 self.centro[1] + math.sin(angulo) * distancia]

    def actualizar(self, dt: float):
        """Cuenta la espera y luego encoge el círculo poco a poco."""
        self.tiempo -= dt
        if self.esperando:
            if self.tiempo <= 0:
                _, _, duracion, _ = self.datos_fase()
                self.esperando = False
                self.tiempo = duracion
                self.desde_centro = list(self.centro)
                self.desde_radio = self.radio
            return
        _, _, duracion, _ = self.datos_fase()
        # avance va de 0 al empezar a cerrarse a 1 al terminar; el círculo
        # se mueve en línea recta del viejo al nuevo
        avance = 1 - max(0.0, self.tiempo) / duracion
        self.radio = (self.desde_radio
                      + (self.siguiente_radio - self.desde_radio) * avance)
        for eje in range(2):
            inicio = self.desde_centro[eje]
            fin = self.siguiente_centro[eje]
            self.centro[eje] = inicio + (fin - inicio) * avance
        if self.tiempo <= 0 and self.fase < len(config.FASES_ZONA) - 1:
            self.fase += 1
            self.preparar_fase()

    def esta_fuera(self, posicion: list) -> bool:
        """True si el punto (x, y, z) está fuera del círculo."""
        distancia = math.dist((posicion[0], posicion[2]), self.centro)
        return distancia > self.radio

    def dano_por_segundo(self) -> float:
        """Daño que reciben quienes están fuera, según la fase."""
        return self.datos_fase()[3]

    def datos(self) -> dict:
        """Lo que se manda a los clientes para dibujar la zona."""
        return {"c": [round(self.centro[0], 1), round(self.centro[1], 1)],
                "r": round(self.radio, 1),
                "sc": [round(self.siguiente_centro[0], 1),
                       round(self.siguiente_centro[1], 1)],
                "sr": self.siguiente_radio,
                "t": math.ceil(max(0.0, self.tiempo)),
                "cerrando": not self.esperando}
