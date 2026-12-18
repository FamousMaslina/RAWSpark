"""Lossless EXR1 storage in DNG OriginalRawFileData, and local recovery."""
from hashlib import md5
from struct import pack, unpack_from
import zlib

from capture import SIZE, decode_capture


BLOCK = 65536
COUNT = (SIZE + BLOCK - 1) // BLOCK
FIRST = 4 * (COUNT + 2)


def archive(data):
    # DNG stores the fork length and its block index in big-endian order,
    # even in a little-endian TIFF. Seven empty fork/type fields follow.
    blocks = [zlib.compress(data[i:i+BLOCK]) for i in range(0, SIZE, BLOCK)]
    offsets = [FIRST]
    for part in blocks:
        offsets.append(offsets[-1] + len(part))
    return pack(f'>{COUNT + 2}I', SIZE, *offsets) + b''.join(blocks) + bytes(28)


def _unpack(data):
    if len(data) < FIRST or unpack_from('>I', data)[0] != SIZE:
        raise ValueError('Embedded file is not a C-2 EXR1 capture.')
    offsets = unpack_from(f'>{COUNT + 1}I', data, 4)
    if offsets[0] != FIRST or offsets[-1] > len(data):
        raise ValueError('Invalid embedded file index.')
    parts = []
    for i, (start, end) in enumerate(zip(offsets, offsets[1:])):
        expected = min(BLOCK, SIZE - BLOCK * i)
        inflater = zlib.decompressobj()
        try:
            part = inflater.decompress(data[start:end], expected + 1)
        except zlib.error as error:
            raise ValueError('Damaged embedded file.') from error
        if not inflater.eof or inflater.unused_data or len(part) != expected:
            raise ValueError('Invalid compressed block.')
        parts.append(part)
    result = b''.join(parts)
    decode_capture(result)  # Check the header, layout, Core and payload CRCs.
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
            raise ValueError('Select a RAWSpark DNG with an embedded BIN.')
        f.seek(offset)
        count, = unpack_from('<H', read(2))
        if count > 4096:
            raise ValueError('Invalid DNG directory.')
        for _ in range(count):
            tag, kind, size, offset = unpack_from('<HHII', read(12))
            if tag in (50828, 50973):
                tags[tag] = (kind, size, offset)
        if 50828 not in tags or 50973 not in tags:
            raise ValueError('No verified original in this DNG. Enable Embed original BIN at conversion.')
        kind, size, offset = tags[50828]
        if kind != 7 or size > SIZE + BLOCK or tags[50973][:2] != (1, 16):
            raise ValueError('Unexpected DNG original-file tags.')
        f.seek(offset)
        data = read(size)
        f.seek(tags[50973][2])
        if md5(data, usedforsecurity=False).digest() != read(16):
            raise ValueError('Embedded file digest mismatch.')
    return _unpack(data)
