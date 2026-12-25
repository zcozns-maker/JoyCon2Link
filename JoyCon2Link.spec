# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_submodules
from PyInstaller.utils.hooks import collect_all

from pathlib import Path
import os

root = Path(SPECPATH)
datas = [(str(root / name), ".") for name in ("joycon2link.toml", "LICENSE", "NOTICE", "CREDITS.md")]
import runpy
import tempfile
(root / "build").mkdir(exist_ok=True)
notices = Path(tempfile.mkdtemp(prefix="notices-", dir=root / "build"))
runpy.run_path(str(root / "tools/package_notices.py"))["stage"](notices, "win")
datas.append((str(notices), "third_party"))
win_icon = root / "build" / "joycon2link.ico"
runpy.run_path(str(root / "package/build_icon.py"))["build_icon"](root / "src/joycon2link/ui/joycon2link.svg", win_icon)
for icon in ("tick.svg", "down.svg", "joycon2link.svg"):
    datas.append((str(root / "src/joycon2link/ui" / icon), "joycon2link/ui"))
datas.append((str(root / "core/catalog"), "core/catalog"))
datas.append((str(root / "core/CREDITS.md"), "core"))
datas.append((str(root / "firmware"), "firmware"))
datas.append((str(root / "patches"), "patches"))
binaries = []
bridge = root / "build" / "core-desktop" / "ucl_desktop.dll"
if bridge.is_file():
    binaries.append((str(bridge), "native"))
monitor = root / "native" / "jc2l_gamepads.dll"
if monitor.is_file():
    binaries.append((str(monitor), "native"))
# Optional SDL installation prefix. Ship its upstream license with the DLL.
if os.environ.get("UCL_SDL_PREFIX"):
    prefix = Path(os.environ["UCL_SDL_PREFIX"]).resolve(strict=True)
    binaries.append((str(prefix / "bin/SDL3.dll"), "native"))
    datas.append((str(prefix / "licenses/SDL3/LICENSE.txt"), "third_party/SDL3"))
hiddenimports = []
hiddenimports += collect_submodules('winrt')
tmp_ret = collect_all('bumble')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('libusb_package')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('usb1')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('vgamepad')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]
tmp_ret = collect_all('hid')
datas += tmp_ret[0]; binaries += tmp_ret[1]; hiddenimports += tmp_ret[2]


a = Analysis(
    [str(root / 'src/joycon2link/__main__.py')],
    pathex=[str(root / "src")],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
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
    name='UCL',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    icon=str(win_icon),
    version=str(root / "package/version.txt"),
    uac_admin=False,  # Keep the controller UI at the caller's privilege level.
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
    name='UCL',
)

# Keep user-facing acknowledgments beside UCL.exe, including in portable previews.
import shutil
portable = Path(DISTPATH) / "UCL"
for name in ("LICENSE", "NOTICE", "CREDITS.md", "core/CREDITS.md"):
    (portable / name).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(root / name, portable / name)
problems = runpy.run_path(str(root / "tools/check_credits.py"))["check"](desktop=portable)
if problems:
    raise SystemExit("\n".join(problems))
