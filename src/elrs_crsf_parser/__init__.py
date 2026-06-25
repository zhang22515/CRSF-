"""ELRS CRSF parser package."""

from .crsf import (
    CHANNEL_MAX_TICKS,
    CHANNEL_MIN_TICKS,
    CHANNEL_TYPE,
    CRSFParser,
    CRSFStats,
    ParsedFrame,
    build_rc_channels_frame,
    crc8,
    decode_rc_channels,
    pack_rc_channels,
    ticks_to_percent,
    ticks_to_us,
)

__all__ = [
    "CHANNEL_MAX_TICKS",
    "CHANNEL_MIN_TICKS",
    "CHANNEL_TYPE",
    "CRSFParser",
    "CRSFStats",
    "ParsedFrame",
    "build_rc_channels_frame",
    "crc8",
    "decode_rc_channels",
    "pack_rc_channels",
    "ticks_to_percent",
    "ticks_to_us",
]
