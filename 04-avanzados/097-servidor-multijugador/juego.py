"""El juego como máquina de estados: carga, menús, partida, pausa y fin."""

from enum import Enum

from ursina import (DirectionalLight, Entity, Sky, Vec3, application,
                    destroy, mouse, scene, time)

import config
from ajustes import Ajustes
from armas import Contexto
from equipo import Equipo
from ia import PlanificadorRutas, crear_bots
from interfaz import ContadorFPS, Hud, InfoMundo
from jugador import Jugador
from menus import (Lobby, MenuAjustes, MenuConectar, MenuPausa,
                   MenuPrincipal, PantallaCarga, PantallaFin)
from mundo import Mundo
from partida_red import PartidaRed
from red import Cliente


class EstadoJuego(Enum):
    """Pantallas por las que pasa el juego."""

    CARGA = "carga"
    MENU = "menu"
    CONECTAR = "conectar"
    AJUSTES = "ajustes"
    LOBBY = "lobby"
    PARTIDA = "partida"
    PAUSA = "pausa"
    FIN = "fin"


def buscar_punto_de_inicio(mundo: Mundo) -> Vec3:
    """Busca cerca del centro una columna de tierra firme, no de agua."""
    for distancia in range(0, 400, 8):
        for x, z in [(distancia, 0), (0, distancia), (-distancia, 0),
                     (0, -distancia)]:
            altura = mundo.altura_superficie(x, z)
            if altura > config.NIVEL_AGUA:
                return Vec3(x + 0.5, altura, z + 0.5)
    return Vec3(0.5, config.ALTURA_MUNDO, 0.5)


class Juego(Entity):
    """Reúne todas las partes y decide qué está activo en cada estado."""

    def __init__(self, semilla: int):
        # El juego atiende Esc también en pausa, por eso ignore_paused
        super().__init__(ignore_paused=True)
        self.mundo = Mundo(semilla)
        self.inicio = buscar_punto_de_inicio(self.mundo)
        self.jugador = Jugador(self.mundo, self.inicio)
        self.crear_ambiente()
        # Los bots cuelgan de un contenedor; así el raycast del rifle
        # revisa solo a ellos y no todas las entidades de la escena
        self.contenedor = Entity(ignore=True)
        self.planificador = PlanificadorRutas(self.mundo)
        self.bots = []
        self.hud = Hud(self.jugador)
        self.contexto = Contexto(self.mundo, self.jugador, self.bots,
                                 self.contenedor, self.hud)
        self.equipo = Equipo(self.contexto)
        self.hud.equipo = self.equipo
        ContadorFPS()
        self.info = InfoMundo(semilla)
        self.tiempo_sombras = 0.0
        self.tiempo_partida = 0.0
        # Partida en red activa, o None cuando se juega solo
        self.red = None

        self.ajustes = Ajustes()
        self.aplicar_ajustes()
        self.pantallas = {
            EstadoJuego.CARGA: PantallaCarga(),
            EstadoJuego.MENU: MenuPrincipal(self),
            EstadoJuego.CONECTAR: MenuConectar(self),
            EstadoJuego.AJUSTES: MenuAjustes(self, self.ajustes),
            EstadoJuego.LOBBY: Lobby(self),
            EstadoJuego.PAUSA: MenuPausa(self),
            EstadoJuego.FIN: PantallaFin(self),
        }
        # Al terminar los ajustes se vuelve a donde se estaba antes
        self.volver_de_ajustes = EstadoJuego.MENU
        self.estado = EstadoJuego.CARGA
        self.chunks_pedidos = self.mundo.precargar(self.inicio.x,
                                                   self.inicio.z)
        self.chunks_listos = 0
        self.ir_a(EstadoJuego.CARGA)

    def crear_ambiente(self):
        """Crea el cielo, el sol con sombras y la niebla."""
        Sky(color=config.COLOR_NIEBLA)
        self.sol = DirectionalLight(
            shadows=config.SOMBRAS,
            shadow_map_resolution=(config.RESOLUCION_SOMBRAS,
                                   config.RESOLUCION_SOMBRAS))
        self.sol.look_at(config.DIRECCION_SOL)
        self.sol.color = config.COLOR_SOL
        # El mapa de sombras solo cubre una zona alrededor del jugador,
        # que se mueve con él, para que las sombras se vean nítidas
        tamano = config.TAMANO_ZONA_SOMBRAS
        self.zona_sombras = Entity(model="cube", visible=False,
                                   scale=(tamano, config.ALTURA_MUNDO, tamano),
                                   ignore=True)
        scene.fog_color = config.COLOR_NIEBLA

    def aplicar_ajustes(self):
        """Aplica los ajustes actuales al jugador, la cámara y el mundo."""
        self.ajustes.aplicar(self.jugador, self.mundo)

    def ir_a(self, estado: EstadoJuego):
        """Cambia de estado: muestra su pantalla y activa lo que toca."""
        self.estado = estado
        for clave, pantalla in self.pantallas.items():
            pantalla.enabled = clave == estado
        jugando = estado == EstadoJuego.PARTIDA
        en_pausa = (estado == EstadoJuego.PAUSA
                    or (estado == EstadoJuego.AJUSTES
                        and self.volver_de_ajustes == EstadoJuego.PAUSA))
        # Solo en la partida el mouse queda atrapado para mirar
        mouse.locked = jugando
        self.jugador.activo = jugando
        self.jugador.mira.enabled = jugando
        if estado in [EstadoJuego.MENU, EstadoJuego.LOBBY]:
            # Detrás de los menús, la cámara mira el paisaje desde lo alto
            self.jugador.position = self.inicio + Vec3(0, 12, 0)
        self.equipo.activar(jugando)
        self.hud.enabled = jugando or en_pausa
        self.info.enabled = jugando
        # application.pause() detiene el update() de todas las entidades
        # que no tengan ignore_paused, como los bots y los cohetes. En red
        # no se pausa: la partida sigue para los demás jugadores.
        if en_pausa and self.red is None:
            application.pause()
        else:
            application.resume()

    def update(self):
        """Avanza el estado actual."""
        posicion = self.jugador.position
        self.mundo.actualizar(posicion.x, posicion.z, time.dt)
        self.actualizar_sombras(posicion)
        if self.red is not None:
            self.red.actualizar(time.dt)
        if self.estado == EstadoJuego.CARGA:
            self.avanzar_carga()
        elif self.estado == EstadoJuego.PARTIDA:
            if self.red is None:
                self.revisar_fin()
        elif self.estado != EstadoJuego.PAUSA:
            # En los menús, la cámara gira despacio sobre el paisaje
            self.jugador.rotation_y += 4 * time.dt
            self.jugador.pivote.rotation_x = 12
        self.info.mostrar(posicion, self.mundo.chunk_jugador,
                          self.mundo.cantidad_cargados())

    def actualizar_sombras(self, posicion: Vec3):
        """Mueve la zona de sombras con el jugador cada cierto tiempo."""
        self.tiempo_sombras -= time.dt
        if config.SOMBRAS and self.tiempo_sombras <= 0:
            self.tiempo_sombras = config.INTERVALO_SOMBRAS
            self.zona_sombras.position = Vec3(posicion.x,
                                              config.ALTURA_MUNDO / 2,
                                              posicion.z)
            self.sol.update_bounds(self.zona_sombras)

    def avanzar_carga(self):
        """Cuenta los chunks que terminó el hilo y llena la barra."""
        # El hilo de trabajo deja un aviso en mundo.progreso por cada
        # chunk terminado; aquí se vacían los que haya y se cuentan
        while not self.mundo.progreso.empty():
            # Solo cuentan los chunks del mundo actual, no los que el hilo
            # terminó de una semilla anterior
            if self.mundo.progreso.get_nowait() == self.mundo.generacion:
                self.chunks_listos += 1
        fraccion = self.chunks_listos / max(1, self.chunks_pedidos)
        self.pantallas[EstadoJuego.CARGA].avance(fraccion)
        termino = self.chunks_listos >= self.chunks_pedidos
        listo = self.mundo.chunk_cargado(self.inicio.x, self.inicio.z)
        if termino and listo and self.red is not None:
            self.empezar_partida_red()
        elif termino and listo:
            self.ir_a(EstadoJuego.MENU)

    def revisar_fin(self):
        """Termina la partida si el jugador cayó o no quedan bots."""
        self.tiempo_partida += time.dt
        quedan = 0
        for bot in self.bots:
            if bot.vida > 0:
                quedan += 1
        if self.jugador.muerto:
            self.terminar(False)
        elif quedan == 0:
            self.terminar(True)

    def terminar(self, victoria: bool):
        """Muestra la pantalla de fin con el resultado."""
        self.ir_a(EstadoJuego.FIN)
        self.pantallas[EstadoJuego.FIN].mostrar(
            victoria, self.hud.derribos, round(self.tiempo_partida))

    def empezar_partida(self):
        """Prepara jugador, armas y bots nuevos, y empieza a jugar."""
        for bot in self.bots:
            destroy(bot)
        # clear() vacía la lista sin crear otra y extend() le agrega los
        # elementos de otra lista. Así el contexto de las armas, que guarda
        # esta misma lista, ve los bots nuevos.
        self.bots.clear()
        self.planificador.pendientes.clear()
        self.bots.extend(crear_bots(self.contenedor, self.inicio, self.mundo,
                                    self.jugador, self.planificador))
        self.jugador.reiniciar(self.inicio)
        self.equipo.reiniciar()
        self.hud.reiniciar()
        self.tiempo_partida = 0.0
        self.ir_a(EstadoJuego.PARTIDA)

    def abrir_menu(self):
        """Vuelve al menú principal; si había conexión, la cierra."""
        self.salir_de_red()
        self.ir_a(EstadoJuego.MENU)

    def en_partida(self) -> bool:
        """Devuelve True si se está jugando o en la pausa de la partida."""
        return self.estado in [EstadoJuego.PARTIDA, EstadoJuego.PAUSA]

    def abrir_conectar(self):
        """Muestra la pantalla para unirse a un servidor."""
        self.ir_a(EstadoJuego.CONECTAR)

    def conectar(self):
        """Intenta conectarse con los datos escritos en la pantalla."""
        pantalla = self.pantallas[EstadoJuego.CONECTAR]
        self.salir_de_red()
        cliente = Cliente()
        try:
            cliente.conectar(pantalla.ip.text.strip(),
                             int(pantalla.puerto.text), pantalla.nombre.text)
        except (OSError, ValueError) as error:
            pantalla.mensaje.text = f"No se pudo conectar: {error}"
            return
        pantalla.mensaje.text = "Conectado. Esperando al servidor..."
        self.red = PartidaRed(self, cliente)

    def preparar_mundo_red(self, semilla: int, posicion: list,
                           cambios: list):
        """Genera el mundo del servidor y pasa a la pantalla de carga."""
        self.mundo.cambiar_semilla(semilla)
        self.info.semilla = semilla
        self.mundo.cambiar_bloques(cambios)
        self.inicio = Vec3(posicion[0], posicion[1], posicion[2])
        self.jugador.position = self.inicio
        self.chunks_pedidos = self.mundo.precargar(self.inicio.x,
                                                   self.inicio.z)
        self.chunks_listos = 0
        self.ir_a(EstadoJuego.CARGA)

    def empezar_partida_red(self):
        """Empieza a jugar en red, sin bots, con la conexión en todo."""
        for bot in self.bots:
            destroy(bot)
        self.bots.clear()
        cliente = self.red.cliente
        self.jugador.red = cliente
        self.contexto.red = cliente
        self.equipo.constructor.red = cliente
        self.jugador.reiniciar(self.inicio)
        self.equipo.reiniciar()
        self.hud.reiniciar()
        self.ir_a(EstadoJuego.PARTIDA)

    def fin_de_ronda(self, ganador: str):
        """Alguien llegó a la meta: se muestra quién ganó la ronda."""
        self.ir_a(EstadoJuego.FIN)
        self.pantallas[EstadoJuego.FIN].mostrar_ronda(ganador)

    def nueva_ronda(self):
        """El servidor empezó otra ronda: se vuelve a jugar."""
        self.equipo.reiniciar()
        self.hud.reiniciar()
        if self.estado == EstadoJuego.FIN:
            self.ir_a(EstadoJuego.PARTIDA)

    def conexion_perdida(self):
        """El servidor se cerró o se cortó la red."""
        self.salir_de_red()
        self.ir_a(EstadoJuego.CONECTAR)
        pantalla = self.pantallas[EstadoJuego.CONECTAR]
        pantalla.mensaje.text = "Se perdió la conexión con el servidor."

    def salir_de_red(self):
        """Cierra la conexión y deja todo listo para jugar solo."""
        if self.red is None:
            return
        self.red.cerrar()
        self.red = None
        self.jugador.red = None
        self.contexto.red = None
        self.equipo.constructor.red = None

    def abrir_lobby(self):
        """Pasa al lobby antes de la partida."""
        self.ir_a(EstadoJuego.LOBBY)

    def abrir_ajustes(self):
        """Abre los ajustes recordando desde dónde se llegó."""
        self.volver_de_ajustes = self.estado
        self.ir_a(EstadoJuego.AJUSTES)

    def cerrar_ajustes(self):
        """Regresa a la pantalla anterior a los ajustes."""
        self.ir_a(self.volver_de_ajustes)
        self.volver_de_ajustes = EstadoJuego.MENU

    def continuar(self):
        """Sale de la pausa."""
        self.ir_a(EstadoJuego.PARTIDA)

    def salir(self):
        """Cierra el programa."""
        application.quit()

    def input(self, key):
        """Esc pausa, continúa o regresa según el estado."""
        if key != "escape":
            return
        if self.estado == EstadoJuego.PARTIDA:
            self.ir_a(EstadoJuego.PAUSA)
        elif self.estado == EstadoJuego.PAUSA:
            self.continuar()
        elif self.estado == EstadoJuego.AJUSTES:
            self.cerrar_ajustes()
        elif self.estado in [EstadoJuego.LOBBY, EstadoJuego.CONECTAR]:
            self.abrir_menu()
