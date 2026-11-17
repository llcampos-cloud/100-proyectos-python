"""El juego completo: carga, menú, sala, partida, fin y estadísticas."""

from enum import Enum

from ursina import (DirectionalLight, Entity, Sky, Vec3, application, camera,
                    mouse, scene, time)

import config
from ajustes import cargar_ajustes
from armas import Contexto
from equipo import Equipo
from interfaz import ContadorFPS, Hud, InfoMundo
from jugador import Jugador
from menus import (LobbySala, MenuAjustes, MenuConectar, MenuPausa,
                   MenuPrincipal, PantallaCarga, PantallaEstadisticas,
                   PantallaFin)
from minimapa import Minimapa
from mundo import Mundo
from partida_red import PartidaRed
from perfil import cargar_perfil
from red import Cliente
from servidor import Servidor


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
    ESTADISTICAS = "estadisticas"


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
        super().__init__(ignore_paused=True)
        # Este mundo es el fondo de los menús; al empezar una partida se
        # regenera con la semilla que manda el servidor
        self.mundo = Mundo(semilla)
        self.inicio = buscar_punto_de_inicio(self.mundo)
        self.jugador = Jugador(self.mundo, self.inicio)
        self.crear_ambiente()
        self.hud = Hud(self.jugador)
        self.contexto = Contexto(self.mundo, self.jugador, self.hud)
        self.equipo = Equipo(self.contexto)
        self.hud.equipo = self.equipo
        ContadorFPS()
        self.info = InfoMundo(semilla)
        self.minimapa = Minimapa()
        self.tiempo_sombras = 0.0
        # Conexión activa con un servidor, y el servidor propio cuando se
        # juega solo
        self.red = None
        self.servidor_local = None
        self.listo = False
        # El perfil y los ajustes se leen de la carpeta del usuario
        self.perfil = cargar_perfil()
        self.partida_registrada = False
        self.ultimo_resultado = None
        self.ultima_experiencia = 0

        self.ajustes = cargar_ajustes()
        self.aplicar_ajustes()
        self.pantallas = {
            EstadoJuego.CARGA: PantallaCarga(),
            EstadoJuego.MENU: MenuPrincipal(self),
            EstadoJuego.CONECTAR: MenuConectar(self),
            EstadoJuego.AJUSTES: MenuAjustes(self, self.ajustes),
            EstadoJuego.LOBBY: LobbySala(self),
            EstadoJuego.PAUSA: MenuPausa(self),
            EstadoJuego.FIN: PantallaFin(self),
            EstadoJuego.ESTADISTICAS: PantallaEstadisticas(self),
        }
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
        scene.set_shader_input("fog_color", config.COLOR_NIEBLA)

    def aplicar_ajustes(self):
        """Aplica los ajustes actuales al jugador, la cámara y el mundo."""
        self.ajustes.aplicar(self.jugador, self.mundo)

    def ir_a(self, estado: EstadoJuego):
        """Cambia de estado: muestra su pantalla y activa lo que toca."""
        self.estado = estado
        for clave, pantalla in self.pantallas.items():
            pantalla.enabled = clave == estado
        jugando = estado == EstadoJuego.PARTIDA
        # Solo en la partida el mouse queda atrapado para mirar
        mouse.locked = jugando
        self.jugador.activo = jugando
        self.jugador.mira.enabled = jugando
        if estado in [EstadoJuego.MENU, EstadoJuego.LOBBY]:
            # Detrás de los menús, la cámara mira el paisaje desde lo alto
            self.jugador.position = self.inicio + Vec3(0, 12, 0)
        self.equipo.activar(jugando)
        self.hud.enabled = jugando or estado == EstadoJuego.PAUSA
        self.info.enabled = jugando
        self.minimapa.enabled = jugando
        if estado == EstadoJuego.MENU:
            self.pantallas[EstadoJuego.MENU].mostrar_perfil(self.perfil)

    def update(self):
        """Avanza el estado actual."""
        # Una sola vez por cuadro, para todos los chunks a la vez
        scene.set_shader_input("camera_world_position",
                               camera.world_position)
        posicion = self.jugador.position
        self.mundo.actualizar(posicion.x, posicion.z, time.dt)
        self.actualizar_sombras(posicion)
        if self.red is not None:
            self.red.actualizar(time.dt)
        if self.estado == EstadoJuego.PARTIDA:
            posiciones = []
            for cofre in self.red.cofres.values():
                posiciones.append(cofre.position)
            self.minimapa.actualizar(self.mundo, posicion, self.red.zona,
                                     posiciones)
        if self.estado == EstadoJuego.CARGA:
            self.avanzar_carga()
        elif self.estado not in [EstadoJuego.PARTIDA, EstadoJuego.PAUSA]:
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
            self.empezar_partida()
        elif termino and listo:
            self.ir_a(EstadoJuego.MENU)

    # Conexión y sala

    def jugar_solo(self):
        """Levanta un servidor dentro del juego y se conecta a él."""
        # Jugar solo es lo mismo que jugar en red, pero con el servidor en
        # esta misma computadora y la sala llena de bots. Así hay una sola
        # forma de jugar y todo funciona igual en los dos modos.
        self.salir_de_red()
        self.servidor_local = Servidor(0, relleno_inmediato=True)
        self.servidor_local.iniciar()
        self.conectar_a("127.0.0.1", self.servidor_local.puerto,
                        self.perfil.nombre)

    def abrir_conectar(self):
        """Muestra la pantalla para unirse a un servidor."""
        self.pantallas[EstadoJuego.CONECTAR].nombre.text = self.perfil.nombre
        self.ir_a(EstadoJuego.CONECTAR)

    def conectar(self):
        """Se conecta con los datos escritos en la pantalla."""
        pantalla = self.pantallas[EstadoJuego.CONECTAR]
        self.salir_de_red()
        try:
            puerto = int(pantalla.puerto.text)
        except ValueError:
            pantalla.mensaje.text = "El puerto debe ser un número."
            return
        # El nombre escrito queda guardado en el perfil para la próxima vez
        self.perfil.nombre = pantalla.nombre.text.strip()[:16]
        self.perfil.guardar()
        self.conectar_a(pantalla.ip.text.strip(), puerto, self.perfil.nombre)

    def conectar_a(self, ip: str, puerto: int, nombre: str):
        """Abre la conexión; si falla, lo dice en la pantalla Conectar."""
        cliente = Cliente()
        try:
            cliente.conectar(ip, puerto, nombre)
        except OSError as error:
            self.ir_a(EstadoJuego.CONECTAR)
            mensaje = f"No se pudo conectar: {error}"
            self.pantallas[EstadoJuego.CONECTAR].mensaje.text = mensaje
            return
        self.red = PartidaRed(self, cliente)

    def abrir_lobby(self):
        """El servidor nos dio lugar en una sala: se muestra el lobby."""
        self.listo = False
        self.ir_a(EstadoJuego.LOBBY)

    def actualizar_lobby(self, datos: dict):
        """Muestra quién está en la sala y cómo va la cuenta."""
        self.pantallas[EstadoJuego.LOBBY].mostrar(datos, self.listo)

    def alternar_listo(self):
        """Cambia entre listo y no listo y se lo dice al servidor."""
        if self.red is None:
            return
        self.listo = not self.listo
        self.red.cliente.enviar({"tipo": "listo", "valor": self.listo})

    def preparar_mundo_red(self, semilla: int, posicion: list,
                           cambios: list):
        """Genera el mundo de la partida y pasa a la pantalla de carga."""
        self.mundo.cambiar_semilla(semilla)
        self.info.semilla = semilla
        self.mundo.cambiar_bloques(cambios)
        self.inicio = Vec3(posicion[0], posicion[1], posicion[2])
        self.jugador.position = self.inicio
        self.chunks_pedidos = self.mundo.precargar(self.inicio.x,
                                                   self.inicio.z)
        self.chunks_listos = 0
        self.ir_a(EstadoJuego.CARGA)

    def empezar_partida(self):
        """Empieza a jugar con la conexión en todo."""
        cliente = self.red.cliente
        self.jugador.red = cliente
        self.contexto.red = cliente
        self.equipo.constructor.red = cliente
        self.jugador.reiniciar(self.inicio)
        # El servidor nos puso en el aire: se baja planeando
        self.jugador.planeando = True
        self.equipo.reiniciar()
        self.hud.reiniciar()
        self.partida_registrada = False
        self.ir_a(EstadoJuego.PARTIDA)

    def mostrar_resultado(self, resultado: dict):
        """Tu partida terminó: se guarda en el perfil y se muestra."""
        # Se registra una sola vez, aunque el mensaje llegara repetido
        experiencia = 0
        if not self.partida_registrada:
            self.partida_registrada = True
            experiencia = self.perfil.registrar_partida(resultado)
        self.ultimo_resultado = resultado
        self.ultima_experiencia = experiencia
        self.ir_a(EstadoJuego.FIN)
        self.pantallas[EstadoJuego.FIN].mostrar(resultado, experiencia,
                                                self.perfil)

    def fin_de_partida(self, ganador: str):
        """Quedó uno en pie; quien ya terminó ve quién ganó."""
        if self.estado == EstadoJuego.FIN:
            self.pantallas[EstadoJuego.FIN].agregar(f"Ganó {ganador}.")

    def abrir_estadisticas(self):
        """Muestra la última partida y el resumen de tu carrera."""
        self.ir_a(EstadoJuego.ESTADISTICAS)
        self.pantallas[EstadoJuego.ESTADISTICAS].mostrar(
            self.perfil, self.ultimo_resultado, self.ultima_experiencia)

    def volver_al_lobby(self):
        """La sala terminó la partida y regresa al lobby."""
        self.red.remotos.limpiar()
        self.abrir_lobby()

    def conexion_perdida(self):
        """El servidor se cerró o se cortó la red."""
        self.salir_de_red()
        self.ir_a(EstadoJuego.CONECTAR)
        pantalla = self.pantallas[EstadoJuego.CONECTAR]
        pantalla.mensaje.text = "Se perdió la conexión con el servidor."

    def salir_de_red(self):
        """Cierra la conexión y, si había, el servidor propio."""
        if self.red is not None:
            self.red.cerrar()
            self.red = None
        if self.servidor_local is not None:
            self.servidor_local.cerrar()
            self.servidor_local = None

    # Navegación

    def en_partida(self) -> bool:
        """Devuelve True si se está jugando o en la pausa de la partida."""
        return self.estado in [EstadoJuego.PARTIDA, EstadoJuego.PAUSA]

    def abrir_menu(self):
        """Vuelve al menú principal; si había conexión, la cierra."""
        self.salir_de_red()
        self.ir_a(EstadoJuego.MENU)

    def abrir_ajustes(self):
        """Abre los ajustes recordando desde dónde se llegó."""
        self.volver_de_ajustes = self.estado
        self.ir_a(EstadoJuego.AJUSTES)

    def cerrar_ajustes(self):
        """Guarda los ajustes y regresa a la pantalla anterior."""
        self.ajustes.guardar()
        self.ir_a(self.volver_de_ajustes)
        self.volver_de_ajustes = EstadoJuego.MENU

    def continuar(self):
        """Sale de la pausa."""
        self.ir_a(EstadoJuego.PARTIDA)

    def salir(self):
        """Cierra el programa."""
        self.salir_de_red()
        application.quit()

    def input(self, key):
        """F abre cofres; Esc pausa, continúa o regresa según el estado."""
        if key == "f" and self.estado == EstadoJuego.PARTIDA:
            self.red.abrir_cofre()
        if key != "escape":
            return
        if self.estado == EstadoJuego.PARTIDA:
            # Siempre se juega con un servidor, así que la partida no se
            # detiene: el menú de pausa solo te quita el control
            self.ir_a(EstadoJuego.PAUSA)
        elif self.estado == EstadoJuego.PAUSA:
            self.continuar()
        elif self.estado == EstadoJuego.AJUSTES:
            self.cerrar_ajustes()
        elif self.estado in [EstadoJuego.LOBBY, EstadoJuego.CONECTAR]:
            self.abrir_menu()
        elif self.estado == EstadoJuego.ESTADISTICAS:
            self.volver_de_estadisticas()

    def volver_de_estadisticas(self):
        """Regresa a la sala si sigues conectado, o al menú si no."""
        if self.red is not None:
            self.abrir_lobby()
            self.red.cliente.enviar({"tipo": "listo", "valor": False})
        else:
            self.abrir_menu()
