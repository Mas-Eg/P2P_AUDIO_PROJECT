import asyncio
import logging
import numpy as np
import sounddevice as sd
from aiortc import MediaStreamTrack
from av import AudioFrame

logger = logging.getLogger(__name__)

# Параметры аудио (совместимы с Opus)
SAMPLE_RATE = 48000
CHANNELS = 1
DTYPE = np.int16
FRAME_SAMPLES = 960  # 20 мс при 48 кГц


class MicrophoneAudioTrack(MediaStreamTrack):
    """Захватывает аудио с микрофона и отдаёт его WebRTC как AudioFrame."""

    kind = "audio"

    def __init__(self):
        super().__init__()
        self._queue: asyncio.Queue = asyncio.Queue(maxsize=30)
        self._stream = sd.InputStream(
            samplerate=SAMPLE_RATE,
            channels=CHANNELS,
            dtype=DTYPE,
            blocksize=FRAME_SAMPLES,
            callback=self._audio_callback,
        )
        self._stream.start()
        self._timestamp = 0
        logger.info("MicrophoneAudioTrack started")

    def _audio_callback(self, indata, frames, time, status):
        """Callback из потока sounddevice — кладём данные в очередь."""
        if status:
            logger.warning(f"Audio callback status: {status}")
        try:
            self._queue.put_nowait(indata.copy())
        except asyncio.QueueFull:
            logger.warning("Audio queue full, dropping frame")

    async def recv(self) -> AudioFrame:
        """Возвращает следующий аудиокадр для WebRTC."""
        try:
            audio_data = await self._queue.get()
        except asyncio.CancelledError:
            logger.info("MicrophoneAudioTrack recv cancelled")
            raise

        # Создаём AudioFrame из numpy-массива
        frame = AudioFrame.from_ndarray(
            audio_data.reshape(1, -1),  # shape: (channels, samples)
            format="s16",
            layout="mono",
        )
        frame.sample_rate = SAMPLE_RATE
        frame.pts = self._timestamp
        frame.time_base = 1 / SAMPLE_RATE
        self._timestamp += FRAME_SAMPLES

        return frame

    def stop(self):
        super().stop()
        if self._stream:
            self._stream.stop()
            self._stream.close()
        logger.info("MicrophoneAudioTrack stopped")