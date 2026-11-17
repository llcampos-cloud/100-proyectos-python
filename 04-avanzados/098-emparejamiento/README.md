# 098 Emparejamiento

Octavo paso de Último Bloque. El servidor ahora es dedicado y organiza a
los jugadores en salas de hasta seis. Al conectarte entras a la sala de
espera, donde ves quién está y quién ya pulsó "Estoy listo". Cuando todas
las personas de la sala están listas y son al menos dos, empieza una
cuenta regresiva. Si pasan 20 segundos sin que se junten, los lugares
vacíos se llenan con bots y se juega igual. El primero en llegar a 5
eliminaciones gana, y la sala vuelve al lobby para la siguiente partida.

"Jugar solo" levanta un servidor dentro del mismo juego: entras a una sala
para ti, y en cuanto estás listo se llena de bots.

## Arquitectura

| Archivo | Responsabilidad |
|---|---|
| `servidor.py` | Acepta conexiones, mantiene la cola de emparejamiento y avanza las salas |
| `sala.py` | Una sala: lobby, cuenta regresiva, partida con sus reglas y fin |
| `participantes.py` | `Participante`, y sus clases hijas `JugadorRed` y `BotRed` con la IA |
| `rutas.py` | A* sobre el mapa de alturas, ahora usado por los bots del servidor |
| `datos_mundo.py` | El mundo del servidor, ahora con el mapa de alturas por chunk |
| `fisica.py` | Raycast, rayo contra caja y explosión, sin Ursina |
| `red.py` | Mensajes JSON por TCP y el cliente |
| `partida_red.py` | Lado del cliente: aplica cada mensaje del servidor |
| `remotos.py` | Avatares de personas y bots, con interpolación |
| `juego.py` | Máquina de estados del cliente, con el lobby de la sala |
| `menus.py` | Pantallas, con el lobby que muestra la sala |
| `mundo.py`, `chunk.py`, `terreno.py` | El mundo del cliente |
| `jugador.py`, `armas.py`, `equipo.py`, `construccion.py` | Jugador, armas y construcción |
| `interfaz.py`, `ajustes.py`, `config.py` | HUD, ajustes y valores ajustables |
| `main.py` | Punto de entrada del juego |

## Qué se agregó

- `sala.py` y `participantes.py`. Las reglas de la partida pasaron del
  servidor a cada sala, y el servidor solo empareja.
- Los bots ahora viven en el servidor. `BotRed` tiene la misma máquina de
  estados del proyecto 095, sin Ursina, y puede pelear contra personas y
  contra otros bots. Por eso `ia.py` se quitó del cliente.
- El cálculo de la superficie pasó de la clase `Chunk` a una función de
  `chunk.py`, que usa el mundo del servidor.
- Siempre se juega a través de un servidor, así que las armas ya no hacen
  daño por su cuenta: solo avisan del disparo. El código de daño local se
  quitó.
- La pausa ya no detiene el juego, porque la partida sigue en el servidor:
  solo te quita el control.

## Cómo instalarlo

En cada computadora, desde esta carpeta:

```bash
pip install -r requirements.txt
```

## Cómo jugar

Para jugar solo: `python main.py` y "Jugar solo". Pulsa "Estoy listo" y la
partida empieza tras la cuenta regresiva.

Para jugar en red local:

1. En una computadora, ejecuta el servidor; te dirá su IP en la red:

   ```bash
   python servidor.py
   ```

   Para otro puerto: `python servidor.py 5050`.

2. En cada computadora, ejecuta `python main.py`, entra a Multijugador,
   escribe la IP del servidor (o `127.0.0.1` en la misma computadora), el
   puerto y tu nombre, y pulsa Conectar.
3. En la sala, cada persona pulsa "Estoy listo".

Todas las computadoras deben estar en la misma red. La primera vez, el
firewall de Windows puede preguntarte si permites que Python se comunique:
acepta para redes privadas.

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
| Menú de pausa | Esc |

## Qué vas a practicar

En este proyecto vas a organizar un servidor que atiende a muchos jugadores
a la vez. Quien se conecta entra a una cola, una `deque` como la del
proyecto 072, y en cada tick el servidor saca de ella a cada jugador y lo
pone en la primera sala con lugar, o abre una nueva. Cada sala es una
máquina de estados: espera, cuenta regresiva, partida y fin.

La herencia vuelve a ordenar el código. `Participante` guarda lo que tienen
en común personas y bots: posición, salud y marcador. `JugadorRed` le
agrega una conexión, y `BotRed`, la IA. Las reglas de la sala, como el daño
o quién gana, tratan a todos como participantes, sin preguntar de qué tipo
son.

Símbolos y sintaxis nuevos: la cola de emparejamiento, `getsockname()` y el
puerto 0 para que el sistema elija uno libre, y un servidor que corre en
hilos dentro del mismo programa que el juego.
