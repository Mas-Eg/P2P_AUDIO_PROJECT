
import asyncio
import logging
import os
import socket
import struct

from dataclasses import dataclass


# STUN protocol constants (RFC 5389)
MAGIC_COOKIE = 0x2112A442

BINDING_REQUEST = 0x0001
BINDING_SUCCESS_RESPONSE = 0x0101

ATTR_XOR_MAPPED_ADDRESS = 0x0020
ATTR_SOFTWARE = 0x8022

HEADER_FORMAT = "!HHI12s"
HEADER_SIZE = struct.calcsize(HEADER_FORMAT)

SOFTWARE_NAME = b"P2P-AUDIO-STUN/1.0"

logger = logging.getLogger("stun_server")


@dataclass(frozen=True)
class StunMessage:
    message_type: int
    transaction_id: bytes
    attributes: bytes


def encode_attribute(attribute_type: int, value: bytes) -> bytes:

    length = len(value)

    padding = (4 - length % 4) % 4

    return (
        struct.pack("!HH", attribute_type, length)
        + value
        + b"\x00" * padding
    )


def encode_xor_mapped_address(
    address: tuple,
    transaction_id: bytes,
) -> bytes:

    ip = address[0]
    port = address[1]

    packed_ip = socket.inet_pton(
        socket.AF_INET if ":" not in ip else socket.AF_INET6,
        ip,
    )

    xor_port = port ^ (MAGIC_COOKIE >> 16)

    if len(packed_ip) == 4:
        family = 0x01
        xor_ip = struct.pack("!I", MAGIC_COOKIE)

    else:
        family = 0x02
        xor_ip = struct.pack("!I", MAGIC_COOKIE) + transaction_id

    xor_address = bytes(
        a ^ b for a, b in zip(packed_ip, xor_ip)
    )

    return (
        struct.pack("!BBH", 0, family, xor_port)
        + xor_address
    )


def parse_stun_request(data: bytes) -> StunMessage | None:

    if len(data) < HEADER_SIZE:
        return None

    if len(data) % 4 != 0:
        return None

    try:
        message_type, message_length, cookie, transaction_id = (
            struct.unpack(HEADER_FORMAT, data[:HEADER_SIZE])
        )
    except struct.error:
        return None

    if message_type != BINDING_REQUEST:
        return None

    if cookie != MAGIC_COOKIE:
        return None

    if message_length != len(data) - HEADER_SIZE:
        return None

    if message_length % 4 != 0:
        return None

    return StunMessage(
        message_type=message_type,
        transaction_id=transaction_id,
        attributes=data[HEADER_SIZE:],
    )


def build_binding_success(
    transaction_id: bytes,
    client_address: tuple,
) -> bytes:

    xor_address = encode_xor_mapped_address(
        client_address,
        transaction_id,
    )

    attributes = b"".join([
        encode_attribute(
            ATTR_XOR_MAPPED_ADDRESS,
            xor_address,
        ),
        encode_attribute(
            ATTR_SOFTWARE,
            SOFTWARE_NAME,
        ),
    ])

    header = struct.pack(
        HEADER_FORMAT,
        BINDING_SUCCESS_RESPONSE,
        len(attributes),
        MAGIC_COOKIE,
        transaction_id,
    )

    return header + attributes


class StunProtocol(asyncio.DatagramProtocol):

    def connection_made(
        self,
        transport: asyncio.BaseTransport,
    ) -> None:
        self.transport = transport

        logger.info(
            "STUN server listening on %s",
            transport.get_extra_info("sockname"),
        )

    def datagram_received(
        self,
        data: bytes,
        addr: tuple,
    ) -> None:
        request = parse_stun_request(data)

        if request is None:
            logger.debug(
                "Rejected invalid STUN packet from %s",
                addr,
            )
            return

        response = build_binding_success(
            request.transaction_id,
            addr,
        )

        self.transport.sendto(response, addr)

        logger.debug(
            "Binding response sent to %s",
            addr,
        )

    def error_received(self, exc: Exception) -> None:
        logger.warning("UDP error: %s", exc)

    def connection_lost(self, exc: Exception | None) -> None:
        logger.info("STUN server stopped")


async def main() -> None:
    host = os.getenv("STUN_HOST", "0.0.0.0")
    port = int(os.getenv("STUN_PORT", "3478"))

    logging.basicConfig(
        level=os.getenv("LOG_LEVEL", "INFO"),
        format="%(asctime)s [%(levelname)s] %(message)s",
    )

    loop = asyncio.get_running_loop()

    transport, protocol = await loop.create_datagram_endpoint(
        StunProtocol,
        local_addr=(host, port),
        family=socket.AF_INET,
    )

    try:
        logger.info("STUN server started")

        await asyncio.Future()

    finally:
        transport.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
