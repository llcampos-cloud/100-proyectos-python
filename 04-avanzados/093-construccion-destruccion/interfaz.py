"""Textos de la interfaz: contador de FPS e información del mundo."""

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
                         color=color.light_gray)
        self.semilla = semilla

    def mostrar(self, posicion, chunk: tuple, cargados: int):
        """Actualiza el texto con los datos recibidos."""
        x = round(posicion.x)
        y = round(posicion.y)
        z = round(posicion.z)
        lugar = f"Semilla {self.semilla}  |  Posición {x}, {y}, {z}"
        self.text = f"{lugar}  |  Chunk {chunk}  |  Chunks cargados {cargados}"


class BarraSeleccion(Entity):
    """Casillas de piezas en la parte de abajo y el material elegido."""

    def __init__(self):
        # Las entidades hijas de camera.ui se dibujan sobre el juego, en
        # coordenadas de pantalla y sin perspectiva
        super().__init__(parent=camera.ui, y=-0.42)
        self.casillas = []
        cantidad = len(config.PIEZAS)
        for numero, nombre in enumerate(config.PIEZAS):
            x = (numero - (cantidad - 1) / 2) * 0.13
            casilla = Entity(parent=self, model="quad", x=x,
                             scale=(0.12, 0.07), color=color.black66)
            # En la interfaz, una z menor queda más al frente: así el texto
            # se ve encima de la casilla aunque esta cambie de color
            Text(parent=self, text=f"{numero + 1}  {nombre}", x=x, z=-0.1,
                 origin=(0, 0), scale=0.9)
            self.casillas.append(casilla)
        self.muestra = Entity(parent=self, model="quad", x=0.33,
                              scale=(0.05, 0.05))
        self.texto_material = Text(parent=self, x=0.37, origin=(-0.5, 0),
                                   scale=0.9)

    def mostrar(self, pieza: int, material: int):
        """Resalta la pieza elegida y muestra el material actual."""
        for numero, casilla in enumerate(self.casillas):
            if numero == pieza:
                casilla.color = color.azure
            else:
                casilla.color = color.black66
        rojo, verde, azul = config.COLORES_MATERIAL[material]
        self.muestra.color = color.rgb(rojo, verde, azul)
        nombre = config.NOMBRES_MATERIAL[material]
        self.texto_material.text = f"{nombre}  (Q / E)"


class BarraProgreso(Entity):
    """Barra delgada bajo la mira que se llena al romper un bloque."""

    def __init__(self):
        super().__init__(parent=camera.ui, y=-0.04)
        self.fondo = Entity(parent=self, model="quad", scale=(0.1, 0.012),
                            color=color.black66)
        # origin_x=-0.5 fija el borde izquierdo, así al crecer la escala la
        # barra se llena de izquierda a derecha
        self.relleno = Entity(parent=self, model="quad", x=-0.05,
                              origin_x=-0.5, scale=(0, 0.012),
                              color=color.white)
        self.visible = False

    def mostrar(self, progreso: float):
        """Llena la barra según el progreso, de 0 a 1."""
        self.visible = progreso > 0
        self.relleno.scale_x = 0.1 * min(progreso, 1)
