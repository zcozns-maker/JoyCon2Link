// MIT. Non-exclusive GameInput diagnostics. No synthetic output or device writes.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <GameInput.h>
#include <wrl/client.h>
#include <array>
#include <mutex>
#include <new>
using Microsoft::WRL::ComPtr;
struct Sample {
    uint64_t timestamp;
    uint16_t vendor, product;
    GameInputGamepadState state;
};
struct Monitor {
    ComPtr<IGameInput> api;
    GameInputCallbackToken token{};
    std::mutex mutex;
    std::array<ComPtr<IGameInputDevice>, 16> devices;
};
static void CALLBACK change(GameInputCallbackToken, void* p, IGameInputDevice* device,
                            uint64_t, GameInputDeviceStatus status, GameInputDeviceStatus) {
    auto& m = *static_cast<Monitor*>(p);
    const auto* info = device->GetDeviceInfo();
    if (info->deviceFamily == GameInputFamilyVirtual || info->deviceFamily == GameInputFamilyAggregate)
        return;
    std::lock_guard lock(m.mutex);
    for (auto& d : m.devices) {
        if (d.Get() == device) {
            if (!(status & GameInputDeviceConnected)) d.Reset();
            return;
        }
    }
    if (status & GameInputDeviceConnected) {
        for (auto& d : m.devices) {
            if (!d) { d = device; return; }
        }
    }
}
extern "C" __declspec(dllexport) Monitor* start_monitor() {
    auto m = new (std::nothrow) Monitor;
    if (!m) return nullptr;
    if (FAILED(GameInputCreate(&m->api)) ||
        FAILED(m->api->RegisterDeviceCallback(nullptr, GameInputKindGamepad, GameInputDeviceConnected,
                GameInputBlockingEnumeration, m, change, &m->token))) {
        delete m;
        return nullptr;
    }
    return m;
}
extern "C" __declspec(dllexport) int sample_pad(Monitor* m, unsigned index, Sample* out) {
    if (!m || index >= m->devices.size() || !out) return 0;
    ComPtr<IGameInputDevice> device;
    {
        std::lock_guard lock(m->mutex);
        device = m->devices[index];
    }
    if (!device) return 0;
    auto info = device->GetDeviceInfo();
    out->vendor = info->vendorId;
    out->product = info->productId;
    ComPtr<IGameInputReading> reading;
    if (FAILED(m->api->GetCurrentReading(GameInputKindGamepad, device.Get(), &reading))) return 1;
    out->timestamp = reading->GetTimestamp();
    return reading->GetGamepadState(&out->state) ? 2 : 1;
}
extern "C" __declspec(dllexport) void stop_monitor(Monitor* m) {
    if (m && m->api->UnregisterCallback(m->token, UINT64_MAX)) delete m;
}
