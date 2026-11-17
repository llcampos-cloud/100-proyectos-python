"""Red: mensajes JSON por TCP entre el cliente y el servidor."""

# json convierte diccionarios y listas de Python en texto y de regreso.
# Así cualquier programa, en cualquier lenguaje, puede leer los mensajes.
import json
import queue

# socket es la conexión de red. Un socket TCP es como una llamada
# telefónica: se conecta una vez y los datos llegan completos y en orden.
import socket
import threading


def enviar(conexion: socket.socket, mensaje: dict):
    """Manda un mensaje: el diccionario en JSON y un salto de línea."""
    # json.dumps() convierte el diccionario en texto, y encode() en bytes,
    # que es lo único que viaja por la red. El salto de línea marca dónde
    # termina cada mensaje, porque TCP entrega un flujo continuo de bytes.
    texto = json.dumps(mensaje) + "\n"
    conexion.sendall(texto.encode("utf-8"))


class Lector:
    """Junta los bytes que llegan y los separa en mensajes completos."""

    def __init__(self, conexion: socket.socket):
        self.conexion = conexion
        self.pendiente = ""

    def leer(self) -> list:
        """Espera datos y devuelve los mensajes completos que llegaron.

        Devuelve una lista vacía si la conexión se cerró.
        """
        # recv() espera hasta que lleguen bytes; puede traer medio mensaje
        # o varios a la vez, por eso se guarda lo que sobra para después
        datos = self.conexion.recv(65536)
        if len(datos) == 0:
            raise ConnectionError("La otra parte cerró la conexión.")
        self.pendiente += datos.decode("utf-8")
        mensajes = []
        while "\n" in self.pendiente:
            # partition() corta el texto en la primera aparición del
            # separador: lo de antes, el separador y lo de después
            linea, _, self.pendiente = self.pendiente.partition("\n")
            if linea.strip() != "":
                # json.loads() hace lo contrario de dumps(): texto a dict
                mensajes.append(json.loads(linea))
        return mensajes


class Cliente:
    """Conexión con el servidor; un hilo recibe y deja todo en una cola."""

    def __init__(self):
        self.conexion = None
        self.entrantes = queue.Queue()
        self.conectado = False

    def conectar(self, ip: str, puerto: int, nombre: str):
        """Se conecta al servidor y se presenta. Lanza OSError si falla."""
        self.conexion = socket.create_connection((ip, puerto), timeout=3)
        # Sin límite de espera para leer: el hilo espera lo que haga falta
        self.conexion.settimeout(None)
        # TCP_NODELAY manda cada mensaje al momento en lugar de juntar
        # varios pequeños, lo que en un juego reduce el retraso
        self.conexion.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.conectado = True
        hilo = threading.Thread(target=self.recibir, daemon=True)
        hilo.start()
        self.enviar({"tipo": "hola", "nombre": nombre})

    def recibir(self):
        """Hilo que lee del servidor sin detener el juego."""
        lector = Lector(self.conexion)
        try:
            while self.conectado:
                for mensaje in lector.leer():
                    self.entrantes.put(mensaje)
        except (OSError, ConnectionError, ValueError):
            self.entrantes.put({"tipo": "desconectado"})
        self.conectado = False

    def enviar(self, mensaje: dict):
        """Manda un mensaje si la conexión sigue abierta."""
        if not self.conectado:
            return
        try:
            enviar(self.conexion, mensaje)
        except OSError:
            self.conectado = False
            self.entrantes.put({"tipo": "desconectado"})

    def mensajes(self) -> list:
        """Saca de la cola todos los mensajes que ya llegaron."""
        lista = []
        while not self.entrantes.empty():
            lista.append(self.entrantes.get_nowait())
        return lista

    def cerrar(self):
        """Cierra la conexión."""
        self.conectado = False
        if self.conexion is not None:
            try:
                self.conexion.close()
            except OSError:
                # Si ya estaba cerrada, no hay nada más que hacer
                self.conexion = None
