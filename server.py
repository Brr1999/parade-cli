import json
import asyncio
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse

from game import Game

app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")

# Un juego simple en memoria (para el prototipo local)
GAME_ID = "local"
game = Game(num_players=2)

# Lista de websockets conectados (broadcast simple)
connections = []  # list of dict {"ws": WebSocket, "player_idx": int}
lock = asyncio.Lock()

@app.get("/")
async def index():
    # Sirve el cliente estático
    with open("static/index.html", "r", encoding="utf-8") as f:
        return HTMLResponse(f.read())


async def broadcast_state():
    state = game.get_state()
    message = json.dumps({"type": "state", "state": state})
    to_remove = []
    async with lock:
        for conn in connections:
            ws = conn["ws"]
            try:
                await ws.send_text(message)
            except Exception:
                to_remove.append(conn)
        for r in to_remove:
            if r in connections:
                connections.remove(r)


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    player_idx = None
    async with lock:
        # asignar índice de jugador disponible (0/1) o -1 si espectador
        taken = {c['player_idx'] for c in connections if 'player_idx' in c}
        if 0 not in taken:
            player_idx = 0
        elif 1 not in taken:
            player_idx = 1
        else:
            player_idx = -1  # espectador
        connections.append({"ws": ws, "player_idx": player_idx})

    # Enviar identificador inicial y estado
    await ws.send_text(json.dumps({"type": "hello", "player_idx": player_idx}))
    await broadcast_state()

    try:
        while True:
            text = await ws.receive_text()
            try:
                data = json.loads(text)
            except json.JSONDecodeError:
                await ws.send_text(json.dumps({"type": "error", "message": "invalid json"}))
                continue

            action = data.get("action")
            # Acciones: play, new_game, final_round
            if action == "play":
                if player_idx is None or player_idx == -1:
                    await ws.send_text(json.dumps({"type": "error", "message": "not a player"}))
                    continue
                try:
                    card_index = int(data.get("card_index"))
                    game.play(player_idx, card_index)
                    await broadcast_state()
                except Exception as e:
                    await ws.send_text(json.dumps({"type": "error", "message": str(e)}))

            elif action == "new_game":
                # reiniciar juego
                async with lock:
                    global game
                    game = Game(num_players=2)
                await broadcast_state()

            elif action == "final_round":
                if player_idx is None or player_idx == -1:
                    await ws.send_text(json.dumps({"type": "error", "message": "not a player"}))
                    continue
                try:
                    a = int(data.get("first"))
                    b = int(data.get("second"))
                    game.final_round(player_idx, a, b)
                    await broadcast_state()
                except Exception as e:
                    await ws.send_text(json.dumps({"type": "error", "message": str(e)}))

            elif action == "who_won":
                w = game.winner()
                await ws.send_text(json.dumps({"type": "winner", "winner": w}))

            else:
                await ws.send_text(json.dumps({"type": "error", "message": "unknown action"}))

    except WebSocketDisconnect:
        # quitar conexión
        async with lock:
            to_remove = None
            for c in connections:
                if c['ws'] == ws:
                    to_remove = c
                    break
            if to_remove:
                connections.remove(to_remove)
        await broadcast_state()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True)
