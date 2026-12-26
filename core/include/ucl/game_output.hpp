// SPDX-License-Identifier: MIT
// UCL contributors. ABI reference: ViGEmClient Common.h and vgamepad win32 API.
#pragma once
#include "core.hpp"
#include <algorithm>
#include <cmath>

namespace ucl::output {
struct Xbox {
    std::uint16_t buttons{};
    Byte lt{},rt{};
    std::int16_t lx{},ly{},rx{},ry{};
};
struct Sony {
    Byte lx=128,ly=128,rx=128,ry=128;
    std::uint16_t buttons=8;
    Byte special{},lt{},rt{},padding{};
};
static_assert(sizeof(Xbox)==12 && sizeof(Sony)==10);
struct Frames { Xbox x; Sony d; };
inline Frames convert(const Report& r) noexcept {
    Frames out{};
    auto& x=out.x;
    auto& d=out.d;
    using B=Button;
    const auto pressed=[&](B button){return r.pressed(button);};
    const int h=pressed(B::RIGHT)-pressed(B::LEFT);
    const int v=pressed(B::UP)-pressed(B::DOWN);
    x.buttons=(v>0?1:v<0?2:0)|(h<0?4:h>0?8:0);
    constexpr unsigned hats[]={5,4,3,6,8,2,7,0,1};
    d.buttons=std::uint16_t(hats[(v+1)*3+h+1]);
    struct Map {B key; unsigned xb,ds;};
    constexpr Map buttons[]={
        {B::PLUS,16,8192},{B::MINUS,32,4096},{B::STICK_L,64,16384},{B::STICK_R,128,32768},
        {B::L,256,256},{B::R,512,512},{B::HOME,1024,0},{B::B,4096,32},
        {B::A,8192,64},{B::Y,16384,16},{B::X,32768,128}};
    for(auto b:buttons) if(pressed(b.key)) {
        x.buttons|=std::uint16_t(b.xb);
        d.buttons|=std::uint16_t(b.ds);
    }
    d.special=Byte(pressed(B::HOME)+2*pressed(B::CAPTURE));
    const MappedAxes none{};
    const auto& a=r.mapped?*r.mapped:none;
    auto axis=[](float val){return std::isfinite(val)?std::clamp(val,-1.f,1.f):0.f;};
    auto stick=[&](float value,std::int16_t& xbox,Byte& ds,bool y){
        float f=axis(value);
        xbox=std::int16_t(std::lround(f*(f<0?32768:32767)));
        ds=Byte(std::lround((1.f+(y?-f:f))*127.5f));
    };
    if(a.left) {stick((*a.left)[0],x.lx,d.lx,false);stick((*a.left)[1],x.ly,d.ly,true);}
    if(a.right) {stick((*a.right)[0],x.rx,d.rx,false);stick((*a.right)[1],x.ry,d.ry,true);}
    auto trigger=[&](std::optional<float> value,B button){
        return Byte(std::lround(255*std::max(0.f,axis(value.value_or(pressed(button)?1.f:0.f)))));
    };
    x.lt=d.lt=trigger(a.zl,B::ZL);
    x.rt=d.rt=trigger(a.zr,B::ZR);
    if(pressed(B::ZL) || d.lt>89) d.buttons|=1024;
    if(pressed(B::ZR) || d.rt>89) d.buttons|=2048;
    return out;
}
}
