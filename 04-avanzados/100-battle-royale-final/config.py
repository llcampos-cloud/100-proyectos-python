"""Configuración del juego: ventana, mundo, jugador, luz e interfaz.

Todos los valores que se pueden ajustar viven aquí, separados de la lógica.
"""

from ursina import Vec3, color

TITULO = "Último Bloque"
ANCHO_VENTANA = 1280
ALTO_VENTANA = 720
# Con vsync, si un cuadro tarda más que un refresco de pantalla, espera al
# siguiente y el juego salta de 60 a 30 FPS. Sin vsync se muestra en
# cuanto está listo: más cuadros por segundo, a cambio de que a veces se
# vea un corte horizontal en la imagen.
VSYNC = False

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
DISTANCIA_CARGA = 4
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
# La barra tiene primero las armas y después las piezas de construcción.
# El + entre dos listas crea una lista nueva con los elementos de ambas.
ARMAS = ["Rifle", "Lanzacohetes"]
RANURAS = ARMAS + PIEZAS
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

# Salud del jugador
VIDA_MAXIMA = 100
ESCUDO_MAXIMO = 100
ESCUDO_INICIAL = 50
# Una caída más rápida que esta velocidad hace daño, proporcional al exceso
VELOCIDAD_CAIDA_SEGURA = 15
DANO_POR_VELOCIDAD = 6
TIEMPO_REAPARICION = 3
RECUPERACION_RETROCESO = 25

# Rifle: disparo instantáneo por raycast
RIFLE_DANO = 22
RIFLE_CARGADOR = 12
RIFLE_RESERVA = 60
RIFLE_CADENCIA = 0.16
RIFLE_RECARGA = 1.6
RIFLE_ALCANCE = 80
RIFLE_RETROCESO = 1.2

# Lanzacohetes: proyectil con explosión
COHETE_DANO = 75
COHETE_CARGADOR = 1
COHETE_RESERVA = 6
COHETE_CADENCIA = 0.9
COHETE_RECARGA = 2.2
COHETE_VELOCIDAD = 32
COHETE_VIDA = 4
COHETE_RETROCESO = 6
RADIO_EXPLOSION = 3.5
# Cuánto aguanta un bloque la explosión: se rompe si la fuerza en su lugar
# (1 en el centro y 0 en la orilla) por esta potencia supera su resistencia
POTENCIA_EXPLOSION = 2.5
EMPUJE_EXPLOSION = 12
# El jugador recibe solo una parte del daño de sus propias explosiones
FACTOR_AUTODANO = 0.4

# Bots con inteligencia artificial
VIDA_BOT = 100
VELOCIDAD_BOT = 4.0
VELOCIDAD_HUIDA = 5.5
RADIO_PATRULLA = 10
DISTANCIA_VISION = 28
RANGO_ATAQUE = 16
TIEMPO_OLVIDO = 4
VIDA_PARA_HUIR = 30
VIDA_PARA_VOLVER = 60
REGENERACION_BOT = 6
DISTANCIA_HUIDA = 14
BOT_DANO = 7
BOT_CADENCIA = 0.7
BOT_PUNTERIA = 0.75
# La IA decide cada INTERVALO_IA segundos, no en cada cuadro
INTERVALO_IA = 0.2
# Cuántas búsquedas de camino A* se resuelven como máximo por cuadro
RUTAS_POR_CUADRO = 1
MAXIMO_NODOS_RUTA = 500
INTERVALO_RUTA = 0.6
SUBIDA_MAXIMA = 1
CAIDA_MAXIMA = 3

# Red local
# 127.0.0.1 es la propia computadora. Para jugar con otra, escribe en el
# menú la IP de la computadora donde corre el servidor.
IP_SERVIDOR = "127.0.0.1"
PUERTO = 5050
NOMBRE_JUGADOR = "Jugador"
# Veces por segundo que el servidor manda el estado y el cliente su posición
TICKS_POR_SEGUNDO = 20
# Los jugadores remotos se dibujan con este retraso para interpolar
RETRASO_INTERPOLACION = 0.1
RADIO_APARICION_SALA = 40
# Al empezar, las personas aparecen en el aire y planean hasta el suelo
ALTURA_APARICION = 28
VELOCIDAD_PLANEO = 5

# Emparejamiento
CAPACIDAD_SALA = 6
# Con al menos estos jugadores listos, la partida puede empezar sin llenar
MINIMO_HUMANOS = 2
# Si la sala no se llena en este tiempo, los lugares vacíos son bots
TIEMPO_RELLENO = 20
CUENTA_REGRESIVA = 5
TIEMPO_VOLVER_LOBBY = 8
# Cada cuánto se manda a la sala quién está y quién está listo
INTERVALO_SALA = 0.5
NOMBRES_BOTS = ["Bot Ámbar", "Bot Cobalto", "Bot Jade", "Bot Ónix",
                "Bot Rubí", "Bot Topacio", "Bot Zafiro"]

# Zona que se cierra: cada fase es (segundos de espera, radio al que se
# cierra, segundos que tarda en cerrarse, daño por segundo fuera de ella)
RADIO_ZONA_INICIAL = 70
FASES_ZONA = [
    (25, 45, 20, 2),
    (20, 26, 18, 4),
    (15, 12, 15, 7),
    (10, 0, 20, 12),
]
ALTURA_MURO_ZONA = 60

# Cofres repartidos por el mapa
CANTIDAD_COFRES = 14
RADIO_COFRES = 60
DISTANCIA_ABRIR = 2.5
# Lo que puede salir de un cofre: (arma, balas para la reserva)
BOTINES = [("Rifle", 24), ("Rifle", 36), ("Lanzacohetes", 2),
           ("Lanzacohetes", 3)]

# Progresión del jugador
XP_POR_PARTIDA = 50
XP_POR_ELIMINACION = 100
XP_POR_VICTORIA = 300
XP_POR_NIVEL = 500

# Minimapa
TAMANO_MINIMAPA = 96
INTERVALO_MINIMAPA = 0.5

# Interfaz
INTERVALO_FPS = 0.5
INTERVALO_INFO = 0.25
COLOR_PANEL = color.rgba(0.05, 0.07, 0.12, 0.85)
COLOR_BOTON = color.rgb(0.16, 0.38, 0.62)
COLOR_TITULO = color.rgb(1, 0.82, 0.3)

# Ajustes que el jugador puede cambiar desde el menú
SENSIBILIDAD_MINIMA = 10
SENSIBILIDAD_MAXIMA = 100
CAMPO_VISION_MINIMO = 60
CAMPO_VISION_MAXIMO = 110
DISTANCIA_MINIMA = 2
DISTANCIA_MAXIMA = 6

# Luz, sombras y niebla
DIRECCION_SOL = Vec3(0.6, -1, 0.8)
COLOR_SOL = color.rgb(0.8, 0.78, 0.72)
# Las sombras son lo que más cuesta dibujar. En una computadora modesta,
# ponlas en False para ganar cuadros por segundo.
SOMBRAS = True
RESOLUCION_SOMBRAS = 1024
# Lecturas del mapa de sombras por lado y por píxel: con 2 son 2 x 2 = 4
# en lugar de las 4 x 4 = 16 del shader original
MUESTRAS_SOMBRA = 2
COLOR_SOMBRA = color.rgba(0.1, 0.12, 0.2, 0.45)
TAMANO_ZONA_SOMBRAS = 56
INTERVALO_SOMBRAS = 1.0
COLOR_NIEBLA = color.rgb(0.62, 0.74, 0.86)
INICIO_NIEBLA = 36
FIN_NIEBLA = 62
