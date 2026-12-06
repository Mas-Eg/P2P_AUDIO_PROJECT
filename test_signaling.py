import asyncio
from websockets.asyncio.client import connect


async def main():
    url = "ws://127.0.0.1:8765/ws/test-room/test-client"

    print(f"Connecting to: {url}")

    try:
        async with connect(url, open_timeout=5) as ws:
            print("WebSocket connection successful!")

            await ws.send('{"type": "test"}')
            print("Test message sent")

    except Exception as exc:
        print(f"Connection failed: {type(exc).__name__}: {exc}")


if __name__ == "__main__":
    asyncio.run(main())