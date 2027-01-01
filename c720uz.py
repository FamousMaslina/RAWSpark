"""EXSpark C-720UZ. Preserve every site in the headerless 10-bit mosaic."""
import hashlib
import struct
import zlib

import numpy as np

from dng import (BYTE, LONG, RATIONAL, SHORT, SRATIONAL, UNDEFINED, SOFTWARE,
                 _image_tags, _tag, _text, assemble)

HEIGHT, WIDTH = 1500, 2016
SIZE = HEIGHT * WIDTH * 2
BLACK, WHITE = 16, 1023
CROP = 16, 6, 1984, 1488
# Provisional scene rendering. Only the preview and profile use these matrices.
XYZ_RGB = np.array([[3.240454, -1.537138, -.498531],
                    [-.969266, 1.876011, .041556],
                    [.055643, -.204026, 1.057225]])
MIX = np.array([[.79, .18, .03], [.10, .82, .08], [.03, .18, .79]])


def _exposure(words):
    # B7 splits each byte low nibble first across two Bayer words.
    # No other padding may be used, even when the packet CRC matches.
    padding = (words & 63).ravel()
    if not padding.any():
        return {}
    nibbles = padding[32:96]
    if padding[:32].any() or padding[96:].any() or nibbles.max() > 15:
        raise ValueError('Invalid C-720UZ Bayer alignment or exposure padding.')
    packet = (nibbles[::2] | (nibbles[1::2] << 4)).astype('u1').tobytes()
    magic, num, den, aperture, scale, iso, mode, check = struct.unpack('<4s7I', packet)
    if magic != b'C7X7' or zlib.crc32(packet[:28]) != check:
        raise ValueError('Invalid C-720UZ RAW EXIF signature or checksum.')
    if not (0 < num <= 65 * den and 0 < den <= 3000000 and 1 <= aperture <= 220
            and scale == 10 and 1 <= iso <= 1800 and mode <= 8):
        raise ValueError('Invalid C-720UZ exposure values.')
    # Same program mapping as Olympus USER 0x4006d3d0.
    program = (2, 3, 4, 1)[mode] if mode < 4 else 5
    return {33434: _tag(RATIONAL, num, den), 33437: _tag(RATIONAL, aperture, scale),
            34850: _tag(SHORT, program), 34855: _tag(SHORT, iso),
            36864: (UNDEFINED, b'0230'), 41986: _tag(SHORT, int(mode == 3))}


def decode_with_exif(data):
    if len(data) != SIZE:
        raise ValueError(f'C-720UZ expects exactly {SIZE:,} bytes.')
    words = np.frombuffer(data, dtype='<u2').reshape(HEIGHT, WIDTH)
    # The firmware writes three probes to every row before capture.
    checks = np.frombuffer(data, dtype='<u4').reshape(HEIGHT, WIDTH // 2)
    for index, value in ((0, 0xe59a71c3), (504, 0xb65dc40e), (1007, 0x93f26a5b)):
        if np.any(checks[:, index] == value):
            raise ValueError('C-720UZ capture probe remains. Keep the file for inspection.')
    exif = _exposure(words)
    pixels = words >> 6
    if pixels.max() == pixels.min():
        raise ValueError('The RAW contains only one value. Check the original file.')
    return pixels, exif


def decode(data):
    return decode_with_exif(data)[0]


def _white_level(pixels):
    """Recognize the two measured ISO 64 clipping plateaus without EXIF."""
    if not 850 <= pixels.max() <= 900:
        return WHITE
    # Saturated rows alternate around 828 and 787. Require both colors
    # on each row to flatten together across many complete Bayer cells.
    r, g1 = pixels[::2, ::2], pixels[::2, 1::2]
    g2, b = pixels[1::2, ::2], pixels[1::2, 1::2]
    plateau = ((r > 795) & (r < 865) & (g1 > 805) & (g1 < 865) &
               (g2 > 755) & (g2 < 825) & (b > 755) & (b < 825))
    if np.count_nonzero(plateau) >= 512:
        offset = np.median(g1[plateau]) - np.median(g2[plateau])
        if 30 <= offset <= 55:
            return 755
    return WHITE


def _render(pixels, white=WHITE, exposure=.4):
    x, y, w, h = CROP
    area = pixels[y:y+h, x:x+w].astype(np.float32)
    rgb = np.stack((area[::2, ::2], (area[1::2, ::2]+area[::2, 1::2])/2,
                    area[1::2, 1::2]), axis=-1)
    # Average four 2x2 cells per preview pixel. Estimate a neutral using
    # well exposed midtones, avoiding noise near black and clipped highlights.
    rgb = rgb.reshape(h//4, 2, w//4, 2, 3).mean(axis=(1, 3))
    valid = (rgb.min(axis=2) > BLACK+10) & (rgb.max(axis=2) < white-32)
    rgb -= BLACK
    if np.count_nonzero(valid) >= 128:
        mid = rgb[valid]
        neutral = np.clip(np.median(mid / mid[:, 1:2], axis=0), .3, 2.5)
        neutral = neutral / neutral.max()
    else:
        neutral = np.ones(3)
    balanced = rgb / (white-BLACK) / neutral
    if white != WHITE:
        balanced = np.minimum(balanced, 1)
    small = balanced @ np.linalg.inv(MIX).T
    small = np.clip(small * 2**exposure, 0, 1)
    srgb = np.where(small <= .0031308, 12.92*small, 1.055*small**(1/2.4)-.055)
    return np.rint(srgb*255).astype('u1'), neutral


def _fraction(values):
    return [v for k in values.ravel() for v in (int(round(k*1000000)), 1000000)]


def encode_native(pixels, original=None, exif=None):
    """Emit the original 2016 x 1500 plane. Cropping is DNG metadata only."""
    pixels = pixels.astype('<u2', copy=False)
    # A recorded ISO takes priority over a similar-looking scene.
    # Older captures have no ISO, so they still use the plateau test.
    iso = (exif or {}).get(34855)
    white = _white_level(pixels) if iso is None or iso == _tag(SHORT, 64) else WHITE
    # The lower white point already adds about 0.45 EV.
    tenths = 4 if white == WHITE else 0
    preview, neutral = _render(pixels, white, tenths / 10)
    main = _image_tags(preview, True)
    main.update({
        270: _text('C-720UZ native samples. Provisional RGGB, crop, black level, WB and color matrix.'),
        271: _text('OLYMPUS'), 272: _text('C720UZ'), 274: _tag(SHORT, 1), 305: _text(SOFTWARE),
        330: _tag(LONG, 0), 50706: (BYTE, bytes([1, 2, 0, 0])),
        50707: (BYTE, bytes([1, 1, 0, 0])), 50708: _text('Olympus C-720UZ EXSpark'),
        50721: _tag(SRATIONAL, *_fraction(MIX @ XYZ_RGB)),
        50728: _tag(RATIONAL, *_fraction(neutral)), 50730: _tag(SRATIONAL, tenths, 10),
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
        33422: (BYTE, bytes([0, 1, 1, 2])), 50710: (BYTE, bytes([0, 1, 2])),
        50711: _tag(SHORT, 1), 50714: _tag(SHORT, BLACK), 50717: _tag(LONG, white),
        50718: _tag(RATIONAL, 1, 1, 1, 1), 50719: _tag(LONG, *CROP[:2]),
        50720: _tag(LONG, *CROP[2:]), 50829: _tag(LONG, 0, 0, HEIGHT, WIDTH),
    })
    return assemble(main, raw, preview, pixels, exif)
