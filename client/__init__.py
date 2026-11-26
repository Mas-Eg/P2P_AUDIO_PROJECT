"""
WebRTC P2P voice chat client.

Пакет содержит:
- MicrophoneAudioTrack — захват аудио с микрофона
- AudioReceiver       — воспроизведение входящего аудио
- SignalingClient     — WebSocket-клиент для сигнализации
- P2PVoiceClient      — основной класс, управляющий RTCPeerConnection
"""

from .audio_track import MicrophoneAudioTrack
from .audio_recover import AudioReceiver
from .signaling import SignalingClient
from .main import P2PVoiceClient

__all__ = [
    "MicrophoneAudioTrack",
    "AudioReceiver",
    "SignalingClient",
    "P2PVoiceClient",
]
__version__ = "0.1.0"