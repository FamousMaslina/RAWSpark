"""Standalone checks plus an optional comparison with the RAW-01 camera files."""
import hashlib
import os
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
import zlib

import numpy as np
import rawpy
import tifffile

import capture
import c720uz
import cmyg
import dng
import rs
import z2


HERE = Path(__file__).resolve().parent
EXAMPLES = HERE / 'examples'
REFERENCE = os.getenv('RS_RAW01')
SHA = '73abdf6f2dbf6489549ea215010e3bb847ee8864135e2b2a1502b90f98a0909d'


def fixture():
    # Each row contains a ramp of all ten-bit values, followed by nonzero padding.
    row = np.arange(1616, dtype='>u2') % 1024
    bits = np.unpackbits(row.astype('>u2').view('u1')).reshape(-1, 16)[:, 6:]
    payload = (np.packbits(bits).tobytes() + b'\x99' * 28) * 1203
    header = struct.pack('>4s15I', b'EXR1', 42, len(payload), zlib.crc32(payload),
                         *capture.LAYOUT, 20, 28, 15, capture.CORE_CRC).ljust(508, b'\0')
    return header + struct.pack('>I', zlib.crc32(header)) + payload


def z2_fixture(tagged=True):
    # Generate a 12-bit ramp with distinct even and odd rows.
    pixels = (np.arange(1710*2288, dtype=np.uint32) % 4096).astype('<u2').reshape(1710, 2288)
    data = bytearray()
    for parity in (0, 1):
        x, y = pixels[parity::2].reshape(-1, 2).T
        packed = np.stack((x >> 4, (x << 4) | (y >> 8), y), axis=1).astype('u1')
        data.extend(packed.reshape(-1, 4)[:, ::-1].tobytes())
        data.extend(bytes.fromhex('2de24db8')*106)
    if tagged:
        t = bytearray(204)
        struct.pack_into('<2sHIH', t, 0, b'II', 42, 8, 4)
        for i, row in enumerate([(271, 2, 15, 160), (272, 2, 10, 176),
                                 (305, 2, 14, 188), (34665, 4, 1, 64)]):
            struct.pack_into('<HHII', t, 10+12*i, *row)
        struct.pack_into('<H', t, 64, 6)
        for i, row in enumerate([(33434, 5, 1, 144), (33437, 5, 1, 152),
                                 (34850, 3, 1, 1), (34855, 3, 1, 640),
                                 (36864, 7, 4, 0x30333230), (41986, 3, 1, 1)]):
            struct.pack_into('<HHII', t, 66+12*i, *row)
        struct.pack_into('<4I16s12s16s', t, 144, 20000, 1000000, 28, 10,
                         b'Konica Minolta', b'DiMAGE Z2', b'EXS-Z2 V1.0B3')
        body = b'Z2Exif\0\0' + t
        data[-424:-208] = body + struct.pack('<I', zlib.crc32(body))
    return bytes(data), pixels


class TestRS(unittest.TestCase):
    def test_z2_native_exif_and_recovery(self):
        data, pixels = z2_fixture()
        source = self.out / 'PICT0001.RaW'
        source.write_bytes(data)
        path, = rs.convert(source, embed_original=True)
        with tifffile.TiffFile(path) as t:
            main = t.pages[0]
            self.assertEqual(main.tags[272].value, 'DiMAGE Z2')
            self.assertEqual(main.tags[305].value, dng.SOFTWARE)
            exif = main.tags[34665].value
            self.assertEqual(exif['ExposureTime'], (20000, 1000000))
            self.assertEqual(exif['FNumber'], (28, 10))
            self.assertEqual(exif['ISOSpeedRatings'], 640)
            self.assertEqual(exif['ExposureMode'], 1)
            self.assertEqual(exif['ExposureProgram'], 1)
            self.assertEqual(main.pages[0].tags[50720].value, (2272, 1704))
            np.testing.assert_array_equal(main.pages[0].asarray(), pixels)
        with rawpy.imread(str(path)) as r:
            self.assertEqual(bytes(r.color_desc[k] for k in r.raw_pattern.flat), b'BGGR')
            np.testing.assert_array_equal(r.raw_image, pixels)
        recovered, = rs.extract(path)
        self.assertEqual(recovered.suffix, '.RAW')
        self.assertEqual(recovered.read_bytes(), data)
        with self.assertRaises(FileExistsError):
            rs.convert(source)

    def test_z2_without_exif(self):
        data, pixels = z2_fixture(False)
        source = self.out / 'plain.RAW'
        source.write_bytes(data)
        path, = rs.convert(source)
        with tifffile.TiffFile(path) as t:
            self.assertNotIn(34665, t.pages[0].tags)
            self.assertNotIn(50828, t.pages[0].tags)
            np.testing.assert_array_equal(t.pages[0].pages[0].asarray(), pixels)

    def test_z2_plain_varying_fill(self):
        data, pixels = z2_fixture(False)
        changed = bytearray(data)
        changed[-300] ^= 1
        decoded, exif = z2.decode(changed)
        self.assertEqual(exif, {})
        np.testing.assert_array_equal(decoded, pixels)

    def test_z2_invalid(self):
        data, _ = z2_fixture()
        for bad in [data[:-1], data+b'X', bytes(len(data)), data[:-424]+bytes(424)]:
            with self.assertRaises(ValueError):
                z2.decode(bad)
        for index in (-424, -300, -209):
            bad = bytearray(data)
            bad[index] ^= 1
            with self.assertRaises(ValueError):
                z2.decode(bad)
        # A valid checksum cannot turn a bad IFD pointer or exposure into a valid tag.
        for pos, value in [(46+8, 4096), (102+8, 801), (148, 0), (152, 0), (126+8, 0)]:
            bad = bytearray(data)
            struct.pack_into('<I', bad, len(data)-416+pos, value)
            struct.pack_into('<I', bad, len(data)-212, zlib.crc32(bad[-424:-212]))
            with self.assertRaises(ValueError):
                z2.decode(bad)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.source = self.out / 'RAW0001.BIN'
        self.source.write_bytes(fixture())

    @unittest.skipUnless(REFERENCE, 'Set RS_RAW01 for the original camera files')
    def test_reference(self):
        BIN = Path(REFERENCE) / 'RAW0001.BIN'
        self.assertEqual(hashlib.sha256(BIN.read_bytes()).hexdigest(), SHA)
        frame = capture.read_capture(BIN)
        for i, field in enumerate('AB'):
            pgm = (Path(REFERENCE) / 'decoded' / (field + '.pgm')).read_bytes()
            values = np.frombuffer(pgm.split(b'1023\n', 1)[1], '>u2')
            np.testing.assert_array_equal(frame.mosaic[i::2].ravel(), values)
        for path in rs.convert(BIN, self.out):
            with tifffile.TiffFile(path) as new, tifffile.TiffFile(EXAMPLES / path.name) as old:
                np.testing.assert_allclose(new.pages[0].pages[0].asarray(),
                                           old.pages[0].pages[0].asarray(), atol=1)
        self.assertEqual(hashlib.sha256(BIN.read_bytes()).hexdigest(), SHA)

    def test_examples(self):
        for kind, channels in [('grayscale', 1), ('color', 3)]:
            path = EXAMPLES / f'RAW0001-{kind}.dng'
            with rawpy.imread(str(path)) as raw:
                self.assertEqual(raw.num_colors, channels)
                self.assertEqual(raw.raw_image.shape[:2], (1203, 1616))
                self.assertGreater(raw.postprocess(use_camera_wb=True).std(), 20)

    def test_uniform_targets(self):
        # Rounded Diag5 values. Test dominant channels with the actual WB step.
        for i, quartet in enumerate([(467, 69, 160, 459), (349, 315, 331, 145),
                                     (99, 584, 115, 345)]):
            tile = np.array(quartet).reshape(2, 2)
            gray, rgb = capture.reconstruct(np.tile(tile, (8, 8)))
            self.assertTrue((rgb.argmax(axis=2) == i).all())
            np.testing.assert_allclose(gray, tile.mean() / 1023, rtol=1e-6)
        gray, rgb = capture.reconstruct(np.zeros((8, 8)))
        self.assertFalse(gray.any() or rgb.any())

    def test_native_mosaic(self):
        data = bytearray(self.source.read_bytes())
        # Make field A, field B and the last row distinct. Keep nonzero row tails.
        data[512:517] = b'\x11\x55\x77\x11\xaa'
        data[1233408:1233413] = b'\x99\x55\x77\x11\x08'
        data[512 + 601 * 2048] = 241
        struct.pack_into('>I', data, 12, zlib.crc32(data[512:]))
        struct.pack_into('>I', data, 508, zlib.crc32(data[:508]))
        self.source.write_bytes(data)
        expected = capture.read_capture(self.source).mosaic
        path, = rs.convert(self.source, self.out, 'cmyg', embed_original=True)
        self.assertEqual(path.name, 'RAW0001-cmyg.dng')
        with tifffile.TiffFile(path) as f:
            main = f.pages[0]
            self.assertEqual(main.tags[305].value, dng.SOFTWARE)
            self.assertEqual(main.tags[50721].value[::2], cmyg.MATRIX)
            self.assertEqual(main.tags[50728].value[::2], cmyg.NEUTRAL)
            self.assertEqual(main.tags[50778].value, 21)
            self.assertEqual(main.tags[50730].value, (0, 1))
            self.assertEqual(main.tags[50972].value, hashlib.md5(expected.astype('<u2').tobytes(),
                                                               usedforsecurity=False).digest())
            raw = main.pages[0]
            self.assertEqual((raw.photometric, raw.bitspersample, raw.samplesperpixel), (32803, 16, 1))
            self.assertEqual(raw.tags[33421].value, (2, 2))
            self.assertEqual(bytes(raw.tags[33422].value), bytes((5, 3, 1, 4)))
            self.assertEqual(bytes(raw.tags[50710].value), bytes((1, 4, 3, 5)))
            self.assertEqual(raw.tags[50717].value, 1023)
            self.assertEqual(raw.tags[50719].value, (8, 3))
            self.assertEqual(raw.tags[50720].value, (1600, 1200))
            np.testing.assert_array_equal(raw.asarray(), expected)
        with rawpy.imread(str(path)) as raw:
            self.assertEqual(raw.num_colors, 4)
            self.assertEqual(bytes(raw.color_desc[k] for k in raw.raw_pattern.flat), b'YCGM')
            np.testing.assert_array_equal(raw.raw_image, expected)
        recovered, = rs.extract(path)
        self.assertEqual(recovered.read_bytes(), data)

    def test_calibrated(self):
        for i, sample in enumerate(((467, 69, 160, 459), (349, 315, 331, 145),
                                    (99, 584, 115, 345), (317.88, 339.71, 248.13, 266.67))):
            tile = np.array(sample).reshape(2, 2)
            rgb = cmyg.render(np.tile(tile, (8, 8)))
            if i < 3:
                self.assertTrue((rgb.argmax(axis=2) == i).all())
            else:
                self.assertLess(float(np.ptp(rgb)), 1e-5)
        self.assertFalse(cmyg.render(np.zeros((8, 8))).any())
        path, = rs.convert(self.source, self.out, 'calibrated')
        with tifffile.TiffFile(path) as f:
            raw = f.pages[0].pages[0]
            self.assertEqual(raw.photometric, 34892)
            expected = np.clip(cmyg.render(capture.read_capture(self.source).mosaic) / 2, 0, 1)
            np.testing.assert_array_equal(raw.asarray(), np.rint(expected * 65535).astype('uint16'))

    def test_modes(self):
        with self.assertRaises(ValueError):
            rs.convert(self.source, self.out, 'cmyg', bayer_copy=True)
        paths = rs.convert(self.source, self.out, 'all', bayer_copy=True)
        self.assertEqual(len(paths), 7)
        self.assertEqual(sum('cmyg' in p.name for p in paths), 1)
        for kind in ('cmyg', 'calibrated'):
            only, = rs.convert(self.source, self.out / 'single', kind)
            self.assertEqual(only.read_bytes(), (self.out / only.name).read_bytes())

    def test_later_cores(self):
        data = bytearray(self.source.read_bytes())
        expected = capture.read_capture(self.source).mosaic
        for crc in (0xA2369616, 0x656C5BC7, 0x3D4569EF, 0xDDFE7DA8, 0x416C70A4, 0x1824A57D, 0x56989334, 0x26CBEA16, 0xC06DF66E):
            struct.pack_into('>4I', data, 48, 0x8000000a, 90, 15, crc)
            struct.pack_into('>I', data, 508, zlib.crc32(data[:508]))
            self.source.write_bytes(data)
            path, = rs.convert(self.source, self.out / str(crc), 'cmyg')
            with tifffile.TiffFile(path) as f:
                exif = f.pages[0].tags[34665].value
                self.assertEqual(exif['ExposureTime'], (10, 10))
                self.assertEqual(exif['FNumber'], (90, 10))
                self.assertNotIn('ISOSpeedRatings', exif)
                np.testing.assert_array_equal(f.pages[0].pages[0].asarray(), expected)
        data[:4] = b'EXF1'
        self.source.write_bytes(data)
        with self.assertRaisesRegex(ValueError, 'flushed'):
            rs.convert(self.source, self.out, 'cmyg')

    def test_core_10_round_trip(self):
        # Two metering values observed on the C-2. Use synthetic sensor data.
        original = self.source.read_bytes()
        expected = capture.decode_capture(original).mosaic
        self.assertEqual(capture.KNOWN_PRODUCERS[0x3D4569EF], 'V1.0')
        for shutter in (250, 600):
            with self.subTest(shutter=shutter):
                data = bytearray(original)
                struct.pack_into('>4I', data, 48, shutter, 28, 15, 0x3D4569EF)
                struct.pack_into('>I', data, 508, zlib.crc32(data[:508]))
                self.source.write_bytes(data)
                np.testing.assert_array_equal(capture.read_capture(self.source).mosaic, expected)
                paths = rs.convert(self.source, self.out / str(shutter), embed_original=True)
                self.assertEqual({p.stem for p in paths}, {'RAW0001-color', 'RAW0001-grayscale'})
                for path in paths:
                    with tifffile.TiffFile(path) as image:
                        tags = image.pages[0].tags
                        self.assertEqual(tags[305].value, dng.SOFTWARE)
                        self.assertEqual(tags[34665].value['ExposureTime'], (10, shutter))
                        self.assertEqual(tags[34665].value['FNumber'], (28, 10))
                    recovered, = rs.extract(path)
                    self.assertEqual(recovered.read_bytes(), data)

    def test_core_101_defaults_and_recovery(self):
        data = bytearray(self.source.read_bytes())
        expected = capture.decode_capture(data).mosaic
        self.assertEqual(capture.KNOWN_PRODUCERS[0xDDFE7DA8], 'V1.0.1')
        struct.pack_into('>I', data, 60, 0xDDFE7DA8)
        struct.pack_into('>I', data, 508, zlib.crc32(data[:508]))
        self.source.write_bytes(data)
        np.testing.assert_array_equal(capture.read_capture(self.source).mosaic, expected)
        paths = rs.convert(self.source, self.out, embed_original=True)
        self.assertEqual({p.stem for p in paths}, {'RAW0001-color', 'RAW0001-grayscale'})
        for path in paths:
            with tifffile.TiffFile(path) as image:
                self.assertEqual(image.pages[0].tags[305].value, dng.SOFTWARE)
            recovered, = rs.extract(path)
            self.assertEqual(recovered.read_bytes(), data)

    def test_core_101_validation(self):
        data = bytearray(self.source.read_bytes())
        struct.pack_into('>I', data, 60, 0xDDFE7DA8)
        with self.assertRaisesRegex(ValueError, 'header CRC'):
            capture.decode_capture(data)
        struct.pack_into('>I', data, 508, zlib.crc32(data[:508]))
        data[512] ^= 1
        with self.assertRaisesRegex(ValueError, 'payload CRC'):
            capture.decode_capture(data)
        data[512] ^= 1
        data[63] ^= 1
        struct.pack_into('>I', data, 508, zlib.crc32(data[:508]))
        frame = capture.decode_capture(data)
        self.assertEqual(frame.producer_crc, int.from_bytes(data[60:64], 'big'))

    def test_core_1_1_paired_slots(self):
        # A film edit is already in the stored samples. The producer ID and
        # slot name alone cannot tell a reader whether a recipe ran.
        self.assertEqual(capture.KNOWN_PRODUCERS[0x416C70A4], 'V1.1')
        for slot, codes in [(1, (0, 1, 2, 3)), (2, (1000, 975, 17, 422))]:
            with self.subTest(slot=slot):
                data = bytearray(fixture())
                struct.pack_into('>I', data, 4, 500 + slot)
                struct.pack_into('>I', data, 60, 0x416C70A4)
                group = sum(value << (30 - 10 * i) for i, value in enumerate(codes))
                # Last sample of this group straddles the writer's 1024-byte boundary.
                for row in (0, 601, 602, 1202):
                    start = 512 + 2048 * row + 1020
                    data[start:start+5] = group.to_bytes(5, 'big')
                struct.pack_into('>I', data, 12, zlib.crc32(data[512:]))
                struct.pack_into('>I', data, 508, zlib.crc32(data[:508]))
                source = self.out / f'RAW{slot:04d}.BIN'
                source.write_bytes(data)
                native, = rs.convert(source, self.out, 'cmyg', embed_original=True)
                with tifffile.TiffFile(native) as image:
                    pixels = image.pages[0].pages[0].asarray()
                    for y in (0, 1202, 1, 1201):
                        np.testing.assert_array_equal(pixels[y, 816:820], codes)
                restored, = rs.extract(native)
                self.assertEqual(restored.read_bytes(), data)

    def test_core_1_2_rc2_b3(self):
        self.assertEqual(capture.KNOWN_PRODUCERS[0xC06DF66E], 'V1.2-RC2-B3')
        data = bytearray(fixture())
        prior = capture.decode_capture(data).mosaic
        struct.pack_into('>I', data, 60, 0xC06DF66E)
        with self.assertRaisesRegex(ValueError, 'header CRC'):
            capture.decode_capture(data)
        struct.pack_into('>I', data, 508, zlib.crc32(data[:508]))
        np.testing.assert_array_equal(capture.decode_capture(data).mosaic, prior)
        data[-1] ^= 1
        with self.assertRaisesRegex(ValueError, 'payload CRC'):
            capture.decode_capture(data)

    def test_core_1_2_rc1(self):
        self.assertEqual(capture.KNOWN_PRODUCERS[0x26CBEA16], 'V1.2-RC1')
        data = bytearray(fixture())
        prior = capture.decode_capture(data).mosaic
        struct.pack_into('>I', data, 60, 0x26CBEA16)
        with self.assertRaisesRegex(ValueError, 'header CRC'):
            capture.decode_capture(data)
        struct.pack_into('>I', data, 508, zlib.crc32(data[:508]))
        np.testing.assert_array_equal(capture.decode_capture(data).mosaic, prior)
        data[-1] ^= 1
        with self.assertRaisesRegex(ValueError, 'payload CRC'):
            capture.decode_capture(data)

    def test_core_1_1_build3(self):
        self.assertEqual(capture.KNOWN_PRODUCERS[0x56989334], 'V1.1-Build3')
        data = bytearray(fixture())
        prior = capture.decode_capture(data).mosaic
        struct.pack_into('>I', data, 60, 0x56989334)
        with self.assertRaisesRegex(ValueError, 'header CRC'):
            capture.decode_capture(data)
        struct.pack_into('>I', data, 508, zlib.crc32(data[:508]))
        np.testing.assert_array_equal(capture.decode_capture(data).mosaic, prior)
        data[-1] ^= 1
        with self.assertRaisesRegex(ValueError, 'payload CRC'):
            capture.decode_capture(data)

    def test_core_1_1_build2(self):
        self.assertEqual(capture.KNOWN_PRODUCERS[0x1824A57D], 'V1.1-Build2')
        data = bytearray(fixture())
        prior = capture.decode_capture(data).mosaic
        struct.pack_into('>I', data, 60, 0x1824A57D)
        struct.pack_into('>I', data, 508, zlib.crc32(data[:508]))
        np.testing.assert_array_equal(capture.decode_capture(data).mosaic, prior)
        data[-1] ^= 1
        with self.assertRaisesRegex(ValueError, 'payload CRC'):
            capture.decode_capture(data)

    def test_core_1_1_validation(self):
        data = bytearray(fixture())
        struct.pack_into('>I', data, 60, 0x416C70A4)
        with self.assertRaisesRegex(ValueError, 'header CRC'):
            capture.decode_capture(data)
        struct.pack_into('>I', data, 508, zlib.crc32(data[:508]))
        data[-1] ^= 1
        with self.assertRaisesRegex(ValueError, 'payload CRC'):
            capture.decode_capture(data)
        data[-1] ^= 1
        data[63] ^= 1
        struct.pack_into('>I', data, 508, zlib.crc32(data[:508]))
        frame = capture.decode_capture(data)
        self.assertEqual(frame.producer_crc, int.from_bytes(data[60:64], 'big'))

    def test_core_10_checks(self):
        data = bytearray(self.source.read_bytes())
        struct.pack_into('>I', data, 60, 0x3D4569EF)
        with self.assertRaisesRegex(ValueError, 'header CRC'):
            capture.decode_capture(data)
        struct.pack_into('>I', data, 508, zlib.crc32(data[:508]))
        data[-1] ^= 1
        with self.assertRaisesRegex(ValueError, 'payload CRC'):
            capture.decode_capture(data)
        data[-1] ^= 1
        data[63] ^= 1
        struct.pack_into('>I', data, 508, zlib.crc32(data[:508]))
        frame = capture.decode_capture(data)
        self.assertEqual(frame.producer_crc, int.from_bytes(data[60:64], 'big'))

    def test_core_011_slots(self):
        data = bytearray(self.source.read_bytes())
        expected = capture.read_capture(self.source).mosaic
        for slot, aperture, shutter, time in [
            (1, 28, 800, (10, 800)), (2, 56, 20, (10, 20)),
            (3, 90, 0x8000000a, (10, 10)), (4, 91, 0x80000028, (40, 10))
        ]:
            with self.subTest(slot=slot):
                struct.pack_into('>I', data, 4, slot)
                struct.pack_into('>4I', data, 48, shutter, aperture, 15, 0x656C5BC7)
                struct.pack_into('>I', data, 508, zlib.crc32(data[:508]))
                path = self.out / f'RAW000{slot}.BIN'
                path.write_bytes(data)
                np.testing.assert_array_equal(capture.read_capture(path).mosaic, expected)
                for output in rs.convert(path, self.out, 'all'):
                    with tifffile.TiffFile(output) as image:
                        tags = image.pages[0].tags
                        self.assertEqual(tags[305].value, dng.SOFTWARE)
                        self.assertEqual(tags[34665].value['ExposureTime'], time)
                        self.assertEqual(tags[34665].value['FNumber'], (aperture, 10))
                        self.assertNotIn('ISOSpeedRatings', tags[34665].value)

    def test_invalid_inputs(self):
        path = self.out / 'test.bin'
        original = self.source.read_bytes()
        for change in ['short', 'blank', 'header', 'payload', 'layout', 'reserved']:
            with self.subTest(change=change):
                buf = bytearray(original)
                if change == 'short':
                    buf.pop()
                elif change == 'blank':
                    buf[:4] = b'EXB1'
                elif change == 'header':
                    buf[50] ^= 1
                elif change == 'payload':
                    buf[-1] ^= 1
                else:
                    buf[16 if change == 'layout' else 64] ^= 1
                    struct.pack_into('>I', buf, 508, zlib.crc32(buf[:508]))
                path.write_bytes(buf)
                with self.assertRaises(ValueError):
                    rs.convert(path)
                self.assertFalse(list(self.out.glob('*.dng')))

    def test_b7_exposure(self):
        raw = bytearray(struct.pack('<HH', 64, 128) * (c720uz.SIZE // 4))
        expected = c720uz.decode(raw)
        def stamp(mode):
            body = struct.pack('<4s6I', b'C7X7', 1, 250, 28, 10, 80, mode)
            for i, v in enumerate(body + struct.pack('<I', zlib.crc32(body))):
                raw[64+4*i] = (raw[64+4*i] & 192) | (v & 15)
                raw[66+4*i] = (raw[66+4*i] & 192) | (v >> 4)
        for mode, program in enumerate([2, 3, 4, 1, 5, 5, 5, 5, 5]):
            stamp(mode)
            pixels, exif = c720uz.decode_with_exif(raw)
            np.testing.assert_array_equal(pixels, expected)
            self.assertEqual(exif[34850], dng._tag(dng.SHORT, program))
        stamp(9)
        with self.assertRaises(ValueError):
            c720uz.decode(raw)
        for offset, mask in [(64, 1), (80, 1), (94, 16), (192, 1)]:
            stamp(3)
            raw[offset] ^= mask
            with self.assertRaises(ValueError):
                c720uz.decode(raw)
            raw[offset] ^= mask

    def test_c720uz_highlight_plateau(self):
        x = np.zeros((64, 64), dtype=np.uint16)
        x[0, 0] = 880
        x[2:18:2] = 828
        x[3:18:2] = 787
        self.assertEqual(c720uz._white_level(x), 1023)
        x[2::2] = 828
        x[3::2] = 787
        self.assertEqual(c720uz._white_level(x), 755)
        x[0, 0] = 1023
        self.assertEqual(c720uz._white_level(x), 1023)
        x[0, 0] = 880
        x[3::2] = 816
        self.assertEqual(c720uz._white_level(x), 1023)

    def test_c720uz_pink_sky_dng(self):
        pixels = np.zeros((1500, 2016), dtype='<u2')
        pixels[::2, :] = 828
        pixels[1::2, :] = 787
        pixels[0, 0] = 880
        for iso, white, baseline in [(None, 755, 0), (64, 755, 0),
                                     (80, 1023, 4), (1250, 1023, 4)]:
            data = bytearray((pixels << 6).tobytes())
            if iso is not None:
                body = struct.pack('<4s6I', b'C7X7', 1, 250, 28, 10, iso, 3)
                for i, v in enumerate(body + struct.pack('<I', zlib.crc32(body))):
                    data[64+4*i] |= v & 15
                    data[66+4*i] |= v >> 4
            path = self.out / f'sky-{iso}.RAW'
            path.write_bytes(data)
            output, = rs.convert(path)
            with tifffile.TiffFile(output) as t:
                main = t.pages[0]
                self.assertEqual(main.tags[50730].value, (baseline, 10))
                self.assertEqual(main.pages[0].tags[50717].value, white)
                self.assertEqual(34665 in main.tags, iso is not None)
                if iso is not None:
                    self.assertEqual(main.tags[34665].value['ISOSpeedRatings'], iso)
                np.testing.assert_array_equal(main.pages[0].asarray(), pixels)

    def test_c720uz_native_and_extract(self):
        source = self.out / 'P1010010.RaW'
        expected = (np.arange(2016*1500) % 1024).astype('<u2').reshape(1500, 2016)
        data = (expected << 6).tobytes()
        source.write_bytes(data)
        path, = rs.convert(source, embed_original=True)
        self.assertEqual(path.name, 'P1010010.dng')
        with tifffile.TiffFile(path) as d:
            main = d.pages[0]
            self.assertEqual(main.tags[305].value, dng.SOFTWARE)
            self.assertEqual(main.tags[272].value, 'C720UZ')
            self.assertEqual(main.asarray().shape, (372, 496, 3))
            self.assertNotIn(34665, main.tags)
            raw = main.pages[0]
            self.assertEqual(raw.tags[50719].value, (16, 6))
            self.assertEqual(raw.tags[50720].value, (1984, 1488))
            np.testing.assert_array_equal(raw.asarray(), expected)
        with rawpy.imread(str(path)) as r:
            np.testing.assert_array_equal(r.raw_image, expected)
            self.assertEqual(r.white_level, 1023)
            self.assertEqual(bytes(r.color_desc[k] for k in r.raw_pattern.flat), b'RGGB')
        restored, = rs.extract(path)
        self.assertEqual(restored.name, 'P1010010-original.RAW')
        self.assertEqual(restored.read_bytes(), data)
        with self.assertRaises(FileExistsError):
            rs.convert(source)
        with self.assertRaises(FileExistsError):
            rs.extract(path)

    def test_c720uz_rejections(self):
        p = self.out / 'shot.RAW'
        for data in (b'', fixture(), bytes(c720uz.SIZE), bytes(c720uz.SIZE+1),
                     b'\x01'+bytes(c720uz.SIZE-1)):
            p.write_bytes(data)
            with self.assertRaises(ValueError):
                rs.convert(p)
        for col, word in ((0, 0xe59a71c3), (504, 0xb65dc40e), (1007, 0x93f26a5b)):
            bad = bytearray(c720uz.SIZE)
            struct.pack_into('<I', bad, 1499*4032+col*4, word)
            p.write_bytes(bad)
            with self.assertRaisesRegex(ValueError, 'probe'):
                rs.convert(p)
        self.assertFalse(list(self.out.glob('*.dng')))

    def test_c720uz_cli_and_dark_frame(self):
        p = self.out / 'dark.RAW'
        p.write_bytes(struct.pack('<HH', 12<<6, 14<<6) * (c720uz.SIZE//4))
        with patch('sys.argv', ['rs', str(p)]), patch('builtins.print') as printed:
            self.assertEqual(rs.main(), 0)
            printed.assert_called_once_with(p.with_suffix('.dng'))
        path = p.with_suffix('.dng')
        with tifffile.TiffFile(path) as d:
            self.assertNotIn(50828, d.pages[0].tags)
            self.assertEqual(d.pages[0].asarray().max(), 0)
        with self.assertRaises(ValueError):
            rs.extract(path)
        with self.assertRaises(ValueError):
            rs.convert(p, mode='cmyg')
        with self.assertRaises(ValueError):
            rs.convert(p, bayer_copy=True)

    def test_version_independent_exr1(self):
        data = bytearray(fixture())
        expected = capture.decode_capture(data).mosaic
        for crc in (0x891C8100, 0xFB65BF84, 0x733DEF0B, 0, 0xAABBCCDD):
            with self.subTest(crc=hex(crc)):
                struct.pack_into('>I', data, 60, crc)
                struct.pack_into('>I', data, 508, zlib.crc32(data[:508]))
                decoded = capture.decode_capture(data)
                self.assertEqual(decoded.producer_crc, crc)
                np.testing.assert_array_equal(expected, decoded.mosaic)
        self.source.write_bytes(data)
        output, = rs.convert(self.source, mode='grayscale', embed_original=True)
        recovered, = rs.extract(output)
        self.assertEqual(recovered.read_bytes(), data)
        data[-1] ^= 1
        with self.assertRaisesRegex(ValueError, 'payload CRC'):
            capture.decode_capture(data)

    def test_mixed_batch(self):
        raw = self.out / 'second photo.RaW'
        raw.write_bytes(struct.pack('<HH', 64, 128) * (c720uz.SIZE // 4))
        dst = self.out / 'batch'
        with patch('sys.argv', ['rs', str(raw), str(self.source), '--embed-original',
                                '-m', 'grayscale', '-o', str(dst)]), patch('builtins.print'):
            self.assertEqual(rs.main(), 0)
        files = sorted(dst.glob('*.dng'))
        self.assertEqual([f.name for f in files], ['RAW0001-grayscale.dng', 'second photo.dng'])
        with patch('sys.argv', ['rs', '--extract-original', *map(str, files)]), patch('builtins.print'):
            self.assertEqual(rs.main(), 0)
        self.assertEqual((dst/'second photo-original.RAW').read_bytes(), raw.read_bytes())
        self.assertEqual((dst/'RAW0001-grayscale-original.BIN').read_bytes(), self.source.read_bytes())

    def test_batch_continues_after_error_and_collision(self):
        first = self.out / 'broken.BIN'
        first.write_bytes(b'EXR1')
        last = self.out / 'good.bin'
        last.write_bytes(self.source.read_bytes())
        existing = self.out / 'RAW0001-color.dng'
        existing.write_bytes(b'preserve')
        with patch('sys.argv', ['rs', str(first), str(self.source), str(last)]), patch('builtins.print'):
            self.assertEqual(rs.main(), 1)
        self.assertEqual(existing.read_bytes(), b'preserve')
        self.assertFalse((self.out/'RAW0001-grayscale.dng').exists())
        self.assertEqual(len(list(self.out.glob('good-*.dng'))), 2)

    def test_no_overwrite(self):
        path = self.out / 'RAW0001-color.dng'
        path.write_bytes(b'keep')
        with self.assertRaises(FileExistsError):
            rs.convert(self.source, self.out)
        self.assertEqual(path.read_bytes(), b'keep')
        self.assertFalse((self.out / 'RAW0001-grayscale.dng').exists())

    def test_optional_bayer(self):
        linear = rs.convert(self.source, self.out / 'default')
        extra = rs.convert(self.source, self.out / 'extra', bayer_copy=True)
        self.assertEqual(len(extra), 4)
        for standard, unchanged, copy in zip(linear, extra[:2], extra[2:], strict=True):
            self.assertEqual(standard.read_bytes(), unchanged.read_bytes())
            self.assertTrue(copy.name.endswith('-bayer.dng'))
            with tifffile.TiffFile(copy) as f, tifffile.TiffFile(standard) as main:
                self.assertNotIn(50828, f.pages[0].tags)
                raw = f.pages[0].pages[0]
                self.assertEqual(raw.photometric, 32803)
                self.assertEqual(raw.tags[33421].value, (2, 2))
                self.assertEqual(bytes(raw.tags[33422].value), bytes([0, 1, 1, 2]))
                pixels = raw.asarray()
                self.assertEqual(pixels.shape, (1200, 1600))
                crop = main.pages[0].pages[0].asarray()[3:1203, 8:1608]
                for y, x, c in ((0, 0, 0), (0, 1, 1), (1, 0, 1), (1, 1, 2)):
                    plane = crop if crop.ndim == 2 else crop[:, :, c]
                    np.testing.assert_array_equal(pixels[y::2, x::2], plane[y::2, x::2])
            with rawpy.imread(str(copy)) as r:
                np.testing.assert_array_equal(r.raw_image, pixels)
                self.assertEqual(bytes(r.color_desc[i] for i in r.raw_pattern.flat), b'RGGB')

    def test_original(self):
        for path in rs.convert(self.source, self.out, bayer_copy=True, embed_original=True):
            restored, = rs.extract(path)
            self.assertEqual(restored.read_bytes(), self.source.read_bytes())
            with self.assertRaises(FileExistsError):
                rs.extract(path)
        with tifffile.TiffFile(path) as f:
            at = f.pages[0].tags[50828].valueoffset
        data = bytearray(path.read_bytes())
        data[at + 333] ^= 1
        path.write_bytes(data)
        with self.assertRaisesRegex(ValueError, 'digest'):
            rs.extract(path, self.out / 'bad')
        with self.assertRaisesRegex(ValueError, 'No verified original'):
            rs.extract(EXAMPLES / 'RAW0001-color.dng', self.out)

    def test_failure_during_both(self):
        with patch.object(rs, 'encode', side_effect=[b'first', OSError('disk full')]):
            with self.assertRaises(OSError):
                rs.convert(self.source, self.out)
        self.assertFalse(list(self.out.glob('*.dng')))

    def test_dng(self):
        expected = np.arange(1616) % 1024
        self.assertTrue((capture.read_capture(self.source).mosaic == expected).all())
        paths = rs.convert(self.source, self.out / 'test photos')
        self.assertEqual(len(paths), 2)
        for kind, path in zip(('grayscale', 'color'), paths):
            color = kind == 'color'
            self.assertEqual(path.name, f'RAW0001-{kind}.dng')
            single, = rs.convert(self.source, self.out, kind)
            self.assertEqual(path.read_bytes(), single.read_bytes())
            with tifffile.TiffFile(path) as f:
                main = f.pages[0]
                self.assertEqual(main.tags[305].value, dng.SOFTWARE)
                self.assertEqual(main.tags[34665].value['ExposureTime'], (10, 20))
                self.assertEqual(main.tags[34665].value['FNumber'], (28, 10))
                self.assertEqual(main.asarray().shape, (240, 320, 3))
                self.assertEqual(50721 in main.tags, color)
                raw = main.pages[0]
                self.assertEqual(raw.photometric, 34892)
                self.assertEqual(raw.tags[50720].value, (1600, 1200))
                pixels = raw.asarray()
                self.assertEqual(pixels.dtype, np.uint16)
                self.assertEqual(pixels.shape, (1203, 1616, 3) if color else (1203, 1616))
                digest = hashlib.md5(pixels.tobytes(), usedforsecurity=False).digest()
                self.assertEqual(main.tags[50972].value, digest)
            with rawpy.imread(str(path)) as r:
                self.assertEqual(r.num_colors, 3 if color else 1)
                np.testing.assert_array_equal(r.raw_image[:, :, :3] if color else r.raw_image, pixels)
                rendered = r.postprocess(use_camera_wb=True)
                self.assertGreater(rendered.std(), 20)
        self.assertEqual(self.source.read_bytes(), fixture())


if __name__ == '__main__':
    unittest.main()
