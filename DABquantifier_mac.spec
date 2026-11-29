# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_data_files
from PyInstaller.utils.hooks import collect_submodules
from PyInstaller.utils.hooks import collect_all

datas = [('dab_icon.png', '.')]
binaries = []
hiddenimports = ['CZI_tile_executor', 'OSL_tile_executor', 'CZI_worker', 'OSL_worker', 'openpyxl']
datas += collect_data_files('skimage')
hiddenimports += collect_submodules('skimage')
tmp_ret = collect_all('openslide')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('openslide_bin')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('aicspylibczi')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    ['DABquantifier.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['jedi', 'IPython', 'ipykernel', 'spyder', 'spyder_kernels', 'jupyter', 'notebook', 'pytest', 'PyQt5', 'PyQt6', 'PySide2', 'PySide6'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='DABquantifier',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=['dab_icon.ico'],
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='DABquantifier',
)
app = BUNDLE(
    coll,
    name='DABquantifier.app',
    icon='dab_icon.ico',
    bundle_identifier='com.aavigen.dabquantifier',
    version='1.5',
    info_plist={
        'CFBundleShortVersionString': '1.5',
        'CFBundleVersion': '1.5',
        'LSMinimumSystemVersion': '12.1',
        'NSHighResolutionCapable': True,
    },
)
