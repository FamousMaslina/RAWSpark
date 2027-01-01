"""RAWSpark command line and shared conversion entry point."""
import argparse
from pathlib import Path
import sys

import cmyg
import c720uz
import z2
from capture import SIZE, decode_capture, reconstruct
from dng import SOFTWARE, encode
from original import archive, recover

MODES = ('grayscale', 'color', 'both', 'cmyg', 'calibrated', 'all')
DEFAULT = 'both'


def _write(paths, contents):
    for path in paths:
        if path.exists():
            raise FileExistsError(f'{path.name} already exists. Choose another folder.')
    paths[0].parent.mkdir(parents=True, exist_ok=True)
    created = []
    try:
        for path, data in zip(paths, contents, strict=True):
            with path.open('xb') as f:
                created.append(path)
                f.write(data)
    except BaseException:
        for path in created:
            path.unlink(missing_ok=True)
        raise
    return paths


def extract(source: Path, destination: Path | None = None):
    data = recover(source)
    extension = 'RAW' if len(data) in (c720uz.SIZE, z2.SIZE) else 'BIN'
    output = (destination or source.parent) / f'{source.stem}-original.{extension}'
    return _write([output], [data])


def convert(source: Path, destination: Path | None = None, mode: str | None = None,
            *, bayer_copy=False, embed_original=False):
    destination = destination or source.parent
    if source.suffix.lower() == '.raw':
        if mode is not None or bayer_copy:
            raise ValueError('C-720UZ and DiMAGE Z2 RAWs use native Bayer. Omit C-2 mode and Bayer options.')
        with source.open('rb') as f:
            data = f.read(max(z2.SIZE, c720uz.SIZE) + 1)
        if len(data) not in (z2.SIZE, c720uz.SIZE):
            raise ValueError(f'Expected {z2.SIZE:,} bytes for DiMAGE Z2 or {c720uz.SIZE:,} for C-720UZ.')
        original = (source.name, archive(data)) if embed_original else None
        path = destination / (source.stem + '.dng')
        if len(data) == z2.SIZE:
            pixels, exif = z2.decode(data)
            output = z2.encode_native(pixels, exif, original)
        else:
            pixels, exif = c720uz.decode_with_exif(data)
            output = c720uz.encode_native(pixels, original, exif)
        return _write([path], [output])
    if mode is None:
        mode = DEFAULT
    if mode not in MODES:
        raise ValueError('Unknown DNG mode.')
    if mode == 'cmyg' and bayer_copy:
        raise ValueError('Bayer copies require a linear output. Choose all or disable Bayer.')
    with source.open('rb') as f:
        data = f.read(SIZE + 1)
    capture = decode_capture(data)
    kinds = {'both': ('grayscale', 'color'),
             'all': ('grayscale', 'color', 'calibrated', 'cmyg')}.get(mode, (mode,))
    outputs = [(kind, False) for kind in kinds]
    if bayer_copy:
        outputs.extend((kind, True) for kind in kinds if kind != 'cmyg')
    paths = [destination / f"{source.stem}-{kind}{'-bayer' if bayer else ''}.dng"
             for kind, bayer in outputs]

    def contents():
        original = (source.name, archive(data)) if embed_original else None
        images = {}
        if 'color' in kinds or 'grayscale' in kinds:
            images['grayscale'], images['color'] = reconstruct(capture.mosaic, color='color' in kinds)
        if 'calibrated' in kinds or 'cmyg' in kinds:
            images['calibrated'] = images['cmyg'] = cmyg.render(capture.mosaic)
        for kind, bayer in outputs:
            yield encode(capture, images[kind], native=kind == 'cmyg', calibrated=kind == 'calibrated',
                         bayer=bayer, original=original)

    return _write(paths, contents())


def process(source, destination=None, *, mode=None, bayer_copy=False,
            embed_original=False, extract_original=False, mixed=False):
    """Apply C-2 options only to C-2 inputs in a mixed selection."""
    if extract_original:
        return extract(source, destination)
    if mixed and source.suffix.lower() == '.raw':
        mode, bayer_copy = None, False
    return convert(source, destination, mode, bayer_copy=bayer_copy,
                   embed_original=embed_original)


def main():
    parser = argparse.ArgumentParser(description=f'{SOFTWARE} | DiMAGE Z2, Olympus C-720UZ or C-2 to DNG')
    parser.add_argument('--version', action='version', version=SOFTWARE)
    parser.add_argument('sources', nargs='+', type=Path, help='Z2 or C-720UZ .RAW, C-2 .BIN or DNG for extraction')
    parser.add_argument('-o', '--output', type=Path, help='output directory (default: beside input)')
    parser.add_argument('-m', '--mode', choices=MODES,
                        help='C-2 only. both (default) writes grayscale and Natural Color. cmyg preserves the '
                             'sensor mosaic. calibrated writes Olympus Color. all writes all four.')
    parser.add_argument('--bayer-copy', action='store_true',
                        help='C-2 only. Also write experimental RGGB copies of linear files')
    parser.add_argument('--embed-original', action='store_true',
                        help='include the complete recoverable RAW or BIN in each DNG')
    parser.add_argument('--extract-original', action='store_true',
                        help='restore an embedded RAW or BIN from a RAWSpark DNG')
    args = parser.parse_args()
    if args.extract_original and (args.mode or args.bayer_copy or args.embed_original):
        parser.error('Use --extract-original with only the source and output folder.')
    if args.mode in ('cmyg', 'all'):
        print('Native CMYG is experimental. Avoid opening the CMYG file in darktable 5.6.2.',
              file=sys.stderr)
    mixed = any(p.suffix.lower() == '.bin' for p in args.sources)
    failed = 0
    for source in args.sources:
        try:
            paths = process(source, args.output, mode=args.mode, bayer_copy=args.bayer_copy,
                            embed_original=args.embed_original, extract_original=args.extract_original,
                            mixed=mixed)
            for path in paths:
                print(path)
        except (OSError, ValueError) as error:
            failed += 1
            print(f'RAWSpark: {source}: {error}', file=sys.stderr)
    if len(args.sources) > 1:
        print(f'{len(args.sources) - failed} succeeded, {failed} failed.', file=sys.stderr)
    return int(bool(failed))


if __name__ == '__main__':
    sys.exit(main())
