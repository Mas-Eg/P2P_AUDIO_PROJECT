import asyncio
import logging
import queue

import numpy as np
import sounddevice as sd
from av import AudioResampler
from aiortc import MediaStreamTrack

logger = logging.getLogger(__name__)

SAMPLE_RATE = 48_000
CHANNELS = 1
OUTPUT_BLOCK_SAMPLES = 480            # 10 ms device callback blocks
PLAYBACK_QUEUE_FRAMES = 6             # up to 120 ms queued decoded audio


class AudioReceiver:
    """
    Receive decoded WebRTC frames asynchronously.
    A dedicated sounddevice callback consumes PCM from a bounded queue;
    it never blocks the asyncio event loop.
    """

    def __init__(self, device=None):
        self._queue: queue.Queue[np.ndarray] = queue.Queue(
            maxsize=PLAYBACK_QUEUE_FRAMES
        )
        self._task: asyncio.Task | None = None
        self._closed = False
        self._current = np.empty(0, dtype=np.int16)
        self._current_offset = 0
        self._underflow_callbacks = 0

        self._output_stream = sd.OutputStream(
            device=device,
            samplerate=SAMPLE_RATE,
            channels=CHANNELS,
            dtype="int16",
            blocksize=OUTPUT_BLOCK_SAMPLES,
            latency="low",
            callback=self._output_callback,
        )
        self._output_stream.start()
        logger.info("Playback started: %s Hz, mono", SAMPLE_RATE)

    def _output_callback(self, outdata, frames, time_info, status):
        # PortAudio calls this on its own audio thread.
        if status:
            logger.warning("Playback callback status: %s", status)

        outdata.fill(0)
        written = 0

        while written < frames:
            if self._current_offset >= self._current.size:
                try:
                    self._current = self._queue.get_nowait()
                    self._current_offset = 0
                except queue.Empty:
                    self._underflow_callbacks += 1
                    break

            available = self._current.size - self._current_offset
            count = min(frames - written, available)
            outdata[written:written + count, 0] = self._current[
                self._current_offset:self._current_offset + count
            ]
            self._current_offset += count
            written += count

    def _enqueue_audio(self, samples: np.ndarray):
        if samples.size == 0:
            return

        # Copy because PyAV-owned frame memory may be reused.
        chunk = np.asarray(samples, dtype=np.int16).reshape(-1).copy()
        try:
            self._queue.put_nowait(chunk)
        except queue.Full:
            # Keep the newest audio; stale playback is worse than a short gap.
            try:
                self._queue.get_nowait()
            except queue.Empty:
                pass
            try:
                self._queue.put_nowait(chunk)
            except queue.Full:
                logger.debug("Playback queue remained full; dropping frame")

    async def handle_track(self, track: MediaStreamTrack):
        logger.info("Receiving remote %s track", track.kind)
        resampler = AudioResampler(
            format="s16",
            layout="mono",
            rate=SAMPLE_RATE,
        )

        try:
            while not self._closed:
                frame = await track.recv()
                for converted in resampler.resample(frame):
                    # AudioResampler guarantees the requested format/layout/rate.
                    samples = converted.to_ndarray().reshape(-1)
                    self._enqueue_audio(samples)
        except asyncio.CancelledError:
            raise
        except Exception:
            if not self._closed:
                logger.exception("Remote audio receive failed")
        finally:
            logger.info("Remote audio track processing ended")

    def start(self, track: MediaStreamTrack):
        if self._task and not self._task.done():
            logger.warning("Audio receiver is already running")
            return
        self._task = asyncio.create_task(self.handle_track(track))

    async def stop(self):
        if self._closed:
            return
        self._closed = True

        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

        if self._output_stream:
            try:
                self._output_stream.stop()
            finally:
                self._output_stream.close()
        logger.info(
            "Playback stopped; callback underflows=%d",
            self._underflow_callbacks,
        )
