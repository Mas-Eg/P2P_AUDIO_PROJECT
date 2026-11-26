"""
Shared message schemas for P2P voice chat signaling.

Этот пакет содержит Pydantic-модели и общие утилиты,
используемые как сигнальным сервером, так и клиентом.
"""

from .messages import SignalingMessage

__all__ = ["SignalingMessage"]
__version__ = "0.1.0"