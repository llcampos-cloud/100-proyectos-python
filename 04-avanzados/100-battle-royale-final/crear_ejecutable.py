"""Crea un ejecutable de Último Bloque con PyInstaller.

Desde esta carpeta:

    pip install pyinstaller==6.22.3
    python crear_ejecutable.py

El resultado queda en dist/UltimoBloque. Esa carpeta completa es el juego:
se puede copiar a otra computadora con el mismo sistema operativo, sin
instalar Python.
"""

# PyInstaller junta tu programa, el intérprete de Python y todas las
# bibliotecas que usa en una carpeta con un ejecutable. Se puede usar desde
# la terminal o, como aquí, llamándolo desde Python con una lista de
# opciones.
import PyInstaller.__main__

OPCIONES = [
    "main.py",
    "--name=UltimoBloque",
    # Borra sin preguntar lo que haya quedado de una construcción anterior
    "--noconfirm",
    # Sin ventana de terminal detrás del juego
    "--windowed",
    # Ursina y Panda3D cargan modelos, texturas, fuentes, shaders y
    # complementos desde sus propias carpetas mientras el juego corre.
    # PyInstaller no los descubre solo, así que se le pide copiar todo.
    "--collect-all=ursina",
    "--collect-all=panda3d",
    "--collect-all=opensimplex",
]


def main():
    """Llama a PyInstaller con las opciones de este juego."""
    print("Creando el ejecutable; puede tardar unos minutos...")
    PyInstaller.__main__.run(OPCIONES)
    print("Listo: el juego está en dist/UltimoBloque")


if __name__ == "__main__":
    main()
