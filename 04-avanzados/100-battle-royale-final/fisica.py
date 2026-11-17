"""Cálculos compartidos por el cliente y el servidor, sin nada de Ursina.

El servidor no abre ventana ni dibuja nada, así que no puede usar entidades.
Estas funciones solo reciben números y otra función que dice qué material
hay en cada bloque, y por eso sirven igual en los dos programas.
"""

import math

import config


def recorrer_rayo(material_en, origen: tuple, direccion: tuple,
                  alcance: float):
    """Busca el primer bloque sólido en línea recta desde el origen.

    material_en es una función que recibe (x, y, z) y devuelve el material.
    Devuelve (bloque, normal, distancia) o None si no toca nada.
    """
    # Un raycast lanza un rayo invisible y averigua qué toca primero. Aquí
    # se recorre la cuadrícula con el algoritmo DDA: se avanza de celda en
    # celda por el eje cuyo siguiente borde queda más cerca, así no se
    # salta ningún bloque y nunca se revisa uno de más.
    inicio = [origen[0], origen[1], origen[2]]
    sentido = [direccion[0], direccion[1], direccion[2]]
    celda = [math.floor(origen[0]), math.floor(origen[1]),
             math.floor(origen[2])]
    paso = [0, 0, 0]
    # math.inf es infinito: un eje sin movimiento nunca cruza un borde
    siguiente_borde = [math.inf, math.inf, math.inf]
    avance_por_celda = [math.inf, math.inf, math.inf]
    for eje in range(3):
        if sentido[eje] > 0:
            paso[eje] = 1
            distancia = celda[eje] + 1 - inicio[eje]
        else:
            paso[eje] = -1
            distancia = inicio[eje] - celda[eje]
        if sentido[eje] != 0:
            siguiente_borde[eje] = distancia / abs(sentido[eje])
            avance_por_celda[eje] = 1 / abs(sentido[eje])

    normal = (0, 0, 0)
    recorrido = 0.0
    while recorrido <= alcance:
        if es_solido(material_en(celda[0], celda[1], celda[2])):
            bloque = (celda[0], celda[1], celda[2])
            return bloque, normal, recorrido
        eje = siguiente_borde.index(min(siguiente_borde))
        recorrido = siguiente_borde[eje]
        celda[eje] += paso[eje]
        siguiente_borde[eje] += avance_por_celda[eje]
        lista_normal = [0, 0, 0]
        lista_normal[eje] = -paso[eje]
        normal = (lista_normal[0], lista_normal[1], lista_normal[2])
    return None


def es_solido(material: int) -> bool:
    """Devuelve True si el material detiene a jugadores y balas."""
    return material != config.AIRE and material != config.AGUA


def rayo_contra_caja(origen: tuple, direccion: tuple, minimo: tuple,
                     maximo: tuple):
    """Distancia a la que un rayo entra a una caja, o None si no la toca."""
    # Método de las franjas: en cada eje se calcula en qué tramo del rayo
    # está dentro de la caja. Si los tres tramos se enciman, el rayo la
    # atraviesa, y la entrada es el mayor de los tres comienzos.
    entrada = -math.inf
    salida = math.inf
    for eje in range(3):
        if direccion[eje] == 0:
            if origen[eje] < minimo[eje] or origen[eje] > maximo[eje]:
                return None
        else:
            t1 = (minimo[eje] - origen[eje]) / direccion[eje]
            t2 = (maximo[eje] - origen[eje]) / direccion[eje]
            entrada = max(entrada, min(t1, t2))
            salida = min(salida, max(t1, t2))
    if entrada > salida or salida < 0:
        return None
    return max(entrada, 0)


def celdas_de_explosion(material_en, centro: tuple, radio: float) -> list:
    """Lista los cambios (posición, AIRE) de los bloques que se rompen."""
    cambios = []
    alcance = math.ceil(radio)
    cx = math.floor(centro[0])
    cy = math.floor(centro[1])
    cz = math.floor(centro[2])
    for x in range(cx - alcance, cx + alcance + 1):
        for y in range(cy - alcance, cy + alcance + 1):
            for z in range(cz - alcance, cz + alcance + 1):
                material = material_en(x, y, z)
                # Distancia del centro de la explosión al centro del
                # bloque; math.dist() la calcula entre dos puntos
                distancia = math.dist((x + 0.5, y + 0.5, z + 0.5), centro)
                fuerza = 1 - distancia / radio
                rompible = (y >= config.ALTURA_MINIMA_ROMPIBLE
                            and config.RESISTENCIA[material] > 0)
                aguanta = (fuerza * config.POTENCIA_EXPLOSION
                           < config.RESISTENCIA[material])
                if fuerza > 0 and rompible and not aguanta:
                    cambios.append(((x, y, z), config.AIRE))
    return cambios
