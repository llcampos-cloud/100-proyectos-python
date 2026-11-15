"""Proyecto 095: Enemigos con IA.

En Último Bloque aparecen bots que patrullan, te persiguen por el terreno
con A*, te disparan cuando te ven y huyen cuando están heridos. Se ejecuta
con python main.py, o con python main.py 1234 para usar otra semilla.
"""

# sys da acceso a datos del intérprete, como los argumentos con los que se
# ejecutó el programa
import sys

from ursina import (DirectionalLight, Entity, Sky, Ursina, Vec3, color,
                    mouse, scene, time, window)
from ursina.shaders import lit_with_shadows_shader

import config
from armas import Contexto
from equipo import Equipo
from ia import PlanificadorRutas, crear_bots
from interfaz import ContadorFPS, Hud, InfoMundo
from jugador import Jugador
from mundo import Mundo
from munecos import crear_munecos


def leer_semilla() -> int:
    """Toma la semilla del primer argumento, o la de config si no hay."""
    # sys.argv es la lista de palabras escritas al ejecutar el programa:
    # en "python main.py 1234", sys.argv[1] es el texto "1234"
    if len(sys.argv) < 2:
        return config.SEMILLA
    try:
        return int(sys.argv[1])
    except ValueError:
        print(f"'{sys.argv[1]}' no es un número; uso la semilla de config.")
        return config.SEMILLA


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
    """Reúne el mundo, el jugador, la luz y la interfaz."""

    def __init__(self, semilla: int):
        super().__init__()
        self.mundo = Mundo(semilla)
        self.jugador = Jugador(self.mundo, buscar_punto_de_inicio(self.mundo))
        self.crear_ambiente()
        # Muñecos y bots cuelgan de un contenedor; así el raycast del rifle
        # revisa solo a ellos y no todas las entidades de la escena
        contenedor = Entity(ignore=True)
        inicio = self.jugador.position
        munecos = crear_munecos(self.mundo, contenedor, inicio)
        planificador = PlanificadorRutas(self.mundo)
        bots = crear_bots(contenedor, inicio, self.mundo, self.jugador,
                          planificador)
        hud = Hud(self.jugador)
        contexto = Contexto(self.mundo, self.jugador, munecos + bots,
                            contenedor, hud)
        self.bots = bots
        self.equipo = Equipo(contexto)
        hud.equipo = self.equipo
        ContadorFPS()
        self.info = InfoMundo(semilla)
        self.tiempo_sombras = 0.0

    def crear_ambiente(self):
        """Crea el cielo, el sol con sombras y la niebla."""
        Sky(color=config.COLOR_NIEBLA)
        self.sol = DirectionalLight(
            shadows=config.SOMBRAS,
            shadow_map_resolution=(config.RESOLUCION_SOMBRAS,
                                   config.RESOLUCION_SOMBRAS))
        self.sol.look_at(config.DIRECCION_SOL)
        self.sol.color = config.COLOR_SOL
        # El mapa de sombras tiene una resolución fija. Si cubriera todo el
        # mundo cargado, cada píxel abarcaría mucho terreno y las sombras
        # se verían borrosas. Por eso solo cubre una zona alrededor del
        # jugador, que se mueve con él.
        tamano = config.TAMANO_ZONA_SOMBRAS
        self.zona_sombras = Entity(model="cube", visible=False,
                                   scale=(tamano, config.ALTURA_MUNDO, tamano),
                                   ignore=True)
        # La niebla oculta el borde del mundo cargado: los chunks lejanos
        # se desvanecen en el color del cielo en lugar de cortarse de golpe
        scene.fog_color = config.COLOR_NIEBLA
        scene.fog_density = (config.INICIO_NIEBLA, config.FIN_NIEBLA)

    def update(self):
        """Actualiza el mundo, la zona de sombras y la información."""
        posicion = self.jugador.position
        self.mundo.actualizar(posicion.x, posicion.z, time.dt)
        self.tiempo_sombras -= time.dt
        if config.SOMBRAS and self.tiempo_sombras <= 0:
            self.tiempo_sombras = config.INTERVALO_SOMBRAS
            self.zona_sombras.position = Vec3(posicion.x,
                                              config.ALTURA_MUNDO / 2,
                                              posicion.z)
            self.sol.update_bounds(self.zona_sombras)
        self.info.mostrar(posicion, self.mundo.chunk_jugador,
                          self.mundo.cantidad_cargados())


def input(key):
    """Esc libera el mouse y un clic lo vuelve a atrapar."""
    if key == "escape":
        mouse.locked = False
    elif key == "left mouse down" and not mouse.locked:
        mouse.locked = True


def main():
    """Prepara la ventana, crea el juego y arranca el ciclo."""
    semilla = leer_semilla()
    app = Ursina(title=config.TITULO, development_mode=False,
                 fullscreen=False, borderless=False,
                 size=(config.ANCHO_VENTANA, config.ALTO_VENTANA))
    window.color = color.black
    lit_with_shadows_shader.default_input["shadow_color"] = config.COLOR_SOMBRA
    Juego(semilla)
    app.run()


if __name__ == "__main__":
    main()
