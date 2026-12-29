"""EXS-Z2 12-bit BGGR files, with optional B3 exposure metadata."""
import hashlib
import struct
import zlib

import numpy as np

from dng import (BYTE, LONG, RATIONAL, SHORT, SRATIONAL, UNDEFINED, SOFTWARE,
                 _image_tags, _tag, _text, assemble)

HEIGHT, WIDTH = 1710, 2288
FIELD = 2934784
SIZE = 2 * FIELD
PAD = 424
FILL = bytes.fromhex('2de24db8')
CROP = 10, 4, 2272, 1704
# LibRaw DiMAGE Z2 D65 matrix and normalized daylight multipliers.
MATRIX = (11280, -3564, -1370, -4655, 12374, 2282, -1423, 2168, 5396)
GAINS = (18417, 10000, 15595)


def _exif(packet):
    """Validate the bounded B3 layout without following file-supplied offsets."""
    # B3 writes plain RAW when even one padding word varies. Allow a few
    # such variations only when no EXIF marker is present.
    if not packet.startswith(b'Z2Exif') and packet.count(FILL) >= 50:
        return {}
    if packet[:8] != b'Z2Exif\0\0':
        raise ValueError('Unrecognized Z2 RAW padding or damaged EXIF signature.')
    if zlib.crc32(packet[:212]) != int.from_bytes(packet[212:], 'little'):
        raise ValueError('Z2 EXIF CRC mismatch. Keep the original RAW.')
    tiff = packet[8:212]
    if (tiff[:10] != b'II*\0\x08\0\0\0\x04\0' or tiff[58:66] != bytes(6)+b'\x06\0'
            or tiff[138:142] != bytes(4) or tiff[176:186] != b'DiMAGE Z2\0'):
        raise ValueError('Invalid Z2 TIFF header or model.')

    def field(offset, tag, kind, count=1, expected=None):
        key, typ, n, value = struct.unpack_from('<HHII', tiff, offset)
        if (key, typ, n) != (tag, kind, count) or (expected is not None and value != expected):
            raise ValueError(f'Invalid Z2 EXIF field {tag}.')
        return value

    field(22, 272, 2, 10, 176)
    field(46, 34665, LONG, expected=64)
    field(66, 33434, RATIONAL, expected=144)
    field(78, 33437, RATIONAL, expected=152)
    program = field(90, 34850, SHORT)
    iso = field(102, 34855, SHORT)
    field(114, 36864, UNDEFINED, 4, int.from_bytes(b'0230', 'little'))
    mode = field(126, 41986, SHORT)
    us, seconds, aperture, scale = struct.unpack_from('<4I', tiff, 144)
    if (program not in (1, 2, 3, 4) or mode != int(program == 1) or not 1 <= iso <= 800
            or seconds != 1000000 or scale != 10 or not 1 <= us <= 30000000
            or not 28 <= aperture <= 80):
        raise ValueError('Invalid Z2 exposure values.')
    return {33434: _tag(RATIONAL, us, seconds), 33437: _tag(RATIONAL, aperture, scale),
            34850: _tag(SHORT, program), 34855: _tag(SHORT, iso),
            36864: (UNDEFINED, b'0230'), 41986: _tag(SHORT, mode)}


def decode(data):
    if len(data) != SIZE:
        raise ValueError(f'DiMAGE Z2 expects exactly {SIZE:,} bytes.')
    # Both field tails have repeated fill. A few words can vary. The metadata
    # occupies the first 216 bytes of the second tail when RAW EXIF is on.
    if data[FIELD-PAD:FIELD].count(FILL) < 96 or data[-208:].count(FILL) < 42:
        raise ValueError('Expected two DiMAGE Z2 RAW field tails.')
    exif = _exif(data[-PAD:-208])
    fields = np.frombuffer(data, 'u1').reshape(2, FIELD)[:, :-PAD]
    triples = fields.reshape(-1, 4)[:, ::-1].reshape(-1, 3).astype('<u2')
    a, b, c = triples.T
    pairs = np.stack(((a << 4) | (b >> 4), ((b & 15) << 8) | c), axis=1)
    pixels = pairs.reshape(2, HEIGHT//2, WIDTH).transpose(1, 0, 2).reshape(HEIGHT, WIDTH)
    if any(plane.min() == plane.max() for plane in (pixels[::2], pixels[1::2])):
        raise ValueError('Empty or uniform Z2 field. Check the original RAW.')
    return pixels, exif


def _preview(pixels):
    x, y, w, h = CROP
    area = pixels[y:y+h, x:x+w].astype(np.float32)
    rgb = np.stack((area[1::2, 1::2], (area[1::2, ::2]+area[::2, 1::2])/2,
                    area[::2, ::2]), axis=-1).reshape(h//4, 2, w//4, 2, 3).mean(axis=(1, 3))
    xyz_rgb = np.array([[3.240454, -1.537138, -.498531],
                        [-.969266, 1.876011, .041556], [.055643, -.204026, 1.057225]])
    transform = xyz_rgb @ np.linalg.inv(np.array(MATRIX).reshape(3, 3)/10000)
    linear = np.clip((rgb / 4095) @ transform.T, 0, 1)
    srgb = np.where(linear <= .0031308, 12.92*linear, 1.055*linear**(1/2.4)-.055)
    return np.rint(srgb*255).astype('u1')


def encode_native(pixels, exif, original=None):
    pixels = pixels.astype('<u2', copy=False)
    preview = _preview(pixels)
    main = _image_tags(preview, True)
    main.update({
        271: _text('Konica Minolta Camera, Inc.'), 272: _text('DiMAGE Z2'),
        274: _tag(SHORT, 1), 305: _text(SOFTWARE), 330: _tag(LONG, 0),
        50706: (BYTE, bytes([1, 2, 0, 0])), 50707: (BYTE, bytes([1, 1, 0, 0])),
        50708: _text('Konica Minolta DiMAGE Z2'),
        50721: _tag(SRATIONAL, *(v for n in MATRIX for v in (n, 10000))),
        50728: _tag(RATIONAL, *(v for gain in GAINS for v in (10000, gain))),
        50778: _tag(SHORT, 21),
        50972: (BYTE, hashlib.md5(pixels.tobytes(), usedforsecurity=False).digest()),
    })
    if exif:
        main[34665] = _tag(LONG, 0)
    if original:
        name, data = original
        main[50827] = (BYTE, name.encode('utf-8') + b'\0')
        main[50828] = (UNDEFINED, data)
        main[50973] = (BYTE, hashlib.md5(data, usedforsecurity=False).digest())
    raw = _image_tags(pixels, False)
    raw.update({
        262: _tag(SHORT, 32803), 33421: _tag(SHORT, 2, 2),
        33422: (BYTE, bytes([2, 1, 1, 0])), 50710: (BYTE, bytes([0, 1, 2])),
        50711: _tag(SHORT, 1), 50714: _tag(SHORT, 0), 50717: _tag(LONG, 4095),
        50718: _tag(RATIONAL, 1, 1, 1, 1), 50719: _tag(LONG, *CROP[:2]),
        50720: _tag(LONG, *CROP[2:]), 50829: _tag(LONG, 0, 0, HEIGHT, WIDTH),
    })
    return assemble(main, raw, preview, pixels, exif)
