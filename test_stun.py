
import socket
import secrets
import struct
import sys

SERVER = sys.argv[1] if len(sys.argv) > 1 else "192.168.56.1"
PORT = 3478

MAGIC_COOKIE = 0x2112A442
TRANSACTION_ID = secrets.token_bytes(12)


request = struct.pack(
    "!HHI12s",
    0x0001,
    0,
    MAGIC_COOKIE,
    TRANSACTION_ID,
)

sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
sock.settimeout(5)

try:
    sock.sendto(request, (SERVER, PORT))
    response, address = sock.recvfrom(2048)

    if len(response) < 20:
        raise RuntimeError("Слишком короткий ответ")

    msg_type, length, cookie, transaction_id = struct.unpack(
        "!HHI12s", response[:20]
    )

    if msg_type != 0x0101:
        raise RuntimeError(f"Не Binding Success Response: 0x{msg_type:04x}")

    if cookie != MAGIC_COOKIE or transaction_id != TRANSACTION_ID:
        raise RuntimeError("Некорректный заголовок или Transaction ID")

    print("STUN-сервер отвечает!")
    print("Адрес сервера:", address)
    print("Размер ответа:", len(response), "байт")


    offset = 20

    while offset + 4 <= min(20 + length, len(response)):
        attr_type, attr_length = struct.unpack(
            "!HH", response[offset:offset + 4]
        )
        value = response[offset + 4:offset + 4 + attr_length]

        if attr_type == 0x0020 and attr_length == 8:
            family = value[1]

            if family == 0x01:
                xport = struct.unpack("!H", value[2:4])[0]
                port = xport ^ (MAGIC_COOKIE >> 16)

                cookie_bytes = struct.pack("!I", MAGIC_COOKIE)
                ip_bytes = bytes(
                    a ^ b for a, b in zip(value[4:8], cookie_bytes)
                )
                ip = socket.inet_ntoa(ip_bytes)

                print("Внешний адрес, определённый STUN:")
                print(f"{ip}:{port}")
                break

        offset += 4 + ((attr_length + 3) // 4) * 4
    else:
        print("Предупреждение: XOR-MAPPED-ADDRESS не найден")

except socket.timeout:
    print("ОШИБКА: STUN-сервер не ответил за 5 секунд")
except Exception as e:
    print("ОШИБКА:", e)
finally:
    sock.close()
