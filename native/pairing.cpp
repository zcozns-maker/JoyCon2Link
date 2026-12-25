// JC2L Windows Bluetooth pairing. Only PairAsync on a user-selected endpoint.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <winrt/Windows.Foundation.h>
#include <winrt/Windows.Foundation.Collections.h>
#include <winrt/Windows.Devices.Bluetooth.h>
#include <winrt/Windows.Devices.Enumeration.h>
#include <map>
#include <memory>
#include <mutex>
#include <vector>
using namespace winrt;
using namespace Windows::Devices::Enumeration;
using namespace Windows::Devices::Bluetooth;
using Report = void (__cdecl *)(const wchar_t*, const wchar_t*, int);

struct Apartment {
    Apartment() { init_apartment(apartment_type::multi_threaded); }
    ~Apartment() { uninit_apartment(); }
};

// Windows can deliver callbacks after Stop. Only the calling thread enters
// Python, and callbacks retain no Python objects or function pointers.
namespace {
struct Discovery {
    std::mutex lock;
    std::map<hstring, DeviceInformation> devices;
    std::map<hstring, hstring> visible;
    struct Change { hstring id, name; int le; };
    std::vector<Change> pending;

    void refresh(DeviceInformation const& d, int le) {
        auto id = d.Id();
        auto name = d.Name();
        auto old = visible.find(id);
        if (name.empty() || !d.Pairing().CanPair() || d.Pairing().IsPaired()) {
            if (visible.erase(id)) pending.push_back({id, {}, le});
        } else if (old == visible.end() || old->second != name) {
            visible.insert_or_assign(id, name);
            pending.push_back({id, name, le});
        }
    }
};
}

extern "C" __declspec(dllexport) int discover_live(Report report, volatile LONG* cancel,
                                                   unsigned duration_ms) noexcept {
    try {
        Apartment apartment;
        auto state = std::make_shared<Discovery>();
        DeviceWatcher watchers[2]{nullptr, nullptr};
        int last_error = -1;
        for (int le : {0, 1}) {
            try {
                auto query = le ? BluetoothLEDevice::GetDeviceSelectorFromPairingState(false)
                                : BluetoothDevice::GetDeviceSelectorFromPairingState(false);
                auto w = DeviceInformation::CreateWatcher(query, single_threaded_vector<hstring>(),
                                                          DeviceInformationKind::AssociationEndpoint);
                w.Added([state, le](DeviceWatcher const&, DeviceInformation const& d) {
                    try {
                        std::lock_guard guard(state->lock);
                        state->devices.insert_or_assign(d.Id(), d);
                        state->refresh(d, le);
                    } catch (hresult_error const&) {}
                });
                w.Updated([state, le](DeviceWatcher const&, DeviceInformationUpdate const& u) {
                    try {
                        std::lock_guard guard(state->lock);
                        auto it = state->devices.find(u.Id());
                        if (it != state->devices.end()) {
                            it->second.Update(u);
                            state->refresh(it->second, le);
                        }
                    } catch (hresult_error const&) {}
                });
                w.Removed([state, le](DeviceWatcher const&, DeviceInformationUpdate const& u) {
                    try {
                        std::lock_guard guard(state->lock);
                        auto id = u.Id();
                        state->devices.erase(id);
                        if (state->visible.erase(id)) state->pending.push_back({id, {}, le});
                    } catch (hresult_error const&) {}
                });
                w.Start();
                watchers[le] = w;
            } catch (hresult_error const& e) { last_error = e.code().value; }
        }
        auto start = GetTickCount64();
        int active = 0;
        do {
            active = 0;
            for (auto& w : watchers) {
                if (!w) continue;
                auto status = w.Status();
                if (status == DeviceWatcherStatus::Started ||
                    status == DeviceWatcherStatus::EnumerationCompleted) ++active;
            }
            std::vector<Discovery::Change> changes;
            {
                std::lock_guard guard(state->lock);
                changes.swap(state->pending);
            }
            for (auto& item : changes) report(item.id.c_str(), item.name.c_str(), item.le);
            if (!active || InterlockedCompareExchange(cancel, 0, 0)) break;
            Sleep(40);
        } while (GetTickCount64() - start < duration_ms);
        for (auto& w : watchers) {
            try { if (w) w.Stop(); } catch (hresult_error const&) {}
        }
        return active ? active : last_error;
    } catch (hresult_error const& e) { return e.code().value; }
      catch (...) { return -1; }
}

extern "C" __declspec(dllexport) int discover(Report report) noexcept {
    try {
        Apartment apartment;
        int ok = 0;
        for (int le : {0, 1}) {
            try {
                auto query = le ? BluetoothLEDevice::GetDeviceSelectorFromPairingState(false)
                                : BluetoothDevice::GetDeviceSelectorFromPairingState(false);
                auto devices = DeviceInformation::FindAllAsync(query, single_threaded_vector<hstring>(),
                                    DeviceInformationKind::AssociationEndpoint).get();
                ++ok;
                for (auto const& dev : devices) {
                    auto name = dev.Name();
                    if (!name.empty() && dev.Pairing().CanPair())
                        report(dev.Id().c_str(), name.c_str(), le);
                }
            } catch (hresult_error const&) { }
        }
        return ok;
    } catch (...) { return -1; }
}

extern "C" __declspec(dllexport) int pair_selected(const wchar_t* id) noexcept {
    try {
        Apartment apartment;
        auto d = DeviceInformation::CreateFromIdAsync(id, single_threaded_vector<hstring>(),
                                     DeviceInformationKind::AssociationEndpoint).get();
        if (!d) return -2;
        auto pairing = d.Pairing();
        if (pairing.IsPaired()) return 0;

        // Only confirm the selected pad. PIN entry requires Windows Settings.
        auto custom = pairing.Custom();
        custom.PairingRequested(
            [](DeviceInformationCustomPairing const&,
               DevicePairingRequestedEventArgs const& args) {
                try {
                    if (args.PairingKind() == DevicePairingKinds::ConfirmOnly)
                        args.Accept();
                } catch (hresult_error const&) {}
            });
        auto kinds = DevicePairingKinds::ConfirmOnly;
        auto result = custom.PairAsync(kinds).get().Status();
        if (result == DevicePairingResultStatus::Paired ||
            result == DevicePairingResultStatus::AlreadyPaired) return 0;
        return static_cast<int>(result);
    } catch (hresult_error const& e) { return e.code().value; }
      catch (...) { return -1; }
}
