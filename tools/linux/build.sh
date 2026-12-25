#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
python -m PyInstaller --noconfirm --clean --onedir --name UCL \
  --add-binary "build/native/libucl_desktop.so:native" \
  --collect-data joycon2link.ui --collect-submodules bleak.backends.bluezdbus \
  --collect-all libusb_package --hidden-import hid --hidden-import evdev \
  --hidden-import dbus_fast --paths tools --paths src tools/linux/launch.py
python tools/package_notices.py dist/UCL/third_party linux
cp LICENSE NOTICE CREDITS.md dist/UCL/
mkdir -p dist/UCL/core
cp core/CREDITS.md dist/UCL/core/
cp -R core/catalog dist/UCL/core/
cmake --install build/native --prefix "$PWD/dist/UCL-SDK"
cmake -S core/tests/consumer -B build/consumer -DCMAKE_PREFIX_PATH="$PWD/dist/UCL-SDK"
cmake --build build/consumer
build/consumer/consumer
build/consumer/player_consumer
python tools/check_credits.py --desktop dist/UCL --sdk dist/UCL-SDK
cp dist/UCL-SDK/bin/ucl_probe dist/UCL/
tar -C dist -czf dist/UCL-Core-SDK-Linux-x86_64.tar.gz UCL-SDK
cp tools/linux/README.md dist/UCL/
cp tools/linux/SteamDeck.sh dist/UCL/
chmod +x dist/UCL/SteamDeck.sh
export XDG_CONFIG_HOME="$(mktemp -d)"
dist/UCL/UCL --help
dist/UCL/UCL --check-linux
QT_QPA_PLATFORM=offscreen dist/UCL/SteamDeck.sh --ui-check
if [[ "${UCL_TEST_X11:-0}" == 1 ]]; then
  timeout 30s xvfb-run -a -s "-screen 0 1280x800x24" env QT_QPA_PLATFORM=xcb dist/UCL/SteamDeck.sh --runtime-check
  if grep -E 'radio stopped|window failed|output pump failed|Traceback' "$XDG_CONFIG_HOME/joycon2link/joycon2link.log"; then exit 1; fi
fi
tar -C dist -czf dist/UCL-Linux-x86_64.tar.gz UCL
mkdir -p dist/UCL-SteamDeck
cp -a dist/UCL/. dist/UCL-SteamDeck/
tar -C dist -czf dist/UCL-SteamDeck-x86_64.tar.gz UCL-SteamDeck
(cd dist && sha256sum *.tar.gz > SHA256SUMS)
