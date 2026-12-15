"""RAWSpark command line and shared conversion entry point."""
import argparse
from pathlib import Path
import sys

from capture import read_capture, reconstruct
from dng import SOFTWARE, encode

MODES = ('grayscale', 'color', 'both')
DEFAULT = 'both'


def convert(source: Path, destination: Path | None = None, mode: str = DEFAULT):
    if mode not in MODES:
        raise ValueError('Choose grayscale, color or both.')
    capture = read_capture(source)
    destination = destination or source.parent
    kinds = MODES[:2] if mode == 'both' else (mode,)
    paths = [destination / f'{source.stem}-{kind}.dng' for kind in kinds]
    for path in paths:
        if path.exists():
            raise FileExistsError(f'{path.name} already exists. Choose another folder.')
    destination.mkdir(parents=True, exist_ok=True)
    light, rgb = reconstruct(capture.mosaic, color='color' in kinds)
    created = []
    try:
        for path, kind in zip(paths, kinds):
            data = encode(capture, light if kind == 'grayscale' else rgb)
            with path.open('xb') as f:
                created.append(path)
                f.write(data)
    except BaseException:
        for path in created:
            path.unlink(missing_ok=True)
        raise
    return paths


def main():
    parser = argparse.ArgumentParser(description=f'{SOFTWARE} | Olympus C-2 EXR1 to linear DNG')
    parser.add_argument('--version', action='version', version=SOFTWARE)
    parser.add_argument('source', type=Path, help='local copy of a completed RAW slot BIN')
    parser.add_argument('-o', '--output', type=Path, help='output directory (default: beside input)')
    parser.add_argument('-m', '--mode', choices=MODES, default=DEFAULT,
                        help='default: both. Color reconstruction is experimental.')
    args = parser.parse_args()
    try:
        for path in convert(args.source, args.output, args.mode):
            print(path)
    except (OSError, ValueError) as error:
        print(f'RAWSpark: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
