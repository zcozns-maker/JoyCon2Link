# UCL Core 0.3.0 preview

A header-only C++17 library for emulator authors who already receive Switch 2 controller reports. It runs in your process without the UCL desktop app, Python, a socket or a background service. It has no third-party runtime dependencies.

The host chooses which devices and input paths to use, handles OS permissions, calibration, player bindings and motor scheduling. Optional USB and Qt Bluetooth readers are described below.

## Mapped controllers, Steam Input and the offline catalog

For controllers already mapped by SDL 3.2+, include `<ucl/sdl3.hpp>` and link your own `SDL3::SDL3` alongside `UCL::Core`. Keep your SDL event loop, device selection and Steam configuration. Read an open gamepad with `ucl::sdl3::read(pad, ucl::sdl3::Purpose::HostInput, 0.06f)`. Use `VirtualOutput` for a remapping bridge. It rejects a gamepad when SDL supplies a Steam Input handle. Zero means unavailable, so the host still needs to resolve duplicate devices. No Steam process, overlay or system settings are changed.

Pass the returned report to the selected player route. A missing report means the host should release that route. The adapter translates SDL positions into the upright Nintendo masks. Read face positions via `ucl::pressed(report, ucl::Face::South)` and physical labels via SDL_GetGamepadButtonLabel. Mapped sticks use positive up and analog triggers use 0 to 1 in `report.mapped`. Missing axes remain empty. Native 12-bit sticks stay separate. Rebuild consumers after this change to Report. This adapter covers standard buttons and axes. Motion, advanced feedback and specialty controls require additional integration. Run the virtual device check with `-DUCL_TEST_SDL3=ON` and an SDL build with virtual joysticks enabled.

Call `ucl::sdl3::capabilities(pad)` when opening a pad and after a remap or reconnect. It returns an optional snapshot of the SDL mapping without activating sensors or motors. A missing snapshot means the pad is unavailable or the query failed.

```cpp
if (auto caps = ucl::sdl3::capabilities(pad)) {
    const bool motion = caps->gyro && caps->accelerometer;
    const bool analog_zl = caps->axes[SDL_GAMEPAD_AXIS_LEFT_TRIGGER];
    const bool has_home = caps->buttons[SDL_GAMEPAD_BUTTON_GUIDE];
    // Use these flags to decide which controls to offer in the host UI.
}
```

The snapshot includes standard and trigger rumble, touchpad count, Steam Input handle presence, connection and power state. An absent battery percentage means unknown. Zero vendor, product or firmware values mean unavailable. SDL may expose a virtual controller or only a subset of the physical hardware. Treat these flags as reported features and keep physical test results separate. Refresh the snapshot for battery updates outside the input loop.

The SDK includes a pinned [community mapping snapshot](catalog/source.json) under share/UCLCore/catalog. Include `<ucl/catalog.hpp>` and `<fstream>` in the host.

```cpp
std::ifstream db("gamecontrollerdb.txt"); // supply the installed file path
if (db) {
    for (const auto& entry : ucl::catalog::load(db)) {
        // Filter entry.platform, entry.guid, entry.name and entry.hardware_id.
        // entry.line contains the original SDL mapping.
    }
}
```

For wheels, throttles, flight sticks, arcade sticks, adapters and instrument controllers, open the adjacent `devices.txt` and call `ucl::catalog::load_devices(stream)`. Each row contains a hardware ID, family, device description and upstream filename. Keep all matching rows. Family names reflect the upstream driver classification and may differ from the physical form.

Entries are reference data. Loading them does not override SDL mappings, permit HID access or install drivers. Keep ambiguous matches separate. Do not use a product name or VID:PID to identify an individual unit. See CREDITS.md for provenance.

## Preventing duplicate input in an emulator

If the host can see a physical device and a virtual copy, assign both the same stable key. Never group by model alone. Reserve one slot per physical hand, then claim the preferred source before subscribing. The example assumes the host already reserved key 12.

```cpp
auto source = players.claim(12);
if (source) {
    // Save this token in this connection's callbacks.
    players.submit(*source, report, std::chrono::steady_clock::now());
    // On link loss without a replacement, close the old source.
    players.close(*source);
}
```

A competing claim fails. Forward only accepted input. Poll `expire` every tick. Silence releases held buttons but retains the current source. Tokens belong to one table on one thread. After the first claim, untagged updates are rejected until the reservation is released. Use `disconnect(key)` only for a host-forced reset.

For a live switch from Bluetooth to a USB grip, wait for the first valid USB report from the same hand. Call `auto wired = players.handoff(bluetooth, firstUsbReport, receivedAt);` with the active route token and a host `steady_clock` timestamp. On success the USB report replaces the previous sample in the same slot. Keep the returned token with the USB callbacks and close the old transport. Late submissions and close events using the Bluetooth token are rejected. On failure leave the current connection in place.

Use one monotonic clock for updates, handoffs and expiry. The table rejects reports older than the last accepted sample or the time it expired. Equal timestamps are accepted. Each transport remains responsible for its own controller connection and vibration stop.

This works inside a cooperating host. It does not identify aliases automatically, install drivers or change which devices Steam or another game can see. Desktop can use the separate [HidHide project by Nefarius](https://docs.nefarius.at/projects/HidHide/) for Windows-wide device visibility rules.

## Experimental Bluetooth input

The optional [Qt Bluetooth adapter](include/ucl/ble_qt.hpp) runs inside the host. It needs Qt 6.2+ Bluetooth and a running Qt event loop. The base library and wired reader remain Qt-free. No UCL desktop process or Python runtime is required. This first version covers common input on Joy-Con 2 left, right and Pro Controller 2. Hardware validation is pending.

Build the [probe](examples/ble_probe.cpp) from the repository root with Qt development headers installed.

```sh
cmake -S core -B build/ble -DUCL_BUILD_BLE_PROBE=ON
cmake --build build/ble --config Release --target ucl_ble_probe
```

Run `ucl_ble_probe` to scan for eight seconds. For a live test, close other controller apps, put one controller in SYNC mode and run `ucl_ble_probe --read left` (or `right` or `pro`). The read test requires exactly one matching SYNC advertisement. It subscribes to input, sends two session feature writes 500 ms apart and counts reports for five seconds. It never sends the console pairing command. The probe prints no device addresses. Exit codes are 0 for success, 1 for scan error, 2 for usage, 3 for selection failure, 4 for session failure and 5 for timeout or stale input. An empty scan is possible if the OS omits manufacturer data.

For embedding, link `UCL::Core` and `Qt6::Bluetooth`. Use `ucl::ble::identify(info)` on Qt discovery results, let the user select a SYNC device, then call `QtConnection::start(info, 2)` for up to two retries on the same device. Accepted startup only schedules connection. Read `state().sample()` on the same event-loop thread and release all controls on an empty sample. Input expires after 250 ms of silence. Three seconds of silence after streaming triggers disconnect. Monitor `state().phase()` and `lastError()`. Call `stop()` before changing devices. Retries reuse the selected address. Changed addresses require a new scan. No persistent pairing, LED or vibration writes are included in this adapter.

## Button names and players

Include `<ucl/player.hpp>`. On an upright Nintendo controller, `ucl::pressed(report, ucl::Face::East)` tests A. The same position is labeled B on Xbox or Circle on PlayStation. The host chooses which game action to trigger. These names alone do not add device drivers.

```cpp
ucl::PlayersTable<> players;
players.reserve(11, 0, ucl::Part::Left);
players.reserve(12, 0, ucl::Part::Right);
players.update(12, report, std::chrono::steady_clock::now());
auto hand = players.sample(0, ucl::Part::Right);
if (hand && ucl::pressed(*hand, ucl::Face::East)) {
    auto name = ucl::label(ucl::Layout::Nintendo, ucl::Face::East);
    // Show name in the host's binding editor.
}
```

Use one thread and stable nonzero host keys. Check reserve and update for failure. The default table holds four zero-based players. Put both hands in one player for joined play or separate players for split play. A full pad occupies a player alone. Read the hands independently for motion. Call `players.expire(now)` every tick, including during silence. Treat missing samples as released. Stop old callbacks before calling `disconnect(key)` to clear input and retain the reservation. Resume updates with the same key on reconnect. Use `release(key)` before reassignment. Reservations last only for this table's lifetime.

See [controller project comparisons and hardware checks](RESEARCH.md).

## Native USB for Windows and Linux

Link **UCL::USB** to discover and read wired Joy-Con 2 charging-grip hands directly. No desktop app, Python interpreter or separate HID library is required at runtime. The header-only target remains available for existing transports.

Build the project as described below. Run `ucl_probe` to count interfaces or `ucl_probe --read` to count valid reports over five seconds. Exit codes 0, 1, 2, 3, 4 and 5 mean success, access error, invalid arguments, no matching interface, disconnected and missing reports respectively. On Linux the current user needs read access to the matching hidraw nodes.

Use [the probe](examples/probe.cpp) as a minimal host. Call `ucl::usb::enumerate()` on a device worker, construct one `Connection` for each selected interface and call `poll()` every few milliseconds. Consume `sample()` on input. Release held controls on expiry or disconnect. On disconnect destroy the connection and enumerate again. Never use the enumeration order as a persistent player ID. The library opens devices read-only. It does not issue pairing, mode changes, LED or vibration writes. Only 0x05 supplies motion. The optional Bluetooth adapter is independent of USB.

Install with `cmake --install build --config Release --prefix /path/to/sdk`. For an installed SDK, set CMAKE_PREFIX_PATH to that prefix, call `find_package(UCLCore 0.3.0 CONFIG REQUIRED)` and link UCL::USB. When building from source, use the following instructions and substitute UCL::USB for UCL::Core if native access is needed.

## Add to an emulator

Copy this directory to `third_party/ucl-core`. After creating your own target, add these lines to the parent CMake project. Substitute its target name for `my_input`.

```cmake
add_subdirectory(third_party/ucl-core)
target_link_libraries(my_input PRIVATE UCL::Core)
```

Alternatively add the `include` directory to your compiler search path. Keep LICENSE with the source. See [the runnable example](examples/read.cpp).

```cpp
#include <ucl/core.hpp>

// Own one of these per physical hand. Use one thread or synchronize in the host.
struct Hand {
    ucl::UsbDecoder usb;
    ucl::InputState state;
    void input(const ucl::Byte* data, std::size_t length, bool via_usb) {
        auto report = via_usb ? usb.decode(data, length)
                              : ucl::decode_common(data, length);
        if (report) state.update(*report, std::chrono::steady_clock::now());
    }
    bool a_down() {
        state.expire(std::chrono::steady_clock::now());
        return state.sample() && state.sample()->pressed(ucl::Button::A);
    }
    void disconnected() {
        state.disconnect();
        usb.reset();
    }
};
```

- Pass a common BLE notification without the report ID, or a USB packet **including** ID 0x05, 0x07 (left) or 0x08 (right). Select the correct stream before decoding. A common payload has no signature. Eight bytes suffice for buttons. Check optional fields before use.
- Common packets use the desktop default offsets. Stick coordinates are raw 12-bit values. Mouse coordinates and distance are raw words. Motion values are signed sensor counts. Field presence describes packet length, not sensor calibration or validity. USB 0x07/08 expose one stick, buttons and estimated power. Packed motion is unavailable there.
- At each host input poll, expire stale input (250 ms by default) even if no packets arrived. Publish neutral controls when the state is empty. On disconnect release controls immediately and reset counters. The host must detect reconnects.
- `ucl::rumble(counter, high, low)` returns 17 bytes for a Joy-Con vibration write. Use `ucl::Motor::Pro` as the fourth argument for Pro framing. Band amplitudes clamp to 0–453. Increment the counter per write. Send a zero-level packet to stop, schedule a stop deadline in the host, and cancel pending writes on disconnect. The library never writes to hardware. Check your transport's framing before use.

## Timed Bluetooth rumble

Use one `ucl::RumbleStream` per connected Joy-Con 2 or Pro Controller 2 on the thread that owns the Bluetooth connection. Keep the object between updates. Calling `set` starts or replaces an effect. Call `poll` every few milliseconds even when the game stops sending commands.

```cpp
#include <ucl/rumble.hpp>
using Clock = std::chrono::steady_clock;
ucl::RumbleStream left;  // For Pro, construct with ucl::Motor::Pro.

// When the game requests vibration
void play() {
    left.set(120, 300, Clock::now() + std::chrono::milliseconds(250));
}

// Called by the host on each transport tick
template<class Write>
void tick(Write write) {
    if (auto packet = left.poll(Clock::now()))
        write(*packet);
}
```

The host writes the 17 bytes to the correct vibration characteristic. Copy the packet if the write is asynchronous. Core refreshes at most once every 12 ms and returns one stop packet on the first poll at or after expiry. A stalled host cannot send that stop. For immediate cancellation, write `left.stop()` while connected. On link loss, cancel queued writes and call `left.disconnect()` to discard stale feedback. No desktop app or second connection is required.

## Verify before shipping

From this directory run the following in a C++17 build environment with CMake 3.16 or newer.

```sh
cmake -S . -B build
cmake --build build --config Release
ctest --test-dir build -C Release --output-on-failure
```

For CMake older than 3.20, run CTest from inside the build directory without `--test-dir`. In the full UCL repository, standalone tests also use Python 3.11+ to compare the desktop codecs. The standalone archive runs the native example and boundary tests. Embedding via add_subdirectory builds neither tests nor examples.

Before claiming hardware support, test both hands, wake and reconnect, buttons held during disconnect, motion orientation, mouse lift and vibration stop on the target platform. Physical USB input remains unverified. The API is experimental.

## Credits

See [CREDITS.md](CREDITS.md) for project contributors, protocol researchers and integration references.

MIT licensed. Based on JoyCon2Link's report and rumble codecs. Layout references include [Switch 2 controller research](https://github.com/ndeadly/switch2_controller_research), [joycon2android](https://github.com/JoeGeC/joycon2android) and the [SDL Switch 2 driver](https://github.com/libsdl-org/SDL). Independent project, unaffiliated with Nintendo.

## Desktop bridge

Standalone CMake builds include the optional `ucl_desktop` shared library. Set `-DUCL_DESKTOP_BRIDGE=OFF` to omit it. Embedding the headers with add_subdirectory does not build the bridge.

Desktop calls the private `ucl_rumble_v1` function to encode a 17-byte vibration packet and `ucl_decode_v1` to read common input reports. The decoder uses the same `decode_common` implementation as C++ hosts. It returns a presence mask and fixed-width values for sticks, buttons, motion, optical tracking, temperature and power. Missing fields stay absent. Custom offsets and mutable buffers use Python. The codec opens no controllers. Desktop keeps transport, timing and input ownership, and falls back to Python if the codec is absent or rejects the call. Emulator developers should use the C++ API. The private bridge is versioned independently.

For a Windows Desktop build, configure Core into `build/core-desktop` and build the ucl_desktop target. Place the matching DLL at `build/core-desktop/ucl_desktop.dll` before running PyInstaller. Linux packaging uses `build/native/libucl_desktop.so`. CTest compares 4,096 vibration packets and 8,192 input reports with Python when Desktop sources and Python are available.

The controller stress test also covers 10,000 four-player cycles with common BLE reports, USB, mapped inputs and a fourth player switching routes. These simulations do not measure radio latency or physical feedback.

For a longer check run `python tools/codec_soak.py build/core-desktop/ucl_desktop.dll --seconds 3600` from the repository root with your own built library. On Linux use the shared object path instead. The standalone process prints aggregate progress every minute and exits on the first mismatch. Keep the seed and frame number to reproduce a failure.
