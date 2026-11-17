"""Una sala del servidor: lobby, cuenta regresiva, partida y fin.

La partida es un battle royale: nadie reaparece, la zona se cierra y gana
quien quede en pie.
"""

import math
import random
import time
from collections import deque
from enum import Enum

import config
from datos_mundo import DatosMundo
from fisica import celdas_de_explosion, rayo_contra_caja, recorrer_rayo
from participantes import BotRed, JugadorRed, Participante
from red import enviar
from zona import Zona


class EstadoSala(Enum):
    """Momentos por los que pasa una sala."""

    ESPERA = "espera"
    CUENTA = "cuenta"
    PARTIDA = "partida"
    FIN = "fin"


class CoheteRed:
    """Cohete que el servidor simula hasta que estalla."""

    def __init__(self, id_cohete: int, autor: Participante, posicion: list,
                 direccion: tuple):
        self.id = id_cohete
        self.autor = autor
        self.posicion = posicion
        self.direccion = direccion
        self.vida = config.COHETE_VIDA


def normalizar(vector: list) -> tuple:
    """Devuelve el vector con largo 1, o (0, 0, 1) si mide cero."""
    largo = math.sqrt(vector[0] ** 2 + vector[1] ** 2 + vector[2] ** 2)
    if largo == 0:
        return (0, 0, 1)
    return (vector[0] / largo, vector[1] / largo, vector[2] / largo)


class Sala:
    """Grupo de participantes que juegan la misma partida."""

    def __init__(self, id_sala: int, nuevo_id, relleno_inmediato: bool):
        self.id = id_sala
        # nuevo_id es una función del servidor que da números únicos, para
        # que un bot nunca tenga el mismo id que un jugador
        self.nuevo_id = nuevo_id
        # En el modo de un jugador no se espera a nadie: los bots entran
        # en cuanto el jugador está listo
        self.relleno_inmediato = relleno_inmediato
        self.participantes = {}
        self.estado = EstadoSala.ESPERA
        self.tiempo_espera = 0.0
        self.cuenta = 0.0
        self.tiempo_fin = 0.0
        self.tiempo_aviso = 0.0
        self.mundo = None
        self.zona = None
        self.cofres = {}
        self.cohetes = []
        self.siguiente_cohete = 1
        self.tiempo_partida = 0.0
        self.rutas_pendientes = deque()

    def humanos(self) -> list:
        """Lista de las personas conectadas en la sala."""
        lista = []
        for participante in self.participantes.values():
            if not participante.es_bot():
                lista.append(participante)
        return lista

    def tiene_lugar(self) -> bool:
        """True si la sala está en el lobby y no está llena."""
        llena = len(self.participantes) >= config.CAPACIDAD_SALA
        return self.estado == EstadoSala.ESPERA and not llena

    def vacia(self) -> bool:
        """True si ya no queda ninguna persona."""
        return len(self.humanos()) == 0

    def agregar(self, jugador: JugadorRed):
        """Mete a un jugador al lobby de la sala."""
        self.participantes[jugador.id] = jugador
        self.difundir({"tipo": "aviso",
                       "texto": f"{jugador.nombre} entró a la sala"})
        self.mandar_sala()

    def quitar(self, jugador: JugadorRed):
        """Saca a un jugador que se desconectó."""
        self.participantes.pop(jugador.id, None)
        self.difundir({"tipo": "aviso", "texto": f"{jugador.nombre} salió"})

    def marcar_listo(self, jugador: JugadorRed, listo: bool):
        """El jugador avisa si está listo para empezar."""
        if self.estado in [EstadoSala.ESPERA, EstadoSala.CUENTA]:
            jugador.listo = listo
            self.mandar_sala()

    def todos_listos(self) -> bool:
        """True si hay personas en la sala y todas están listas."""
        humanos = self.humanos()
        if len(humanos) == 0:
            return False
        for jugador in humanos:
            if not jugador.listo:
                return False
        return True

    def actualizar(self, dt: float):
        """Avanza la sala según su estado."""
        if self.estado == EstadoSala.ESPERA:
            self.esperar(dt)
        elif self.estado == EstadoSala.CUENTA:
            self.contar(dt)
        elif self.estado == EstadoSala.PARTIDA:
            self.jugar(dt)
        else:
            self.tiempo_fin -= dt
            if self.tiempo_fin <= 0:
                self.volver_al_lobby()
        self.tiempo_aviso -= dt
        en_lobby = self.estado in [EstadoSala.ESPERA, EstadoSala.CUENTA]
        if en_lobby and self.tiempo_aviso <= 0:
            self.tiempo_aviso = config.INTERVALO_SALA
            self.mandar_sala()

    def esperar(self, dt: float):
        """Lobby: decide cuándo empezar la cuenta regresiva."""
        self.tiempo_espera += dt
        if not self.todos_listos():
            return
        llena = len(self.participantes) >= config.CAPACIDAD_SALA
        suficientes = len(self.humanos()) >= config.MINIMO_HUMANOS
        espero = self.tiempo_espera >= config.TIEMPO_RELLENO
        if llena or suficientes or espero or self.relleno_inmediato:
            self.rellenar_con_bots()
            self.estado = EstadoSala.CUENTA
            self.cuenta = config.CUENTA_REGRESIVA
            self.mandar_sala()

    def contar(self, dt: float):
        """Cuenta regresiva; si alguien deja de estar listo, se cancela."""
        if not self.todos_listos():
            self.estado = EstadoSala.ESPERA
            self.mandar_sala()
            return
        self.cuenta -= dt
        if self.cuenta <= 0:
            self.empezar()

    def rellenar_con_bots(self):
        """Ocupa los lugares vacíos con bots."""
        nombres = list(config.NOMBRES_BOTS)
        random.shuffle(nombres)
        while len(self.participantes) < config.CAPACIDAD_SALA:
            bot = BotRed(self.nuevo_id(), nombres.pop())
            self.participantes[bot.id] = bot

    def empezar(self):
        """Genera un mundo nuevo, reparte a todos y avisa a los clientes."""
        semilla = random.randint(1, 999999)
        self.mundo = DatosMundo(semilla)
        self.zona = Zona()
        self.cohetes = []
        self.rutas_pendientes.clear()
        self.tiempo_partida = 0.0
        for participante in self.participantes.values():
            participante.eliminaciones = 0
            participante.dano_causado = 0.0
            participante.revivir(self.punto_de_aparicion())
            if not participante.es_bot():
                # Las personas empiezan sin armas y en el aire: planean
                # hasta el suelo y buscan armas en los cofres
                participante.armas = set()
                participante.posicion[1] += config.ALTURA_APARICION
        self.repartir_cofres()
        self.estado = EstadoSala.PARTIDA
        cofres = []
        for id_cofre, posicion in self.cofres.items():
            cofres.append({"id": id_cofre, "pos": posicion})
        for jugador in self.humanos():
            self.mandar(jugador, {"tipo": "inicio", "semilla": semilla,
                                  "pos": jugador.posicion, "cambios": [],
                                  "cofres": cofres,
                                  "total": len(self.participantes)})

    def repartir_cofres(self):
        """Pone cofres en lugares al azar, en tierra firme."""
        self.cofres = {}
        for id_cofre in range(config.CANTIDAD_COFRES):
            angulo = random.uniform(0, 2 * math.pi)
            distancia = random.uniform(4, config.RADIO_COFRES)
            x = math.floor(math.cos(angulo) * distancia)
            z = math.floor(math.sin(angulo) * distancia)
            altura = self.mundo.superficie_en(x, z)
            if altura > config.NIVEL_AGUA:
                self.cofres[id_cofre] = [x + 0.5, altura, z + 0.5]

    def volver_al_lobby(self):
        """Al terminar, saca a los bots y deja a las personas sin listo."""
        for participante in list(self.participantes.values()):
            if participante.es_bot():
                del self.participantes[participante.id]
            else:
                participante.listo = False
        self.estado = EstadoSala.ESPERA
        self.tiempo_espera = 0.0
        self.difundir({"tipo": "volver_lobby"})
        self.mandar_sala()

    def mandar_sala(self):
        """Manda la lista de la sala a quienes están en el lobby."""
        lista = []
        for participante in self.participantes.values():
            lista.append({"nombre": participante.nombre,
                          "listo": participante.listo,
                          "bot": participante.es_bot()})
        faltan = max(0, config.TIEMPO_RELLENO - self.tiempo_espera)
        self.difundir({"tipo": "sala", "id": self.id,
                       "estado": self.estado.value, "jugadores": lista,
                       "capacidad": config.CAPACIDAD_SALA,
                       "cuenta": math.ceil(self.cuenta),
                       "relleno": math.ceil(faltan)})

    def punto_de_aparicion(self) -> list:
        """Un lugar al azar en tierra firme."""
        for _ in range(200):
            angulo = random.uniform(0, 2 * math.pi)
            distancia = random.uniform(0, config.RADIO_APARICION_SALA)
            x = math.floor(math.cos(angulo) * distancia)
            z = math.floor(math.sin(angulo) * distancia)
            altura = self.mundo.superficie_en(x, z)
            if altura > config.NIVEL_AGUA:
                return [x + 0.5, altura, z + 0.5]
        return [0.5, config.ALTURA_MUNDO, 0.5]

    # Partida

    def jugar(self, dt: float):
        """Avanza bots, rutas, cohetes y la zona, y manda el estado."""
        self.tiempo_partida += dt
        for participante in self.participantes.values():
            if participante.es_bot():
                participante.actualizar(self, dt)
        self.procesar_rutas()
        for cohete in list(self.cohetes):
            self.mover_cohete(cohete, dt)
        self.zona.actualizar(dt)
        # La zona hace daño poco a poco a quien está fuera de ella
        dano = self.zona.dano_por_segundo() * dt
        for participante in list(self.participantes.values()):
            fuera = self.zona.esta_fuera(participante.posicion)
            if fuera and not participante.muerto:
                self.danar(participante, dano, None)
        if self.estado == EstadoSala.PARTIDA:
            self.enviar_estado()

    def vivos(self) -> list:
        """Participantes que siguen en pie."""
        lista = []
        for participante in self.participantes.values():
            if not participante.muerto:
                lista.append(participante)
        return lista

    def pedir_ruta(self, bot: BotRed, meta: tuple):
        """Pone a un bot en la fila para calcular su camino."""
        bot.meta = meta
        if bot not in self.rutas_pendientes:
            self.rutas_pendientes.append(bot)

    def procesar_rutas(self):
        """Resuelve pocas búsquedas A* por tick para no frenar al servidor."""
        for _ in range(config.RUTAS_POR_CUADRO):
            if len(self.rutas_pendientes) == 0:
                return
            self.rutas_pendientes.popleft().calcular_ruta(self.mundo)

    def procesar(self, jugador: JugadorRed, mensaje: dict):
        """Aplica un mensaje de juego de un jugador de esta sala."""
        if self.estado != EstadoSala.PARTIDA:
            return
        tipo = mensaje.get("tipo")
        if tipo == "estado" and not jugador.muerto:
            jugador.posicion = mensaje["pos"]
            jugador.rotacion = mensaje["rot"]
        elif tipo == "disparo":
            self.disparo(jugador, mensaje)
        elif tipo == "cohete":
            self.lanzar_cohete(jugador, mensaje)
        elif tipo == "bloques":
            self.cambiar_bloques(jugador, mensaje["cambios"])
        elif tipo == "caida":
            self.danar(jugador, min(float(mensaje["dano"]), 100), None,
                       "una caída")
        elif tipo == "abrir":
            self.abrir_cofre(jugador, mensaje["id"])

    def abrir_cofre(self, jugador: JugadorRed, id_cofre: int):
        """Abre un cofre cercano y le da al jugador un botín al azar."""
        posicion = self.cofres.get(id_cofre)
        if posicion is None or jugador.muerto:
            return
        if math.dist(posicion, jugador.posicion) > config.DISTANCIA_ABRIR + 1:
            return
        del self.cofres[id_cofre]
        arma, balas = random.choice(config.BOTINES)
        jugador.armas.add(arma)
        self.difundir({"tipo": "cofre_abierto", "id": id_cofre})
        self.mandar(jugador, {"tipo": "botin", "arma": arma,
                              "balas": balas})

    def disparo(self, jugador: JugadorRed, mensaje: dict):
        """Revisa un disparo de rifle y decide si alguien recibe daño."""
        # El cliente solo dice desde dónde y hacia dónde disparó; si dijera
        # a quién le dio, un tramposo podría inventar impactos
        ahora = time.monotonic()
        # Solo dispara un arma que de verdad sacó de un cofre
        if jugador.muerto or "Rifle" not in jugador.armas:
            return
        if ahora - jugador.ultimo_disparo < config.RIFLE_CADENCIA * 0.8:
            return
        jugador.ultimo_disparo = ahora
        origen = mensaje["origen"]
        if math.dist(origen, jugador.ojos()) > 2:
            return
        direccion = normalizar(mensaje["direccion"])
        limite = config.RIFLE_ALCANCE
        golpe = recorrer_rayo(self.mundo.material_en, origen, direccion,
                              limite)
        if golpe is not None:
            limite = golpe[2]
        victima = None
        distancia_victima = limite
        for otro in self.participantes.values():
            if otro is not jugador and not otro.muerto:
                minimo, maximo = otro.caja()
                distancia = rayo_contra_caja(origen, direccion, minimo,
                                             maximo)
                if distancia is not None and distancia < distancia_victima:
                    victima = otro
                    distancia_victima = distancia
        if victima is not None:
            altura = origen[1] + direccion[1] * distancia_victima
            dano = config.RIFLE_DANO
            if altura > victima.posicion[1] + 1.45:
                dano *= 2
            derribado = self.danar(victima, dano, jugador)
            self.mandar(jugador, {"tipo": "impacto",
                                  "derribado": derribado})

    def lanzar_cohete(self, jugador: JugadorRed, mensaje: dict):
        """Crea un cohete si ya pasó la espera desde el anterior."""
        ahora = time.monotonic()
        if jugador.muerto or "Lanzacohetes" not in jugador.armas:
            return
        if ahora - jugador.ultimo_cohete < config.COHETE_CADENCIA * 0.8:
            return
        jugador.ultimo_cohete = ahora
        cohete = CoheteRed(self.siguiente_cohete, jugador,
                           list(mensaje["origen"]),
                           normalizar(mensaje["direccion"]))
        self.siguiente_cohete += 1
        self.cohetes.append(cohete)
        self.difundir({"tipo": "cohete", "id": cohete.id,
                       "origen": cohete.posicion,
                       "direccion": list(cohete.direccion)})

    def cambiar_bloques(self, jugador: JugadorRed, lista: list):
        """Aplica bloques construidos o rotos y avisa a los demás."""
        if jugador.muerto or len(lista) > 40:
            return
        cambios = []
        for x, y, z, material in lista:
            cerca = math.dist((x, y, z), jugador.posicion) < 10
            if cerca and 0 <= material < len(config.RESISTENCIA):
                cambios.append(((x, y, z), material))
        self.mundo.cambiar(cambios)
        self.difundir({"tipo": "bloques", "cambios": lista}, jugador)

    def danar(self, victima: Participante, cantidad: float, autor,
              causa: str = "la zona") -> bool:
        """Resta escudo y vida. Devuelve True si la víctima cayó.

        causa es lo que se anuncia cuando no hay un autor, como la zona.
        """
        if victima.muerto or self.estado != EstadoSala.PARTIDA:
            return False
        # El daño real no puede ser mayor que lo que le quedaba
        real = min(cantidad, victima.escudo + victima.vida)
        if autor is not None and autor is not victima:
            autor.dano_causado += real
        absorbido = min(victima.escudo, cantidad)
        victima.escudo -= absorbido
        victima.vida -= cantidad - absorbido
        if victima.vida > 0:
            return False
        victima.vida = 0
        victima.muerto = True
        victima.segundos_vivo = self.tiempo_partida
        nombre_autor = causa
        hay_autor = autor is not None and autor is not victima
        if hay_autor:
            autor.eliminaciones += 1
            nombre_autor = autor.nombre
        self.difundir({"tipo": "aviso",
                       "texto": f"{nombre_autor} eliminó a {victima.nombre}"})
        vivos = self.vivos()
        # El puesto es cuántos seguían en pie, contando a quien cayó
        if not victima.es_bot():
            self.mandar_resultado(victima, False, len(vivos) + 1,
                                  f"Te eliminó {nombre_autor}.")
        if len(vivos) <= 1:
            self.terminar(vivos)
        return True

    def terminar(self, vivos: list):
        """Termina la partida y cuenta el tiempo para volver al lobby."""
        self.estado = EstadoSala.FIN
        self.tiempo_fin = config.TIEMPO_VOLVER_LOBBY
        nombre = "nadie"
        id_ganador = 0
        if len(vivos) == 1:
            ganador = vivos[0]
            nombre = ganador.nombre
            id_ganador = ganador.id
            ganador.segundos_vivo = self.tiempo_partida
            if not ganador.es_bot():
                self.mandar_resultado(ganador, True, 1,
                                      "Fuiste el último en pie.")
        self.difundir({"tipo": "fin", "ganador": nombre,
                       "ganador_id": id_ganador})

    def mandar_resultado(self, jugador: JugadorRed, victoria: bool,
                         puesto: int, detalle: str):
        """Manda a una persona cómo le fue cuando termina su partida."""
        self.mandar(jugador, {"tipo": "resultado", "victoria": victoria,
                              "puesto": puesto,
                              "total": len(self.participantes),
                              "detalle": detalle,
                              "eliminaciones": jugador.eliminaciones,
                              "dano": round(jugador.dano_causado),
                              "segundos": round(jugador.segundos_vivo)})

    def mover_cohete(self, cohete: CoheteRed, dt: float):
        """Avanza un cohete en pasos cortos y lo hace estallar al chocar."""
        cohete.vida -= dt
        recorrido = config.COHETE_VELOCIDAD * dt
        pasos = max(1, math.ceil(recorrido / 0.5))
        tramo = recorrido / pasos
        for _ in range(pasos):
            for eje in range(3):
                cohete.posicion[eje] += cohete.direccion[eje] * tramo
            if self.cohete_choca(cohete):
                self.estallar(cohete)
                return
        if cohete.vida <= 0:
            self.estallar(cohete)

    def cohete_choca(self, cohete: CoheteRed) -> bool:
        """Revisa si el cohete tocó un bloque o a otro participante."""
        x, y, z = cohete.posicion
        material = self.mundo.material_en(math.floor(x), math.floor(y),
                                          math.floor(z))
        if material != config.AIRE and material != config.AGUA:
            return True
        for otro in self.participantes.values():
            if otro is not cohete.autor and not otro.muerto:
                minimo, maximo = otro.caja()
                dentro = True
                for eje in range(3):
                    valor = cohete.posicion[eje]
                    if valor < minimo[eje] or valor > maximo[eje]:
                        dentro = False
                if dentro:
                    return True
        return False

    def estallar(self, cohete: CoheteRed):
        """Rompe bloques, hace daño por distancia y avisa a todos."""
        self.cohetes.remove(cohete)
        # tuple() convierte la lista de la posición en una tupla
        centro = tuple(cohete.posicion)
        cambios = celdas_de_explosion(self.mundo.material_en, centro,
                                      config.RADIO_EXPLOSION)
        self.mundo.cambiar(cambios)
        lista = []
        for posicion, material in cambios:
            lista.append([posicion[0], posicion[1], posicion[2], material])
        self.difundir({"tipo": "explosion", "id": cohete.id,
                       "centro": list(centro), "cambios": lista})
        for otro in list(self.participantes.values()):
            x, y, z = otro.posicion
            distancia = math.dist((x, y + 0.9, z), centro)
            fuerza = max(0, 1 - distancia / config.RADIO_EXPLOSION)
            if fuerza > 0:
                dano = config.COHETE_DANO * fuerza
                if otro is cohete.autor:
                    dano *= config.FACTOR_AUTODANO
                self.danar(otro, dano, cohete.autor)
                if not otro.es_bot():
                    self.mandar(otro, {"tipo": "empuje",
                                       "fuerza": config.EMPUJE_EXPLOSION
                                       * fuerza})

    def enviar_estado(self):
        """Manda a todos dónde está y cómo está cada participante."""
        lista = []
        for participante in self.participantes.values():
            lista.append(participante.datos())
        self.difundir({"tipo": "estado", "jugadores": lista,
                       "zona": self.zona.datos(),
                       "vivos": len(self.vivos())})

    # Mensajes

    def mandar(self, jugador: JugadorRed, mensaje: dict):
        """Manda un mensaje a un jugador; si falla, lo marca desconectado."""
        try:
            enviar(jugador.conexion, mensaje)
        except OSError:
            jugador.desconectado = True

    def difundir(self, mensaje: dict, excepto=None):
        """Manda un mensaje a todas las personas de la sala, menos una."""
        for jugador in self.humanos():
            if jugador is not excepto:
                self.mandar(jugador, mensaje)
