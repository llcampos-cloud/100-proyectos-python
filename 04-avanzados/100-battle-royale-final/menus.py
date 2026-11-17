"""Pantallas del juego: carga, menú principal, ajustes, lobby, pausa y fin."""

from ursina import (Button, Entity, InputField, Slider, Text, camera, color,
                    time, window)

import config
from ajustes import Ajustes


class Pantalla(Entity):
    """Base de las pantallas: fondo, título y botones que siguen en pausa."""

    def __init__(self, titulo: str, opaca: bool = False):
        # ignore_paused=True hace que la pantalla siga respondiendo aunque
        # el juego esté en pausa con application.pause()
        super().__init__(parent=camera.ui, enabled=False, ignore_paused=True)
        if opaca:
            fondo = color.rgb(0.04, 0.05, 0.09)
        else:
            fondo = config.COLOR_PANEL
        # window.aspect_ratio es el ancho de la ventana dividido entre su
        # alto; así el fondo cubre toda la pantalla en cualquier tamaño
        Entity(parent=self, model="quad", color=fondo, z=1, ignore=True,
               scale=(window.aspect_ratio, 1))
        Text(parent=self, text=titulo, y=0.3, origin=(0, 0), scale=3,
             color=config.COLOR_TITULO)

    def boton(self, texto: str, y: float, accion, x: float = 0) -> Button:
        """Crea un botón que llama a accion al hacerle clic."""
        # on_click guarda la función que Ursina llama con el clic; se pasa
        # sin paréntesis, como el command de tkinter
        return Button(parent=self, text=texto, x=x, y=y, scale=(0.34, 0.065),
                      color=config.COLOR_BOTON, on_click=accion,
                      ignore_paused=True)


class PantallaCarga(Pantalla):
    """Barra que avanza conforme el hilo de trabajo termina chunks."""

    def __init__(self):
        super().__init__(config.TITULO, opaca=True)
        Text(parent=self, text="Generando el mundo...", y=0.05,
             origin=(0, 0), scale=1.3)
        Entity(parent=self, model="quad", y=-0.05, scale=(0.6, 0.03),
               color=color.black66, ignore=True)
        self.relleno = Entity(parent=self, model="quad", x=-0.3, y=-0.05,
                              origin_x=-0.5, scale=(0, 0.03), z=-0.01,
                              color=config.COLOR_TITULO, ignore=True)
        self.porcentaje = Text(parent=self, y=-0.12, origin=(0, 0),
                               scale=1.1, text="0 %")

    def avance(self, fraccion: float):
        """Muestra el avance, un número entre 0 y 1."""
        fraccion = min(fraccion, 1)
        self.relleno.scale_x = 0.6 * fraccion
        self.porcentaje.text = f"{round(fraccion * 100)} %"


class MenuPrincipal(Pantalla):
    """Primer menú: jugar, ajustes o salir."""

    def __init__(self, juego):
        super().__init__(config.TITULO)
        Text(parent=self, text="Construye, destruye y sé el último en pie",
             y=0.2, origin=(0, 0), scale=1.1)
        self.perfil = Text(parent=self, y=0.13, origin=(0, 0), scale=1,
                           color=color.light_gray)
        Entity(parent=self, model="quad", y=0.095, scale=(0.4, 0.012),
               color=color.black66, ignore=True)
        self.barra_xp = Entity(parent=self, model="quad", x=-0.2, y=0.095,
                               origin_x=-0.5, scale=(0, 0.012), z=-0.01,
                               color=config.COLOR_TITULO, ignore=True)
        self.boton("Jugar solo", 0.04, juego.jugar_solo)
        self.boton("Multijugador", -0.04, juego.abrir_conectar)
        self.boton("Estadísticas", -0.12, juego.abrir_estadisticas)
        self.boton("Ajustes", -0.2, juego.abrir_ajustes)
        self.boton("Salir", -0.28, juego.salir)


    def mostrar_perfil(self, perfil):
        """Escribe el resumen del perfil y llena la barra de nivel."""
        self.perfil.text = perfil.resumen()
        self.barra_xp.scale_x = 0.4 * perfil.progreso_nivel()


class MenuAjustes(Pantalla):
    """Controles deslizantes que cambian los ajustes al momento."""

    def __init__(self, juego, ajustes: Ajustes):
        super().__init__("Ajustes")
        self.juego = juego
        self.ajustes = ajustes
        # Slider es un control deslizante entre un mínimo y un máximo.
        # dynamic=True llama a on_value_changed mientras se arrastra, así
        # el cambio se ve al momento y no solo al soltar.
        self.sensibilidad = self.control(
            "Sensibilidad", 0.12, config.SENSIBILIDAD_MINIMA,
            config.SENSIBILIDAD_MAXIMA, ajustes.sensibilidad)
        self.campo_vision = self.control(
            "Campo de visión", 0.02, config.CAMPO_VISION_MINIMO,
            config.CAMPO_VISION_MAXIMO, ajustes.campo_vision)
        self.distancia = self.control(
            "Distancia (chunks)", -0.08, config.DISTANCIA_MINIMA,
            config.DISTANCIA_MAXIMA, ajustes.distancia)
        self.boton("Volver", -0.22, juego.cerrar_ajustes)

    def control(self, nombre: str, y: float, minimo: float, maximo: float,
                valor: float) -> Slider:
        """Crea un control deslizante con su nombre a la izquierda."""
        Text(parent=self, text=nombre, x=-0.42, y=y, origin=(-0.5, 0))
        deslizador = Slider(parent=self, min=minimo, max=maximo,
                            default=valor, step=1, dynamic=True, x=-0.1, y=y,
                            ignore_paused=True)
        deslizador.knob.ignore_paused = True
        deslizador.on_value_changed = self.cambiar
        return deslizador

    def cambiar(self):
        """Copia los valores de los controles y los aplica."""
        self.ajustes.sensibilidad = self.sensibilidad.value
        self.ajustes.campo_vision = self.campo_vision.value
        self.ajustes.distancia = int(self.distancia.value)
        self.juego.aplicar_ajustes()


class MenuConectar(Pantalla):
    """Campos para la IP, el puerto y el nombre, y el botón Conectar."""

    def __init__(self, juego):
        super().__init__("Multijugador")
        # InputField es una caja de texto donde el jugador escribe
        self.ip = self.campo("IP del servidor", 0.14, config.IP_SERVIDOR)
        self.puerto = self.campo("Puerto", 0.06, str(config.PUERTO))
        self.nombre = self.campo("Tu nombre", -0.02, config.NOMBRE_JUGADOR)
        self.mensaje = Text(parent=self, y=-0.1, origin=(0, 0), scale=1.1,
                            color=color.orange)
        self.boton("Conectar", -0.18, juego.conectar)
        self.boton("Volver", -0.27, juego.abrir_menu)

    def campo(self, nombre: str, y: float, valor: str) -> InputField:
        """Crea una caja de texto con su nombre a la izquierda."""
        Text(parent=self, text=nombre, x=-0.42, y=y, origin=(-0.5, 0))
        caja = InputField(parent=self, default_value=valor, x=0.1, y=y,
                          ignore_paused=True)
        return caja


class VistaPersonaje(Entity):
    """Muñequito de cubos que gira en el lobby."""

    def __init__(self, parent: Entity):
        super().__init__(parent=parent, x=-0.4, y=-0.12, scale=0.075,
                         rotation_x=-10, ignore_paused=True)
        traje = color.rgb(0.2, 0.45, 0.85)
        piel = color.rgb(0.95, 0.8, 0.65)
        oscuro = color.rgb(0.15, 0.15, 0.2)
        # Cada parte es (posición, escala, color), en unidades del muñequito
        partes = [
            ((-0.25, 0.5, 0), (0.4, 1, 0.4), oscuro),
            ((0.25, 0.5, 0), (0.4, 1, 0.4), oscuro),
            ((0, 1.5, 0), (1, 1.1, 0.5), traje),
            ((-0.7, 1.5, 0), (0.35, 1, 0.35), traje),
            ((0.7, 1.5, 0), (0.35, 1, 0.35), traje),
            ((0, 2.45, 0), (0.7, 0.7, 0.7), piel),
            ((0, 2.5, 0.36), (0.5, 0.15, 0.02), oscuro),
        ]
        for posicion, escala, color_parte in partes:
            Entity(parent=self, model="cube", position=posicion,
                   scale=escala, color=color_parte, ignore=True)

    def update(self):
        """Gira despacio sobre su eje vertical."""
        self.rotation_y += 40 * time.dt


class LobbySala(Pantalla):
    """Lobby de la sala: quién está, quién está listo y la cuenta."""

    def __init__(self, juego):
        super().__init__("Sala")
        VistaPersonaje(self)
        # Hasta que el servidor asigna una sala, el lobby espera
        self.lista = Text(parent=self, x=0.0, y=0.17, origin=(-0.5, 0.5),
                          scale=1.1, text="Buscando sala...")
        self.estado = Text(parent=self, x=0.0, y=-0.1, origin=(-0.5, 0.5),
                           scale=1.1, color=config.COLOR_TITULO)
        self.boton_listo = self.boton("Estoy listo", -0.2,
                                      juego.alternar_listo, x=0.2)
        self.boton("Salir", -0.29, juego.abrir_menu, x=0.2)

    def mostrar(self, datos: dict, listo: bool):
        """Escribe la lista de la sala y en qué va."""
        lineas = []
        for jugador in datos["jugadores"]:
            if jugador["bot"]:
                marca = "bot"
            elif jugador["listo"]:
                marca = "listo"
            else:
                marca = "esperando"
            lineas.append(f"{jugador['nombre']}  ({marca})")
        ocupados = len(datos["jugadores"])
        capacidad = datos["capacidad"]
        encabezado = f"Sala {datos['id']}: {ocupados} de {capacidad}"
        self.lista.text = "\n".join([encabezado, ""] + lineas)
        if datos["estado"] == "cuenta":
            self.estado.text = f"La partida empieza en {datos['cuenta']}"
        elif listo:
            segundos = datos["relleno"]
            self.estado.text = f"Esperando jugadores... bots en {segundos} s"
        else:
            self.estado.text = "Pulsa Estoy listo cuando quieras jugar"
        if listo:
            self.boton_listo.text = "Ya no estoy listo"
        else:
            self.boton_listo.text = "Estoy listo"


class MenuPausa(Pantalla):
    """Menú que aparece con Esc durante la partida."""

    def __init__(self, juego):
        super().__init__("Pausa")
        self.boton("Continuar", 0.05, juego.continuar)
        self.boton("Ajustes", -0.04, juego.abrir_ajustes)
        self.boton("Salir al menú", -0.13, juego.abrir_menu)


class PantallaFin(Pantalla):
    """Victoria o derrota, apenas termina tu partida."""

    def __init__(self, juego):
        super().__init__("Fin de la partida")
        self.resultado = Text(parent=self, y=0.15, origin=(0, 0), scale=2.5)
        self.datos = Text(parent=self, y=0.03, origin=(0, 0), scale=1.2)
        self.lineas = []
        self.boton("Ver estadísticas", -0.14, juego.abrir_estadisticas)
        self.boton("Volver al menú", -0.23, juego.abrir_menu)

    def mostrar(self, resultado: dict, experiencia: int, perfil):
        """Escribe si ganaste, tu puesto y la XP."""
        if resultado["victoria"]:
            self.resultado.text = "¡Victoria!"
            self.resultado.color = color.lime
        else:
            self.resultado.text = "Derrota"
            self.resultado.color = color.red
        puesto = f"Puesto {resultado['puesto']} de {resultado['total']}"
        self.lineas = [f"{puesto}. {resultado['detalle']}",
                       f"+{experiencia} XP  (nivel {perfil.nivel()})"]
        self.datos.text = "\n".join(self.lineas)

    def agregar(self, linea: str):
        """Agrega una línea, por ejemplo quién ganó al final."""
        self.lineas.append(linea)
        self.datos.text = "\n".join(self.lineas)


class PantallaEstadisticas(Pantalla):
    """Números de la última partida y de toda tu carrera."""

    def __init__(self, juego):
        super().__init__("Estadísticas")
        Text(parent=self, text="Última partida", x=-0.5, y=0.19,
             origin=(-0.5, 0.5), scale=1.3, color=config.COLOR_TITULO)
        self.partida = Text(parent=self, x=-0.5, y=0.13, origin=(-0.5, 0.5),
                            scale=1.1)
        Text(parent=self, text="Tu carrera", x=0.08, y=0.19,
             origin=(-0.5, 0.5), scale=1.3, color=config.COLOR_TITULO)
        self.carrera = Text(parent=self, x=0.08, y=0.13, origin=(-0.5, 0.5),
                            scale=1.1)
        self.boton("Volver", -0.3, juego.volver_de_estadisticas)

    def mostrar(self, perfil, resultado, experiencia: int):
        """Llena las dos columnas con los datos recibidos."""
        if resultado is None:
            self.partida.text = "Todavía no juegas\nninguna partida."
        else:
            minutos = resultado["segundos"] // 60
            segundos = resultado["segundos"] % 60
            lineas = [f"Puesto: {resultado['puesto']} de {resultado['total']}",
                      f"Eliminaciones: {resultado['eliminaciones']}",
                      f"Daño causado: {resultado['dano']}",
                      f"Tiempo vivo: {minutos}:{segundos:02d}",
                      f"Experiencia: +{experiencia}"]
            self.partida.text = "\n".join(lineas)
        porcentaje = 0
        if perfil.partidas > 0:
            porcentaje = round(perfil.victorias * 100 / perfil.partidas)
        mejor = "-"
        if perfil.mejor_puesto > 0:
            mejor = str(perfil.mejor_puesto)
        lineas = [f"Nivel: {perfil.nivel()}  ({perfil.experiencia} XP)",
                  f"Partidas: {perfil.partidas}",
                  f"Victorias: {perfil.victorias}  ({porcentaje} %)",
                  f"Eliminaciones: {perfil.eliminaciones}",
                  f"Daño total: {perfil.dano}",
                  f"Mejor puesto: {mejor}"]
        self.carrera.text = "\n".join(lineas)
