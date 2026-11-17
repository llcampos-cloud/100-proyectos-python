"""Mundo del servidor: solo los bloques, sin mallas ni nada que dibujar."""

import config
from chunk import calcular_superficie, generar_bloques
from terreno import GeneradorTerreno


class DatosMundo:
    """Bloques del mundo generados con la misma semilla que los clientes."""

    def __init__(self, semilla: int):
        self.semilla = semilla
        self.generador = GeneradorTerreno(semilla)
        self.chunks = {}
        # Todos los cambios hechos en la partida, para mandárselos a quien
        # se conecte después y vea el mismo mundo que los demás
        self.historial = {}
        # Mapas de alturas ya calculados; se borran al cambiar un chunk
        self.superficies = {}

    def bloques_de(self, coordenada: tuple):
        """Devuelve los bloques de un chunk, generándolo si hace falta."""
        if coordenada not in self.chunks:
            self.chunks[coordenada] = generar_bloques(self.generador,
                                                      coordenada)
        return self.chunks[coordenada]

    def material_en(self, x: int, y: int, z: int) -> int:
        """Devuelve el material del bloque global (x, y, z)."""
        if y < 0:
            return config.PIEDRA
        if y >= config.ALTURA_MUNDO:
            return config.AIRE
        tamano = config.TAMANO_CHUNK
        coordenada = (x // tamano, z // tamano)
        bloques = self.bloques_de(coordenada)
        local_x = x - coordenada[0] * tamano + 1
        local_z = z - coordenada[1] * tamano + 1
        return int(bloques[local_x, y, local_z])

    def cambiar(self, cambios: list):
        """Aplica una lista de ((x, y, z), material) y la guarda."""
        tamano = config.TAMANO_CHUNK
        for posicion, material in cambios:
            x, y, z = posicion
            if 0 <= y < config.ALTURA_MUNDO:
                coordenada = (x // tamano, z // tamano)
                bloques = self.bloques_de(coordenada)
                local_x = x - coordenada[0] * tamano + 1
                local_z = z - coordenada[1] * tamano + 1
                bloques[local_x, y, local_z] = material
                self.historial[(x, y, z)] = material
                self.superficies.pop(coordenada, None)

    def lista_de_cambios(self) -> list:
        """Devuelve el historial como lista [x, y, z, material]."""
        lista = []
        for posicion, material in self.historial.items():
            lista.append([posicion[0], posicion[1], posicion[2], material])
        return lista

    def superficie_en(self, x: int, z: int) -> int:
        """Altura donde se pisa en la columna (x, z), o -1 si hay agua."""
        tamano = config.TAMANO_CHUNK
        coordenada = (x // tamano, z // tamano)
        if coordenada not in self.superficies:
            bloques = self.bloques_de(coordenada)
            self.superficies[coordenada] = calcular_superficie(bloques)
        superficie, con_agua = self.superficies[coordenada]
        local_x = x - coordenada[0] * tamano
        local_z = z - coordenada[1] * tamano
        if con_agua[local_x, local_z]:
            return -1
        return int(superficie[local_x, local_z])

    def altura_superficie(self, x: int, z: int) -> int:
        """Altura del suelo en una columna según el generador."""
        return int(self.generador.alturas(x, z, 1)[0, 0])
