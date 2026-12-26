// SPDX-License-Identifier: MIT
// UCL original implementation. Diagnostic design from UCL Env HANDOFF.md,
// trace.cpp and test.py. USBPcap format and SDL 3.4.20 references in CREDITS.md.
#pragma once
#include "core.hpp"
#include <map>
#include <sstream>
#include <string>
#include <string_view>

namespace ucl {
// Empty means invalid. Never return partial evidence from an incomplete record.
inline std::string steam_trace(const Byte* data, std::size_t size, unsigned bus, unsigned address) {
    if (!data || size < 24 || size > 32*1024*1024 || !bus || bus>65535 || !address || address>127) return {};
    auto read=[](const Byte* p, unsigned width, bool big=false) {
        std::uint64_t value=0;
        for (unsigned i=0;i<width;++i) value=value*256+p[big?i:width-1-i];
        return value;
    };
    const auto magic=read(data,4);
    const bool big=magic==0xd4c3b2a1 || magic==0x4d3cb2a1;
    const bool nano=magic==0x4d3cb2a1 || magic==0xa1b23c4d;
    if ((!big && !nano && magic!=0xa1b2c3d4) || read(data+4,2,big)!=2 ||
        read(data+6,2,big)!=4 || read(data+20,4,big)!=249) return {};
    const auto snap=read(data+16,4,big);
    struct Request { unsigned iface, seconds; const char* kind; };
    std::map<std::uint64_t,Request> pending;
    unsigned selected=0, enables=0, ok=0, errors=0, states=0, bad=0, lines=0;
    unsigned pending_enable=0, failed_enable=0, disable=0, commit=0;
    std::uint64_t until[5]{},since[5]{};
    unsigned in_window=0, state_after_pair=0;
    std::uint64_t paired_until[16]{},paired_at[16]{};
    unsigned events[4]{}, endpoints[16]{};
    std::ostringstream details;
    for (std::size_t pos=24;pos<size;) {
        if (size-pos<16) return {};
        const auto h=data+pos;
        const auto n=read(h+8,4,big), fraction=read(h+4,4,big);
        pos+=16;
        if (fraction >= (nano?1000000000u:1000000u) || n<27 || n>size-pos ||
            n>snap || n!=read(h+12,4,big)) return {};
        const auto p=data+pos;
        pos+=n;
        if (read(p+17,2)!=bus || read(p+19,2)!=address) continue;
        ++selected;
        const auto offset=read(p,2), len=read(p+23,4);
        if (offset<27 || offset+len!=n) return {};
        const auto body=p+offset;
        const auto id=read(p+2,8), status=read(p+10,4);
        const bool done=p[16]&1;
        const auto ms=read(h,4,big)*1000+fraction/(nano?1000000:1000);
        if (p[22]==2 && !(p[21]&127)) {
            if (offset<28) return {};
            if (done && (p[27]==3 || p[27]==2)) {
                auto found=pending.find(id);
                if (found==pending.end()) continue;
                const auto req=found->second;
                if (status) ++errors;
                if (req.seconds) {
                    --pending_enable;
                    if (status) ++failed_enable;
                    else {
                        ++ok;
                        since[req.iface]=ms;
                        until[req.iface]=ms+1000u*req.seconds;
                    }
                }
                if(!status && std::string_view(req.kind)=="disable") {
                    until[req.iface]=0;
                    std::fill_n(paired_until,16,0);
                }
                if (++lines<=12) details<<"\n"<<ms<<" ms  IF "<<req.iface<<" "<<req.kind<<" USB status "<<status;
                pending.erase(found);
                continue;
            }
            if (done || p[27]!=0) continue;
            if (pending.count(id)) return {};
            if (len<8 || read(body,4)!=0x03000921) continue;
            const auto iface=unsigned(read(body+4,2));
            if (iface<1 || iface>4) continue;
            if (read(body+6,2)!=len-8) return {};
            if (len!=72) continue;
            const auto cmd=body+8;
            Request req{iface,0,"commit"};
            if (cmd[0]==0xb3) ++commit;
            else if (cmd[0]==0xad && cmd[1]==2) {
                if (cmd[2]==1 && cmd[3]) {
                    ++enables;
                    ++pending_enable;
                    req={iface,cmd[3],"enable"};
                } else if (!cmd[2] && !cmd[3]) {
                    ++disable;
                    req.kind="disable";
                } else continue;
            } else continue;
            if (pending.size()>=4096) return {};
            pending.emplace(id,req);
            if (++lines<=12) {
                details<<"\n"<<ms<<" ms  IF "<<iface<<" "<<req.kind<<" requested";
                if (req.seconds) details<<" ("<<req.seconds<<" s)";
            }
        } else if (p[22]==1 && done && p[21]>=129 && p[21]<=143) {
            if (status) { ++bad; continue; }
            if (!len) continue;
            ++endpoints[p[21]-128];
            if (len<5 || body[0]!=1 || body[1]!=0 || body[3]>len-4) continue;
            const unsigned ep=p[21]-128;
            std::uint64_t expiry=0;
            for(unsigned iface=1;iface<=4;++iface)
                if(since[iface]<=ms && ms<until[iface]) expiry=(std::max)(expiry,until[iface]);
            if (body[2]==1 && body[3]==60) {
                ++states;
                if(expiry && paired_at[ep]<=ms && ms<paired_until[ep]) {++state_after_pair;paired_until[ep]=0;}
            }
            if (body[2]!=3 || body[3]!=1 || body[4]<1 || body[4]>3) continue;
            const char* names[]={"","disconnected","connected","newly paired"};
            ++events[body[4]];
            if(body[4]==1) paired_until[ep]=0;
            if(body[4]==3) {paired_until[ep]=expiry;paired_at[ep]=ms;if(expiry) ++in_window;}
            if (++lines<=12) details<<"\n"<<ms<<" ms  EP "<<unsigned(p[21])<<" "<<names[body[4]];
        }
    }
    if (!selected) return {};
    std::ostringstream result;
    result<<"Enable requests "<<enables<<" | USB completed "<<ok<<" | failed "<<failed_enable<<" | pending "<<pending_enable
          <<"\nDisable requests "<<disable<<" | commit requests "<<commit<<" | all control errors "<<errors
          <<"\nSteam events: disconnected "<<events[1]<<", connected "<<events[2]<<", newly paired "<<events[3]
          <<"\nState reports "<<states<<" | interrupt errors "<<bad<<" | packets "<<selected;
    for (unsigned i=1;i<16;++i) if (endpoints[i]) result<<"\nEP "<<128+i<<" payloads "<<endpoints[i];
    result<<"\nDuring requested pairing windows: new events "<<in_window
          <<" | followed by state on same endpoint "<<state_after_pair;
    result<<"\nGuitar identity unverified. ";
    if (!enables) result<<"No enable observed. Check capture start, address and control traffic.";
    else if (!ok) result<<"No confirmed enable transfer. Check USB errors and capture end.";
    else result<<"USB completion alone cannot confirm radio acceptance. Check endpoint coverage and input.";
    result<<details.str();
    if (lines>12) result<<"\nShowing first 12 of "<<lines<<" control and event records.";
    return result.str();
}
}
