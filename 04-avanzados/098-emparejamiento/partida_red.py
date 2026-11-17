"""Lado del cliente de una partida en red: aplica lo que manda el servidor."""

from ursina import Vec3, destroy

import config
from armas import Explosion, Trazo
from red import Cliente
from remotos import CoheteVisual, Remotos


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
        self.mi_id = 0
        self.tiempo_envio = 0.0

    def actualizar(self, dt: float):
        """Procesa los mensajes que llegaron y manda la posición."""
        # Los mensajes los recibe otro hilo, pero se aplican aquí, en el
        # hilo principal, porque cambian la escena de Panda3D
        for mensaje in self.cliente.mensajes():
            self.procesar(mensaje)
        jugador = self.juego.jugador
        if jugador.muerto:
            jugador.tiempo_muerto = max(0, jugador.tiempo_muerto - dt)
        self.tiempo_envio -= dt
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
            juego.preparar_mundo_red(mensaje["semilla"], mensaje["pos"],
                                     a_cambios(mensaje["cambios"]))
        elif tipo == "estado":
            self.aplicar_estado(mensaje["jugadores"])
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
        elif tipo == "reaparecer":
            x, y, z = mensaje["pos"]
            juego.jugador.position = Vec3(x, y + 1, z)
            juego.jugador.velocidad_y = 0
            juego.jugador.muerto = False
        elif tipo == "aviso":
            juego.hud.avisar(mensaje["texto"])
        elif tipo == "tiro_bot":
            self.tiro_bot(mensaje)
        elif tipo == "fin":
            juego.fin_de_partida(mensaje["ganador"])
        elif tipo == "volver_lobby":
            juego.volver_al_lobby()
        elif tipo == "desconectado":
            juego.conexion_perdida()

    def aplicar_estado(self, jugadores: list):
        """Mueve a los demás y copia la salud propia que dice el servidor."""
        self.remotos.actualizar(jugadores, self.mi_id)
        jugador = self.juego.jugador
        for datos in jugadores:
            if datos["id"] == self.mi_id:
                # La vida no la decide el cliente: se copia la del servidor
                jugador.vida = datos["vida"]
                jugador.escudo = datos["escudo"]
                if datos["muerto"] and not jugador.muerto:
                    jugador.tiempo_muerto = config.TIEMPO_REAPARICION
                    jugador.tiempo_dano = 0.3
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
        self.remotos.limpiar()
        for cohete in self.cohetes.values():
            destroy(cohete)
        self.cohetes = {}

