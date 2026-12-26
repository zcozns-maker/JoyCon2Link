// SPDX-License-Identifier: MIT
// UCL contributors. Offline narrowband timing hypotheses, not a receiver driver.
#pragma once
#include "core.hpp"
#include <cmath>
#include <algorithm>

namespace ucl {
// Signed interleaved I/Q at 8 MS/s, tuned to one candidate channel.
// Count isolated eight-symbol alternating runs at three candidate rates.
// Subtract the local mean phase increment to tolerate small tuning errors.
inline bool timing(const Byte* raw,std::size_t n,unsigned* counts) noexcept {
    if(!raw || !counts || n<514 || n%2 || n>8*1024*1024) return false;
    std::array<double,512> phase{};
    std::array<std::size_t,3> next{};
    std::fill_n(counts,3,0u);
    const auto sample=[](Byte b){return b<128?int(b):int(b)-256;};
    int x=0,y=0;
    std::size_t run=0;
    double sum=0;
    for(std::size_t j=0;j<n;j+=2) {
        int a=sample(raw[j]), b=sample(raw[j+1]);
        if(a*a+b*b<144) {run=0;sum=0;continue;}
        if(!run) {phase[0]=0; x=a;y=b;run=1;continue;}
        sum+=std::atan2(double(x*b-y*a),double(x*a+y*b));
        x=a;y=b;
        phase[run%512]=sum;
        for(unsigned k=0;k<3;++k) {
            unsigned width=k==0?32:k==1?8:4;
            if(run<8*width || j<next[k]) continue;
            double mean=(sum-phase[(run-8*width)%512])/8;
            double alt=0,energy=0;
            for(unsigned i=0;i<8;++i) {
                auto end=run-i*width;
                double v=phase[end%512]-phase[(end-width)%512]-mean;
                alt+=i%2?-v:v;
                energy+=v*v;
            }
            if(std::abs(alt)>3.2 && alt*alt>7.6*energy) {
                ++counts[k];
                next[k]=j+16*width;
            }
        }
        ++run;
    }
    return true;
}
}
