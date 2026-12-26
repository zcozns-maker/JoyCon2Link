// SPDX-License-Identifier: MIT
// Transport-free C ABI for the UCL desktop client. Packet credits in core/CREDITS.md.
#include <ucl/core.hpp>
#include <ucl/radio_analysis.hpp>
#include <ucl/steam_trace.hpp>
#include <ucl/packet_evidence.hpp>
#include <ucl/host.hpp>
#include <ucl/ble.hpp>
#include <ucl/controller.hpp>
#include <algorithm>
#if defined(_WIN32)
#define UCL_EXPORT __declspec(dllexport)
#else
#define UCL_EXPORT __attribute__((visibility("default")))
#endif

extern "C" UCL_EXPORT int ucl_link_v1(double ms,int latency,int timeout,unsigned* result) noexcept {
    auto link=ucl::host::link(ms,latency,timeout);
    if(!link || !result) return 0;
    result[0]=link->interval;
    result[1]=link->latency;
    result[2]=link->timeout;
    return 1;
}
extern "C" UCL_EXPORT int ucl_gatt_role_v1(const char* id,const char* vib) noexcept {
    return id && vib ? ucl::host::characteristic(id,vib) : 0;
}
extern "C" UCL_EXPORT int ucl_psm_v1(int encrypted,int closing,int control,int interrupt) noexcept {
    return ucl::host::next_psm(encrypted,closing,control,interrupt);
}
extern "C" UCL_EXPORT int ucl_claim_frame_v1(unsigned step,const ucl::Byte* host,std::size_t length,
                                             ucl::Byte* out,std::size_t capacity) noexcept {
    return length==6 ? int(ucl::host::windows_frame(step,host,out,capacity)) : 0;
}
extern "C" UCL_EXPORT int ucl_confirm_v1(const char* wanted,const char* seen,double remaining,int allowed) noexcept {
    return int(ucl::host::confirm(wanted,seen,remaining,allowed));
}
extern "C" UCL_EXPORT int ucl_reader_v1(unsigned vid, unsigned pid, int reserved,
                                          int hid, int sdl) noexcept {
    return static_cast<int>(ucl::reader(vid, pid, reserved != 0, hid != 0, sdl != 0));
}

extern "C" UCL_EXPORT double ucl_retry_v1(double previous) noexcept {
    return ucl::retry_seconds(previous);
}
extern "C" UCL_EXPORT double ucl_fallback_v1(double active, const double* rates, std::size_t n) noexcept {
    return ucl::fallback_ms(active, rates, n);
}
extern "C" UCL_EXPORT int ucl_host_v1(const ucl::Byte* saved, const ucl::Byte* seen, int repair) noexcept {
    if (!saved || !seen) return -1;
    ucl::PeerProfile profile;
    ucl::AddressBytes address{};
    std::copy_n(saved, 6, address.begin());
    profile.host = address;
    std::copy_n(seen, 6, address.begin());
    return profile.allows(address, repair != 0);
}
extern "C" UCL_EXPORT int ucl_sony_v1(unsigned vid, unsigned pid, const ucl::Byte* p,
                                      std::size_t n, int* out) noexcept {
    if (!out) return 0;
    auto v = ucl::sony_power(vid, pid, p, n);
    out[0] = v.percent; out[1] = v.charge; out[2] = static_cast<int>(v.connection);
    return 1;
}
extern "C" UCL_EXPORT int ucl_xinput_v1(const ucl::Byte* p, std::size_t n, double* out) noexcept {
    auto r = ucl::xinput_diagnostic(p, n);
    if (!r || !out) return 0;
    const auto& m = *r->mapped;
    out[0] = r->buttons;
    std::copy_n(m.left->begin(), 2, out+1);
    std::copy_n(m.right->begin(), 2, out+3);
    out[5] = *m.zl; out[6] = *m.zr;
    return 1;
}
extern "C" UCL_EXPORT int ucl_stick_v1(int x, int y, double zone, double* out) noexcept {
    if (!out || x < -32768 || x > 32767 || y < -32768 || y > 32767) return 0;
    ucl::MappedInput sample;
    sample.axes[0] = static_cast<std::int16_t>(x);
    sample.axes[1] = static_cast<std::int16_t>(y);
    auto r = ucl::decode_mapped(sample, zone);
    if (!r) return 0;
    std::copy_n(r->mapped->left->begin(), 2, out);
    return 1;
}
extern "C" UCL_EXPORT std::uint32_t ucl_layout_v1(std::uint32_t bits, const ucl::ButtonRoute* routes,
                                                    std::size_t n) noexcept {
    return ucl::remap(bits, routes, n);
}

extern "C" UCL_EXPORT int ucl_rumble_v1(unsigned char* output, std::size_t capacity,
    int counter, int high, int low, int motor) noexcept {
    if (!output || capacity < 17 || (motor != 1 && motor != 2)) return 0;
    auto packet = ucl::rumble(static_cast<ucl::Byte>(counter), high, low,
                              motor == 2 ? ucl::Motor::Pro : ucl::Motor::JoyCon);
    std::copy(packet.begin(), packet.end(), output);
    return static_cast<int>(packet.size());
}

// Fixed-width values keep the ABI independent of C++ optional and structure padding.
// Flags: sticks, optical mouse, power, temperature and motion (in that order).
extern "C" UCL_EXPORT int ucl_decode_v1(const ucl::Byte* data, std::size_t size,
    std::int64_t* out, std::size_t capacity) noexcept {
    if (!out || capacity < 20) return 0;
    const auto report = ucl::decode_common(data, size);
    if (!report) return 0;
    const auto& r = *report;
    std::fill_n(out, 20, 0);
    out[1] = r.counter;
    out[2] = r.buttons;
    if (r.left && r.right) {
        out[0] |= 1;
        out[3] = r.left->x;
        out[4] = r.left->y;
        out[5] = r.right->x;
        out[6] = r.right->y;
    }
    if (r.mouse) {
        out[0] |= 2;
        out[7] = r.mouse->x;
        out[8] = r.mouse->y;
        out[9] = r.mouse->quality;
        out[10] = r.mouse->distance;
    }
    if (r.power) {
        out[0] |= 4;
        out[11] = r.power->millivolts;
        out[12] = r.power->charging;
    }
    if (r.temperature) {
        out[0] |= 8;
        out[13] = *r.temperature;
    }
    if (r.motion) {
        out[0] |= 16;
        std::copy_n(r.motion->accel.begin(), 3, out+14);
        std::copy_n(r.motion->gyro.begin(), 3, out+17);
    }
    return 20;
}

extern "C" UCL_EXPORT int ucl_prefer_v1(unsigned vid, unsigned pid, int reserved,
                                         int hid, int sdl, int prefer) noexcept {
    return static_cast<int>(ucl::prefer_reader(vid,pid,reserved,hid,sdl,prefer));
}
extern "C" UCL_EXPORT std::size_t ucl_classic_v1(const ucl::Byte* p, std::size_t n) noexcept {
    return ucl::classic_input(p,n);
}
extern "C" UCL_EXPORT int ucl_vacant_v1(unsigned mask,int preferred,unsigned count) noexcept {
    return ucl::vacant_player(mask,preferred,count);
}

extern "C" UCL_EXPORT int ucl_classic_action_v1(int selected,int bonded,int paused,int failed) noexcept {
    return static_cast<int>(ucl::classic_action(selected,bonded,paused,failed));
}

extern "C" UCL_EXPORT int ucl_radio_v1(unsigned mask,unsigned a,unsigned b,unsigned cap,int preferred) noexcept {
    return ucl::choose_radio(mask,a,b,cap,preferred);
}
extern "C" UCL_EXPORT double ucl_curve_v1(double v,double dead,double exponent) noexcept {
    return ucl::response_axis(v,dead,exponent);
}

extern "C" UCL_EXPORT int ucl_ghlive_v1(const ucl::Byte* data, std::size_t size,
                                       double* axes) noexcept {
    auto state=ucl::decode_ghlive(data,size);
    if (!axes || !state) return -1;
    axes[0]=state->tilt;
    axes[1]=state->whammy;
    return static_cast<int>(state->buttons);
}

extern "C" UCL_EXPORT int ucl_steam_trace_v1(const ucl::Byte* data, std::size_t size,
        unsigned bus, unsigned address, char* output, std::size_t capacity) noexcept {
    if (!output || !capacity) return 0;
    output[0]=0;
    try {
        auto text=ucl::steam_trace(data,size,bus,address);
        if (text.empty() || text.size()>=capacity) return 0;
        std::copy_n(text.c_str(),text.size()+1,output);
        return 1;
    } catch (...) { return 0; }
}

// Each call owns the whole comparison. No captures or addresses persist.
extern "C" UCL_EXPORT int ucl_packet_series_v1(const ucl::Byte* const* files,size_t n,unsigned count,unsigned* out) noexcept {
    if(!files || !out || count<3 || count>8) return 0;
    try {
        ucl::Series series;
        unsigned temp[9]{};
        for(unsigned i=0;i<count*2;++i) {
            series.sample=i%count;
            series.trial=i>=count;
            if(!ucl::packet_evidence(files[i],n,temp,&series)) return 0;
        }
        series.summary(count,out);
        return 1;
    } catch(...) {return 0;}
}

extern "C" UCL_EXPORT int ucl_packet_evidence_v1(const ucl::Byte* data,std::size_t n,unsigned* out) noexcept {
    try {return ucl::packet_evidence(data,n,out);} catch(...) {return 0;}
}

extern "C" UCL_EXPORT int ucl_timing_v1(const ucl::Byte* raw,std::size_t n,unsigned* out) noexcept {
    return ucl::timing(raw,n,out);
}

// Manufacturer payload with or without the Nintendo company prefix.
// Field layout credited in core/CREDITS.md. Return product, wake and wire host.
extern "C" UCL_EXPORT int ucl_advert_v1(const ucl::Byte* p,std::size_t n,ucl::Byte* out) noexcept {
    if(!p || !out) return 0;
    if(n>=2 && p[0]==0x53 && p[1]==5) {p+=2;n-=2;}
    if(n<16) return 0;
    if(!ucl::ble::identify(0x553,p,n) &&
       !(p[0]==1 && p[2]==3 && p[3]==0x7e && p[4]==5 && p[5]==0x73 && p[6]==0x20)) return 0;
    out[0]=p[5];out[1]=p[6];out[2]=p[9]==0x81;
    std::copy_n(p+10,6,out+3);
    return 1;
}

// UCL contributors. H4 event diagnostics only. Never store device addresses.
// Bluetooth Core Vol 4 Part E section 7.7, see core/CREDITS.md.
extern "C" UCL_EXPORT int ucl_health_v1(const ucl::Byte* p,std::size_t n) noexcept {
    if(!p || !n || p[0]!=4) return 0;
    if(n<3 || p[2]!=n-3) return -1;
    switch(p[1]) {
    case 0x0e: // Command Complete for Reset
        if(n<6) return -1;
        if(p[4]!=3 || p[5]!=12) return 0;
        return n==7?0x100+p[6]:-1;
    case 0x10: return n==4?0x200+p[3]:-1; // Hardware Error
    case 0x1a: return n==4?0x300+p[3]:-1; // Data Buffer Overflow
    case 0x05: // Disconnection Complete
        if(n!=7) return -1;
        return p[3]==0?0x400+p[6]:0;
    default: return 0;
    }
}
