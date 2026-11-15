"""Configuración del juego: ventana, mundo, jugador, luz e interfaz.

Todos los valores que se pueden ajustar viven aquí, separados de la lógica.
"""

from ursina import Vec3, color

TITULO = "Último Bloque"
ANCHO_VENTANA = 1280
ALTO_VENTANA = 720

# Mundo
SEMILLA = 2024
TAMANO_CHUNK = 16
ALTURA_MUNDO = 48
NIVEL_AGUA = 12
ALTURA_BASE = 16
AMPLITUD_TERRENO = 20
ESCALA_RUIDO = 0.012
OCTAVAS = 4
PERSISTENCIA = 0.5
# El ruido se calcula cada PASO_RUIDO bloques y el resto se interpola
PASO_RUIDO = 4
DISTANCIA_CARGA = 5
DISTANCIA_DESCARGA = 7
CHUNKS_POR_CUADRO = 2
INTERVALO_REVISION = 0.25

# Materiales: cada bloque guarda un número
AIRE = 0
AGUA = 1
ARENA = 2
PASTO = 3
TIERRA = 4
PIEDRA = 5
NIEVE = 6
MADERA = 7
LADRILLO = 8
METAL = 9
# Color (rojo, verde, azul) de cada material, en el orden de sus números
COLORES_MATERIAL = [
    (0.0, 0.0, 0.0),
    (0.22, 0.47, 0.82),
    (0.86, 0.80, 0.55),
    (0.38, 0.66, 0.29),
    (0.50, 0.36, 0.24),
    (0.52, 0.52, 0.55),
    (0.95, 0.96, 0.98),
    (0.72, 0.52, 0.30),
    (0.62, 0.62, 0.66),
    (0.40, 0.50, 0.62),
]
# Segundos que hay que mantener el clic para romper cada material. El
# agua y el aire no se rompen, por eso valen 0.
RESISTENCIA = [0, 0, 0.25, 0.3, 0.3, 1.0, 0.2, 0.4, 1.0, 2.0]

# Hasta qué altura llega cada material de la superficie
LIMITE_ARENA = NIVEL_AGUA + 2
LIMITE_PASTO = 26
LIMITE_PIEDRA = 32
PROFUNDIDAD_TIERRA = 3

# Construcción
ALCANCE = 6
ALTURA_MINIMA_ROMPIBLE = 1
MATERIALES_CONSTRUCCION = [MADERA, LADRILLO, METAL]
NOMBRES_MATERIAL = {MADERA: "Madera", LADRILLO: "Piedra", METAL: "Metal"}
PIEZAS = ["Bloque", "Pared", "Piso", "Rampa"]
PARTICULAS_POR_BLOQUE = 8
VIDA_PARTICULA = 0.6

# Jugador
ALTURA_JUGADOR = 1.8
ALTURA_OJOS = 1.6
RADIO_JUGADOR = 0.3
VELOCIDAD_JUGADOR = 6
VELOCIDAD_EN_AGUA = 3
GRAVEDAD = 25
IMPULSO_SALTO = 8.5
IMPULSO_NADO = 4
SENSIBILIDAD_MOUSE = 40
CAMPO_VISION = 85

# Interfaz
INTERVALO_FPS = 0.5

# Luz, sombras y niebla
DIRECCION_SOL = Vec3(0.6, -1, 0.8)
COLOR_SOL = color.rgb(0.8, 0.78, 0.72)
# Las sombras son lo que más cuesta dibujar. En una computadora modesta,
# ponlas en False para ganar cuadros por segundo.
SOMBRAS = True
RESOLUCION_SOMBRAS = 1024
COLOR_SOMBRA = color.rgba(0.1, 0.12, 0.2, 0.45)
TAMANO_ZONA_SOMBRAS = 56
INTERVALO_SOMBRAS = 1.0
COLOR_NIEBLA = color.rgb(0.62, 0.74, 0.86)
INICIO_NIEBLA = 45
FIN_NIEBLA = 78
