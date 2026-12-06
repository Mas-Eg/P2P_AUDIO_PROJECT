
import asyncio
import os

from aiortc import RTCPeerConnection, RTCConfiguration, RTCIceServer


async def main():
    stun_url = os.getenv(
        "P2P_STUN_URL",
        "stun:127.0.0.1:3478"
    )

    config = RTCConfiguration(
        iceServers=[
            RTCIceServer(urls=[stun_url])
        ]
    )

    pc = RTCPeerConnection(configuration=config)
    pc.createDataChannel("test")

    try:
        offer = await pc.createOffer()
        await pc.setLocalDescription(offer)

        print("ICE candidates:\n")

        sdp = pc.localDescription.sdp

        for line in sdp.splitlines():
            if line.startswith("a=candidate:"):
                print(line)

        if " typ srflx " in sdp:
            print("\nSUCCESS: STUN candidate (srflx) найден")
        elif " typ relay " in sdp:
            print("\nНайден relay candidate")
        else:
            print("\nSTUN candidate не найден")

    finally:
        await pc.close()


asyncio.run(main())
