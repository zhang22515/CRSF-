import unittest

from elrs_crsf_parser.crsf import (
    CHANNEL_TYPE,
    CRSFParser,
    build_rc_channels_frame,
    crc8,
    decode_rc_channels,
    pack_rc_channels,
    ticks_to_percent,
    ticks_to_us,
)


class TestCRSF(unittest.TestCase):
    def test_crc8_known_vectors(self):
        self.assertEqual(crc8(b""), 0x00)
        self.assertEqual(crc8(b"\x01"), 0xD5)
        self.assertEqual(crc8(bytes([CHANNEL_TYPE])), 0xD3)

    def test_pack_and_decode_channels(self):
        channels = tuple([172, 992, 1811, 500] + [1000 + i for i in range(12)])
        payload = pack_rc_channels(channels)
        self.assertEqual(len(payload), 22)
        self.assertEqual(decode_rc_channels(payload), channels)

    def test_parser_decodes_complete_rc_frame(self):
        channels = tuple(range(900, 916))
        frame = build_rc_channels_frame(channels)
        parser = CRSFParser()

        parsed = parser.feed(frame)

        self.assertEqual(len(parsed), 1)
        self.assertEqual(parsed[0].frame_type, CHANNEL_TYPE)
        self.assertEqual(parsed[0].channels, channels)
        self.assertEqual(parser.stats.frames, 1)
        self.assertEqual(parser.stats.channel_frames, 1)
        self.assertEqual(parser.stats.crc_errors, 0)

    def test_parser_handles_noise_split_and_sticky_packets(self):
        first = build_rc_channels_frame([992] * 16)
        second = build_rc_channels_frame([1000] * 16)
        parser = CRSFParser()

        self.assertEqual(parser.feed(b"\x99\x98" + first[:7]), [])
        parsed = parser.feed(first[7:] + second)

        self.assertEqual(len(parsed), 2)
        self.assertEqual(parsed[0].channels, tuple([992] * 16))
        self.assertEqual(parsed[1].channels, tuple([1000] * 16))
        self.assertEqual(parser.stats.discarded_bytes, 2)

    def test_parser_rejects_bad_crc_without_crashing(self):
        frame = bytearray(build_rc_channels_frame([992] * 16))
        frame[-1] ^= 0xFF
        parser = CRSFParser()

        self.assertEqual(parser.feed(frame), [])
        self.assertEqual(parser.stats.crc_errors, 1)
        self.assertEqual(parser.stats.frames, 0)

    def test_display_conversions(self):
        self.assertEqual(ticks_to_us(992), 1500)
        self.assertAlmostEqual(ticks_to_percent(172), 0.0)
        self.assertAlmostEqual(ticks_to_percent(1811), 100.0)
        self.assertAlmostEqual(ticks_to_percent(0), 0.0)
        self.assertAlmostEqual(ticks_to_percent(2047), 100.0)


if __name__ == "__main__":
    unittest.main()
