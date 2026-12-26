// SPDX-License-Identifier: MIT
// UCL contributors. Protocol references in core/CREDITS.md, UCL pairing.py,
// Bluetooth Core Vol 3 Parts A, F and G and Vol 4 Part E. Transport independent.
#pragma once
#include "core.hpp"
#include <algorithm>
#include <cmath>
#include <cstring>
#include <string_view>

namespace ucl::host {
struct Link {
    unsigned interval, latency, timeout;
};
inline std::optional<Link> link(double interval, int latency, int timeout) noexcept {
    if (!std::isfinite(interval) || interval<7.5 || interval>4000 ||
        latency<0 || latency>499 || timeout<100 || timeout>32000) return {};
    auto ticks=unsigned(std::ceil(interval/1.25));
    auto units=unsigned(timeout/10);
    if (units*4<=ticks*(1+unsigned(latency))) return {};
    return Link{ticks,unsigned(latency),units};
}

// Use UUID bytes in canonical display order, independent of the ATT byte order.
inline int characteristic(std::string_view id,std::string_view vibration) noexcept {
    if(id=="ab7de9be-89fe-49ad-828f-118f09df7fd2") return 1;
    if(id=="649d4ac9-8eb7-4e6c-af44-1ea54fe5f005") return 2;
    if(id.size()==36 && id==vibration) return 3;
    return 0;
}

// Only perform an approved Windows host write. This path has no reply key.
// Matches the existing Windows blind exchange. Confirmation is a separate advert.
inline unsigned windows_frame(unsigned index,const Byte* host,Byte* dest,std::size_t n) noexcept {
    constexpr Byte ops[]={1,4,2,3}, lengths[]={14,17,17,1};
    constexpr Byte public_key[]={0x35,3,0xe9,0x29,0x82,0x87,0x71,0x24,0xbe,0xa8,0x0c,0x66,0x46,0x15,0x83,0x4b};
    if(!host || !dest || index>3 || n<8u+lengths[index] ||
       std::all_of(host,host+6,[](Byte v){return !v;})) return 0;
    const Byte header[]={0x15,0x91,1,ops[index],0,lengths[index],0,0};
    std::copy_n(header,8,dest);
    std::fill_n(dest+8,lengths[index],Byte{});
    if(index==0) {
        dest[9]=2;
        std::copy_n(host,6,dest+10);
        std::copy_n(host,6,dest+16);
    } else if(index==1) std::copy_n(public_key,16,dest+9);
    return 8+lengths[index];
}
enum class Decision { Expired, Wait, Confirm, Other };
inline Decision confirm(const char* expected,const char* seen,double remaining,bool authorized) noexcept {
    if(!authorized || !std::isfinite(remaining) || remaining<=0 || !expected || !*expected)
        return Decision::Expired;
    if(!seen || !*seen) return Decision::Wait;
    return std::strcmp(expected,seen)==0 ? Decision::Confirm : Decision::Other;
}

// Open Classic HID control before interrupt. Never continue after link loss.
inline int next_psm(bool encrypted,bool closing,bool control,bool interrupt) noexcept {
    if(!encrypted || closing || (interrupt && !control)) return -1;
    return !control ? 0x11 : !interrupt ? 0x13 : 0;
}
}
