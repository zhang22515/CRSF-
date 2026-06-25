"""CRSF frame parsing and RC channel decoding.

The implementation focuses on the ELRS/Crossfire broadcast channel frame:
0x16 RC Channels Packed Payload. Each frame carries 16 contiguous 11-bit
little-endian channel values packed into 22 bytes.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


CHANNEL_TYPE = 0x16
CHANNEL_PAYLOAD_SIZE = 22
CHANNEL_COUNT = 16
CHANNEL_BITS = 11
CHANNEL_MIN_TICKS = 172
CHANNEL_CENTER_TICKS = 992
CHANNEL_MAX_TICKS = 1811

MAX_FRAME_LENGTH = 62
MIN_FRAME_LENGTH = 2

COMMON_SYNC_BYTES = {
    0x00,  # Broadcast address
    0x10,  # USB device
    0x12,  # Bluetooth/Wi-Fi
    0x13,  # Wi-Fi receiver
    0x14,  # Video receiver
    0x80,  # OSD
    0xC0,
    0xC2,
    0xC4,
    0xC8,  # Flight controller / serial sync
    0xCE,
    0xEA,  # Remote control
    0xEB,
    0xEC,  # RC receiver
    0xED,
    0xEE,  # RC transmitter
}


@dataclass(frozen=True)
class ParsedFrame:
    """A validated CRSF frame."""

    sync: int
    length: int
    frame_type: int
    payload: bytes
    crc: int
    raw: bytes
    channels: tuple[int, ...] | None = None


@dataclass
class CRSFStats:
    """Counters collected while parsing a serial byte stream."""

    frames: int = 0
    channel_frames: int = 0
    crc_errors: int = 0
    discarded_bytes: int = 0
    invalid_lengths: int = 0

    def copy(self) -> "CRSFStats":
        return CRSFStats(
            frames=self.frames,
            channel_frames=self.channel_frames,
            crc_errors=self.crc_errors,
            discarded_bytes=self.discarded_bytes,
            invalid_lengths=self.invalid_lengths,
        )


def crc8(data: bytes | bytearray | memoryview) -> int:
    """Calculate CRSF CRC8 with polynomial 0xD5 over type + payload bytes."""

    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 0x80:
                crc = ((crc << 1) ^ 0xD5) & 0xFF
            else:
                crc = (crc << 1) & 0xFF
    return crc


def is_sync_byte(value: int) -> bool:
    """Return whether a byte is a plausible CRSF sync/device address."""

    return value in COMMON_SYNC_BYTES or 0x20 <= value <= 0x7F


def decode_rc_channels(payload: bytes | bytearray | memoryview) -> tuple[int, ...]:
    """Decode the first 22 payload bytes into 16 11-bit channel values."""

    if len(payload) < CHANNEL_PAYLOAD_SIZE:
        raise ValueError(
            f"RC channel payload must contain at least {CHANNEL_PAYLOAD_SIZE} bytes"
        )

    packed = int.from_bytes(bytes(payload[:CHANNEL_PAYLOAD_SIZE]), "little")
    return tuple(
        (packed >> (channel_index * CHANNEL_BITS)) & 0x7FF
        for channel_index in range(CHANNEL_COUNT)
    )


def pack_rc_channels(channels: Iterable[int]) -> bytes:
    """Pack 16 channel values into a CRSF 0x16 payload."""

    channel_values = list(channels)
    if len(channel_values) != CHANNEL_COUNT:
        raise ValueError(f"expected {CHANNEL_COUNT} channels")

    packed = 0
    for channel_index, value in enumerate(channel_values):
        if not 0 <= value <= 0x7FF:
            raise ValueError(f"channel {channel_index + 1} is outside 11-bit range")
        packed |= (value & 0x7FF) << (channel_index * CHANNEL_BITS)
    return packed.to_bytes(CHANNEL_PAYLOAD_SIZE, "little")


def build_rc_channels_frame(channels: Iterable[int], sync: int = 0xC8) -> bytes:
    """Build a valid 0x16 frame. Used by tests and sample-frame debugging."""

    payload = pack_rc_channels(channels)
    body = bytes([CHANNEL_TYPE]) + payload
    length = len(body) + 1
    return bytes([sync, length]) + body + bytes([crc8(body)])


def ticks_to_us(ticks: int) -> float:
    """Convert CRSF channel ticks to microseconds using the spec formula."""

    return (ticks - CHANNEL_CENTER_TICKS) * 5 / 8 + 1500


def ticks_to_percent(ticks: int) -> float:
    """Convert ticks to a clamped 0-100 display percentage."""

    span = CHANNEL_MAX_TICKS - CHANNEL_MIN_TICKS
    percent = (ticks - CHANNEL_MIN_TICKS) * 100 / span
    return max(0.0, min(100.0, percent))


class CRSFParser:
    """Incremental parser for arbitrary CRSF serial byte streams."""

    def __init__(self) -> None:
        self._buffer = bytearray()
        self.stats = CRSFStats()

    def reset(self) -> None:
        self._buffer.clear()
        self.stats = CRSFStats()

    def feed(self, data: bytes | bytearray | memoryview) -> list[ParsedFrame]:
        """Feed bytes from serial and return any complete validated frames."""

        if not data:
            return []

        self._buffer.extend(data)
        parsed: list[ParsedFrame] = []

        while True:
            self._drop_until_sync()
            if len(self._buffer) < 2:
                break

            frame_length = self._buffer[1]
            if frame_length < MIN_FRAME_LENGTH or frame_length > MAX_FRAME_LENGTH:
                del self._buffer[0]
                self.stats.discarded_bytes += 1
                self.stats.invalid_lengths += 1
                continue

            total_size = frame_length + 2
            if len(self._buffer) < total_size:
                break

            raw = bytes(self._buffer[:total_size])
            del self._buffer[:total_size]

            body = raw[2:]
            frame_type = body[0]
            payload = body[1:-1]
            received_crc = body[-1]
            calculated_crc = crc8(body[:-1])

            if received_crc != calculated_crc:
                self.stats.crc_errors += 1
                continue

            channels: tuple[int, ...] | None = None
            if frame_type == CHANNEL_TYPE and len(payload) >= CHANNEL_PAYLOAD_SIZE:
                channels = decode_rc_channels(payload)
                self.stats.channel_frames += 1

            self.stats.frames += 1
            parsed.append(
                ParsedFrame(
                    sync=raw[0],
                    length=frame_length,
                    frame_type=frame_type,
                    payload=payload,
                    crc=received_crc,
                    raw=raw,
                    channels=channels,
                )
            )

        return parsed

    def _drop_until_sync(self) -> None:
        while self._buffer and not is_sync_byte(self._buffer[0]):
            del self._buffer[0]
            self.stats.discarded_bytes += 1
