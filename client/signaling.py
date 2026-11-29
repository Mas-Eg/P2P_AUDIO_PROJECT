import json
import logging

from websockets.asyncio.client import connect

logger = logging.getLogger(__name__)


class SignalingClient:
    """Small WebSocket client for SDP offer/answer exchange."""

    def __init__(self, url: str):
        self.url = url
        self._ws = None

    async def connect(self):
        self._ws = await connect(
            self.url,
            ping_interval=20,
            ping_timeout=20,
            max_size=1_000_000,
        )
        logger.info("Connected to signaling server: %s", self.url)

    async def send(self, message: dict):
        if self._ws is None:
            raise RuntimeError("Signaling socket is not connected")
        await self._ws.send(json.dumps(message))

    async def listen(self, on_message):
        if self._ws is None:
            raise RuntimeError("Signaling socket is not connected")

        async for raw in self._ws:
            message = json.loads(raw)
            await on_message(message)

    async def close(self):
        if self._ws is not None:
            await self._ws.close()
            self._ws = None
