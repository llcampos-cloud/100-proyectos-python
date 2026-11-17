"""Interfaz: FPS, información del mundo, barras, HUD y avisos."""

import math

from ursina import Entity, Text, camera, color, time, window

import config


class ContadorFPS(Text):
    """Texto en una esquina que muestra los cuadros por segundo."""

    def __init__(self):
        # Los textos no reciben update() a menos que se indique
        # ignore=False, porque casi nunca lo necesitan
        super().__init__(text="FPS: --", position=window.top_left,
                         origin=(-0.5, 0.5), scale=1.1, color=color.white,
                         ignore=False)
        self.tiempo = 0.0
        self.cuadros = 0

    def update(self):
        """Cuenta cuadros y actualiza el texto cada medio segundo."""
        self.cuadros += 1
        self.tiempo += time.dt
        if self.tiempo >= config.INTERVALO_FPS:
            fps = round(self.cuadros / self.tiempo)
            self.text = f"FPS: {fps}"
            self.tiempo = 0.0
            self.cuadros = 0


class InfoMundo(Text):
    """Texto con la semilla, la posición y los chunks cargados."""

    def __init__(self, semilla: int):
        super().__init__(text="", position=window.top_left + (0, -0.04),
                         origin=(-0.5, 0.5), scale=0.9,
                         color=color.light_gray, ignore=False)
        self.semilla = semilla
        self.tiempo = 0.0

    def mostrar(self, posicion, chunk: tuple, cargados: int):
        """Actualiza el texto, como mucho cuatro veces por segundo."""
        # Rehacer el texto en cada cuadro mientras caminas costaba casi
        # medio milisegundo; nadie lee tan rápido
        self.tiempo -= time.dt
        if self.tiempo > 0:
            return
        self.tiempo = config.INTERVALO_INFO
        x = round(posicion.x)
        y = round(posicion.y)
        z = round(posicion.z)
        lugar = f"Semilla {self.semilla}  |  Posición {x}, {y}, {z}"
        texto = f"{lugar}  |  Chunk {chunk}  |  Chunks cargados {cargados}"
        # Cambiar un Text vuelve a construir sus letras, así que solo se
        # hace cuando el contenido cambió
        if texto != self.text:
            self.text = texto


class BarraSeleccion(Entity):
    """Casillas de armas y piezas en la parte de abajo."""

    def __init__(self):
        # Las entidades hijas de camera.ui se dibujan sobre el juego, en
        # coordenadas de pantalla y sin perspectiva
        super().__init__(parent=camera.ui, y=-0.43)
        self.casillas = []
        cantidad = len(config.RANURAS)
        for numero, nombre in enumerate(config.RANURAS):
            x = (numero - (cantidad - 1) / 2) * 0.15
            casilla = Entity(parent=self, model="quad", x=x,
                             scale=(0.14, 0.06), color=color.black66,
                             ignore=True)
            # En la interfaz, una z menor queda más al frente: así el texto
            # se ve encima de la casilla aunque esta cambie de color
            Text(parent=self, text=f"{numero + 1} {nombre}", x=x, z=-0.1,
                 origin=(0, 0), scale=0.7)
            self.casillas.append(casilla)
        self.muestra = Entity(parent=self, model="quad", x=-0.05, y=0.06,
                              scale=(0.03, 0.03), ignore=True)
        self.texto_material = Text(parent=self, x=-0.03, y=0.06,
                                   origin=(-0.5, 0), scale=0.8)

    def mostrar(self, ranura: int, material: int):
        """Resalta la ranura elegida y, si construye, el material."""
        for numero, casilla in enumerate(self.casillas):
            if numero == ranura:
                casilla.color = color.azure
            else:
                casilla.color = color.black66
        # material vale None cuando la ranura elegida es un arma
        construyendo = material is not None
        self.muestra.visible = construyendo
        self.texto_material.visible = construyendo
        if construyendo:
            rojo, verde, azul = config.COLORES_MATERIAL[material]
            self.muestra.color = color.rgb(rojo, verde, azul)
            nombre = config.NOMBRES_MATERIAL[material]
            self.texto_material.text = f"{nombre}  (Q / E)"


class BarraProgreso(Entity):
    """Barra delgada bajo la mira que se llena al romper un bloque."""

    def __init__(self):
        super().__init__(parent=camera.ui, y=-0.04)
        self.fondo = Entity(parent=self, model="quad", scale=(0.1, 0.012),
                            color=color.black66, ignore=True)
        # origin_x=-0.5 fija el borde izquierdo, así al crecer la escala la
        # barra se llena de izquierda a derecha
        self.relleno = Entity(parent=self, model="quad", x=-0.05,
                              origin_x=-0.5, scale=(0, 0.012),
                              color=color.white, ignore=True)
        self.visible = False

    def mostrar(self, progreso: float):
        """Llena la barra según el progreso, de 0 a 1."""
        self.visible = progreso > 0
        self.relleno.scale_x = 0.1 * min(progreso, 1)


class Hud(Entity):
    """Vida, escudo, munición, avisos y marca de impacto."""

    def __init__(self, jugador):
        super().__init__(parent=camera.ui)
        self.jugador = jugador
        # El equipo se asigna después, cuando ya existe
        self.equipo = None
        self.vida = self.crear_barra(-0.38, color.rgb(0.85, 0.2, 0.2))
        self.escudo = self.crear_barra(-0.34, color.rgb(0.25, 0.55, 0.95))
        self.texto_vida = Text(parent=self, x=-0.86, y=-0.38,
                               origin=(-0.5, 0), scale=0.8, z=-0.1)
        self.texto_escudo = Text(parent=self, x=-0.86, y=-0.34,
                                 origin=(-0.5, 0), scale=0.8, z=-0.1)
        self.texto_municion = Text(parent=self, x=0.86, y=-0.36,
                                   origin=(0.5, 0), scale=1.4)
        self.aviso = Text(parent=self, y=0.12, origin=(0, 0), scale=1.4)
        self.derribos = 0
        self.texto_derribos = Text(parent=self, x=0.86, y=0.47,
                                   origin=(0.5, 0.5), scale=1.1)
        # Avisos breves en la parte de arriba, como quién eliminó a quién
        self.texto_avisos = Text(parent=self, y=0.35, origin=(0, 0.5),
                                 scale=1.1, color=color.yellow)
        self.tiempo_avisos = 0.0
        self.texto_zona = Text(parent=self, y=0.41, origin=(0, 0.5),
                               scale=1.1)
        self.texto_vivos = Text(parent=self, x=0.86, y=0.43,
                                origin=(0.5, 0.5), scale=1.1)
        self.pista = Text(parent=self, y=-0.3, origin=(0, 0), scale=1.2,
                          color=color.yellow)
        # La marca de impacto son cuatro rayitas en diagonal alrededor de
        # la mira que aparecen un instante al acertar
        self.marca = Entity(parent=self, visible=False, ignore=True)
        for angulo in [45, 135, 225, 315]:
            Entity(parent=self.marca, model="quad", scale=(0.02, 0.003),
                   rotation_z=angulo, position=self.desde_centro(angulo),
                   ignore=True)
        self.tiempo_marca = 0.0
        # Un velo rojo transparente que cubre la pantalla al recibir daño
        self.velo = Entity(parent=self, model="quad", scale=(2, 1),
                           color=color.rgba(0.8, 0, 0, 0), z=0.1, ignore=True)
        # Se guarda el último texto escrito para no rehacer los textos en
        # cada cuadro: cambiar un Text vuelve a construir sus letras
        self.ultimos = {}

    def desde_centro(self, angulo: float) -> tuple:
        """Posición a 0.02 del centro en la dirección del ángulo."""
        radianes = math.radians(angulo)
        return (math.cos(radianes) * 0.02, math.sin(radianes) * 0.02)

    def crear_barra(self, y: float, color_barra) -> Entity:
        """Crea una barra horizontal con fondo y devuelve el relleno."""
        Entity(parent=self, model="quad", x=-0.72, y=y, scale=(0.3, 0.03),
               color=color.black66, ignore=True)
        return Entity(parent=self, model="quad", x=-0.87, y=y, origin_x=-0.5,
                      scale=(0.3, 0.03), color=color_barra, z=-0.05,
                      ignore=True)

    def escribir(self, texto: Text, contenido: str):
        """Cambia un texto solo si su contenido es distinto."""
        # id() devuelve un número único para cada objeto; sirve como llave
        # para recordar qué se escribió en cada texto
        if self.ultimos.get(id(texto)) != contenido:
            texto.text = contenido
            self.ultimos[id(texto)] = contenido

    def reiniciar(self):
        """Pone en cero el contador de derribos."""
        self.derribos = 0

    def mostrar_zona(self, texto: str, alerta: bool):
        """Dice cómo va la zona; en rojo si estás fuera de ella."""
        self.escribir(self.texto_zona, texto)
        if alerta:
            self.texto_zona.color = color.red
        else:
            self.texto_zona.color = color.white

    def mostrar_vivos(self, vivos: int):
        """Cuántos siguen en pie."""
        self.escribir(self.texto_vivos, f"Vivos: {vivos}")

    def mostrar_pista(self, texto: str):
        """Una pista de lo que puedes hacer, como abrir un cofre."""
        self.escribir(self.pista, texto)

    def avisar(self, texto: str):
        """Muestra un aviso arriba durante unos segundos."""
        self.escribir(self.texto_avisos, texto)
        self.tiempo_avisos = 4.0

    def marcar_impacto(self, derribado: bool):
        """Muestra la marca de impacto, roja si el blanco cayó."""
        self.tiempo_marca = 0.15
        self.marca.visible = True
        if derribado:
            self.derribos += 1
            self.marca.color = color.red
        else:
            self.marca.color = color.white

    def update(self):
        """Lee el estado del jugador y del arma y lo muestra."""
        jugador = self.jugador
        self.vida.scale_x = 0.3 * jugador.vida / config.VIDA_MAXIMA
        self.escudo.scale_x = 0.3 * jugador.escudo / config.ESCUDO_MAXIMO
        self.escribir(self.texto_vida, f"Vida {round(jugador.vida)}")
        self.escribir(self.texto_escudo, f"Escudo {round(jugador.escudo)}")
        self.velo.color = color.rgba(0.8, 0, 0, jugador.tiempo_dano)

        self.tiempo_avisos -= time.dt
        if self.tiempo_avisos <= 0:
            self.escribir(self.texto_avisos, "")
        self.tiempo_marca -= time.dt
        if self.tiempo_marca <= 0:
            self.marca.visible = False

        aviso = ""
        municion = ""
        arma = None
        if self.equipo is not None:
            arma = self.equipo.arma_actual()
        if arma is not None and not arma.obtenida:
            municion = f"{arma.nombre}: búscalo en un cofre"
        elif arma is not None:
            municion = f"{arma.nombre}  {arma.balas} / {arma.reserva}"
            if arma.recargando > 0:
                aviso = "Recargando..."
            elif arma.balas == 0 and arma.reserva == 0:
                aviso = "Sin munición"
        if jugador.muerto:
            segundos = math.ceil(jugador.tiempo_muerto)
            aviso = f"Caíste. Reapareces en {segundos}"
        self.escribir(self.texto_municion, municion)
        self.escribir(self.aviso, aviso)
        self.escribir(self.texto_derribos, f"Derribos: {self.derribos}")
