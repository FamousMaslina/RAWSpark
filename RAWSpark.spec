# Build both front ends with shared, local runtime files.
from pathlib import Path
import sys
from PyInstaller.utils.win32 import versioninfo as vi

sys.path.insert(0, SPECPATH)
from dng import BUILD, PACKAGE, SOFTWARE, VERSION

version_num = tuple(map(int, VERSION[1:].split('-')[0].split('.')))
version_num += (0,) * (3 - len(version_num)) + (int(BUILD),)


def executable(script, name, console):
    analysis = Analysis([str(Path(SPECPATH) / script)], pathex=[SPECPATH])
    info = vi.VSVersionInfo(
        ffi=vi.FixedFileInfo(filevers=version_num, prodvers=version_num, mask=63,
                             flags=0, OS=0x40004, fileType=1, subtype=0, date=(0, 0)),
        kids=[
            vi.StringFileInfo([vi.StringTable('040904B0', [
                vi.StringStruct('FileDescription', SOFTWARE + (' CLI' if console else ' GUI')),
                vi.StringStruct('ProductName', 'RAWSpark'),
                vi.StringStruct('ProductVersion', VERSION + '-b' + BUILD),
                vi.StringStruct('FileVersion', '.'.join(map(str, version_num))),
                vi.StringStruct('OriginalFilename', name + '.exe'),
            ])]),
            vi.VarFileInfo([vi.VarStruct('Translation', [1033, 1200])])
        ])
    exe = EXE(PYZ(analysis.pure), analysis.scripts, [], exclude_binaries=True,
              name=name, console=console, version=info, upx=False)
    return exe, analysis.binaries, analysis.datas


gui = executable('gui.pyw', 'RAWSpark', False)
cli = executable('rs.py', 'rs', True)
bundle = COLLECT(*gui, *cli, name=PACKAGE, upx=False)
