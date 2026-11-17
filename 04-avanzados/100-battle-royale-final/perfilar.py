"""Mide en qué se va el tiempo del juego con cProfile.

Se ejecuta en lugar de main.py:

    python perfilar.py

Juega un rato y cierra la ventana. El informe queda en
perfil_rendimiento.txt, con las funciones que más tiempo tomaron.
"""

# cProfile es el perfilador de la biblioteca estándar: mientras está
# encendido, anota cuántas veces se llama cada función y cuánto tarda.
# pstats ordena y muestra esas anotaciones.
import cProfile
import pstats
from pathlib import Path

import main

# __file__ es la ruta de este archivo; así el informe queda junto a él
ARCHIVO = Path(__file__).parent / "perfil_rendimiento.txt"
FUNCIONES_A_MOSTRAR = 40


def perfilar():
    """Ejecuta el juego con el perfilador y guarda el informe al salir."""
    perfilador = cProfile.Profile()
    perfilador.enable()
    # finally se ejecuta aunque el juego termine con una excepción, como
    # SystemExit al cerrar la ventana, así el informe siempre se guarda
    try:
        main.main()
    finally:
        perfilador.disable()
        with open(ARCHIVO, "w", encoding="utf-8") as archivo:
            estadisticas = pstats.Stats(perfilador, stream=archivo)
            # "cumulative" ordena por el tiempo total de cada función,
            # incluido el de las funciones que llama; "tottime" contaría
            # solo el tiempo dentro de la función misma
            estadisticas.sort_stats("cumulative")
            estadisticas.print_stats(FUNCIONES_A_MOSTRAR)
        print(f"Informe guardado en {ARCHIVO}")


if __name__ == "__main__":
    perfilar()
