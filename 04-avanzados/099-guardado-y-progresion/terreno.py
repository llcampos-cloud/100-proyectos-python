"""Generación de alturas del terreno con ruido simplex y numpy."""

# numpy trabaja con arreglos: tablas de números del mismo tipo sobre las
# que una sola operación se aplica a todos los elementos a la vez, mucho
# más rápido que recorrerlos con un for
import numpy as np

# opensimplex genera ruido simplex: valores entre -1 y 1 que cambian de
# forma suave y continua. Dos puntos cercanos dan valores parecidos, por
# eso sirve para hacer colinas en lugar de picos al azar.
from opensimplex import OpenSimplex

import config


class GeneradorTerreno:
    """Calcula la altura del suelo en cualquier punto del mundo."""

    def __init__(self, semilla: int):
        # La semilla fija la secuencia de ruido: la misma semilla siempre
        # produce el mismo mundo, y otra semilla produce uno distinto
        self.ruido = OpenSimplex(seed=semilla)

    def ruido_fractal(self, xs: np.ndarray, zs: np.ndarray) -> np.ndarray:
        """Suma varias capas de ruido, cada una más fina y más débil."""
        # La primera octava da las montañas grandes y las siguientes, con
        # el doble de frecuencia y la mitad de fuerza, agregan detalle
        total = np.zeros((len(xs), len(zs)))
        amplitud = 1.0
        frecuencia = config.ESCALA_RUIDO
        maximo = 0.0
        for _ in range(config.OCTAVAS):
            # noise2array() evalúa el ruido en todas las combinaciones de
            # xs y zs; devuelve filas por z, así que .T lo transpone para
            # que el primer índice sea x
            capa = self.ruido.noise2array(xs * frecuencia, zs * frecuencia)
            total += capa.T * amplitud
            maximo += amplitud
            amplitud *= config.PERSISTENCIA
            frecuencia *= 2
        return total / maximo

    def alturas(self, x_inicio: int, z_inicio: int, ancho: int) -> np.ndarray:
        """Devuelve un arreglo ancho x ancho con la altura de cada columna."""
        paso = config.PASO_RUIDO
        # El ruido se calcula solo en una rejilla global de puntos cada
        # PASO_RUIDO bloques. Como la rejilla es la misma para todo el
        # mundo, dos chunks vecinos usan los mismos puntos y sus bordes
        # coinciden. // redondea hacia abajo también con negativos.
        primero_x = x_inicio // paso
        primero_z = z_inicio // paso
        puntos = (ancho + paso - 1) // paso + 2
        # np.arange(n) crea el arreglo [0, 1, 2, ..., n - 1]
        rejilla_x = (np.arange(puntos) + primero_x) * paso
        rejilla_z = (np.arange(puntos) + primero_z) * paso
        valores = self.ruido_fractal(rejilla_x, rejilla_z)

        # Interpolación bilineal: cada bloque mezcla los cuatro puntos de
        # la rejilla que lo rodean según qué tan cerca está de cada uno
        fx = (np.arange(ancho) + x_inicio) / paso - primero_x
        fz = (np.arange(ancho) + z_inicio) / paso - primero_z
        ix = np.floor(fx).astype(int)
        iz = np.floor(fz).astype(int)
        tx = (fx - ix)[:, np.newaxis]
        tz = (fz - iz)[np.newaxis, :]
        # Indexar con dos arreglos y np.ix_ toma todas sus combinaciones
        v00 = valores[np.ix_(ix, iz)]
        v10 = valores[np.ix_(ix + 1, iz)]
        v01 = valores[np.ix_(ix, iz + 1)]
        v11 = valores[np.ix_(ix + 1, iz + 1)]
        arriba = v00 * (1 - tx) + v10 * tx
        abajo = v01 * (1 - tx) + v11 * tx
        mezcla = arriba * (1 - tz) + abajo * tz

        alturas = config.ALTURA_BASE + mezcla * config.AMPLITUD_TERRENO
        # np.clip() recorta cada valor entre un mínimo y un máximo
        alturas = np.clip(alturas, 1, config.ALTURA_MUNDO - 2)
        return alturas.astype(int)
