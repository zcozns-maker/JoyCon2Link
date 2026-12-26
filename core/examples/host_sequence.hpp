// SPDX-License-Identifier: MIT
// UCL contributors. Wire layout from UCL protocol/pairing.py, see core/CREDITS.md.
#pragma once
#include <chrono>
#include <vector>
#include <string>
#include <cstdint>
namespace ucl {
struct HostSequence {
    using Time=std::chrono::steady_clock::time_point;
    unsigned step=0;
    bool asked=false,writing=false;
    Time due{},deadline{};
    bool request(Time now) {
        if(asked || writing || step>=4 || now<due) return false;
        asked=true;
        deadline=now+std::chrono::seconds(2);
        return true;
    }
    bool expired(Time now) const {return (asked || writing) && now>=deadline;}
    std::vector<uint8_t> accept(const std::string& line,Time now) {
        static constexpr unsigned op[]={1,4,2,3},length[]={14,17,17,1};
        if(!asked || expired(now) || step>=4 || !line.starts_with("P ") ||
           line.size()!=2+2*(8+length[step])) return {};
        std::vector<uint8_t> buf;
        auto digit=[](char c){return c>='0'&&c<='9'?c-'0':c>='a'&&c<='f'?c-'a'+10:-1;};
        for(size_t i=2;i<line.size();i+=2) {
            int a=digit(line[i]),b=digit(line[i+1]);
            if(a<0 || b<0) return {};
            buf.push_back(uint8_t(a*16+b));
        }
        if(buf[0]!=0x15 || buf[1]!=0x91 || buf[2]!=1 || buf[3]!=op[step] ||
           buf[4] || buf[5]!=length[step] || buf[6] || buf[7] || buf[8]) return {};
        if(step==0) {
            if(buf[9]!=2) return {};
            bool any=false;
            for(unsigned i=10;i<16;++i) {
                if(buf[i]!=buf[i+6]) return {};
                any|=buf[i]!=0;
            }
            if(!any) return {};
        }
        asked=false;
        writing=true;
        deadline=now+std::chrono::seconds(1);
        return buf;
    }
    bool complete(Time now) {
        if(!writing || expired(now)) return false;
        writing=false;
        ++step;
        due=now+std::chrono::milliseconds(150);
        return true;
    }
};
}
