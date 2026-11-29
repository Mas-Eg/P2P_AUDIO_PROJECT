import asyncio
import logging
import queue
from fractions import Fraction

import numpy as np
import sounddevice as sd
from aiortc import MediaStreamTrack
from av import AudioFrame

logger = logging.getLogger(__name__)

SAMPLE_RATE = 48_000
CHANNELS = 1
FRAME_SAMPLES = 960                 # 20 ms at 48 kHz
CAPTURE_QUEUE_FRAMES = 3            # at most 60 ms of queued microphone audio


class MicrophoneAudioTrack(MediaStreamTrack):
    """Capture microphone audio and expose it as timestamped 48 kHz mono PCM."""

    kind = "audio"

    def __init__(self, device=None):
        super().__init__()
        self._loop = asyncio.get_running_loop()
        self._queue: queue.Queue[np.ndarray] = queue.Queue(
            maxsize=CAPTURE_QUEUE_FRAMES
        )
        self._ready = asyncio.Event()
        self._timestamp = 0
        self._closed = False

        self._stream = sd.InputStream(
            device=device,
            samplerate=SAMPLE_RATE,
            channels=CHANNELS,
            dtype="int16",
            blocksize=FRAME_SAMPLES,
            latency="low",
            callback=self._audio_callback,
        )
        self._stream.start()
        logger.info("Microphone started: %s Hz, mono, 20 ms frames", SAMPLE_RATE)

    def _audio_callback(self, indata, frames, time_info, status):
        # This callback runs on PortAudio's audio thread. Keep it short:
        # no logging-heavy work, blocking calls, or asyncio.Queue operations.
        if status:
            logger.warning("Microphone callback status: %s", status)

        if self._closed:
            return

        chunk = np.asarray(indata, dtype=np.int16).reshape(-1).copy()
        if chunk.size == 0:
            return

        try:
            self._queue.put_nowait(chunk)
        except queue.Full:
            # Prefer fresh speech over stale queued speech.
            try:
                self._queue.get_nowait()
            except queue.Empty:
                pass
            try:
                self._queue.put_nowait(chunk)
            except queue.Full:
                return

        try:
            self._loop.call_soon_threadsafe(self._ready.set)
        except RuntimeError:
            # Event loop is already shutting down.
            pass

    async def recv(self) -> AudioFrame:
        while True:
            if self._closed:
                raise asyncio.CancelledError

            try:
                samples = self._queue.get_nowait()
            except queue.Empty:
                self._ready.clear()
                # Re-check after clear to avoid a lost wake-up.
                try:
                    samples = self._queue.get_nowait()
                except queue.Empty:
                    await self._ready.wait()
                    continue

            frame = AudioFrame.from_ndarray(
                samples.reshape(1, -1),
                format="s16",
                layout="mono",
            )
            frame.sample_rate = SAMPLE_RATE
            frame.pts = self._timestamp
            frame.time_base = Fraction(1, SAMPLE_RATE)
            self._timestamp += samples.size
            return frame

    def stop(self):
        if self._closed:
            return
        self._closed = True
        super().stop()
        try:
            self._loop.call_soon_threadsafe(self._ready.set)
        except RuntimeError:
            pass
        if self._stream:
            try:
                self._stream.stop()
            finally:
                self._stream.close()
        logger.info("Microphone stopped")
