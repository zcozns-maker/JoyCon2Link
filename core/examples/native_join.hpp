// SPDX-License-Identifier: MIT
// UCL contributors. See core/CREDITS.md for the Nintendo advertisement and
// host exchange references. No session keys or device addresses in logs.
#pragma once
#include <ucl/ble.hpp>
#include <ucl/host.hpp>
#include <array>
#include <mutex>
namespace ucl::join {
using Role=ble::Model;
using Address=std::uint64_t;
inline bool valid(Address a){return a && a<0xffffffffffffULL;}
inline auto wire_address(Address id) {
    std::array<Byte,6> bytes{};
    for(auto& b:bytes){b=Byte(id);id>>=8;}
    return bytes;
}
struct Selection {
    Role role;
    Address peer=0;
    bool ambiguous=false,confirmed=false;
    std::mutex mutex;
    explicit Selection(Role m):role(m){}
    void observe(Address id,const Byte* data,size_t size,Address host) {
        auto a=ble::identify(0x553,data,size);
        if(!valid(id)||!a||a->model!=role) return;
        std::lock_guard guard(mutex);
        if(host) {
            auto expected=wire_address(host);
            if(id==peer && valid(host) && !a->sync)
                confirmed=std::equal(expected.begin(),expected.end(),data+10);
        } else if(a->sync) {
            if(peer && peer!=id) ambiguous=true;
            peer=id;
        } else if(id==peer) ambiguous=true;
    }
    Address selected(bool require_confirm=false) {
        std::lock_guard guard(mutex);
        return ambiguous || (require_confirm && !confirmed) ? 0:peer;
    }
};
template<class Write,class Pause>
bool exchange(Address host,Write write,Pause pause) {
    if(!valid(host)) return false;
    auto own=wire_address(host);
    for(unsigned i=0;i<4;++i) {
        std::array<Byte,25> frame{};
        auto size=host::windows_frame(i,own.data(),frame.data(),frame.size());
        if(!size || !write(frame.data(),size)) return false;
        if(i!=3 && !pause()) return false;
    }
    return true;
}
inline bool self_test() {
    std::array<Byte,16> p{1,0,3,0x7e,5,0x67,0x20};
    Selection s(Role::Left);
    s.observe(1,p.data(),15,0);
    if(s.selected()) return false;
    s.observe(1,p.data(),16,0);
    if(s.selected()!=1 || s.selected(true)) return false;
    auto addr=wire_address(0x112233445566);
    std::copy(addr.begin(),addr.end(),p.begin()+10);
    s.observe(2,p.data(),16,0x112233445566);
    s.observe(1,p.data(),16,4);
    if(s.selected(true)) return false;
    s.observe(1,p.data(),16,0x112233445566);
    if(s.selected(true)!=1) return false;
    p[10]=p[11]=p[12]=p[13]=p[14]=p[15]=0;
    s.observe(2,p.data(),16,0);
    if(s.selected()) return false;
    for(unsigned fail=0;fail<=4;++fail) {
        unsigned calls=0;
        bool ok=exchange(4,[&](auto b,auto n){return n>=9 && b[0]==0x15 && calls++!=fail;},[]{return true;});
        if(ok!=(fail==4) || calls!=(std::min)(fail+1,4u)) return false;
    }
    return !exchange(3,[](auto,auto){return true;},[]{return false;});
}
}
