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
    std::vector<Common::ParamPackage> GetInputDevices() const override;
    ButtonMapping GetButtonMappingForDevice(const Common::ParamPackage&) override;
    AnalogMapping GetAnalogMappingForDevice(const Common::ParamPackage&) override;
    MotionMapping GetMotionMappingForDevice(const Common::ParamPackage&) override;
private:
    Common::ParamPackage Binding(int side) const;
    void Submit(const UclWire::Frame& frame);
    std::unique_ptr<UclWire::Receiver> receiver;
};
}
