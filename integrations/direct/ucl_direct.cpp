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
constexpr int players=UCL_DIRECT_PORT==26775 ? 4 : 1;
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
PadIdentifier Device(int side, int slot) {
    // Preserve both original GUIDs for existing P1 profiles.
    auto guid=Common::UUID{"55434c31-0000-0000-0000-000000000001"};
    guid.uuid.back()=static_cast<std::uint8_t>(1+slot*2+side);
    return {.guid=guid,.port=static_cast<std::size_t>(slot),.pad=static_cast<std::size_t>(side)};
}
}
UclDirect::UclDirect(std::string name) : InputEngine(std::move(name)) {
    for (int slot=0;slot<players;++slot)
    for (int side=0;side<2;++side) {
        const auto id=Device(side,slot);
        PreSetController(id);
        for (const auto& c:controls) if (c.hand==side) PreSetButton(id,c.bit);
        PreSetButton(id,side==0?25:24);
        PreSetAxis(id,0);
        PreSetAxis(id,1);
        PreSetAxis(id,2);
        if (side==1) PreSetButton(id,14);
        PreSetMotion(id,0);
    }
    receiver=std::make_unique<UclWire::Receiver>();
    if (!receiver->Start(UCL_DIRECT_PORT,[this](const auto& frame){Submit(frame);})) receiver.reset();
}
UclDirect::~UclDirect() { receiver.reset(); }

bool UclDirect::IsVibrationEnabled(const PadIdentifier& id) {
    return players>1 && receiver && id.port==0 && id.pad<=2;
}
Common::Input::DriverResult UclDirect::SetVibration(
        const PadIdentifier& id, const Common::Input::VibrationStatus& v) {
    using namespace Common::Input;
    if (!IsVibrationEnabled(id)) return DriverResult::InvalidHandle;
    const std::array<float,4> values{v.low_amplitude,v.low_frequency,v.high_amplitude,v.high_frequency};
    if (id.pad==0 || (id.pad==2 && v.side!=VibrationSide::Right)) receiver->Rumble(0,values);
    if (id.pad==1 || (id.pad==2 && v.side!=VibrationSide::Left)) receiver->Rumble(1,values);
    return DriverResult::Success;
}

void UclDirect::Submit(const UclWire::Frame& frame) {
    const auto id=Device(frame.side,frame.slot);
    for (const auto& c:controls) {
        if (c.hand==frame.side) SetButton(id,c.bit,(frame.buttons & (1u<<c.bit))!=0);
    }
    const int rear=frame.side==0?25:24;
    SetButton(id,rear,(frame.buttons & (1u<<rear))!=0);
    const auto& a=frame.axes;
    SetAxis(id,0,a[0]);
    SetAxis(id,1,-a[1]);
    SetAxis(id,2,frame.trigger);
    if (frame.side==1) SetButton(id,14,(frame.buttons & (1u<<14))!=0);
    SetMotion(id,0,{a[2],a[3],a[4],a[5],a[6],a[7],frame.delta});
}
Common::ParamPackage UclDirect::Binding(int side, int slot) const {
    return {{"engine",GetEngineName()},{"guid",Device(side,slot).guid.RawString()},
            {"port",std::to_string(slot)},{"pad",std::to_string(side)}};
}
std::vector<Common::ParamPackage> UclDirect::GetInputDevices() const {
    if (!receiver) return {};
    std::vector<Common::ParamPackage> result;
    for (int slot=0;slot<players;++slot) {
        auto dual=Binding(0,slot);
        if (!slot) {
            auto left=dual,right=Binding(1,slot);
            left.Set("display","UCL Direct Left");
            right.Set("display","UCL Direct Right");
            result.push_back(left);
            result.push_back(right);
        }
        dual.Set("pad",2);
        dual.Set("guid2",Device(1,slot).guid.RawString());
        dual.Set("display",slot ? "UCL Direct P"+std::to_string(slot+1) : "UCL Direct Dual");
        result.push_back(dual);
    }
    return result;
}
ButtonMapping UclDirect::GetButtonMappingForDevice(const Common::ParamPackage& dev) {
    ButtonMapping out;
    const int slot=dev.Get("port",0);
    if (slot<0 || slot>=players) return out;
    const int pad=dev.Get("pad",-1);
    for (const auto& c:controls) {
        if (pad!=2 && pad!=c.hand) continue;
        auto entry=Binding(c.hand,slot);
        entry.Set("button",c.bit);
        out.emplace(c.key,std::move(entry));
    }
    return out;
}
AnalogMapping UclDirect::GetAnalogMappingForDevice(const Common::ParamPackage& dev) {
    AnalogMapping out;
    const int slot=dev.Get("port",0);
    if (slot<0 || slot>=players) return out;
    const int pad=dev.Get("pad",-1);
    for (int side=0;side<2;++side) {
        if (pad!=2 && pad!=side) continue;
        auto entry=Binding(side,slot);
        entry.Set("axis_x",0);
        entry.Set("axis_y",1);
        out.emplace(side==0?Settings::NativeAnalog::LStick:Settings::NativeAnalog::RStick,std::move(entry));
    }
    return out;
}
MotionMapping UclDirect::GetMotionMappingForDevice(const Common::ParamPackage& dev) {
    MotionMapping out;
    const int slot=dev.Get("port",0);
    if (slot<0 || slot>=players) return out;
    const int pad=dev.Get("pad",-1);
    for (int side=0;side<2;++side) {
        if (pad!=2 && pad!=side) continue;
        auto entry=Binding(side,slot);
        entry.Set("motion",0);
        out.emplace(side==0?Settings::NativeMotion::MotionLeft:Settings::NativeMotion::MotionRight,std::move(entry));
    }
    return out;
}
}
