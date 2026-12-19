"""Source RCON protocol client for executing server commands."""

from __future__ import annotations

import socket
import struct
from dataclasses import dataclass
from enum import IntEnum
from typing import Optional

from csvm.exceptions import RCONAuthError, RCONConnectionError, RCONError

DEFAULT_TIMEOUT = 6.0
MAX_RESPONSE_BYTES = 8192


class RCONPacketType(IntEnum):
    """Source RCON packet type codes."""

    SERVERDATA_RESPONSE_VALUE = 0
    SERVERDATA_EXECCOMMAND = 2
    SERVERDATA_AUTH_RESPONSE = 2
    SERVERDATA_AUTH = 3


@dataclass
class RCONPacket:
    """One Source RCON protocol packet."""

    request_id: int
    ptype: int
    body: str

    def encode(self) -> bytes:
        """Serialise the packet into network bytes."""
        payload = struct.pack("<ii", self.request_id, self.ptype) + self.body.encode("utf-8") + b"\x00\x00"
        return struct.pack("<i", len(payload)) + payload

    @staticmethod
    def decode(data: bytes) -> "RCONPacket":
        """Parse one packet from raw bytes."""
        if len(data) < 12:
            raise RCONError(detail="truncated packet")
        request_id, ptype = struct.unpack("<ii", data[:8])
        body = data[8:-2].decode("utf-8", errors="replace")
        return RCONPacket(request_id=request_id, ptype=ptype, body=body)


class RCONClient:
    """Minimal, dependency free Source RCON client."""

    def __init__(self, host: str, port: int, password: str, timeout: float = DEFAULT_TIMEOUT) -> None:
        self._host = host
        self._port = int(port)
        self._password = password
        self._timeout = timeout
        self._socket: Optional[socket.socket] = None
        self._request_id = 0

    # -- connection management ------------------------------------------------

    def connect(self) -> None:
        """Open the TCP connection and authenticate."""
        if self._socket is not None:
            return
        try:
            sock = socket.create_connection((self._host, self._port), timeout=self._timeout)
            sock.settimeout(self._timeout)
        except OSError as exc:
            raise RCONConnectionError(detail=f"{self._host}:{self._port} {exc}") from exc
        self._socket = sock
        try:
            self._authenticate()
        except (RCONError, OSError):
            self.disconnect()
            raise

    def _authenticate(self) -> None:
        packet = RCONPacket(request_id=self._next_id(), ptype=RCONPacketType.SERVERDATA_AUTH, body=self._password)
        self._send(packet)
        # CS2 may echo an empty RESPONSE_VALUE before the AUTH_RESPONSE.
        self._recv_packet()
        response = self._recv_packet()
        if response.ptype != RCONPacketType.SERVERDATA_AUTH_RESPONSE:
            raise RCONAuthError(detail="unexpected auth response type")
        if response.request_id == -1:
            raise RCONAuthError()

    def disconnect(self) -> None:
        """Close the underlying socket; safe to call repeatedly."""
        if self._socket is not None:
            try:
                self._socket.close()
            except OSError:
                pass
            self._socket = None

    # -- command execution ------------------------------------------------------

    def command(self, command_line: str, *, reconnect: bool = True) -> str:
        """Execute a console command and return the response body."""
        if self._socket is None and reconnect:
            self.connect()
        if self._socket is None:
            raise RCONConnectionError(detail="not connected")
        packet = RCONPacket(request_id=self._next_id(), ptype=RCONPacketType.SERVERDATA_EXECCOMMAND, body=command_line)
        try:
            self._send(packet)
            response = self._recv_packet()
        except (OSError, RCONError) as exc:
            self.disconnect()
            if reconnect:
                self.connect()
                return self.command(command_line, reconnect=False)
            raise RCONConnectionError(detail=str(exc)) from exc
        return response.body

    # -- internals ---------------------------------------------------------------

    def _next_id(self) -> int:
        self._request_id = (self._request_id + 1) % 0x7FFFFFFF
        return self._request_id

    def _send(self, packet: RCONPacket) -> None:
        assert self._socket is not None
        try:
            self._socket.sendall(packet.encode())
        except OSError as exc:
            raise RCONConnectionError(detail=str(exc)) from exc

    def _recv_packet(self) -> RCONPacket:
        assert self._socket is not None
        try:
            header = self._recv_exact(4)
            (size,) = struct.unpack("<i", header)
            if size < 10 or size > MAX_RESPONSE_BYTES:
                raise RCONError(detail=f"invalid packet size {size}")
            payload = self._recv_exact(size)
        except socket.timeout as exc:
            raise RCONConnectionError(detail="timeout waiting for response") from exc
        return RCONPacket.decode(payload)

    def _recv_exact(self, count: int) -> bytes:
        assert self._socket is not None
        chunks = bytearray()
        while len(chunks) < count:
            chunk = self._socket.recv(count - len(chunks))
            if not chunk:
                raise RCONConnectionError(detail="connection closed by server")
            chunks.extend(chunk)
        return bytes(chunks)

    # -- context manager -----------------------------------------------------------

    def __enter__(self) -> "RCONClient":
        self.connect()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.disconnect()
