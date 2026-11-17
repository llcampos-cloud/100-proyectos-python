"""Perfil del jugador y ajustes guardados en la carpeta del usuario."""

import json
from dataclasses import asdict, dataclass

# pathlib representa rutas de archivos como objetos. El operador / une
# partes de una ruta, y funciona igual en Windows, macOS y Linux, aunque
# cada sistema use un separador distinto.
from pathlib import Path

import config

# Path.home() es la carpeta del usuario, por ejemplo C:/Users/Ana. Los
# datos se guardan ahí y no en la carpeta del juego, así no se mezclan con
# el código ni terminan en el repositorio.
CARPETA = Path.home() / ".ultimo_bloque"
ARCHIVO_PERFIL = CARPETA / "perfil.json"
ARCHIVO_AJUSTES = CARPETA / "ajustes.json"


def leer_json(archivo: Path) -> dict:
    """Lee un archivo JSON; si no existe o está dañado, devuelve {}."""
    # exists() dice si el archivo está en el disco y read_text() lo lee
    # completo, sin tener que abrirlo y cerrarlo a mano
    if not archivo.exists():
        return {}
    try:
        return json.loads(archivo.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def guardar_json(archivo: Path, datos: dict):
    """Escribe los datos en un archivo JSON, creando la carpeta si falta."""
    # mkdir() crea la carpeta; parents=True crea también las de arriba y
    # exist_ok=True evita un error si ya existía
    archivo.parent.mkdir(parents=True, exist_ok=True)
    # indent=2 deja el JSON ordenado en varias líneas, fácil de leer, y
    # ensure_ascii=False guarda los acentos tal cual en lugar de códigos
    archivo.write_text(json.dumps(datos, indent=2, ensure_ascii=False),
                       encoding="utf-8")


@dataclass
class Perfil:
    """Estadísticas del jugador a lo largo de todas sus partidas."""

    nombre: str = config.NOMBRE_JUGADOR
    partidas: int = 0
    victorias: int = 0
    eliminaciones: int = 0
    experiencia: int = 0
    dano: int = 0
    # 0 significa que todavía no hay partidas
    mejor_puesto: int = 0

    def nivel(self) -> int:
        """Cada XP_POR_NIVEL puntos de experiencia se sube un nivel."""
        return 1 + self.experiencia // config.XP_POR_NIVEL

    def progreso_nivel(self) -> float:
        """Qué tanto falta para el siguiente nivel, de 0 a 1."""
        return (self.experiencia % config.XP_POR_NIVEL) / config.XP_POR_NIVEL

    def registrar_partida(self, resultado: dict) -> int:
        """Suma una partida con su resultado y devuelve la XP que dio."""
        eliminaciones = resultado["eliminaciones"]
        victoria = resultado["victoria"]
        ganada = config.XP_POR_PARTIDA
        ganada += eliminaciones * config.XP_POR_ELIMINACION
        self.partidas += 1
        self.eliminaciones += eliminaciones
        self.dano += resultado["dano"]
        puesto = resultado["puesto"]
        if self.mejor_puesto == 0 or puesto < self.mejor_puesto:
            self.mejor_puesto = puesto
        if victoria:
            self.victorias += 1
            ganada += config.XP_POR_VICTORIA
        self.experiencia += ganada
        self.guardar()
        return ganada

    def guardar(self):
        """Guarda el perfil en la carpeta del usuario."""
        # asdict() convierte el dataclass en un diccionario, listo para JSON
        guardar_json(ARCHIVO_PERFIL, asdict(self))

    def resumen(self) -> str:
        """Una línea con el nivel y las estadísticas principales."""
        partes = [self.nombre, f"Nivel {self.nivel()}",
                  f"{self.victorias} victorias en {self.partidas} partidas",
                  f"{self.eliminaciones} eliminaciones"]
        return "  |  ".join(partes)


def cargar_perfil() -> Perfil:
    """Lee el perfil guardado, o crea uno nuevo si no hay."""
    datos = leer_json(ARCHIVO_PERFIL)
    perfil = Perfil()
    # Solo se copian los campos conocidos, por si el archivo trae otros
    for campo in ["nombre", "partidas", "victorias", "eliminaciones",
                  "experiencia", "dano", "mejor_puesto"]:
        if campo in datos:
            setattr(perfil, campo, datos[campo])
    return perfil
