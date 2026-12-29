"""Lossless EXSpark BIN and RAW storage in DNG OriginalRawFileData."""
from hashlib import md5
from struct import pack, unpack_from
import zlib

from capture import SIZE, decode_capture
import c720uz
import z2


BLOCK = 65536


def _layout(size):
    if size not in (SIZE, c720uz.SIZE, z2.SIZE):
        raise ValueError('Unexpected embedded EXSpark input size.')
    count = (size + BLOCK - 1) // BLOCK
    return count, 4 * (count + 2)


def archive(data):
    # DNG stores the fork length and its block index in big-endian order,
    # even in a little-endian TIFF. Seven empty fork/type fields follow.
    size = len(data)
    count, first = _layout(size)
    blocks = [zlib.compress(data[i:i+BLOCK]) for i in range(0, size, BLOCK)]
    offsets = [first]
    for part in blocks:
        offsets.append(offsets[-1] + len(part))
    return pack(f'>{count + 2}I', size, *offsets) + b''.join(blocks) + bytes(28)


def _unpack(data):
    if len(data) < 4:
        raise ValueError('Truncated original.')
    size, = unpack_from('>I', data)
    count, first = _layout(size)
    if len(data) < first:
        raise ValueError('Truncated original-file index.')
    offsets = unpack_from(f'>{count + 1}I', data, 4)
    if offsets[0] != first or offsets[-1] > len(data) or any(
            a >= b for a,b in zip(offsets, offsets[1:])):
        raise ValueError('Invalid embedded file index.')
    parts = []
    for i, (start, end) in enumerate(zip(offsets, offsets[1:])):
        expected = min(BLOCK, size - BLOCK * i)
        inflater = zlib.decompressobj()
        try:
            part = inflater.decompress(data[start:end], expected + 1)
        except zlib.error as error:
            raise ValueError('Damaged embedded file.') from error
        if not inflater.eof or inflater.unused_data or len(part) != expected:
            raise ValueError('Invalid compressed block.')
        parts.append(part)
    result = b''.join(parts)
    if size == c720uz.SIZE:
        c720uz.decode(result)
    elif size == z2.SIZE:
        z2.decode(result)
    else:
        decode_capture(result)
    return result


def recover(path):
    """Read only the two required IFD0 fields from a little-endian RS DNG."""
    tags = {}
    with path.open('rb') as f:
        def read(n):
            data = f.read(n)
            if len(data) != n:
                raise ValueError('Incomplete DNG.')
            return data

        magic, offset = unpack_from('<4sI', read(8))
        if magic != b'II*\0':
            raise ValueError('Select a RAWSpark DNG with an embedded RAW or BIN.')
        f.seek(offset)
        count, = unpack_from('<H', read(2))
        if count > 4096:
            raise ValueError('Invalid DNG directory.')
        for _ in range(count):
            tag, kind, size, offset = unpack_from('<HHII', read(12))
            if tag in (50828, 50973):
                tags[tag] = (kind, size, offset)
        if 50828 not in tags or 50973 not in tags:
            raise ValueError('No verified original in this DNG. Enable Embed original at conversion.')
        kind, size, offset = tags[50828]
        if kind != 7 or size > max(SIZE, c720uz.SIZE, z2.SIZE) + BLOCK or tags[50973][:2] != (1, 16):
            raise ValueError('Unexpected DNG original-file tags.')
        f.seek(offset)
        data = read(size)
        f.seek(tags[50973][2])
        if md5(data, usedforsecurity=False).digest() != read(16):
            raise ValueError('Embedded file digest mismatch.')
    return _unpack(data)
