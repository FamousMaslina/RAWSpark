"""EXSpark C-720UZ V0.1. Preserve every site in the headerless 10-bit mosaic."""
import hashlib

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


def decode(data):
    if len(data) != SIZE:
        raise ValueError(f'C-720UZ V0.1 expects exactly {SIZE:,} bytes.')
    words = np.frombuffer(data, dtype='<u2').reshape(HEIGHT, WIDTH)
    # The firmware writes three probes to every row before capture.
    checks = np.frombuffer(data, dtype='<u4').reshape(HEIGHT, WIDTH // 2)
    for index, value in ((0, 0xe59a71c3), (504, 0xb65dc40e), (1007, 0x93f26a5b)):
        if np.any(checks[:, index] == value):
            raise ValueError('C-720UZ capture probe remains. Keep the file for inspection.')
    if np.any(words & 63):
        raise ValueError('Expected C-720UZ little-endian samples in bits 15 through 6.')
    if words.max() == words.min():
        raise ValueError('The RAW contains only one value. Check the original file.')
    return words >> 6


def _render(pixels):
    x, y, w, h = CROP
    area = pixels[y:y+h, x:x+w].astype(np.float32)
    rgb = np.stack((area[::2, ::2], (area[1::2, ::2]+area[::2, 1::2])/2,
                    area[1::2, 1::2]), axis=-1)
    # Average four 2x2 cells per preview pixel. Estimate a neutral using
    # well exposed midtones, avoiding noise near black and clipped highlights.
    rgb = rgb.reshape(h//4, 2, w//4, 2, 3).mean(axis=(1, 3))
    valid = (rgb.min(axis=2) > BLACK+10) & (rgb.max(axis=2) < WHITE-32)
    rgb -= BLACK
    if np.count_nonzero(valid) >= 128:
        mid = rgb[valid]
        neutral = np.clip(np.median(mid / mid[:, 1:2], axis=0), .3, 2.5)
        neutral = neutral / neutral.max()
    else:
        neutral = np.ones(3)
    small = (rgb / (WHITE-BLACK) / neutral) @ np.linalg.inv(MIX).T
    small = np.clip(small * 2**.4, 0, 1)
    srgb = np.where(small <= .0031308, 12.92*small, 1.055*small**(1/2.4)-.055)
    return np.rint(srgb*255).astype('u1'), neutral


def _fraction(values):
    return [v for k in values.ravel() for v in (int(round(k*1000000)), 1000000)]


def encode_native(pixels, original=None):
    """Emit the original 2016 x 1500 plane. Cropping is DNG metadata only."""
    pixels = pixels.astype('<u2', copy=False)
    preview, neutral = _render(pixels)
    main = _image_tags(preview, True)
    main.update({
        270: _text('C-720UZ native samples. Provisional RGGB, crop, black level, WB and color matrix.'),
        271: _text('OLYMPUS'), 272: _text('C720UZ'), 274: _tag(SHORT, 1), 305: _text(SOFTWARE),
        330: _tag(LONG, 0), 50706: (BYTE, bytes([1, 2, 0, 0])),
        50707: (BYTE, bytes([1, 1, 0, 0])), 50708: _text('Olympus C-720UZ EXSpark'),
        50721: _tag(SRATIONAL, *_fraction(MIX @ XYZ_RGB)),
        50728: _tag(RATIONAL, *_fraction(neutral)), 50730: _tag(SRATIONAL, 4, 10),
        50778: _tag(SHORT, 21),
        50972: (BYTE, hashlib.md5(pixels.tobytes(), usedforsecurity=False).digest()),
    })
    if original:
        name, data = original
        main[50827] = (BYTE, name.encode('utf-8') + b'\0')
        main[50828] = (UNDEFINED, data)
        main[50973] = (BYTE, hashlib.md5(data, usedforsecurity=False).digest())
    raw = _image_tags(pixels, False)
    raw.update({
        262: _tag(SHORT, 32803), 33421: _tag(SHORT, 2, 2),
        33422: (BYTE, bytes([0, 1, 1, 2])), 50710: (BYTE, bytes([0, 1, 2])),
        50711: _tag(SHORT, 1), 50714: _tag(SHORT, BLACK), 50717: _tag(LONG, WHITE),
        50718: _tag(RATIONAL, 1, 1, 1, 1), 50719: _tag(LONG, *CROP[:2]),
        50720: _tag(LONG, *CROP[2:]), 50829: _tag(LONG, 0, 0, HEIGHT, WIDTH),
    })
    return assemble(main, raw, preview, pixels)
