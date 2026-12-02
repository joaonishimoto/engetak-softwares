import sys
from pathlib import Path

from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo, VarStruct, VSVersionInfo,
)

root = Path(SPECPATH)
sys.path.insert(0, str(root / 'shared'))
from version import APP_VERSION  # noqa: E402

_numbers = tuple(int(part) for part in APP_VERSION.split('.')) + (0,)
version_info = VSVersionInfo(
    ffi=FixedFileInfo(filevers=_numbers[:4], prodvers=_numbers[:4]),
    kids=[
        StringFileInfo([StringTable('041604B0', [
            StringStruct('CompanyName', 'Engetak'),
            StringStruct('FileDescription', 'EngetakXBP - Parametros 3D e Formatos 2D para CATIA V5'),
            StringStruct('FileVersion', APP_VERSION),
            StringStruct('ProductName', 'EngetakXBP'),
            StringStruct('ProductVersion', APP_VERSION),
            StringStruct('OriginalFilename', 'EngetakXBP.exe'),
        ])]),
        VarFileInfo([VarStruct('Translation', [0x0416, 1200])]),
    ],
)

analysis = Analysis(
    [str(root / 'app.py')],
    pathex=[str(root), str(root / 'shared'), str(root / 'windows')],
    binaries=[],
    datas=[
        (str(root / 'company_standard' / 'parameters_3d.json'), 'company_standard'),
        (str(root / 'company_standard' / 'format_2d_settings.json'), 'company_standard'),
    ],
    hiddenimports=[
        'licensing', 'profile_runtime', 'profile_data', 'license_pubkey', 'profile_pubkey',
        'standard_loader', 'xbp_naming', 'colors', 'catia_errors', 'logging_config', 'version', 'machine_id',
        'pythoncom', 'pywintypes', 'win32com.client',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['profile_issue', 'shared.profile_issue', '_license_keygen', 'license_issue', 'tools', 'pytest'],
    noarchive=False,
    optimize=0,
)

archive = PYZ(analysis.pure)

executable = EXE(
    archive,
    analysis.scripts,
    analysis.binaries,
    analysis.datas,
    [],
    name='EngetakXBP',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    runtime_tmpdir=None,
    version=version_info,
)