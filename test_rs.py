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
import dng
import rs


HERE = Path(__file__).resolve().parent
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


class TestRS(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=HERE)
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
            with tifffile.TiffFile(path) as new, tifffile.TiffFile(HERE / 'examples' / path.name) as old:
                np.testing.assert_allclose(new.pages[0].pages[0].asarray(),
                                           old.pages[0].pages[0].asarray(), atol=1)
        self.assertEqual(hashlib.sha256(BIN.read_bytes()).hexdigest(), SHA)

    def test_examples(self):
        for kind, channels in [('grayscale', 1), ('color', 3)]:
            path = HERE / 'examples' / f'RAW0001-{kind}.dng'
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

    def test_core_010(self):
        data = bytearray(self.source.read_bytes())
        expected = capture.read_capture(self.source).mosaic
        struct.pack_into('>I', data, 60, 0xA2369616)
        for n in range(1, 5):
            struct.pack_into('>I', data, 4, n)
            struct.pack_into('>I', data, 508, zlib.crc32(data[:508]))
            path = self.out / f'RAW000{n}.BIN'
            path.write_bytes(data)
            np.testing.assert_array_equal(capture.read_capture(path).mosaic, expected)
        data[:4] = b'EXF1'
        struct.pack_into('>I', data, 508, zlib.crc32(data[:508]))
        path.write_bytes(data)
        with self.assertRaisesRegex(ValueError, 'flushed'):
            capture.read_capture(path)

    def test_core_011(self):
        data = bytearray(self.source.read_bytes())
        expected = capture.read_capture(self.source).mosaic
        for slot, aperture, shutter, time in [
            (1, 28, 5000, (10, 5000)), (2, 56, 20, (10, 20)),
            (3, 90, 0x8000000A, (10, 10)), (4, 91, 0x80000028, (40, 10))
        ]:
            with self.subTest(slot=slot):
                struct.pack_into('>I', data, 4, slot)
                struct.pack_into('>4I', data, 48, shutter, aperture, 15, 0x656C5BC7)
                struct.pack_into('>I', data, 508, zlib.crc32(data[:508]))
                path = self.out / f'RAW000{slot}.BIN'
                path.write_bytes(data)
                np.testing.assert_array_equal(capture.read_capture(path).mosaic, expected)
                for output in rs.convert(path, self.out):
                    with tifffile.TiffFile(output) as image:
                        tags = image.pages[0].tags
                        self.assertEqual(tags[305].value, 'RAWSpark V0.1.2 Build 0004')
                        exif = tags[34665].value
                        self.assertEqual(exif['ExposureTime'], time)
                        self.assertEqual(exif['FNumber'], (aperture, 10))
                        self.assertNotIn('ISOSpeedRatings', exif)

    def test_invalid_inputs(self):
        path = self.out / 'test.bin'
        original = self.source.read_bytes()
        for change in ['short', 'blank', 'header', 'payload', 'layout', 'core']:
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
                    buf[16 if change == 'layout' else 60] ^= 1
                    struct.pack_into('>I', buf, 508, zlib.crc32(buf[:508]))
                path.write_bytes(buf)
                with self.assertRaises(ValueError):
                    rs.convert(path)
                self.assertFalse(list(self.out.glob('*.dng')))

    def test_no_overwrite(self):
        path = self.out / 'RAW0001-color.dng'
        path.write_bytes(b'keep')
        with self.assertRaises(FileExistsError):
            rs.convert(self.source, self.out)
        self.assertEqual(path.read_bytes(), b'keep')
        self.assertFalse((self.out / 'RAW0001-grayscale.dng').exists())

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
