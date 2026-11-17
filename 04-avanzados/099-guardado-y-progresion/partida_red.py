"""Lado del cliente de una partida en red: aplica lo que manda el servidor."""

from ursina import Vec3, destroy

import config
from armas import Explosion, Trazo
from red import Cliente
from remotos import CofreVisual, CoheteVisual, Remotos, ZonaVisual


def a_cambios(lista: list) -> list:
    """Convierte [x, y, z, material] en ((x, y, z), material)."""
    cambios = []
    for x, y, z, material in lista:
        cambios.append(((x, y, z), material))
    return cambios


class PartidaRed:
    """Conexión activa: reparte cada mensaje del servidor a quien toca."""

    def __init__(self, juego, cliente: Cliente):
        self.juego = juego
        self.cliente = cliente
        self.remotos = Remotos()
        self.cohetes = {}
        self.cofres = {}
        self.zona = None
        self.zona_visual = ZonaVisual()
        self.vivos = 0
        self.total = 0
        self.mi_id = 0
        self.tiempo_envio = 0.0

    def actualizar(self, dt: float):
        """Procesa los mensajes que llegaron y manda la posición."""
        # Los mensajes los recibe otro hilo, pero se aplican aquí, en el
        # hilo principal, porque cambian la escena de Panda3D
        for mensaje in self.cliente.mensajes():
            self.procesar(mensaje)
        jugador = self.juego.jugador
        self.tiempo_envio -= dt
        if self.juego.en_partida():
            self.mostrar_ayudas()
        if self.tiempo_envio <= 0 and self.juego.en_partida():
            self.tiempo_envio = 1 / config.TICKS_POR_SEGUNDO
            self.cliente.enviar({"tipo": "estado",
                                 "pos": [jugador.x, jugador.y, jugador.z],
                                 "rot": jugador.rotation_y})

    def procesar(self, mensaje: dict):
        """Aplica un mensaje del servidor según su tipo."""
        tipo = mensaje["tipo"]
        juego = self.juego
        if tipo == "bienvenida":
            self.mi_id = mensaje["id"]
            juego.abrir_lobby()
        elif tipo == "sala":
            juego.actualizar_lobby(mensaje)
        elif tipo == "inicio":
            self.limpiar_partida()
            for cofre in mensaje["cofres"]:
                self.cofres[cofre["id"]] = CofreVisual(cofre["pos"])
            self.total = mensaje["total"]
            juego.preparar_mundo_red(mensaje["semilla"], mensaje["pos"],
                                     a_cambios(mensaje["cambios"]))
        elif tipo == "estado":
            self.aplicar_estado(mensaje)
        elif tipo == "bloques":
            juego.mundo.cambiar_bloques(a_cambios(mensaje["cambios"]))
        elif tipo == "cohete":
            self.cohetes[mensaje["id"]] = CoheteVisual(mensaje["origen"],
                                                       mensaje["direccion"])
        elif tipo == "explosion":
            self.explosion(mensaje)
        elif tipo == "impacto":
            juego.hud.marcar_impacto(mensaje["derribado"])
        elif tipo == "empuje":
            juego.jugador.empujar(mensaje["fuerza"])
        elif tipo == "cofre_abierto":
            cofre = self.cofres.pop(mensaje["id"], None)
            if cofre is not None:
                destroy(cofre)
        elif tipo == "botin":
            juego.equipo.recibir_botin(mensaje["arma"], mensaje["balas"])
        elif tipo == "eliminado":
            juego.eliminado(mensaje["puesto"], mensaje["total"],
                            mensaje["autor"])
        elif tipo == "aviso":
            juego.hud.avisar(mensaje["texto"])
        elif tipo == "tiro_bot":
            self.tiro_bot(mensaje)
        elif tipo == "fin":
            juego.fin_de_partida(mensaje["ganador"],
                                 mensaje["ganador_id"] == self.mi_id)
        elif tipo == "volver_lobby":
            self.limpiar_partida()
            juego.volver_al_lobby()
        elif tipo == "desconectado":
            juego.conexion_perdida()

    def aplicar_estado(self, mensaje: dict):
        """Mueve a los demás y copia la salud propia que dice el servidor."""
        jugadores = mensaje["jugadores"]
        self.zona = mensaje["zona"]
        self.vivos = mensaje["vivos"]
        self.zona_visual.mostrar(self.zona)
        self.remotos.actualizar(jugadores, self.mi_id)
        jugador = self.juego.jugador
        for datos in jugadores:
            if datos["id"] == self.mi_id:
                # La vida no la decide el cliente: se copia la del servidor
                jugador.vida = datos["vida"]
                jugador.escudo = datos["escudo"]
                jugador.muerto = datos["muerto"]
                self.juego.hud.derribos = datos["elim"]

    def tiro_bot(self, mensaje: dict):
        """Dibuja el disparo de un bot; si falló, la bala se desvía."""
        x, y, z = mensaje["origen"]
        inicio = Vec3(x, y, z)
        x, y, z = mensaje["destino"]
        fin = Vec3(x, y, z)
        if not mensaje["acierta"]:
            fin += Vec3(0.8, 0.5, -0.8)
        Trazo(inicio, fin)

    def cofre_cercano(self):
        """El id del cofre más cercano al alcance, o None si no hay."""
        jugador = self.juego.jugador.position
        elegido = None
        menor = config.DISTANCIA_ABRIR
        for id_cofre, cofre in self.cofres.items():
            distancia = (cofre.position - jugador).length()
            if distancia < menor:
                elegido = id_cofre
                menor = distancia
        return elegido

    def abrir_cofre(self):
        """Pide al servidor abrir el cofre cercano."""
        id_cofre = self.cofre_cercano()
        if id_cofre is not None:
            self.cliente.enviar({"tipo": "abrir", "id": id_cofre})

    def mostrar_ayudas(self):
        """Pista de cofre cercano, estado de la zona y vivos."""
        hud = self.juego.hud
        if self.cofre_cercano() is not None:
            hud.mostrar_pista("F para abrir el cofre")
        else:
            hud.mostrar_pista("")
        if self.zona is None:
            return
        jugador = self.juego.jugador.position
        centro = self.zona["c"]
        distancia = ((jugador.x - centro[0]) ** 2
                     + (jugador.z - centro[1]) ** 2) ** 0.5
        if distancia > self.zona["r"]:
            hud.mostrar_zona("¡Estás fuera de la zona!", True)
        elif self.zona["cerrando"]:
            hud.mostrar_zona("La zona se está cerrando", False)
        else:
            hud.mostrar_zona(f"La zona se cierra en {self.zona['t']} s",
                             False)
        hud.mostrar_vivos(self.vivos)

    def limpiar_partida(self):
        """Quita cofres y avatares de la partida anterior."""
        for cofre in self.cofres.values():
            destroy(cofre)
        self.cofres = {}
        self.remotos.limpiar()
        self.zona = None
        self.zona_visual.visible = False

    def explosion(self, mensaje: dict):
        """Quita el cohete visual, dibuja la explosión y rompe bloques."""
        cohete = self.cohetes.pop(mensaje["id"], None)
        if cohete is not None:
            destroy(cohete)
        x, y, z = mensaje["centro"]
        Explosion(Vec3(x, y, z))
        self.juego.mundo.cambiar_bloques(a_cambios(mensaje["cambios"]))

    def cerrar(self):
        """Cierra la conexión y quita lo que venía de la red."""
        self.cliente.cerrar()
        self.limpiar_partida()
        destroy(self.zona_visual)
        for cohete in self.cohetes.values():
            destroy(cohete)
        self.cohetes = {}

