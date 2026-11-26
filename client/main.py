import asyncio
import logging
import sys
from aiortc import (
    RTCPeerConnection,
    RTCConfiguration,
    RTCIceServer,
    RTCSessionDescription,
    RTCIceCandidate,
)
from aiortc.sdp import candidate_from_sdp

from audio_track import MicrophoneAudioTrack
from audio_recover import AudioReceiver
from signaling import SignalingClient

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# STUN-сервер для определения публичного IP
ICE_SERVERS = [
    RTCIceServer(urls="stun:stun.l.google.com:19302"),
]


class P2PVoiceClient:
    def __init__(self, room_id: str, client_id: str, server_host: str = "localhost:8765"):
        self.room_id = room_id
        self.client_id = client_id
        self.server_host = server_host

        self.pc = RTCPeerConnection(RTCConfiguration(iceServers=ICE_SERVERS))
        self.local_track = MicrophoneAudioTrack()
        self.receiver = AudioReceiver()
        self.signaling = SignalingClient(
            f"ws://{server_host}/ws/{room_id}/{client_id}"
        )
        self._is_initiator = False
        self._remote_track_handled = False

        self._setup_peer_connection()

    def _setup_peer_connection(self):
        """Настраивает обработчики событий RTCPeerConnection."""
        # Добавляем локальный аудиотрек
        self.pc.addTrack(self.local_track)

        @self.pc.on("icecandidate")
        async def on_icecandidate(candidate: RTCIceCandidate):
            if candidate:
                await self.signaling.send({
                    "type": "candidate",
                    "candidate": candidate.to_sdp(),
                    "sdpMid": candidate.sdpMid,
                    "sdpMLineIndex": candidate.sdpMLineIndex,
                })

        @self.pc.on("track")
        async def on_track(track):
            logger.info(f"Remote track received: {track.kind}")
            if track.kind == "audio" and not self._remote_track_handled:
                self._remote_track_handled = True
                self.receiver.start(track)

        @self.pc.on("connectionstatechange")
        async def on_connectionstatechange():
            logger.info(f"Connection state: {self.pc.connectionState}")
            if self.pc.connectionState == "failed":
                logger.error("Connection failed")
                await self.pc.close()

    async def _handle_signaling_message(self, message: dict):
        """Обрабатывает входящие сигнальные сообщения."""
        msg_type = message.get("type")

        if msg_type == "peer_joined":
            logger.info("Peer joined — creating offer")
            self._is_initiator = True
            await self._create_offer()

        elif msg_type == "offer":
            logger.info("Offer received — creating answer")
            offer = RTCSessionDescription(sdp=message["sdp"], type="offer")
            await self.pc.setRemoteDescription(offer)
            answer = await self.pc.createAnswer()
            await self.pc.setLocalDescription(answer)
            await self.signaling.send({
                "type": "answer",
                "sdp": self.pc.localDescription.sdp,
                "sdpType": self.pc.localDescription.type,
            })

        elif msg_type == "answer":
            logger.info("Answer received")
            answer = RTCSessionDescription(sdp=message["sdp"], type="answer")
            await self.pc.setRemoteDescription(answer)

        elif msg_type == "candidate":
            logger.debug("ICE candidate received")
            candidate = candidate_from_sdp(message["candidate"])
            candidate.sdpMid = message.get("sdpMid")
            candidate.sdpMLineIndex = message.get("sdpMLineIndex")
            await self.pc.addIceCandidate(candidate)

    async def _create_offer(self):
        """Создаёт SDP-оффер и отправляет его второму участнику."""
        offer = await self.pc.createOffer()
        await self.pc.setLocalDescription(offer)
        await self.signaling.send({
            "type": "offer",
            "sdp": self.pc.localDescription.sdp,
            "sdpType": self.pc.localDescription.type,
        })

    async def run(self):
        """Запускает клиент: подключается к сигнализации и слушает."""
        await self.signaling.connect()

        # Отправляем сообщение о присоединении
        await self.signaling.send({"type": "join", "client_id": self.client_id})

        try:
            await self.signaling.listen(self._handle_signaling_message)
        except asyncio.CancelledError:
            pass
        finally:
            await self.cleanup()

    async def cleanup(self):
        """Корректно закрывает все ресурсы."""
        self.receiver.stop()
        self.local_track.stop()
        await self.pc.close()
        await self.signaling.close()
        logger.info("Client cleaned up")


async def main():
    if len(sys.argv) < 4:
        print("Usage: python main.py <room_id> <client_id> [server_host]")
        print("Example: python main.py room1 alice localhost:8765")
        sys.exit(1)

    room_id = sys.argv[1]
    client_id = sys.argv[2]
    server_host = sys.argv[3] if len(sys.argv) > 3 else "localhost:8765"

    client = P2PVoiceClient(room_id, client_id, server_host)
    await client.run()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nShutting down...")