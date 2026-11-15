"""Proyecto 091: Motor 3D con Ursina.

Primer paso del juego Último Bloque: un escenario de prueba en 3D con suelo,
bloques y escalera, una cámara en primera persona, cielo, sol con sombras y
un contador de FPS.
"""

# Ursina es un motor de juegos 3D construido sobre Panda3D. Se importan solo
# los nombres que se usan, en lugar de traer todo el módulo.
from ursina import (DirectionalLight, Entity, Sky, Text, Ursina, color,
                    mouse, time, window)
from ursina.prefabs.first_person_controller import FirstPersonController
from ursina.shaders import lit_with_shadows_shader

import config


class ContadorFPS(Text):
    """Texto en una esquina que muestra los cuadros por segundo."""

    def __init__(self):
        # position usa las coordenadas de la interfaz: (0, 0) es el centro
        # de la pantalla y window.top_left la esquina superior izquierda
        # Los textos no reciben update() a menos que se indique
        # ignore=False, porque casi nunca lo necesitan
        super().__init__(text="FPS: --", position=window.top_left,
                         origin=(-0.5, 0.5), scale=1.1, color=color.white,
                         ignore=False)
        self.tiempo = 0.0
        self.cuadros = 0

    # Ursina llama al método update() de cada entidad una vez por cuadro.
    # time.dt es el delta time en segundos, igual que en el proyecto 082.
    def update(self):
        """Cuenta cuadros y actualiza el texto cada medio segundo."""
        # += suma y asigna en un solo paso: self.cuadros += 1 es lo mismo
        # que self.cuadros = self.cuadros + 1. -= hace lo mismo restando.
        self.cuadros += 1
        self.tiempo += time.dt
        if self.tiempo >= config.INTERVALO_FPS:
            fps = round(self.cuadros / self.tiempo)
            self.text = f"FPS: {fps}"
            self.tiempo = 0.0
            self.cuadros = 0


def crear_luz():
    """Crea el cielo y un sol que proyecta sombras."""
    # Sky es una esfera enorme con textura de cielo que rodea la escena
    Sky()
    # DirectionalLight ilumina toda la escena desde una dirección, como el
    # sol: sus rayos llegan paralelos. Con shadows=True genera un mapa de
    # sombras, una imagen que guarda qué zonas no ve la luz.
    sol = DirectionalLight(shadows=True,
                           shadow_map_resolution=(config.RESOLUCION_SOMBRAS,
                                                  config.RESOLUCION_SOMBRAS))
    sol.look_at(config.DIRECCION_SOL)
    return sol


def crear_bloque(posicion: tuple, escala: tuple, color_bloque) -> Entity:
    """Crea un bloque sólido apoyado sobre su posición."""
    # Entity es la pieza básica de Ursina: todo lo que hay en la escena es
    # una entidad con modelo, posición, escala, color y más.
    # collider="box" le da una caja de choque para que el jugador no lo
    # atraviese. Sin collider, el bloque se ve pero no estorba.
    # origin_y=-0.5 mueve el punto de origen a la base del cubo, así la
    # posición indica dónde se apoya y no dónde está su centro.
    # El shader decide cómo se pinta cada píxel; este calcula la luz del
    # sol y las sombras que caen sobre el bloque.
    return Entity(model="cube", position=posicion, scale=escala,
                  origin_y=-0.5, color=color_bloque, collider="box",
                  texture="white_cube", shader=lit_with_shadows_shader)


def crear_escenario():
    """Crea el suelo, los bloques y la escalera de prueba."""
    tamano = config.TAMANO_SUELO
    # El plano es plano de verdad: no tiene grosor. Su collider de caja
    # sirve igual para pararse encima.
    Entity(model="plane", scale=(tamano, 1, tamano), color=config.COLOR_SUELO,
           texture="white_cube", texture_scale=(tamano, tamano),
           collider="box", shader=lit_with_shadows_shader)

    for posicion, escala, color_bloque in config.BLOQUES:
        crear_bloque(posicion, escala, color_bloque)

    # Cada escalón es un poco más alto que el anterior, así se puede subir
    # caminando: el controlador sube solo los desniveles pequeños
    x, z, cantidad, alto = config.ESCALERA
    for numero in range(cantidad):
        crear_bloque((x, 0, z + numero), (2, alto * (numero + 1), 1),
                     config.COLOR_PIEDRA)


def crear_jugador() -> FirstPersonController:
    """Crea el controlador en primera persona."""
    # FirstPersonController junta una cámara, movimiento con WASD, salto
    # con Espacio, gravedad y giro con el mouse. Usa raycasts hacia abajo
    # para saber si está pisando algo, por eso el suelo necesita collider.
    jugador = FirstPersonController(position=config.POSICION_INICIAL,
                                    height=config.ALTURA_JUGADOR,
                                    speed=config.VELOCIDAD_JUGADOR,
                                    jump_height=config.ALTURA_SALTO)
    jugador.mouse_sensitivity = (config.SENSIBILIDAD_MOUSE,
                                 config.SENSIBILIDAD_MOUSE)
    return jugador


def input(key):
    """Ursina llama a esta función con cada tecla o botón pulsado."""
    # mouse.locked esconde el puntero y lo deja fijo en el centro para
    # girar la cámara. Esc lo libera para usar otras ventanas, y un clic
    # sobre el juego lo vuelve a atrapar.
    if key == "escape":
        mouse.locked = False
    elif key == "left mouse down" and not mouse.locked:
        mouse.locked = True


def main():
    """Prepara la ventana, crea la escena y arranca el ciclo del juego."""
    # Ursina() abre la ventana y prepara el motor. development_mode=False
    # quita las herramientas de desarrollo y fullscreen=False mantiene la
    # ventana del tamaño indicado.
    app = Ursina(title=config.TITULO, development_mode=False,
                 fullscreen=False, borderless=False,
                 size=(config.ANCHO_VENTANA, config.ALTO_VENTANA))
    window.color = color.black

    # default_input guarda los valores iniciales del shader; se cambia el
    # color de la sombra antes de crear las entidades que lo usan
    lit_with_shadows_shader.default_input["shadow_color"] = config.COLOR_SOMBRA
    sol = crear_luz()
    crear_escenario()
    # El área de las sombras se ajusta a la escena ya creada
    sol.update_bounds()
    crear_jugador()
    ContadorFPS()

    # run() arranca el ciclo de juego de Ursina: en cada cuadro lee la
    # entrada, llama a los update() y dibuja la escena
    app.run()


if __name__ == "__main__":
    main()
