# Python P2P Voice Chat

Минималистичный голосовой чат на Python, работающий по технологии WebRTC (Peer-to-Peer). 
Проект представляет собой: установление стабильного двустороннего аудиосоединения между двумя клиентами без использования медиасерверов.

## 🛠 Технологический стек

*   **Язык:** Python 3.11+
*   **WebRTC:** [aiortc](https://github.com/aiortc/aiortc) (асинхронная реализация WebRTC)
*   **Сигнализация:** FastAPI + Uvicorn (WebSocket)
*   **Захват/воспроизведение звука:** `sounddevice` + `numpy`
*   **Кодеки:** Opus (встроен в WebRTC)

## 📂 Структура проекта

```text
p2p-voice-chat/
├── pyproject.toml          # Конфигурация пакета (для pip install -e .)
├── requirements.txt        # Зависимости проекта
├── README.md               # Документация
├── shared/
│   ├── __init__.py
│   └── messages.py         # Pydantic-схемы сигнальных сообщений
├── signaling_server/
│   ├── __init__.py
│   └── main.py             # WebSocket-сервер для обмена SDP и ICE
└── client/
    ├── __init__.py
    ├── main.py             # Точка входа, управление RTCPeerConnection
    ├── audio_track.py      # Захват микрофона (MediaStreamTrack)
    ├── audio_receiver.py   # Воспроизведение входящего аудио
    └── signaling.py        # WebSocket-клиент
⚙️ Установка и настройка
1. Системные требования
Windows: Ничего дополнительно устанавливать не нужно (библиотеки идут в комплекте с пакетами).

Linux: Требуется библиотека PortAudio: sudo apt install libportaudio2

macOS: brew install portaudio

2. Установка зависимостей
Все команды выполняются из корня проекта (где лежит pyproject.toml).

bash
# 1. Создаем виртуальное окружение
python -m venv .venv

# 2. Активируем его
# Windows:
.venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

# 3. Устанавливаем зависимости
pip install -r requirements.txt

# 4. Устанавливаем проект в editable-режиме (КРИТИЧЕСКИ ВАЖНО)
pip install -e .
🚀 Запуск
Для тестирования потребуется 3 терминала (все они должны работать внутри активированного виртуального окружения .venv).

Терминал 1: Запуск сигнального сервера
Сервер принимает WebSocket-подключения и передает SDP-офферы/ответы между клиентами. Аудио через него не идет.

bash
python -m uvicorn signaling_server:app --host 0.0.0.0 --port 8765
Терминал 2: Клиент "Alice"
bash
python -m client.main room1 alice localhost:8765
Терминал 3: Клиент "Bob"
bash
python -m client.main room1 bob localhost:8765