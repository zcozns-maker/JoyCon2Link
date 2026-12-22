// JC2L Windows Bluetooth pairing. Only PairAsync on a user-selected endpoint.
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <winrt/Windows.Foundation.h>
#include <winrt/Windows.Foundation.Collections.h>
#include <winrt/Windows.Devices.Bluetooth.h>
#include <winrt/Windows.Devices.Enumeration.h>
using namespace winrt;
using namespace Windows::Devices::Enumeration;
using namespace Windows::Devices::Bluetooth;
using Report = void (__cdecl *)(const wchar_t*, const wchar_t*, int);

struct Apartment {
    Apartment() { init_apartment(apartment_type::multi_threaded); }
    ~Apartment() { uninit_apartment(); }
};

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
        if (d.Pairing().IsPaired()) return 0;
        auto result = d.Pairing().PairAsync().get().Status();
        if (result == DevicePairingResultStatus::Paired ||
            result == DevicePairingResultStatus::AlreadyPaired) return 0;
        return static_cast<int>(result);
    } catch (hresult_error const& e) { return e.code().value; }
      catch (...) { return -1; }
}
