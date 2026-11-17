"""Servidor de Último Bloque para jugar en red local.

Se ejecuta aparte del juego, en una de las computadoras:

    python servidor.py              (puerto y semilla de config.py)
    python servidor.py 5050 1234    (puerto 5050 y semilla 1234)

El servidor es la autoridad: guarda el mundo, decide quién recibe daño y
avisa a todos de lo que pasa. Los clientes solo proponen lo que hacen.
"""

import math
import queue
import random
import socket
import sys
import threading
import time
from dataclasses import dataclass

import config
from datos_mundo import DatosMundo
from fisica import celdas_de_explosion, rayo_contra_caja, recorrer_rayo
from red import Lector, enviar


@dataclass
class JugadorRed:
    """Lo que el servidor sabe de cada jugador conectado."""

    id: int
    nombre: str
    conexion: socket.socket
    posicion: list
    rotacion: float = 0.0
    vida: float = config.VIDA_MAXIMA
    escudo: float = config.ESCUDO_INICIAL
    muerto: bool = False
    tiempo_muerto: float = 0.0
    eliminaciones: int = 0
    ultimo_disparo: float = 0.0
    ultimo_cohete: float = 0.0

    def ojos(self) -> tuple:
        """Punto desde el que mira y dispara."""
        x, y, z = self.posicion
        return (x, y + config.ALTURA_OJOS, z)

    def caja(self) -> tuple:
        """Esquinas (mínimo, máximo) de la caja de choque del jugador."""
        x, y, z = self.posicion
        radio = config.RADIO_JUGADOR + 0.1
        return ((x - radio, y, z - radio),
                (x + radio, y + config.ALTURA_JUGADOR, z + radio))


@dataclass
class CoheteRed:
    """Cohete que el servidor simula hasta que estalla."""

    id: int
    autor: JugadorRed
    posicion: list
    direccion: list
    vida: float = config.COHETE_VIDA


def normalizar(vector: list) -> tuple:
    """Devuelve el vector con largo 1, o (0, 0, 1) si mide cero."""
    largo = math.sqrt(vector[0] ** 2 + vector[1] ** 2 + vector[2] ** 2)
    if largo == 0:
        return (0, 0, 1)
    return (vector[0] / largo, vector[1] / largo, vector[2] / largo)


class Servidor:
    """Acepta clientes, aplica las reglas y reparte el estado."""

    def __init__(self, puerto: int, semilla: int):
        self.semilla = semilla
        self.mundo = DatosMundo(semilla)
        self.jugadores = {}
        self.cohetes = []
        self.siguiente_id = 1
        self.siguiente_cohete = 1
        self.tiempo_nueva_ronda = 0.0
        # Todos los mensajes de todos los clientes llegan a esta cola. Solo
        # el hilo del ciclo la vacía, así las reglas nunca corren en dos
        # hilos a la vez y no hace falta proteger los datos con candados.
        self.entrantes = queue.Queue()
        # Un socket de escucha espera conexiones nuevas. SO_REUSEADDR
        # permite volver a abrir el puerto justo después de cerrar.
        self.escucha = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.escucha.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        # "" significa todas las direcciones de esta computadora, así se
        # puede conectar tanto desde ella misma como desde la red local
        self.escucha.bind(("", puerto))
        self.escucha.listen()
        self.activo = True

    def iniciar(self):
        """Arranca los hilos de aceptar conexiones y del ciclo de juego."""
        threading.Thread(target=self.aceptar, daemon=True).start()
        threading.Thread(target=self.ciclo, daemon=True).start()

    def aceptar(self):
        """Hilo que espera clientes nuevos y abre un lector para cada uno."""
        while self.activo:
            try:
                conexion, direccion = self.escucha.accept()
            except OSError:
                return
            conexion.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            id_jugador = self.siguiente_id
            self.siguiente_id += 1
            print(f"Conexión de {direccion[0]} (jugador {id_jugador})")
            threading.Thread(target=self.leer, daemon=True,
                             args=(id_jugador, conexion)).start()

    def leer(self, id_jugador: int, conexion: socket.socket):
        """Hilo de un cliente: pasa sus mensajes a la cola común."""
        lector = Lector(conexion)
        try:
            while self.activo:
                for mensaje in lector.leer():
                    self.entrantes.put((id_jugador, conexion, mensaje))
        except (OSError, ConnectionError, ValueError):
            self.entrantes.put((id_jugador, conexion, {"tipo": "salir"}))

    def ciclo(self):
        """Ciclo del servidor: TICKS_POR_SEGUNDO veces por segundo."""
        intervalo = 1 / config.TICKS_POR_SEGUNDO
        while self.activo:
            # monotonic() es un reloj que nunca retrocede, ideal para
            # medir cuánto tardó algo
            inicio = time.monotonic()
            while not self.entrantes.empty():
                id_jugador, conexion, mensaje = self.entrantes.get_nowait()
                self.procesar(id_jugador, conexion, mensaje)
            self.simular(intervalo)
            self.enviar_estado()
            # El servidor no dibuja nada, así que aquí sí se puede dormir
            # con time.sleep() el resto del intervalo
            tardo = time.monotonic() - inicio
            time.sleep(max(0, intervalo - tardo))

    def procesar(self, id_jugador: int, conexion: socket.socket,
                 mensaje: dict):
        """Aplica un mensaje de un cliente según su tipo."""
        tipo = mensaje.get("tipo")
        if tipo == "hola":
            self.recibir_jugador(id_jugador, conexion, mensaje)
            return
        jugador = self.jugadores.get(id_jugador)
        if jugador is None:
            return
        if tipo == "estado" and not jugador.muerto:
            jugador.posicion = mensaje["pos"]
            jugador.rotacion = mensaje["rot"]
        elif tipo == "disparo":
            self.disparo(jugador, mensaje)
        elif tipo == "cohete":
            self.lanzar_cohete(jugador, mensaje)
        elif tipo == "bloques":
            self.cambiar_bloques(jugador, mensaje["cambios"])
        elif tipo == "caida":
            self.danar(jugador, min(float(mensaje["dano"]), 100), None)
        elif tipo == "salir":
            self.quitar(jugador)

    def recibir_jugador(self, id_jugador: int, conexion: socket.socket,
                        mensaje: dict):
        """Registra al jugador y le manda lo que necesita para empezar."""
        nombre = str(mensaje.get("nombre", "Jugador"))[:16]
        jugador = JugadorRed(id_jugador, nombre, conexion,
                             self.punto_de_aparicion())
        self.jugadores[id_jugador] = jugador
        # La semilla basta para que el cliente genere el mismo terreno; los
        # cambios hechos antes de que llegara viajan aparte
        self.mandar(jugador, {"tipo": "bienvenida", "id": id_jugador,
                              "semilla": self.semilla,
                              "pos": jugador.posicion,
                              "cambios": self.mundo.lista_de_cambios()})
        self.difundir({"tipo": "aviso", "texto": f"{nombre} se unió"})
        print(f"{nombre} entró. Jugadores: {len(self.jugadores)}")

    def quitar(self, jugador: JugadorRed):
        """Saca a un jugador que se desconectó."""
        if jugador.id in self.jugadores:
            del self.jugadores[jugador.id]
            jugador.conexion.close()
            self.difundir({"tipo": "aviso",
                           "texto": f"{jugador.nombre} salió"})
            print(f"{jugador.nombre} salió. Jugadores: {len(self.jugadores)}")

    def punto_de_aparicion(self) -> list:
        """Un lugar al azar en tierra firme, cerca del centro."""
        for _ in range(100):
            angulo = random.uniform(0, 2 * math.pi)
            distancia = random.uniform(0, config.RADIO_APARICION)
            x = math.floor(math.cos(angulo) * distancia)
            z = math.floor(math.sin(angulo) * distancia)
            altura = self.mundo.altura_superficie(x, z)
            if altura > config.NIVEL_AGUA:
                return [x + 0.5, altura, z + 0.5]
        return [0.5, config.ALTURA_MUNDO, 0.5]

    def disparo(self, jugador: JugadorRed, mensaje: dict):
        """Revisa un disparo de rifle y decide si alguien recibe daño."""
        # El cliente solo dice desde dónde y hacia dónde disparó. Si fuera
        # él quien dijera a quién le dio y cuánto daño hizo, un tramposo
        # podría inventar impactos. Aquí se comprueba todo.
        ahora = time.monotonic()
        if jugador.muerto:
            return
        if ahora - jugador.ultimo_disparo < config.RIFLE_CADENCIA * 0.8:
            return
        jugador.ultimo_disparo = ahora
        origen = mensaje["origen"]
        if math.dist(origen, jugador.ojos()) > 2:
            return
        direccion = normalizar(mensaje["direccion"])
        limite = config.RIFLE_ALCANCE
        golpe = recorrer_rayo(self.mundo.material_en, origen, direccion,
                              limite)
        if golpe is not None:
            limite = golpe[2]
        victima = None
        distancia_victima = limite
        for otro in self.jugadores.values():
            if otro is not jugador and not otro.muerto:
                minimo, maximo = otro.caja()
                distancia = rayo_contra_caja(origen, direccion, minimo,
                                             maximo)
                if distancia is not None and distancia < distancia_victima:
                    victima = otro
                    distancia_victima = distancia
        if victima is not None:
            altura = origen[1] + direccion[1] * distancia_victima
            dano = config.RIFLE_DANO
            if altura > victima.posicion[1] + 1.45:
                dano *= 2
            derribado = self.danar(victima, dano, jugador)
            self.mandar(jugador, {"tipo": "impacto",
                                  "derribado": derribado})

    def lanzar_cohete(self, jugador: JugadorRed, mensaje: dict):
        """Crea un cohete si ya pasó la espera desde el anterior."""
        ahora = time.monotonic()
        if jugador.muerto:
            return
        if ahora - jugador.ultimo_cohete < config.COHETE_CADENCIA * 0.8:
            return
        jugador.ultimo_cohete = ahora
        direccion = normalizar(mensaje["direccion"])
        cohete = CoheteRed(self.siguiente_cohete, jugador,
                           list(mensaje["origen"]), list(direccion))
        self.siguiente_cohete += 1
        self.cohetes.append(cohete)
        self.difundir({"tipo": "cohete", "id": cohete.id,
                       "origen": cohete.posicion,
                       "direccion": cohete.direccion})

    def cambiar_bloques(self, jugador: JugadorRed, lista: list):
        """Aplica bloques construidos o rotos y avisa a los demás."""
        # Una regla sencilla contra trampas: pocos bloques por mensaje y
        # todos cerca de quien los cambia
        if jugador.muerto or len(lista) > 40:
            return
        cambios = []
        for x, y, z, material in lista:
            cerca = math.dist((x, y, z), jugador.posicion) < 10
            if cerca and 0 <= material < len(config.RESISTENCIA):
                cambios.append(((x, y, z), material))
        self.mundo.cambiar(cambios)
        self.difundir({"tipo": "bloques", "cambios": lista}, jugador)

    def danar(self, victima: JugadorRed, cantidad: float, autor) -> bool:
        """Resta escudo y vida. Devuelve True si la víctima cayó."""
        if victima.muerto:
            return False
        absorbido = min(victima.escudo, cantidad)
        victima.escudo -= absorbido
        victima.vida -= cantidad - absorbido
        if victima.vida > 0:
            return False
        victima.vida = 0
        victima.muerto = True
        victima.tiempo_muerto = config.TIEMPO_REAPARICION
        nombre_autor = "el mundo"
        if autor is not None and autor is not victima:
            autor.eliminaciones += 1
            nombre_autor = autor.nombre
        self.difundir({"tipo": "aviso",
                       "texto": f"{nombre_autor} eliminó a {victima.nombre}"})
        ganador = autor is not None and autor is not victima
        if ganador and autor.eliminaciones >= config.ELIMINACIONES_PARA_GANAR:
            self.difundir({"tipo": "fin", "ganador": autor.nombre})
            self.tiempo_nueva_ronda = config.TIEMPO_NUEVA_RONDA
        return True

    def simular(self, dt: float):
        """Avanza cohetes, reapariciones y el cambio de ronda."""
        for cohete in list(self.cohetes):
            self.mover_cohete(cohete, dt)
        for jugador in self.jugadores.values():
            if jugador.muerto and self.tiempo_nueva_ronda <= 0:
                jugador.tiempo_muerto -= dt
                if jugador.tiempo_muerto <= 0:
                    self.revivir(jugador)
        if self.tiempo_nueva_ronda > 0:
            self.tiempo_nueva_ronda -= dt
            if self.tiempo_nueva_ronda <= 0:
                self.nueva_ronda()

    def revivir(self, jugador: JugadorRed):
        """Devuelve a un jugador a la partida en un lugar al azar."""
        jugador.vida = config.VIDA_MAXIMA
        jugador.escudo = config.ESCUDO_INICIAL
        jugador.muerto = False
        jugador.posicion = self.punto_de_aparicion()
        self.mandar(jugador, {"tipo": "reaparecer",
                              "pos": jugador.posicion})

    def nueva_ronda(self):
        """Pone los marcadores en cero y revive a todos."""
        for jugador in self.jugadores.values():
            jugador.eliminaciones = 0
            self.revivir(jugador)
        self.difundir({"tipo": "ronda"})

    def mover_cohete(self, cohete: CoheteRed, dt: float):
        """Avanza un cohete en pasos cortos y lo hace estallar al chocar."""
        cohete.vida -= dt
        recorrido = config.COHETE_VELOCIDAD * dt
        pasos = max(1, math.ceil(recorrido / 0.5))
        tramo = recorrido / pasos
        for _ in range(pasos):
            for eje in range(3):
                cohete.posicion[eje] += cohete.direccion[eje] * tramo
            if self.cohete_choca(cohete):
                self.estallar(cohete)
                return
        if cohete.vida <= 0:
            self.estallar(cohete)

    def cohete_choca(self, cohete: CoheteRed) -> bool:
        """Revisa si el cohete tocó un bloque o a otro jugador."""
        x, y, z = cohete.posicion
        material = self.mundo.material_en(math.floor(x), math.floor(y),
                                          math.floor(z))
        if material != config.AIRE and material != config.AGUA:
            return True
        for jugador in self.jugadores.values():
            if jugador is not cohete.autor and not jugador.muerto:
                minimo, maximo = jugador.caja()
                dentro = True
                for eje in range(3):
                    valor = cohete.posicion[eje]
                    if valor < minimo[eje] or valor > maximo[eje]:
                        dentro = False
                if dentro:
                    return True
        return False

    def estallar(self, cohete: CoheteRed):
        """Rompe bloques, hace daño por distancia y avisa a todos."""
        self.cohetes.remove(cohete)
        # tuple() convierte la lista de la posición en una tupla
        centro = tuple(cohete.posicion)
        cambios = celdas_de_explosion(self.mundo.material_en, centro,
                                      config.RADIO_EXPLOSION)
        self.mundo.cambiar(cambios)
        lista = []
        for posicion, material in cambios:
            lista.append([posicion[0], posicion[1], posicion[2], material])
        self.difundir({"tipo": "explosion", "id": cohete.id,
                       "centro": list(centro), "cambios": lista})
        for jugador in list(self.jugadores.values()):
            x, y, z = jugador.posicion
            distancia = math.dist((x, y + 0.9, z), centro)
            fuerza = max(0, 1 - distancia / config.RADIO_EXPLOSION)
            if fuerza > 0:
                dano = config.COHETE_DANO * fuerza
                if jugador is cohete.autor:
                    dano *= config.FACTOR_AUTODANO
                self.danar(jugador, dano, cohete.autor)
                self.mandar(jugador, {"tipo": "empuje",
                                      "fuerza": config.EMPUJE_EXPLOSION
                                      * fuerza})

    def enviar_estado(self):
        """Manda a todos dónde está y cómo está cada jugador."""
        lista = []
        for jugador in self.jugadores.values():
            x, y, z = jugador.posicion
            # Se redondea para que el mensaje pese menos
            lista.append({"id": jugador.id, "nombre": jugador.nombre,
                          "pos": [round(x, 2), round(y, 2), round(z, 2)],
                          "rot": round(jugador.rotacion, 1),
                          "vida": round(jugador.vida),
                          "escudo": round(jugador.escudo),
                          "muerto": jugador.muerto,
                          "elim": jugador.eliminaciones})
        self.difundir({"tipo": "estado", "jugadores": lista})

    def mandar(self, jugador: JugadorRed, mensaje: dict):
        """Manda un mensaje a un jugador; si falla, lo da por desconectado."""
        try:
            enviar(jugador.conexion, mensaje)
        except OSError:
            self.entrantes.put((jugador.id, jugador.conexion,
                                {"tipo": "salir"}))

    def difundir(self, mensaje: dict, excepto=None):
        """Manda un mensaje a todos, menos al indicado."""
        for jugador in list(self.jugadores.values()):
            if jugador is not excepto:
                self.mandar(jugador, mensaje)


def leer_numero(posicion: int, por_defecto: int) -> int:
    """Lee un número de los argumentos, o usa el valor por defecto."""
    if len(sys.argv) > posicion:
        try:
            return int(sys.argv[posicion])
        except ValueError:
            print(f"'{sys.argv[posicion]}' no es un número.")
    return por_defecto


def main():
    """Arranca el servidor y lo deja corriendo hasta Ctrl+C."""
    puerto = leer_numero(1, config.PUERTO)
    semilla = leer_numero(2, config.SEMILLA)
    servidor = Servidor(puerto, semilla)
    servidor.iniciar()
    # gethostname() da el nombre de esta computadora y gethostbyname() su
    # IP en la red local, la que deben escribir los demás jugadores
    ip = socket.gethostbyname(socket.gethostname())
    print(f"Servidor de {config.TITULO} en {ip}, puerto {puerto}")
    print(f"Semilla {semilla}. Ctrl+C para cerrar.")
    # Los hilos trabajan solos; el hilo principal solo espera. Ctrl+C en la
    # terminal lanza KeyboardInterrupt, que aquí se usa para cerrar bien.
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        servidor.activo = False
        servidor.escucha.close()
        print("Servidor cerrado.")


if __name__ == "__main__":
    main()
