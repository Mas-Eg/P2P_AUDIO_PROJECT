"""
WebSocket signaling server for P2P voice chat.

Сервер выполняет только одну задачу: пересылает SDP-офферы,
SDP-ответы и ICE-кандидаты между двумя участниками комнаты.
Аудиопоток через него не идёт — он передаётся напрямую через WebRTC.
"""

from .main import app

__all__ = ["app"]
__version__ = "0.1.0"