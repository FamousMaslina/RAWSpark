"""Validate Olympus C-2 EXR1 captures and reconstruct linear images."""
from dataclasses import dataclass
from pathlib import Path
import struct
import zlib

import numpy as np


WIDTH, HEIGHT, STRIDE = 1616, 1203, 2048
LAYOUT = (0x010AE800, 602, 0x011DD800, 601, STRIDE, WIDTH, 10, 0x9365C)
CORE_CRC = 0x6DDA2F53
SUPPORTED_CORE_CRCS = {
    CORE_CRC: "V0.8",
    0xA2369616: "V0.10",
    0x656C5BC7: "V0.11",
    0x3D4569EF: "V1.0",  # Firmware V3.0, displayed as RC2 on the camera
    0xDDFE7DA8: "V1.0.1",
    0x416C70A4: "V1.1",  # Original and film-processed EXR1 slots share this ID.
    0x1824A57D: "V1.1-Build2",
    0x56989334: "V1.1-Build3",
    0xC06DF66E: "V1.2-RC2-B3",
    0x26CBEA16: "V1.2-RC1",
}
SIZE = 512 + STRIDE * HEIGHT


@dataclass
class Capture:
    mosaic: np.ndarray
    shutter: int
    aperture: int


def read_capture(path: Path) -> Capture:
    with path.open('rb') as f:
        return decode_capture(f.read(SIZE + 1))


def decode_capture(data: bytes) -> Capture:
    if len(data) != SIZE:
        raise ValueError(f'Expected a {SIZE:,}-byte EXSpark RAW capture.')
    header = struct.unpack_from('>128I', data)
    if data[:4] == b'EXB1':
        raise ValueError('This is a blank slot. Select a completed RAW capture.')
    if data[:4] == b'EXF1':
        raise ValueError('This slot was flushed. Select a completed RAW capture.')
    if data[:4] != b'EXR1':
        raise ValueError('Missing EXR1 header. Select a completed RAW slot BIN.')
    if header[127] != zlib.crc32(data[:508]):
        raise ValueError('RAW header CRC mismatch.')
    if not header[1] or any(header[16:127]) or header[2] != SIZE - 512 or header[4:12] != LAYOUT:
        raise ValueError('Invalid or unsupported EXR1 layout.')
    if header[15] not in SUPPORTED_CORE_CRCS:
        supported = ', '.join(SUPPORTED_CORE_CRCS.values())
        raise ValueError(f'Unsupported Core. Supported EXSpark Core versions are {supported}.')
    payload = memoryview(data)[512:]
    if header[3] != zlib.crc32(payload):
        raise ValueError('RAW payload CRC mismatch. Check the original file.')

    # Each row has 404 groups of four MSB-first samples and 28 unused bytes.
    rows = np.frombuffer(payload, np.uint8).reshape(HEIGHT, STRIDE)
    groups = rows[:, :2020].reshape(HEIGHT, -1, 5).astype(np.uint16)
    a, b, c, d, e = groups.transpose(2, 0, 1)
    fields = np.empty((HEIGHT, WIDTH), np.uint16)
    fields[:, 0::4] = (a << 2) | (b >> 6)
    fields[:, 1::4] = ((b & 63) << 4) | (c >> 4)
    fields[:, 2::4] = ((c & 15) << 6) | (d >> 2)
    fields[:, 3::4] = ((d & 3) << 8) | e
    mosaic = np.empty_like(fields)
    mosaic[::2], mosaic[1::2] = fields[:602], fields[602:]
    return Capture(mosaic, header[12], header[13])


def _smooth(image):
    """Separable [1, 2, 1] filter with reflected boundary samples."""
    p = np.pad(image, ((1, 1), (0, 0)), 'reflect')
    v = (p[:-2] + 2 * image + p[2:]) * 0.25
    p = np.pad(v, ((0, 0), (1, 1)), 'reflect')
    return (p[:, :-2] + 2 * v + p[:, 2:]) * 0.25


def _plane(mosaic, y, x):
    # Bilinear interpolation from just this position in the 2x2 cell.
    sparse = np.zeros(mosaic.shape, np.float32)
    sparse[y::2, x::2] = mosaic[y::2, x::2]
    return _smooth(sparse) * 4


def _components(ye, cy, gr, mg):
    # Adapted from the C-2 firmware color statistics transform.
    m = mg - gr / 8
    s = m + ye + cy + gr
    d1 = m + ye - gr - cy
    d2 = m + cy - ye - gr
    return (36 * s + 136 * d1, 72 * s - 80 * d1 - 70 * d2, 36 * s + 120 * d2)


# Diag4 white target, in scanner order. Provisional reference only.
WHITE = _components(317.88, 339.71, 248.13, 266.67)


def reconstruct(mosaic, color=True):
    """Return full-size linear luminance and optionally approximate linear RGB."""
    planes = [_plane(mosaic, y, x) for y in range(2) for x in range(2)]
    light = sum(planes) / (4 * 1023)
    if not color:
        return light, None

    # Smooth chroma before differencing. Restore spatial detail with the ratio
    # of the original luminance to its low-pass version.
    smooth = [_smooth(_smooth(p)) for p in planes]
    base = sum(smooth) / (4 * 1023)
    channels = _components(*smooth)
    valid = (base > 0.04) & (np.maximum.reduce(smooth) < 980)
    target = base[valid].mean() if valid.sum() > 100 else None
    detail = light / np.maximum(base, 1e-6)
    rgb = np.empty((*light.shape, 3), np.float32)
    for i, (channel, ref) in enumerate(zip(channels, WHITE)):
        # Normalize the four-filter response to the measured white. Apply
        # limited gray-world adaptation so a dominant color can survive.
        channel *= (293.1 / 1023) / ref
        if target is not None:
            ratio = target / max(channel[valid].mean(), 0.001)
            channel *= np.clip(ratio, 0.5, 2.0) ** 0.65
        rgb[:, :, i] = channel * detail
    return light, rgb
