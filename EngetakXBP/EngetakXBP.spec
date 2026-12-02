from pathlib import Path

root = Path(SPECPATH)

analysis = Analysis(
    [str(root / 'app.py')],
    pathex=[str(root), str(root / 'shared'), str(root / 'windows')],
    binaries=[],
    datas=[
        (str(root / 'company_standard' / 'parameters_3d.json'), 'company_standard'),
        (str(root / 'company_standard' / 'format_2d_settings.json'), 'company_standard'),
    ],
    hiddenimports=[
        'licensing', 'profile_runtime', 'profile_data', 'license_pubkey',
        'standard_loader', 'xbp_naming', 'colors', 'catia_errors',
        'pythoncom', 'pywintypes', 'win32com.client',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['profile_issue', 'shared.profile_issue', '_license_keygen', 'license_issue', 'pytest'],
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
)