"""Servidor dedicado de Último Bloque con emparejamiento por salas.

Se ejecuta aparte del juego, en una de las computadoras:

    python servidor.py           (puerto de config.py)
    python servidor.py 5050      (puerto 5050)

Quien se conecta entra a una cola; el servidor lo pasa a una sala con
lugar o abre una nueva. Cada sala juega su propia partida.
"""

import queue
import socket
import sys
import threading
import time
from collections import deque

import config
from participantes import JugadorRed
from red import Lector, enviar
from sala import Sala


class Servidor:
    """Acepta conexiones, empareja jugadores y avanza todas las salas."""

    def __init__(self, puerto: int, relleno_inmediato: bool = False):
        self.relleno_inmediato = relleno_inmediato
        self.jugadores = {}
        self.sala_de = {}
        self.salas = []
        # Cola de emparejamiento: jugadores que aún no tienen sala
        self.cola = deque()
        self.siguiente_id = 1
        self.siguiente_sala = 1
        # Todos los mensajes de todos los clientes llegan a esta cola. Solo
        # el hilo del ciclo la vacía, así las reglas nunca corren en dos
        # hilos a la vez y no hace falta proteger los datos con candados.
        self.entrantes = queue.Queue()
        # Un socket de escucha espera conexiones nuevas. SO_REUSEADDR
        # permite volver a abrir el puerto justo después de cerrar.
        self.escucha = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.escucha.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        # "" significa todas las direcciones de esta computadora. Con el
        # puerto 0, el sistema elige uno libre; getsockname() dice cuál.
        self.escucha.bind(("", puerto))
        self.escucha.listen()
        self.puerto = self.escucha.getsockname()[1]
        self.activo = True

    def nuevo_id(self) -> int:
        """Da un número que nadie más tiene, para jugadores y bots."""
        numero = self.siguiente_id
        self.siguiente_id += 1
        return numero

    def iniciar(self):
        """Arranca los hilos de aceptar conexiones y del ciclo."""
        threading.Thread(target=self.aceptar, daemon=True).start()
        threading.Thread(target=self.ciclo, daemon=True).start()

    def cerrar(self):
        """Detiene el servidor."""
        self.activo = False
        self.escucha.close()

    def aceptar(self):
        """Hilo que espera clientes nuevos y abre un lector para cada uno."""
        while self.activo:
            try:
                conexion, direccion = self.escucha.accept()
            except OSError:
                return
            conexion.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            id_jugador = self.nuevo_id()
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
            inicio = time.monotonic()
            while not self.entrantes.empty():
                id_jugador, conexion, mensaje = self.entrantes.get_nowait()
                self.procesar(id_jugador, conexion, mensaje)
            self.emparejar()
            for sala in list(self.salas):
                sala.actualizar(intervalo)
                self.quitar_desconectados(sala)
                if sala.vacia():
                    self.salas.remove(sala)
                    print(f"Sala {sala.id} cerrada")
            # El servidor no dibuja nada, así que aquí sí se puede dormir
            # con time.sleep() el resto del intervalo
            tardo = time.monotonic() - inicio
            time.sleep(max(0, intervalo - tardo))

    def procesar(self, id_jugador: int, conexion: socket.socket,
                 mensaje: dict):
        """Reparte un mensaje: entrada, listo, salida o juego."""
        tipo = mensaje.get("tipo")
        if tipo == "hola":
            nombre = str(mensaje.get("nombre", "Jugador"))[:16]
            jugador = JugadorRed(id_jugador, nombre, conexion)
            self.jugadores[id_jugador] = jugador
            self.cola.append(jugador)
            try:
                enviar(conexion, {"tipo": "bienvenida", "id": id_jugador})
            except OSError:
                jugador.desconectado = True
            return
        jugador = self.jugadores.get(id_jugador)
        if jugador is None:
            return
        sala = self.sala_de.get(id_jugador)
        if tipo == "salir":
            self.sacar(jugador)
        elif sala is None:
            return
        elif tipo == "listo":
            sala.marcar_listo(jugador, bool(mensaje["valor"]))
        else:
            sala.procesar(jugador, mensaje)

    def emparejar(self):
        """Pasa a cada jugador de la cola a una sala con lugar."""
        while len(self.cola) > 0:
            jugador = self.cola.popleft()
            elegida = None
            for sala in self.salas:
                if elegida is None and sala.tiene_lugar():
                    elegida = sala
            if elegida is None:
                elegida = Sala(self.siguiente_sala, self.nuevo_id,
                               self.relleno_inmediato)
                self.siguiente_sala += 1
                self.salas.append(elegida)
                print(f"Sala {elegida.id} abierta")
            self.sala_de[jugador.id] = elegida
            elegida.agregar(jugador)
            print(f"{jugador.nombre} entró a la sala {elegida.id}")

    def quitar_desconectados(self, sala: Sala):
        """Saca de la sala a quien ya no responde."""
        for jugador in sala.humanos():
            if jugador.desconectado:
                self.sacar(jugador)

    def sacar(self, jugador: JugadorRed):
        """Saca a un jugador de su sala y del servidor."""
        sala = self.sala_de.pop(jugador.id, None)
        if sala is not None:
            sala.quitar(jugador)
        self.jugadores.pop(jugador.id, None)
        if jugador in self.cola:
            self.cola.remove(jugador)
        try:
            jugador.conexion.close()
        except OSError:
            jugador.desconectado = True
        print(f"{jugador.nombre} salió")


def main():
    """Arranca el servidor y lo deja corriendo hasta Ctrl+C."""
    puerto = config.PUERTO
    if len(sys.argv) > 1:
        try:
            puerto = int(sys.argv[1])
        except ValueError:
            print(f"'{sys.argv[1]}' no es un número; uso el puerto {puerto}.")
    servidor = Servidor(puerto)
    servidor.iniciar()
    # gethostname() da el nombre de esta computadora y gethostbyname() su
    # IP en la red local, la que deben escribir los demás jugadores
    ip = socket.gethostbyname(socket.gethostname())
    print(f"Servidor de {config.TITULO} en {ip}, puerto {servidor.puerto}")
    print("Ctrl+C para cerrar.")
    # Los hilos trabajan solos; el hilo principal solo espera. Ctrl+C en la
    # terminal lanza KeyboardInterrupt, que aquí se usa para cerrar bien.
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        servidor.cerrar()
        print("Servidor cerrado.")


if __name__ == "__main__":
    main()
