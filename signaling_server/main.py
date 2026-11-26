import asyncio
import json
import logging
from fastapi import FastAPI, WebSocket, WebSocketDisconnect

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app=FastAPI()

rooms: dict[str,list[WebSocket]] = {}

@app.websocket("/ws/{room_id}/{client_id}")
async def signaling_endpoint(websocket: WebSocket, room_id: str, client_id: str):
    await websocket.accept()
    logger.info(f"Client {client_id} connected to room {room_id}")

    if room_id not in rooms:
        rooms[room_id] = []
    rooms[room_id].append(websocket)

    if len(rooms[room_id])==2:
        for ws in rooms[room_id]:
            if ws!=websocket:
                await ws.send_json({"type":"peer_joined","peer_id":client_id})

    try:
        while True:
            raw = await websocket.receive_text()
            message = json.loads(raw)
            logger.info(f"[{room_id}]{client_id}->[{message['type']}]")
            for ws in rooms[room_id]:
                if ws!=websocket:
                    try:
                        await ws.send_text(raw)
                    except Exception as e:
                        logger.warning(f"Client {client_id} disconnected")

    except WebSocketDisconnect:
        logger.info(f"Client {client_id} disconnected")
        rooms[room_id].remove(websocket)
        if not rooms[room_id]:
            del rooms[room_id]

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8765)

#cd signaling_server
#python -m unicorn main:app --host 0.0.0.0 --port 8765
