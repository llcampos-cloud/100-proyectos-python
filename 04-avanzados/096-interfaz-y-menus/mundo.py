"""El mundo: carga chunks en un hilo aparte, cambia bloques y lanza rayos."""

import math

# queue tiene colas seguras entre hilos: un hilo mete datos con put() y
# otro los saca con get() sin que se mezclen ni se pierdan
import queue

# threading permite ejecutar una función en un hilo aparte, al mismo tiempo
# que el ciclo de juego sigue corriendo en el hilo principal
import threading

import numpy as np
from ursina import Vec3

import config
from chunk import Chunk, calcular_malla, generar_bloques
from terreno import GeneradorTerreno

# Las cuatro direcciones horizontales hacia los chunks vecinos
VECINOS = [(1, 0), (-1, 0), (0, 1), (0, -1)]


def franja(bloques: np.ndarray, dx: int, indice: int) -> np.ndarray:
    """Devuelve una columna de bloques a lo largo del borde de un chunk."""
    # Si el vecino está en x, la franja es un corte en x; si no, en z. El
    # recorte de numpy no copia los datos: es una vista del mismo arreglo,
    # así que cambiar la franja cambia el chunk.
    tamano = config.TAMANO_CHUNK
    if dx != 0:
        return bloques[indice, :, 1:tamano + 1]
    return bloques[1:tamano + 1, :, indice]


class Mundo:
    """Conjunto de chunks cargados alrededor del jugador."""

    def __init__(self, semilla: int):
        self.generador = GeneradorTerreno(semilla)
        # Los chunks se guardan en un diccionario cuya llave es la
        # coordenada (cx, cz) del chunk
        self.chunks = {}
        # Bloques de los chunks que se editaron y luego se descargaron,
        # para no perder lo construido al alejarse
        self.guardados = {}
        self.pendientes = set()
        self.pedidos = queue.Queue()
        self.listos = queue.Queue()
        # Cada vez que el hilo termina un chunk deja un aviso en esta cola.
        # La pantalla de carga los cuenta para mostrar el avance real.
        self.progreso = queue.Queue()
        self.distancia_carga = config.DISTANCIA_CARGA
        self.chunk_jugador = (0, 0)
        self.tiempo_revision = 0.0
        # Un hilo daemon se cierra solo cuando termina el programa, así no
        # deja el juego abierto esperando más trabajo
        hilo = threading.Thread(target=self.trabajar, daemon=True)
        hilo.start()

    def trabajar(self):
        """Hilo de trabajo: genera bloques y calcula mallas sin parar."""
        # Aquí solo hay cálculos con numpy, que no tocan la escena. El
        # resultado se deja en la cola listos para el hilo principal.
        while True:
            coordenada, guardados = self.pedidos.get()
            if guardados is None:
                bloques = generar_bloques(self.generador, coordenada)
            else:
                bloques = guardados
            datos = calcular_malla(bloques, coordenada)
            modificado = guardados is not None
            self.listos.put((coordenada, bloques, datos, modificado))
            self.progreso.put(coordenada)

    def coordenada_de(self, x: float, z: float) -> tuple:
        """Devuelve la coordenada del chunk que contiene el punto (x, z)."""
        tamano = config.TAMANO_CHUNK
        return (int(x // tamano), int(z // tamano))

    def deseados(self) -> list:
        """Lista los chunks a cargar, del más cercano al más lejano."""
        cx, cz = self.chunk_jugador
        radio = self.distancia_carga
        lista = []
        for dx in range(-radio, radio + 1):
            for dz in range(-radio, radio + 1):
                # Se cargan en círculo y no en cuadro, que se nota menos
                if dx * dx + dz * dz <= radio * radio:
                    lista.append((cx + dx, cz + dz))
        return sorted(lista, key=lambda c: (c[0] - cx) ** 2
                      + (c[1] - cz) ** 2)

    def esta_cerca(self, coordenada: tuple) -> bool:
        """Devuelve True si el chunk no debe descargarse todavía."""
        dx = coordenada[0] - self.chunk_jugador[0]
        dz = coordenada[1] - self.chunk_jugador[1]
        # Se descargan un poco más lejos de donde se cargan, para que un
        # chunk en la orilla no se cargue y descargue a cada paso
        limite = self.distancia_carga + 2
        return dx * dx + dz * dz <= limite * limite

    def actualizar(self, x: float, z: float, dt: float):
        """Pide, crea y descarga chunks según la posición del jugador."""
        self.chunk_jugador = self.coordenada_de(x, z)
        self.tiempo_revision -= dt
        if self.tiempo_revision <= 0:
            self.tiempo_revision = config.INTERVALO_REVISION
            self.pedir_cercanos()
            self.descargar_lejanos()
        self.recibir_listos()

    def precargar(self, x: float, z: float) -> int:
        """Pide de una vez los chunks alrededor de un punto.

        Devuelve cuántos se pidieron, para saber cuándo termina la carga.
        """
        self.chunk_jugador = self.coordenada_de(x, z)
        antes = len(self.pendientes)
        self.pedir_cercanos()
        return len(self.pendientes) - antes

    def pedir_cercanos(self):
        """Manda al hilo de trabajo los chunks que faltan."""
        for coordenada in self.deseados():
            cargado = coordenada in self.chunks
            if not cargado and coordenada not in self.pendientes:
                self.pendientes.add(coordenada)
                # pop() con un segundo valor lo devuelve si la llave no
                # existe, en lugar de lanzar un error
                guardados = self.guardados.pop(coordenada, None)
                self.pedidos.put((coordenada, guardados))

    def descargar_lejanos(self):
        """Quita los chunks lejanos y guarda los que se editaron."""
        # list() hace una copia de las llaves, porque no se puede borrar de
        # un diccionario mientras se recorre
        for coordenada in list(self.chunks):
            if not self.esta_cerca(coordenada):
                chunk = self.chunks[coordenada]
                if chunk.modificado:
                    self.guardados[coordenada] = chunk.bloques
                chunk.destruir()
                del self.chunks[coordenada]

    def recibir_listos(self):
        """Crea en la escena unos pocos chunks terminados por cuadro."""
        # La malla se crea aquí, en el hilo principal, y no en el hilo de
        # trabajo: la escena de Panda3D no es segura entre hilos. Si dos
        # hilos la modifican a la vez, el programa puede fallar de formas
        # difíciles de reproducir. Por eso el hilo solo entrega números y
        # el hilo principal los convierte en entidades.
        for _ in range(config.CHUNKS_POR_CUADRO):
            # empty() dice si la cola no tiene nada; get_nowait() saca un
            # elemento sin quedarse esperando
            if self.listos.empty():
                return
            coordenada, bloques, datos, modificado = self.listos.get_nowait()
            # discard() quita un elemento del conjunto si está
            self.pendientes.discard(coordenada)
            if self.esta_cerca(coordenada):
                chunk = Chunk(coordenada, bloques, modificado)
                chunk.construir_entidad(datos)
                self.chunks[coordenada] = chunk
                for cambiado in self.sincronizar_bordes(coordenada):
                    self.reconstruir(cambiado)
            elif modificado:
                # El jugador se alejó antes de que terminara; lo editado
                # vuelve a guardarse para no perderlo
                self.guardados[coordenada] = bloques

    def sincronizar_bordes(self, coordenada: tuple) -> set:
        """Iguala el borde copiado de un chunk con sus vecinos cargados."""
        # Cada chunk guarda una copia de la orilla de sus vecinos. Si un
        # vecino se editó, esa copia puede estar vieja. Normalmente son
        # iguales y no hay nada que reconstruir.
        tamano = config.TAMANO_CHUNK
        chunk = self.chunks[coordenada]
        cambiados = set()
        for dx, dz in VECINOS:
            vecino = self.chunks.get((coordenada[0] + dx, coordenada[1] + dz))
            if vecino is not None:
                hacia = dx + dz
                if hacia == 1:
                    mi_relleno, mi_orilla = tamano + 1, tamano
                    su_relleno, su_orilla = 0, 1
                else:
                    mi_relleno, mi_orilla = 0, 1
                    su_relleno, su_orilla = tamano + 1, tamano
                destino = franja(chunk.bloques, dx, mi_relleno)
                origen = franja(vecino.bloques, dx, su_orilla)
                # array_equal() compara dos arreglos completos; copyto()
                # copia los valores de uno dentro del otro
                if not np.array_equal(destino, origen):
                    np.copyto(destino, origen)
                    cambiados.add(coordenada)
                destino = franja(vecino.bloques, dx, su_relleno)
                origen = franja(chunk.bloques, dx, mi_orilla)
                if not np.array_equal(destino, origen):
                    np.copyto(destino, origen)
                    cambiados.add(vecino.coordenada)
        return cambiados

    def reconstruir(self, coordenada: tuple):
        """Vuelve a calcular la malla y la superficie de un chunk cargado."""
        chunk = self.chunks[coordenada]
        chunk.construir_entidad(calcular_malla(chunk.bloques, coordenada))
        chunk.calcular_superficie()

    def cambiar_bloques(self, cambios: list):
        """Aplica una lista de (posición, material) y rehace las mallas."""
        tamano = config.TAMANO_CHUNK
        afectados = set()
        for posicion, material in cambios:
            x, y, z = posicion
            coordenada = self.coordenada_de(x, z)
            chunk = self.chunks.get(coordenada)
            if chunk is not None and 0 <= y < config.ALTURA_MUNDO:
                local_x = x - coordenada[0] * tamano + 1
                local_z = z - coordenada[1] * tamano + 1
                chunk.bloques[local_x, y, local_z] = material
                chunk.modificado = True
                afectados.add(coordenada)
                # Un bloque en la orilla también aparece en la copia de
                # borde del vecino, y su cara visible puede cambiar allá.
                # update() agrega al conjunto todos los elementos de otro.
                afectados.update(self.copiar_a_vecinos(coordenada, local_x,
                                                       y, local_z, material))
        for coordenada in afectados:
            self.reconstruir(coordenada)

    def copiar_a_vecinos(self, coordenada: tuple, local_x: int, y: int,
                         local_z: int, material: int) -> set:
        """Copia un bloque de la orilla al borde del chunk vecino."""
        tamano = config.TAMANO_CHUNK
        vecinos = set()
        cx, cz = coordenada
        lados = [
            (local_x == 1, (cx - 1, cz), (tamano + 1, local_z)),
            (local_x == tamano, (cx + 1, cz), (0, local_z)),
            (local_z == 1, (cx, cz - 1), (local_x, tamano + 1)),
            (local_z == tamano, (cx, cz + 1), (local_x, 0)),
        ]
        for en_orilla, vecina, indice in lados:
            vecino = self.chunks.get(vecina)
            if en_orilla and vecino is not None:
                vecino.bloques[indice[0], y, indice[1]] = material
                vecino.modificado = True
                vecinos.add(vecina)
        return vecinos

    def material_en(self, x: int, y: int, z: int) -> int:
        """Devuelve el material del bloque global (x, y, z)."""
        if y < 0:
            return config.PIEDRA
        if y >= config.ALTURA_MUNDO:
            return config.AIRE
        coordenada = self.coordenada_de(x, z)
        chunk = self.chunks.get(coordenada)
        # Un chunk que todavía no se carga se trata como roca, así nadie
        # cae a través de un pedazo del mundo que aún no existe
        if chunk is None:
            return config.PIEDRA
        tamano = config.TAMANO_CHUNK
        local_x = x - coordenada[0] * tamano + 1
        local_z = z - coordenada[1] * tamano + 1
        return int(chunk.bloques[local_x, y, local_z])

    def es_solido(self, x: int, y: int, z: int) -> bool:
        """Devuelve True si el bloque detiene al jugador."""
        material = self.material_en(x, y, z)
        return material != config.AIRE and material != config.AGUA

    def raycast(self, origen: Vec3, direccion: Vec3, alcance: float):
        """Busca el primer bloque sólido en línea recta desde el origen.

        Devuelve una tupla (bloque, normal, distancia), donde normal apunta
        hacia la cara por la que entró el rayo, o None si no toca nada.
        """
        # Un raycast lanza un rayo invisible y averigua qué toca primero.
        # El raycast de Ursina necesita colliders; aquí se recorre la
        # cuadrícula con el algoritmo DDA: se avanza de celda en celda por
        # el eje cuyo siguiente borde queda más cerca, así no se salta
        # ningún bloque y nunca se revisa uno de más.
        inicio = [origen.x, origen.y, origen.z]
        sentido = [direccion.x, direccion.y, direccion.z]
        celda = [math.floor(origen.x), math.floor(origen.y),
                 math.floor(origen.z)]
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
            if self.es_solido(celda[0], celda[1], celda[2]):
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

    def romper_esfera(self, centro: Vec3, radio: float) -> list:
        """Rompe los bloques que la explosión alcanza y los devuelve."""
        cambios = []
        alcance = math.ceil(radio)
        cx = math.floor(centro.x)
        cy = math.floor(centro.y)
        cz = math.floor(centro.z)
        for x in range(cx - alcance, cx + alcance + 1):
            for y in range(cy - alcance, cy + alcance + 1):
                for z in range(cz - alcance, cz + alcance + 1):
                    material = self.material_en(x, y, z)
                    # Distancia del centro de la explosión al centro del
                    # bloque; math.dist() la calcula entre dos puntos
                    distancia = math.dist((x + 0.5, y + 0.5, z + 0.5),
                                          (centro.x, centro.y, centro.z))
                    fuerza = 1 - distancia / radio
                    rompible = (y >= config.ALTURA_MINIMA_ROMPIBLE
                                and config.RESISTENCIA[material] > 0)
                    aguanta = (fuerza * config.POTENCIA_EXPLOSION
                               < config.RESISTENCIA[material])
                    if fuerza > 0 and rompible and not aguanta:
                        cambios.append(((x, y, z), config.AIRE))
        if len(cambios) > 0:
            self.cambiar_bloques(cambios)
        return cambios

    def superficie_en(self, x: int, z: int) -> int:
        """Altura donde se pisa en la columna (x, z), o -1 si no se puede.

        Vale -1 si el chunk no está cargado o si sobre el suelo hay agua.
        """
        coordenada = self.coordenada_de(x, z)
        chunk = self.chunks.get(coordenada)
        if chunk is None:
            return -1
        local_x = x - coordenada[0] * config.TAMANO_CHUNK
        local_z = z - coordenada[1] * config.TAMANO_CHUNK
        if chunk.con_agua[local_x, local_z]:
            return -1
        return int(chunk.superficie[local_x, local_z])

    def chunk_cargado(self, x: float, z: float) -> bool:
        """Devuelve True si el chunk de ese punto ya está en la escena."""
        return self.coordenada_de(x, z) in self.chunks

    def altura_superficie(self, x: int, z: int) -> int:
        """Altura del suelo en una columna, calculada con el generador."""
        return int(self.generador.alturas(x, z, 1)[0, 0])

    def cantidad_cargados(self) -> int:
        """Devuelve cuántos chunks hay en la escena."""
        return len(self.chunks)
