# -*- mode: python ; coding: utf-8 -*-
#
# PyInstaller spec for PlantPet desktop bundle.
#
# Adapted from plant_pet/PlantPet.spec for the new src/ layout:
#   entry script:  src/desktop/main.py
#   bundled web:   src/web/ → packaged as 'web/' inside _MEIPASS
#                  (so presets.py can find _MEIPASS/web/static)
#
# Build:
#   pyinstaller --clean --noconfirm PlantPet.spec
# Output:
#   dist/PlantPet/PlantPet.exe

import os


def collect_web_datas():
    """Walk src/web/ and emit (src, dst) tuples for PyInstaller datas=."""
    root = os.path.join('src', 'web')
    bundle_root = 'web'  # destination dir name inside _MEIPASS
    excluded_dirs = {'__pycache__', 'uploads', 'audio', 'chat_memories', 'generated_pets'}
    excluded_exts = {'.pyc'}
    datas = []

    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [name for name in dirnames if name not in excluded_dirs]
        rel_dir = os.path.relpath(dirpath, root)
        dest_dir = bundle_root if rel_dir == '.' else os.path.join(bundle_root, rel_dir)

        for filename in filenames:
            if filename.startswith('.env'):
                continue
            if os.path.splitext(filename)[1] in excluded_exts:
                continue
            datas.append((os.path.join(dirpath, filename), dest_dir))

    return datas


web_datas = collect_web_datas()


a = Analysis(
    [os.path.join('src', 'desktop', 'main.py')],
    pathex=[],
    binaries=[],
    datas=web_datas,
    hiddenimports=[
        'flask',
        'werkzeug.serving',
        'dotenv',
        'requests',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='PlantPet',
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
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='PlantPet',
)
