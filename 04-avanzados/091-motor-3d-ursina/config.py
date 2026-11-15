"""Configuración del juego: ventana, jugador, luz y escenario de prueba.

Todos los valores que se pueden ajustar viven aquí, separados de la lógica.
Así cambiar la velocidad del jugador o el tamaño del suelo no obliga a
buscar dentro del código del juego.
"""

from ursina import Vec3, color

TITULO = "Último Bloque"
ANCHO_VENTANA = 1280
ALTO_VENTANA = 720

# Jugador
ALTURA_JUGADOR = 1.8
VELOCIDAD_JUGADOR = 6
ALTURA_SALTO = 1.6
SENSIBILIDAD_MOUSE = 40
POSICION_INICIAL = (0, 2, -12)

# Interfaz
INTERVALO_FPS = 0.5

# Luz y sombras
DIRECCION_SOL = Vec3(0.6, -1, 0.8)
RESOLUCION_SOMBRAS = 2048
COLOR_SOMBRA = color.rgba(0.1, 0.12, 0.2, 0.45)

# Escenario de prueba
TAMANO_SUELO = 64
COLOR_SUELO = color.rgb(0.42, 0.62, 0.32)
COLOR_MADERA = color.rgb(0.62, 0.43, 0.25)
COLOR_PIEDRA = color.rgb(0.55, 0.55, 0.58)
COLOR_METAL = color.rgb(0.36, 0.42, 0.5)
COLOR_LADRILLO = color.rgb(0.72, 0.33, 0.27)

# Cada bloque es (posición, escala, color). La posición marca el centro de
# la base del bloque, así un bloque de alto 3 en y = 0 queda sobre el suelo.
BLOQUES = [
    ((0, 0, 0), (2, 2, 2), COLOR_MADERA),
    ((4, 0, 3), (2, 4, 2), COLOR_PIEDRA),
    ((-5, 0, 4), (6, 1, 2), COLOR_LADRILLO),
    ((-5, 1, 4), (2, 2, 2), COLOR_LADRILLO),
    ((8, 0, -4), (1, 6, 1), COLOR_METAL),
    ((-9, 0, -6), (4, 3, 4), COLOR_PIEDRA),
    ((12, 0, 10), (8, 0.5, 8), COLOR_MADERA),
    ((12, 0.5, 10), (2, 5, 2), COLOR_METAL),
]

# Escalones: (x, z, cantidad, alto de cada escalón)
ESCALERA = (-14, 8, 6, 0.5)
