"""Shared DNG writer and Olympus C-2 CMYG, linear and derived RGGB modes."""
import hashlib
from struct import pack

import numpy as np
import cmyg


VERSION = "V0.6.1"
BUILD = "0021"
SOFTWARE = f"RAWSpark {VERSION} Build {BUILD}"
PACKAGE = f"RAWSpark-{VERSION}-b{BUILD}"
CROP = (8, 3, 1600, 1200)

# TIFF field types and the number of bytes per item.
BYTE, ASCII, SHORT, LONG, RATIONAL, UNDEFINED, SRATIONAL = 1, 2, 3, 4, 5, 7, 10
SIZES = {BYTE: 1, ASCII: 1, SHORT: 2, LONG: 4, RATIONAL: 8, UNDEFINED: 1, SRATIONAL: 8}


def _tag(kind, *values):
    fmt = {SHORT: 'H', LONG: 'I', RATIONAL: 'I', SRATIONAL: 'i'}[kind]
    return kind, pack('<' + fmt * len(values), *values)


def _text(value):
    return ASCII, value.encode('ascii') + b'\0'


def _append_ifd(buf, tags):
    # Reserve the directory, then append out-of-line values on word boundaries.
    start = len(buf)
    buf.extend(bytes(2 + 12 * len(tags) + 4))
    directory = bytearray(pack('<H', len(tags)))
    for tag, (kind, data) in sorted(tags.items()):
        directory.extend(pack('<HHI', tag, kind, len(data) // SIZES[kind]))
        if len(data) <= 4:
            directory.extend(data.ljust(4, b'\0'))
        else:
            directory.extend(pack('<I', len(buf)))
            buf.extend(data)
            if len(buf) % 2:
                buf.append(0)
    buf[start:start + len(directory)] = directory
    return start


def _image_tags(pixels, preview):
    h, w = pixels.shape[:2]
    planes = 1 if pixels.ndim == 2 else 3
    return {
        254: _tag(LONG, int(preview)), 256: _tag(LONG, w), 257: _tag(LONG, h),
        258: _tag(SHORT, *([8 if preview else 16] * planes)),
        259: _tag(SHORT, 1), 262: _tag(SHORT, 2 if preview else 34892),
        273: _tag(LONG, 0), 277: _tag(SHORT, planes), 278: _tag(LONG, h),
        279: _tag(LONG, pixels.nbytes), 284: _tag(SHORT, 1),
    }


def _preview(linear):
    x, y, w, h = CROP
    crop = linear[y:y+h, x:x+w]
    small = crop.reshape(h//5, 5, w//5, 5, -1).mean(axis=(1, 3))
    if small.shape[-1] == 1:
        small = small.repeat(3, axis=2)
    small = np.clip(small, 0, 1)
    srgb = np.where(small <= 0.0031308, 12.92 * small, 1.055 * small ** (1 / 2.4) - 0.055)
    return np.rint(srgb * 255).astype('u1')


def _exif(capture):
    tags = {}
    shutter = capture.shutter
    value = shutter & 0x7fffffff
    if 0 < value <= 20000:
        n, d = (value, 10) if shutter >> 31 else (10, value)
        tags[33434] = _tag(RATIONAL, n, d)
    if capture.aperture in (28, 56, 90, 91):
        tags[33437] = _tag(RATIONAL, capture.aperture, 10)
    return tags


def _bayer_copy(linear):
    """Sample the display crop on an RGGB grid. The C-2 itself uses CMYG."""
    x, y, w, h = CROP
    image = linear[y:y+h, x:x+w]
    if image.ndim == 2:
        # A neutral RGB reconstruction has the same value at all three channels.
        return image
    grid = image[:, :, 1].copy()
    grid[::2, ::2] = image[::2, ::2, 0]
    grid[1::2, 1::2] = image[1::2, 1::2, 2]
    return grid


def encode(capture, linear, *, bayer=False, original=None, native=False, calibrated=False):
    color = linear.ndim == 3
    if native:
        if bayer or calibrated:
            raise ValueError('Native CMYG must be a separate output.')
        pixels = capture.mosaic.astype('<u2', copy=False)
    else:
        # Reserve one stop for positive excursions of the color matrix.
        samples = _bayer_copy(linear) if bayer else linear
        scaled = np.clip(samples * (0.5 if color else 1.0), 0, 1)
        pixels = np.rint(scaled * 65535).astype('<u2')
    preview = _preview(linear)
    exif = _exif(capture)
    main = _image_tags(preview, True)
    main.update({
        271: _text("OLYMPUS"), 272: _text("C-2 / D-230"),
        274: _tag(SHORT, 1), 305: _text(SOFTWARE),
        330: _tag(LONG, 0),  # SubIFD
        50706: (BYTE, bytes([1, 2, 0, 0])), 50707: (BYTE, bytes([1, 1, 0, 0])),
        50708: _text("Olympus C-2 RAWSpark " + ("Color" if color else "Grayscale")),
        50730: _tag(SRATIONAL, int(color and not native), 1),
        50972: (BYTE, hashlib.md5(pixels.tobytes(), usedforsecurity=False).digest()),
    })
    if exif:
        main[34665] = _tag(LONG, 0)
    if original:
        name, data = original
        main[50827] = (BYTE, name.encode('utf-8') + b'\0')
        main[50828] = (UNDEFINED, data)
        main[50973] = (BYTE, hashlib.md5(data, usedforsecurity=False).digest())
    if calibrated:
        main[50708] = _text("Olympus C-2 RAWSpark Calibrated RGB")
        main[270] = _text("C-2 experimental linear RGB from a JPEG-derived profile.")
    if bayer:
        label = "Calibrated" if calibrated else ("Color" if color else "Grayscale")
        main[50708] = _text(f"Olympus C-2 RAWSpark Derived RGGB {label}")
        main[270] = _text(f"Experimental {label} RGGB copy reconstructed from C-2 CMYG.")
    if native:
        main.update({
            270: _text("Native C-2 CMYG. Provisional A-first order, fixed white and JPEG-derived profile."),
            50708: _text("Olympus C-2 RAWSpark Native CMYG"),
            50721: _tag(SRATIONAL, *(v for n in cmyg.MATRIX for v in (n, cmyg.SCALE))),
            50728: _tag(RATIONAL, *(v for n in cmyg.NEUTRAL for v in (n, cmyg.SCALE))),
            50778: _tag(SHORT, 21),
        })
    elif color or bayer:
        # XYZ D65 to linear sRGB. The estimated WB is applied in reconstruction.
        matrix = (3240454, -1537138, -498531, -969266, 1876011, 41556,
                  55643, -204026, 1057225)
        main[50721] = _tag(SRATIONAL, *(v for n in matrix for v in (n, 1000000)))
        main[50728] = _tag(RATIONAL, 1, 1, 1, 1, 1, 1)
        main[50778] = _tag(SHORT, 21)  # D65
    raw = _image_tags(pixels, False)
    planes = 3 if pixels.ndim == 3 else 1
    raw.update({
        50714: _tag(SHORT, *([0] * planes)),
        50717: _tag(LONG, *([65535] * planes)),
        50718: _tag(RATIONAL, 1, 1, 1, 1),
        50719: _tag(LONG, *CROP[:2]), 50720: _tag(LONG, *CROP[2:]),
    })
    if native:
        raw.update({
            262: _tag(SHORT, 32803),
            33421: _tag(SHORT, 2, 2),
            33422: (BYTE, cmyg.PATTERN),
            50710: (BYTE, cmyg.PLANES),
            50711: _tag(SHORT, 1),
            50717: _tag(LONG, 1023),
        })
    elif bayer:
        raw.update({
            262: _tag(SHORT, 32803),  # CFA
            33421: _tag(SHORT, 2, 2),
            33422: (BYTE, bytes([0, 1, 1, 2])),  # R G / G B
            50710: (BYTE, bytes([0, 1, 2])),
            50711: _tag(SHORT, 1),
            50719: _tag(LONG, 0, 0),
        })

    return assemble(main, raw, preview, pixels, exif)


def assemble(main, raw, preview, pixels, exif=None):
    """Write the RGB preview and a single uncompressed raw SubIFD."""
    def directories():
        buf = bytearray(pack('<2sHI', b'II', 42, 8))
        _append_ifd(buf, main)
        if exif:
            main[34665] = _tag(LONG, _append_ifd(buf, exif))
        main[330] = _tag(LONG, _append_ifd(buf, raw))
        return buf

    # All pointer fields have a fixed width. Resolve them on the first pass.
    start = len(directories())
    main[273] = _tag(LONG, start)
    raw[273] = _tag(LONG, start + preview.nbytes)
    result = directories()
    result.extend(preview.tobytes())
    result.extend(pixels.tobytes())
    return result
