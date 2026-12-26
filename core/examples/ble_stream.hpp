// SPDX-License-Identifier: MIT
// Native BLE stream framing by UCL contributors.
#pragma once
#include <ucl/ble.hpp>
#include <ostream>

namespace ucl::ble {
struct Output {
    bool online=false;
    std::uint64_t last=0;
    void clear(std::ostream& out, unsigned slot) {
        if(online) out<<"{\"v\":1,\"slot\":"<<slot<<",\"online\":false,\"buttons\":0}\n"<<std::flush;
        online=false;
    }
    void update(std::ostream& out, unsigned slot, const Session& state) {
        const auto& sample=state.sample();
        if(!sample) {clear(out,slot);return;}
        if(online && state.reports()==last) return;
        online=true;
        last=state.reports();
        const auto& r=*sample;
        out<<"{\"v\":1,\"slot\":"<<slot<<",\"online\":true,\"buttons\":"<<r.buttons;
        if(r.left) out<<",\"left\":["<<r.left->x<<","<<r.left->y<<"]";
        if(r.right) out<<",\"right\":["<<r.right->x<<","<<r.right->y<<"]";
        if(r.motion) {
            const auto& a=r.motion->accel;
            const auto& g=r.motion->gyro;
            out<<",\"accel\":["<<a[0]<<","<<a[1]<<","<<a[2]<<"],\"gyro\":["
               <<g[0]<<","<<g[1]<<","<<g[2]<<"]";
        }
        if(r.power) out<<",\"mv\":"<<r.power->millivolts;
        out<<"}\n"<<std::flush;
    }
};
}
