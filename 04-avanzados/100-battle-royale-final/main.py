"""Proyecto 100: Battle royale final.

La versión completa de Último Bloque: carga, menú, sala con emparejamiento,
aparición desde el cielo, partida con zona, victoria o derrota y
estadísticas. Se ejecuta con python main.py; el servidor dedicado, con
python servidor.py.
"""

# sys da acceso a datos del intérprete, como los argumentos con los que se
# ejecutó el programa
import sys

from ursina import Ursina, color, window
from ursina.shaders import lit_with_shadows_shader

import config
from juego import Juego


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


def main():
    """Prepara la ventana, crea el juego y arranca el ciclo."""
    semilla = leer_semilla()
    app = Ursina(title=config.TITULO, development_mode=False,
                 fullscreen=False, borderless=False, vsync=config.VSYNC,
                 size=(config.ANCHO_VENTANA, config.ALTO_VENTANA))
    window.color = color.black
    lit_with_shadows_shader.default_input["shadow_color"] = config.COLOR_SOMBRA
    Juego(semilla)
    app.run()


if __name__ == "__main__":
    main()
