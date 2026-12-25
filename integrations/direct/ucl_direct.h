// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
#include <memory>
#include "input_common/input_engine.h"

namespace UclWire { class Receiver; struct Frame; }
namespace InputCommon {
class UclDirect final : public InputEngine {
public:
    explicit UclDirect(std::string name);
    ~UclDirect() override;
    bool IsVibrationEnabled(const PadIdentifier& id) override;
    Common::Input::DriverResult SetVibration(const PadIdentifier& id,
        const Common::Input::VibrationStatus& vibration) override;
    std::vector<Common::ParamPackage> GetInputDevices() const override;
    ButtonMapping GetButtonMappingForDevice(const Common::ParamPackage&) override;
    AnalogMapping GetAnalogMappingForDevice(const Common::ParamPackage&) override;
    MotionMapping GetMotionMappingForDevice(const Common::ParamPackage&) override;
private:
    Common::ParamPackage Binding(int side, int slot) const;
    void Submit(const UclWire::Frame& frame);
    std::unique_ptr<UclWire::Receiver> receiver;
};
}
