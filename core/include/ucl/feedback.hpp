// SPDX-License-Identifier: MIT
// UCL contributors. Packet references and SDL attribution in core/CREDITS.md.
#pragma once
#include <ucl/rumble.hpp>
#include <sstream>
#include <vector>
#include <string>
namespace ucl {
class Feedback {
    RumbleStream motor;
    std::optional<int> leds;
    bool grip=false;
    bool motor_ok=true,command_ok=true;
public:
    explicit Feedback(bool pro):motor(pro?Motor::Pro:Motor::JoyCon) {}
    void failed(bool vibration) noexcept {
        if(vibration) {motor_ok=false;motor.disconnect();}
        else {command_ok=false;leds.reset();grip=false;}
    }
    using Time=RumbleStream::Time;
    bool accept(const std::string& line,Time now) {
        std::istringstream in(line);
        std::string op,extra;
        int a,b,ms;
        if(!(in>>op)) return false;
        if(op=="L" && in>>a && a>=0 && a<=15 && !(in>>extra)) {if(command_ok) leds=a;return true;}
        if(op=="G" && !(in>>extra)) {if(command_ok) grip=true;return true;}
        if(op=="R" && in>>a>>b>>ms && a>=0 && a<=453 && b>=0 && b<=453 &&
           ms>=0 && ms<=300 && !(in>>extra)) {
            if(motor_ok) motor.set(a,b,now+std::chrono::milliseconds(ms));
            return true;
        }
        return false;
    }
    struct Frame {bool vibration;std::vector<Byte> bytes;};
    std::optional<Frame> next(Time now) {
        if(auto packet=motor.poll(now)) return Frame{true,{packet->begin(),packet->end()}};
        if(leds) {
            auto mask=Byte(*leds);
            leds.reset();
            return Frame{false,{9,0x91,1,7,0,8,0,0,mask,0,0,0,0,0,0,0}};
        }
        if(grip) {
            grip=false;
            return Frame{false,{8,0x91,1,2,0,4,0,0,1,0,0,0}};
        }
        return {};
    }
    auto stop() {return motor.stop();}
};
}
