import asyncio
import logging
import numpy as np
import sounddevice as sd
from aiortc import MediaStreamTrack

logger = logging.getLogger(__name__)

SAMPLE_RATE = 48000
CHANNELS = 1


class AudioReceiver:
    """Принимает AudioFrame от удалённого пира и воспроизводит через динамики."""

    def __init__(self):
        self._output_stream = sd.OutputStream(
            samplerate=SAMPLE_RATE,
            channels=CHANNELS,
            dtype=np.int16,
        )
        self._output_stream.start()
        self._task: asyncio.Task | None = None
        logger.info("AudioReceiver started")

    async def handle_track(self, track: MediaStreamTrack):
        """Бесконечно читает кадры из входящего трека и воспроизводит их."""
        logger.info(f"Receiving audio track: {track.kind}")
        try:
            while True:
                frame = await track.recv()
                # Конвертируем AudioFrame в numpy-массив
                audio_array = frame.to_ndarray()
                # Приводим к int16 и моно
                if audio_array.ndim > 1:
                    audio_array = audio_array.mean(axis=0)
                audio_int16 = audio_array.astype(np.int16)
                self._output_stream.write(audio_int16)
        except asyncio.CancelledError:
            logger.info("AudioReceiver cancelled")
        except Exception as e:
            logger.error(f"AudioReceiver error: {e}")
        finally:
            self.stop()

    def start(self, track: MediaStreamTrack):
        """Запускает обработку трека в фоне."""
        self._task = asyncio.create_task(self.handle_track(track))

    def stop(self):
        if self._task and not self._task.done():
            self._task.cancel()
        if self._output_stream:
            self._output_stream.stop()
            self._output_stream.close()
        logger.info("AudioReceiver stopped")