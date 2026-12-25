# Universal Controller Link

## Development checks

Run commands from the project root. Keep the installed app, controller settings and unrelated work intact. Software-only checks need no controller, account secrets or Bluetooth permissions.

```sh
python tools/check_credits.py
cmake -S core -B build/core -DCMAKE_BUILD_TYPE=Release
cmake --build build/core --config Release
ctest --test-dir build/core -C Release --output-on-failure
```

Use Python 3.11 or newer. Add `-DUCL_BUILD_BLE_PROBE=ON` when Qt 6.2+ Bluetooth development files are available. The Qt self-test uses simulated advertisements. Report simulated tests separately from physical tests. Run the relevant desktop tests when changing the shared protocol.

## Attribution for every release

- Review code, patches, dependencies, firmware, art, icons, fonts, translations, documentation and design references with each change. Credit public creators and projects in CREDITS.md and the affected source. Include core/CREDITS.md when Core is affected. Preserve original notices, source links, revisions and modification history.
- Distinguish original contributions, imported work and research. Verify redistribution terms separately. Flag missing sources or unclear permissions before publishing. Use public handles for public work and obtain consent before identifying private contributors or testers.
- Check desktop packages and installed SDKs with `python tools/check_credits.py --desktop <app-directory> --sdk <sdk-directory>`. Review third_party/INDEX.txt, native binaries and assets manually. Include new acknowledgments and links to both credits files in release notes.
