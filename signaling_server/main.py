
import json
import logging

from fastapi import FastAPI, WebSocket, WebSocketDisconnect

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI()

rooms: dict[str, dict[str, WebSocket]] = {}


@app.websocket("/ws/{room_id}/{client_id}")
async def signaling_endpoint(
    websocket: WebSocket,
    room_id: str,
    client_id: str,
):
    room = rooms.setdefault(room_id, {})

    if client_id in room or len(room) >= 2:
        await websocket.close(
            code=1008,
            reason="Room full or client_id already used",
        )
        return

    await websocket.accept()
    room[client_id] = websocket

    logger.info(
        "Client %s joined room %s",
        client_id,
        room_id,
    )

    for peer_id, peer_ws in list(room.items()):
        if peer_id != client_id:
            await peer_ws.send_json({
                "type": "peer_joined",
                "peer_id": client_id,
            })

    try:
        while True:
            raw = await websocket.receive_text()

            try:
                message = json.loads(raw)
            except json.JSONDecodeError:
                await websocket.send_json({
                    "type": "error",
                    "message": "Invalid JSON",
                })
                continue

            if not isinstance(message, dict):
                await websocket.send_json({
                    "type": "error",
                    "message": "Message must be a JSON object",
                })
                continue

            msg_type = message.get("type")

            if msg_type == "join":
                continue

            for peer_id, peer_ws in list(room.items()):
                if peer_id == client_id:
                    continue

                try:
                    await peer_ws.send_text(raw)
                except Exception:
                    logger.exception(
                        "Could not relay message to %s",
                        peer_id,
                    )

    except WebSocketDisconnect:
        logger.info(
            "Client %s disconnected from room %s",
            client_id,
            room_id,
        )

    finally:
        current_room = rooms.get(room_id)

        if current_room is not None:
            current_room.pop(client_id, None)

            for peer_ws in list(current_room.values()):
                try:
                    await peer_ws.send_json({
                        "type": "peer_left",
                        "peer_id": client_id,
                    })
                except Exception:
                    logger.exception(
                        "Could not notify peer about disconnect"
                    )

            if not current_room:
                rooms.pop(room_id, None)
