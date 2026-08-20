# -*- mode: python ; coding: utf-8 -*-

from pathlib import Path


project_root = Path(SPECPATH).parent
source_root = project_root / "src"
assets_root = source_root / "today_todo" / "assets"
icon_path = project_root / "build" / "app_icon.ico"
version_path = project_root / "packaging" / "version_info.txt"

asset_data = [
    (str(asset), "today_todo/assets")
    for asset in assets_root.glob("*.svg")
]

a = Analysis(
    [str(project_root / "packaging" / "launcher.py")],
    pathex=[str(source_root)],
    binaries=[],
    datas=asset_data,
    hiddenimports=[],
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
    name="TodayTodo",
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
    icon=str(icon_path),
    version=str(version_path),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="TodayTodo",
)
