
import asyncio
import logging
import os
import sys

from aiortc import (
    RTCPeerConnection,
    RTCConfiguration,
    RTCIceServer,
    RTCSessionDescription,
)

from .audio_track import MicrophoneAudioTrack
from .audio_recover import AudioReceiver
from .signaling import SignalingClient


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

logging.getLogger("aioice").setLevel(logging.WARNING)

logger = logging.getLogger(__name__)


def create_rtc_configuration() -> RTCConfiguration:
    stun_url = os.getenv(
        "P2P_STUN_URL",
        "stun:stun.l.google.com:19302",
    ).strip()

    ice_servers = []

    if stun_url:
        ice_servers.append(
            RTCIceServer(urls=[stun_url])
        )
        logger.info("Using STUN server: %s", stun_url)
    else:
        logger.info("STUN disabled. Using host ICE candidates only.")

    return RTCConfiguration(
        iceServers=ice_servers
    )


class P2PVoiceClient:

    def __init__(
        self,
        room_id: str,
        client_id: str,
        server_host: str = "localhost:8765",
    ):
        self.room_id = room_id
        self.client_id = client_id

        self.configuration = create_rtc_configuration()

        self.pc = RTCPeerConnection(
            configuration=self.configuration
        )

        self.local_track = MicrophoneAudioTrack()
        self.receiver = AudioReceiver()

        self.signaling = SignalingClient(
            f"ws://{server_host}/ws/{room_id}/{client_id}"
        )

        self._remote_track_handled = False
        self._closed = False

        self._setup_peer_connection()

    def _setup_peer_connection(self):
        self.pc.addTrack(self.local_track)

        @self.pc.on("track")
        def on_track(track):
            logger.info(
                "Remote track received: %s",
                track.kind,
            )

            if track.kind == "audio" and not self._remote_track_handled:
                self._remote_track_handled = True
                self.receiver.start(track)

        @self.pc.on("connectionstatechange")
        async def on_connectionstatechange():
            state = self.pc.connectionState

            logger.info(
                "Peer connection state: %s",
                state,
            )

            if state == "failed":
                logger.error("WebRTC connection failed")
            elif state == "connected":
                logger.info("WebRTC connection established")
            elif state == "closed":
                logger.info("WebRTC connection closed")

        @self.pc.on("iceconnectionstatechange")
        async def on_iceconnectionstatechange():
            state = self.pc.iceConnectionState

            logger.info(
                "ICE connection state: %s",
                state,
            )

            if state == "failed":
                logger.error("ICE connection failed")
            elif state == "connected":
                logger.info("ICE connection established")

    async def _create_offer(self):
        offer = await self.pc.createOffer()

        await self.pc.setLocalDescription(offer)

        await self.signaling.send({
            "type": "offer",
            "sdp": self.pc.localDescription.sdp,
        })

        logger.info("SDP offer sent")

    async def _handle_signaling_message(self, message: dict):
        msg_type = message.get("type")

        if msg_type == "peer_joined":
            logger.info("Peer joined; creating SDP offer")

            if self.pc.signalingState == "stable":
                await self._create_offer()

        elif msg_type == "offer":
            logger.info("SDP offer received")

            offer = RTCSessionDescription(
                sdp=message["sdp"],
                type="offer",
            )

            await self.pc.setRemoteDescription(offer)

            answer = await self.pc.createAnswer()

            await self.pc.setLocalDescription(answer)

            await self.signaling.send({
                "type": "answer",
                "sdp": self.pc.localDescription.sdp,
            })

            logger.info("SDP answer sent")

        elif msg_type == "answer":
            logger.info("SDP answer received")

            answer = RTCSessionDescription(
                sdp=message["sdp"],
                type="answer",
            )

            await self.pc.setRemoteDescription(answer)

        elif msg_type == "peer_left":
            logger.info("The other peer left the room")

        elif msg_type == "error":
            logger.error(
                "Signaling server error: %s",
                message.get("message", "Unknown error"),
            )

        else:
            logger.warning(
                "Unknown signaling message: %r",
                msg_type,
            )

    async def run(self):
        try:
            await self.signaling.connect()

            await self.signaling.send({
                "type": "join",
                "client_id": self.client_id,
            })

            logger.info(
                "Joined room %s as %s",
                self.room_id,
                self.client_id,
            )

            await self.signaling.listen(
                self._handle_signaling_message
            )

        finally:
            await self.cleanup()

    async def cleanup(self):
        if self._closed:
            return

        self._closed = True

        logger.info("Cleaning up client resources")

        await self.receiver.stop()

        self.local_track.stop()

        await self.pc.close()

        await self.signaling.close()


async def main():
    if len(sys.argv) < 3:
        print(
            "Usage: python -m client.main "
            "<room_id> <client_id> [server_host]"
        )
        raise SystemExit(1)

    room_id = sys.argv[1]
    client_id = sys.argv[2]

    server_host = (
        sys.argv[3]
        if len(sys.argv) > 3
        else "localhost:8765"
    )

    client = P2PVoiceClient(
        room_id,
        client_id,
        server_host,
    )

    await client.run()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nShutting down...")
