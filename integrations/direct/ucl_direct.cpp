// SPDX-License-Identifier: GPL-3.0-or-later
#include "ucl_receiver.h"
#include "ucl_direct.h"
#if defined(UCL_EDEN_MODULES)
import common;
import common.uuid;
import common.settings;
#else
#include "common/param_package.h"
#include "common/settings_input.h"
#endif

namespace InputCommon {
namespace {
using Key = Settings::NativeButton::Values;
struct Control { Key key; int hand; int bit; };
constexpr Control controls[] = {
    {Key::DDown,0,16},{Key::DUp,0,17},{Key::DRight,0,18},{Key::DLeft,0,19},
    {Key::Minus,0,8},{Key::LStick,0,11},{Key::Screenshot,0,13},
    {Key::SRLeft,0,20},{Key::SLLeft,0,21},{Key::L,0,22},{Key::ZL,0,23},
    {Key::Y,1,0},{Key::X,1,1},{Key::B,1,2},{Key::A,1,3},
    {Key::SRRight,1,4},{Key::SLRight,1,5},{Key::R,1,6},{Key::ZR,1,7},
    {Key::Plus,1,9},{Key::RStick,1,10},{Key::Home,1,12}
};
PadIdentifier Device(int side) {
    return {.guid=side==0 ? Common::UUID{"55434c31-0000-0000-0000-000000000001"}
                          : Common::UUID{"55434c31-0000-0000-0000-000000000002"},
            .port=0,.pad=static_cast<std::size_t>(side)};
}
}
UclDirect::UclDirect(std::string name) : InputEngine(std::move(name)) {
    for (int side=0;side<2;++side) {
        const auto id=Device(side);
        PreSetController(id);
        for (const auto& c:controls) if (c.hand==side) PreSetButton(id,c.bit);
        PreSetButton(id,side==0?25:24);
        PreSetAxis(id,0);
        PreSetAxis(id,1);
        PreSetMotion(id,0);
    }
    receiver=std::make_unique<UclWire::Receiver>();
    if (!receiver->Start(UCL_DIRECT_PORT,[this](const auto& frame){Submit(frame);})) receiver.reset();
}
UclDirect::~UclDirect() { receiver.reset(); }

void UclDirect::Submit(const UclWire::Frame& frame) {
    const auto id=Device(frame.side);
    for (const auto& c:controls) {
        if (c.hand==frame.side) SetButton(id,c.bit,(frame.buttons & (1u<<c.bit))!=0);
    }
    const int rear=frame.side==0?25:24;
    SetButton(id,rear,(frame.buttons & (1u<<rear))!=0);
    const auto& a=frame.axes;
    SetAxis(id,0,a[0]);
    SetAxis(id,1,-a[1]);
    SetMotion(id,0,{a[2],a[3],a[4],a[5],a[6],a[7],frame.delta});
}
Common::ParamPackage UclDirect::Binding(int side) const {
    return {{"engine",GetEngineName()},{"guid",Device(side).guid.RawString()},
            {"port","0"},{"pad",std::to_string(side)}};
}
std::vector<Common::ParamPackage> UclDirect::GetInputDevices() const {
    if (!receiver) return {};
    auto left=Binding(0),right=Binding(1),dual=Binding(0);
    left.Set("display","UCL Direct Left");
    right.Set("display","UCL Direct Right");
    dual.Set("pad",2);
    dual.Set("guid2",Device(1).guid.RawString());
    dual.Set("display","UCL Direct Dual");
    return {left,right,dual};
}
ButtonMapping UclDirect::GetButtonMappingForDevice(const Common::ParamPackage& dev) {
    ButtonMapping out;
    const int pad=dev.Get("pad",-1);
    for (const auto& c:controls) {
        if (pad!=2 && pad!=c.hand) continue;
        auto entry=Binding(c.hand);
        entry.Set("button",c.bit);
        out.emplace(c.key,std::move(entry));
    }
    return out;
}
AnalogMapping UclDirect::GetAnalogMappingForDevice(const Common::ParamPackage& dev) {
    AnalogMapping out;
    const int pad=dev.Get("pad",-1);
    for (int side=0;side<2;++side) {
        if (pad!=2 && pad!=side) continue;
        auto entry=Binding(side);
        entry.Set("axis_x",0);
        entry.Set("axis_y",1);
        out.emplace(side==0?Settings::NativeAnalog::LStick:Settings::NativeAnalog::RStick,std::move(entry));
    }
    return out;
}
MotionMapping UclDirect::GetMotionMappingForDevice(const Common::ParamPackage& dev) {
    MotionMapping out;
    const int pad=dev.Get("pad",-1);
    for (int side=0;side<2;++side) {
        if (pad!=2 && pad!=side) continue;
        auto entry=Binding(side);
        entry.Set("motion",0);
        out.emplace(side==0?Settings::NativeMotion::MotionLeft:Settings::NativeMotion::MotionRight,std::move(entry));
    }
    return out;
}
}
