import asyncio
import json
import logging
import websockets
from aiortc import RTCSessionDescription, RTCIceCandidate
from aiortc.sdp import candidate_from_sdp

logger = logging.getLogger(__name__)


class SignalingClient:
    """WebSocket-клиент для обмена SDP и ICE-кандидатами."""

    def __init__(self, url: str):
        self.url = url
        self._ws: websockets.WebSocketClientProtocol | None = None
        self._on_message_callback = None

    async def connect(self):
        self._ws = await websockets.connect(self.url)
        logger.info(f"Connected to signaling server: {self.url}")

    async def send(self, message: dict):
        if self._ws:
            await self._ws.send(json.dumps(message))
            logger.debug(f"Sent: {message['type']}")

    async def listen(self, on_message):
        """Слушает сообщения и передаёт их в callback."""
        self._on_message_callback = on_message
        async for raw in self._ws:
            message = json.loads(raw)
            logger.debug(f"Received: {message.get('type')}")
            await self._on_message_callback(message)

    async def close(self):
        if self._ws:
            await self._ws.close()