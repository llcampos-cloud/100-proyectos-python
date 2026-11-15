"""El mundo: decide qué chunks cargar y los genera en un hilo aparte."""

# queue tiene colas seguras entre hilos: un hilo mete datos con put() y
# otro los saca con get() sin que se mezclen ni se pierdan
import queue

# threading permite ejecutar una función en un hilo aparte, al mismo tiempo
# que el ciclo de juego sigue corriendo en el hilo principal
import threading

import config
from chunk import Chunk, calcular_malla, generar_bloques
from terreno import GeneradorTerreno


class Mundo:
    """Conjunto de chunks cargados alrededor del jugador."""

    def __init__(self, semilla: int):
        self.generador = GeneradorTerreno(semilla)
        # Los chunks se guardan en un diccionario cuya llave es la
        # coordenada (cx, cz) del chunk
        self.chunks = {}
        self.pendientes = set()
        self.pedidos = queue.Queue()
        self.listos = queue.Queue()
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
            coordenada = self.pedidos.get()
            bloques = generar_bloques(self.generador, coordenada)
            datos = calcular_malla(bloques, coordenada)
            self.listos.put((coordenada, bloques, datos))

    def coordenada_de(self, x: float, z: float) -> tuple:
        """Devuelve la coordenada del chunk que contiene el punto (x, z)."""
        tamano = config.TAMANO_CHUNK
        return (int(x // tamano), int(z // tamano))

    def deseados(self) -> list:
        """Lista los chunks a cargar, del más cercano al más lejano."""
        cx, cz = self.chunk_jugador
        radio = config.DISTANCIA_CARGA
        lista = []
        for dx in range(-radio, radio + 1):
            for dz in range(-radio, radio + 1):
                # Se cargan en círculo y no en cuadro, que se nota menos
                if dx * dx + dz * dz <= radio * radio:
                    lista.append((cx + dx, cz + dz))
        return sorted(lista, key=lambda c: (c[0] - cx) ** 2
                      + (c[1] - cz) ** 2)

    def actualizar(self, x: float, z: float, dt: float):
        """Pide, crea y descarga chunks según la posición del jugador."""
        self.chunk_jugador = self.coordenada_de(x, z)
        self.tiempo_revision -= dt
        if self.tiempo_revision <= 0:
            self.tiempo_revision = config.INTERVALO_REVISION
            self.pedir_cercanos()
            self.descargar_lejanos()
        self.recibir_listos()

    def pedir_cercanos(self):
        """Manda al hilo de trabajo los chunks que faltan."""
        for coordenada in self.deseados():
            cargado = coordenada in self.chunks
            if not cargado and coordenada not in self.pendientes:
                self.pendientes.add(coordenada)
                self.pedidos.put(coordenada)

    def descargar_lejanos(self):
        """Quita los chunks que quedaron demasiado lejos."""
        cx, cz = self.chunk_jugador
        limite = config.DISTANCIA_DESCARGA
        # list() hace una copia de las llaves, porque no se puede borrar de
        # un diccionario mientras se recorre
        for coordenada in list(self.chunks):
            dx = coordenada[0] - cx
            dz = coordenada[1] - cz
            if dx * dx + dz * dz > limite * limite:
                self.chunks[coordenada].destruir()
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
            coordenada, bloques, datos = self.listos.get_nowait()
            # discard() quita un elemento del conjunto si está
            self.pendientes.discard(coordenada)
            cx, cz = self.chunk_jugador
            dx = coordenada[0] - cx
            dz = coordenada[1] - cz
            # Si el jugador ya se alejó mientras se generaba, se descarta
            limite = config.DISTANCIA_DESCARGA
            if dx * dx + dz * dz <= limite * limite:
                chunk = Chunk(coordenada, bloques)
                chunk.construir_entidad(datos)
                self.chunks[coordenada] = chunk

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

    def chunk_cargado(self, x: float, z: float) -> bool:
        """Devuelve True si el chunk de ese punto ya está en la escena."""
        return self.coordenada_de(x, z) in self.chunks

    def altura_superficie(self, x: int, z: int) -> int:
        """Altura del suelo en una columna, calculada con el generador."""
        return int(self.generador.alturas(x, z, 1)[0, 0])

    def cantidad_cargados(self) -> int:
        """Devuelve cuántos chunks hay en la escena."""
        return len(self.chunks)
