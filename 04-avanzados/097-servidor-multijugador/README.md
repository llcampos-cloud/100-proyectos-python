# 097 Servidor multijugador

Séptimo paso de Último Bloque. Ahora puedes jugar contra tus amigos en la
red local. Una computadora ejecuta el servidor y todas, incluida esa, se
conectan desde el menú Multijugador. Todos ven el mismo mundo, lo que uno
construye o destruye aparece para los demás y cada eliminación cuenta: el
primero en llegar a 5 eliminaciones gana la ronda, y a los pocos segundos
empieza otra. El modo de un jugador contra bots sigue disponible en
"Jugar solo".

## Arquitectura

| Archivo | Responsabilidad |
|---|---|
| `servidor.py` | Programa aparte: acepta jugadores, aplica las reglas y reparte el estado |
| `red.py` | Mensajes JSON por TCP y el cliente con su hilo de recepción |
| `partida_red.py` | Lado del cliente de una partida en red: aplica cada mensaje |
| `remotos.py` | Avatares de los demás jugadores con interpolación, y cohetes visuales |
| `fisica.py` | Raycast, rayo contra caja y explosión, sin Ursina, para cliente y servidor |
| `datos_mundo.py` | El mundo del servidor: solo bloques, sin mallas |
| `juego.py` | Máquina de estados, ahora con la pantalla de conexión y la partida en red |
| `menus.py` | Pantallas, ahora con la de conexión |
| `config.py` | Valores ajustables, ahora con IP, puerto y datos de la red |
| `mundo.py`, `chunk.py`, `terreno.py` | El mundo del cliente: chunks, mallas y terreno |
| `jugador.py`, `armas.py`, `equipo.py`, `construccion.py` | Jugador, armas y construcción |
| `ia.py`, `rutas.py` | Bots del modo de un jugador |
| `interfaz.py`, `ajustes.py` | HUD y ajustes |
| `main.py` | Punto de entrada del juego |

El servidor es la autoridad. Los clientes solo dicen qué hicieron: dónde
están, que dispararon hacia tal dirección o que pusieron un bloque. El
servidor revisa si es posible y decide el resultado. Así, aunque alguien
modifique su juego, no puede inventar que le dio a otro jugador.

## Qué se agregó

- El servidor, el cliente de red y la partida en red.
- El raycast y la explosión pasaron de `mundo.py` a `fisica.py`, que no usa
  Ursina, para que el servidor calcule exactamente lo mismo que el cliente.
- `mundo.py` puede cambiar de semilla para generar el mundo del servidor, y
  guarda los cambios que llegan para chunks que aún no se cargan.
- Las armas, la construcción y el daño por caída, en red, avisan al servidor
  en lugar de aplicar el resultado ellos mismos.
- El HUD muestra avisos como "Ana eliminó a Beto".

## Cómo instalarlo

En cada computadora, desde esta carpeta:

```bash
pip install -r requirements.txt
```

## Cómo jugar en red local

1. En una computadora, abre una terminal en esta carpeta y ejecuta el
   servidor. Te dirá su IP en la red local:

   ```bash
   python servidor.py
   ```

   También puedes elegir puerto y semilla: `python servidor.py 5050 1234`.

2. En cada computadora, incluida la del servidor, ejecuta el juego con
   `python main.py`, entra a Multijugador, escribe la IP del servidor (o
   `127.0.0.1` en la misma computadora), el puerto y tu nombre, y pulsa
   Conectar.

Todas las computadoras deben estar en la misma red. La primera vez que
ejecutes el servidor, el firewall de Windows puede preguntarte si permites
que Python se comunique en la red: acepta para redes privadas. Si los demás
no logran conectarse, revisa que el firewall permita Python o el puerto que
elegiste.

Para jugar solo: `python main.py` y "Jugar solo".

## Controles

| Acción | Control |
|---|---|
| Moverte | W, A, S, D |
| Mirar y apuntar | Mouse |
| Saltar o nadar | Espacio |
| Elegir arma o pieza | 1 Rifle, 2 Lanzacohetes, 3 a 6 piezas |
| Disparar / recargar | Clic izquierdo / R |
| Romper / construir | Mantener clic izquierdo / clic derecho, con una pieza elegida |
| Cambiar material | Q y E |
| Menú de pausa | Esc (en red la partida sigue) |

## Qué vas a practicar

En este proyecto vas a usar `socket`, la conexión de red de Python. TCP
funciona como una llamada: se conecta una vez y los datos llegan completos
y en orden, pero como un flujo continuo de bytes. Por eso cada mensaje es un
diccionario convertido a texto con `json` y terminado en un salto de línea,
y quien lee junta los bytes hasta encontrar ese salto.

El servidor tiene un hilo que acepta conexiones y uno por cliente que lee
sus mensajes, y todos dejan lo que reciben en una sola cola. Un único hilo
aplica las reglas, así nunca hay dos hilos cambiando los mismos datos. En
el cliente, un hilo recibe y el hilo principal aplica, porque solo él puede
tocar la escena.

El servidor manda el estado 20 veces por segundo, pero la pantalla se dibuja
unas 60. Si los demás jugadores saltaran al último dato recibido, se
moverían a tirones. Por eso se dibujan un instante en el pasado, cuando casi
siempre hay un dato antes y otro después, y se calcula el punto intermedio:
eso es interpolar.

Símbolos y sintaxis nuevos: los módulos `socket` y `json` con
`create_connection()`, `bind()`, `listen()`, `accept()`, `sendall()`,
`recv()`, `json.dumps()` y `json.loads()`; `encode()` y `decode()`,
`str.partition()`, `dict.setdefault()`, `tuple()`, `time.monotonic()`,
`time.perf_counter()`, `lerp()`, `InputField` y `try` / `except
KeyboardInterrupt`.
