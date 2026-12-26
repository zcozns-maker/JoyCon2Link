// SPDX-License-Identifier: MIT
// UCL contributors. Offline candidate detector, Nordic nRF24L01 v2 sections
// 7.3-7.4 (core/CREDITS.md). No address, content or recording leaves the call.
#pragma once
#include "core.hpp"
#include <algorithm>
#include <cmath>
#include <vector>
#include <map>
namespace ucl {
// CS8 at 8 MS/s, channel centred. Try all symbol phases, 5-byte address,
// dynamic length and CRC16. Count only non-overlapping, complete candidates.
struct Series {
    struct Seen {unsigned idle=0,sync=0,retries=0,answers=0,changed=0;};
    std::map<uint64_t,Seen> tracks;
    unsigned sample=0;
    bool trial=false;
    void observe(unsigned rate,uint64_t address,unsigned len,bool retry,bool answer,bool changed) {
        if(rate>=3 || address>0xffffffffffULL || sample>=8 || (!len && !answer)) return;
        auto& t=tracks[(uint64_t(rate)<<40)|address];
        unsigned mask=1u<<sample;
        if(!trial) {t.idle|=mask;return;}
        t.sync|=mask;
        if(retry) t.retries|=mask;
        if(answer) t.answers|=mask;
        if(changed) t.changed|=mask;
    }
    void summary(unsigned count,unsigned* out) const {
        if(!out) return;
        std::fill_n(out,12,0u);
        if(!count || count>8) return;
        const unsigned all=(1u<<count)-1;
        for(const auto& entry:tracks) {
            auto& t=entry.second;
            if(t.idle || t.sync!=all) continue;
            auto row=out+4*(entry.first>>40);
            ++row[0];
            if(t.retries==all) ++row[1];
            if(t.answers==all) ++row[2];
            if(t.changed==all) ++row[3];
        }
    }
};
inline bool packet_evidence(const Byte* raw,size_t n,unsigned* out,Series* series=nullptr) {
    if(!raw || !out || n<514 || n%2 || n>8*1024*1024) return false;
    std::fill_n(out,9,0u);
    const size_t count=n/2;
    std::vector<float> phase(count);
    std::vector<unsigned> quiet(count);
    auto sample=[](Byte x){return x<128?int(x):int(x)-256;};
    int x=sample(raw[0]),y=sample(raw[1]);
    for(size_t i=1;i<count;++i) {
        int a=sample(raw[i*2]),b=sample(raw[i*2+1]);
        quiet[i]=quiet[i-1]+(a*a+b*b<144 || x*x+y*y<144);
        phase[i]=phase[i-1]+std::atan2(float(x*b-y*a),float(x*a+y*b));
        x=a;y=b;
    }
    for(unsigned rate=0;rate<3;++rate) {
        size_t w=rate==0?32:rate==1?8:4;
        uint64_t prior=0;
        unsigned pid=0,previous_crc=0;
        size_t end=0;
        bool waiting=false;
        for(size_t j=0;j+73*w<count;++j) {
            if(quiet[j+73*w]!=quiet[j]) continue;
            float mean=(phase[j+8*w]-phase[j])/8;
            auto bit=[&](size_t i){return unsigned(phase[j+(i+1)*w]-phase[j+i*w]>mean);};
            unsigned start=bit(0);
            bool match=true;
            for(unsigned i=1;i<9;++i) if(bit(i)!=(start^(i&1))) {match=false;break;}
            if(!match) continue;
            auto field=[&](unsigned i,unsigned width){
                uint64_t v=0;
                while(width--) v=v*2+bit(i++);
                return v;
            };
            unsigned len=unsigned(field(48,6));
            if(len>32) continue;
            unsigned stop=57+8*len;
            size_t last=j+(stop+16)*w;
            if(last>=count || quiet[last]!=quiet[j]) continue;
            unsigned crc=0xffff;
            for(unsigned i=8;i<stop;++i) {
                auto feedback=(crc>>15)^bit(i);
                crc=((crc<<1)&65535)^(feedback?0x1021:0);
            }
            if(crc!=field(stop,16)) continue;
            auto address=field(8,40);
            unsigned sequence=unsigned(field(54,2));
            ++out[rate*3];
            if(!len) ++out[rate*3+1];
            if(waiting && !len && prior==address && pid==sequence && j>=end && j-end<=8000)
                ++out[rate*3+2];
            if(series) {
                bool adjacent=waiting && prior==address && pid==sequence && j>=end;
                series->observe(rate,address,len,adjacent && len && crc==previous_crc && j-end<=80000,
                    adjacent && !len && j-end<=8000,adjacent && len && crc!=previous_crc && j-end<=8000);
            }
            previous_crc=crc;
            waiting=len && !bit(56);
            end=last; prior=address;pid=sequence;
            j=last-1;
        }
    }
    return true;
}
}
