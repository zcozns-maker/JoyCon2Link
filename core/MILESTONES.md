# UCL Core milestones

## 0.3.0 Developer Preview

Embed C++17 report decoding, routing, stale input handling and rumble encoding via UCL::Core. The optional UCL::USB target adds wired input on Windows and Linux. The Windows x64 SDK includes a CMake package, headers, static USB library, shared codec, examples, an offline controller catalog and experimental workers.

### Try it offline

Extract the SDK and point CMAKE_PREFIX_PATH at the directory containing include and lib. Build a consumer with find_package(UCLCore 0.3.0 CONFIG REQUIRED) and target_link_libraries(your_target PRIVATE UCL::Core). To run the included consumer tests, use the matching source archive and a C++17 toolchain.

```sh
cmake -S tests/consumer -B consumer-build -DCMAKE_PREFIX_PATH=/absolute/path/to/sdk
cmake --build consumer-build --config Release
ctest --test-dir consumer-build -C Release --output-on-failure
```

Run these commands from the Core source directory. To rebuild the Windows SDK use CMake, Ninja, x64 Clang with the Windows SDK, C++20 for native workers and SDL 3.4.20. Configure with -DCMAKE_BUILD_TYPE=Release -DUCL_BUILD_INPUTS=ON -DUCL_WIN_BLE=ON -DUCL_DESKTOP_BRIDGE=ON -DUCL_INSTALL_SDL_RUNTIME=OFF and point CMAKE_PREFIX_PATH at SDL. Build and install to a fresh prefix. Keep the SDL license with any redistributed SDL DLL.

The SDK omits SDL3.dll. For ucl_service and ucl_inputs, extract the x64 DLL from [SDL 3.4.20](https://github.com/libsdl-org/SDL/releases/tag/release-3.4.20) into the SDK bin directory. The C++ decoder and consumer tests work without it.

### Scope

- Hardware verification is deferred. Offline tests do not establish radio compatibility, latency, reconnect reliability or physical feedback.
- The controller catalog is reference data. Only known report layouts are decoded. Direct GH Live pairing with the Valve 1002 receiver remains unsupported.
- Live pairing can replace a controller's previous host. Dedicated radio sessions require matching USB access and firmware. A joined dedicated session requires two supported adapters. No drivers or firmware are distributed or installed by the SDK.
- The experimental native panel and workers do not replace the full Desktop dashboard. Profiles, split use, motion output and feedback differ by route. The SDK excludes Desktop and its runtime dependencies. Windows binaries may need the x64 Microsoft Visual C++ runtime.
- The Windows build is the tested binary target. Other platforms and optional Qt integration require independent validation. No stable ABI commitment.

## Next milestones

1. Integration parity. Complete native routing, feedback, profile migration and reconnect behavior with replay and consumer tests.
2. Hardware qualification. Validate each controller and transport separately before listing it as supported. Require repeatable input and reconnect for any new wireless route.
3. Release candidate. Freeze the public interface after compatibility review, repeat packaging checks and publish a tested platform matrix.

Internal build numbers track iterations. Publish one versioned source snapshot, SDK and checksum set per meaningful milestone. Desktop has a separate release schedule.

See [Core credits](CREDITS.md) and [project credits](https://github.com/zcozns-maker/UCL/blob/core-v0.3.0-dev.1/CREDITS.md).
