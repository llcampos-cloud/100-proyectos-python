"""Búsqueda de caminos con A* sobre el mapa de alturas del mundo."""

# heapq convierte una lista en una cola de prioridad: heappop() siempre saca
# el elemento más pequeño, sin tener que ordenar toda la lista cada vez
import heapq

import config

PASOS = [(1, 0), (-1, 0), (0, 1), (0, -1)]


def distancia_estimada(desde: tuple, hasta: tuple) -> int:
    """Heurística: pasos en línea recta por la cuadrícula, sin obstáculos."""
    # La distancia Manhattan suma lo que falta en x y en z. Como nunca es
    # mayor que el camino real, A* sigue encontrando el camino más corto.
    return abs(desde[0] - hasta[0]) + abs(desde[1] - hasta[1])


def buscar_ruta(mundo, inicio: tuple, meta: tuple) -> list:
    """Busca un camino de columnas (x, z) desde inicio hasta meta.

    mundo es cualquier objeto con superficie_en(x, z); en este proyecto
    es el mundo del servidor. Devuelve la lista de celdas (x, y, z) por
    las que hay que pasar. Si la meta no se alcanza, devuelve el camino
    hasta el punto más cercano que se encontró, para que el bot al menos
    se acerque.
    """
    # A* explora primero las celdas con menor costo total: lo recorrido
    # hasta ellas más lo que se estima que falta. Así avanza hacia la meta
    # y solo rodea los obstáculos cuando hace falta.
    altura_inicio = mundo.superficie_en(inicio[0], inicio[1])
    if altura_inicio < 0:
        return []
    abiertos = [(distancia_estimada(inicio, meta), 0, inicio)]
    costos = {inicio: 0}
    anteriores = {}
    alturas = {inicio: altura_inicio}
    mejor = inicio
    expandidos = 0
    while len(abiertos) > 0 and expandidos < config.MAXIMO_NODOS_RUTA:
        # Cada elemento es una tupla (prioridad, costo, celda). Las tuplas
        # se comparan por su primer valor, así sale la de menor prioridad.
        _, costo, actual = heapq.heappop(abiertos)
        expandidos += 1
        if actual == meta:
            mejor = actual
            break
        if distancia_estimada(actual, meta) < distancia_estimada(mejor, meta):
            mejor = actual
        for dx, dz in PASOS:
            vecino = (actual[0] + dx, actual[1] + dz)
            altura = mundo.superficie_en(vecino[0], vecino[1])
            desnivel = altura - alturas[actual]
            # Se puede subir un bloque y bajar unos pocos, como el jugador
            transitable = (altura >= 0 and desnivel <= config.SUBIDA_MAXIMA
                           and desnivel >= -config.CAIDA_MAXIMA)
            nuevo_costo = costo + 1 + abs(desnivel) * 0.5
            mejora = vecino not in costos or nuevo_costo < costos[vecino]
            if transitable and mejora:
                costos[vecino] = nuevo_costo
                anteriores[vecino] = actual
                alturas[vecino] = altura
                prioridad = nuevo_costo + distancia_estimada(vecino, meta)
                heapq.heappush(abiertos, (prioridad, nuevo_costo, vecino))

    # El camino se arma al revés, de la meta al inicio, siguiendo de dónde
    # se llegó a cada celda, y al final reverse() invierte la lista
    camino = []
    celda = mejor
    while celda != inicio:
        camino.append((celda[0], alturas[celda], celda[1]))
        celda = anteriores[celda]
    camino.reverse()
    return camino
