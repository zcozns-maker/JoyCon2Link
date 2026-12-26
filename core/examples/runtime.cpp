// SPDX-License-Identifier: MIT
// Standalone line-based Core worker. Radio-independent normalized inputs.
// The only physical device path (--grip) must be explicitly requested.
#include <ucl/controller.hpp>
#include <ucl/usb.hpp>
#include <iostream>
#include <thread>
#include <sstream>
#include <charconv>
#include <array>

namespace {
struct Session {
    std::array<bool,8> live{};
    void event(unsigned slot, bool connected, unsigned buttons, double x=0, double y=0) {
        live.at(slot)=connected;
        std::cout << "{\"v\":1,\"slot\":" << slot+1 << ",\"online\":" << (connected?"true":"false")
                  << ",\"buttons\":" << buttons << ",\"tilt\":" << x << ",\"whammy\":" << y << "}\n" << std::flush;
    }
    void reset() {
        for (unsigned i=0;i<live.size();++i) if (live[i]) event(i,false,0);
    }
    bool accept(std::string line) {
        std::istringstream in(line);
        std::string op,hex,extra;
        int slot=0;
        if (!(in>>op>>slot) || slot<1 || slot>8) return false;
        --slot;
        if (op=="disconnect" && !(in>>extra)) {event(slot,false,0);return true;}
        if (op!="ghlive" || !(in>>hex) || (in>>extra) || (hex.size()!=54 && hex.size()!=56)) return false;
        std::array<ucl::Byte,28> data{};
        for(std::size_t i=0;i<hex.size();i+=2) {
            unsigned b=0;
            const char* p=hex.data()+i;
            auto r=std::from_chars(p,p+2,b,16);
            if(r.ec!=std::errc{} || r.ptr!=p+2) return false;
            data[i/2]=static_cast<ucl::Byte>(b);
        }
        auto pad=ucl::decode_ghlive(data.data(),hex.size()/2);
        if(!pad) return false;
        event(slot,true,pad->buttons,pad->tilt,pad->whammy);
        return true;
    }
};
int replay() {
    Session session;
    char line[161];
    while(std::cin.getline(line,sizeof line)) {
        if (std::string(line)=="quit") {session.reset();return 0;}
        if (!session.accept(line)) {session.reset();return 2;}
    }
    session.reset();
    return std::cin.eof() ? 0:2;
}
int grip() {
    using namespace ucl::usb;
    using namespace std::chrono_literals;
    Session session;
    std::array<std::unique_ptr<Connection>,2> readers;
    auto next=std::chrono::steady_clock::now();
    while(std::cout) {
        const auto now=std::chrono::steady_clock::now();
        if (now>=next) {
            next=now+2s;
            if(!readers[0] || !readers[1]) {
                for(const auto& d:enumerate()) {
                    unsigned slot=d.hand==Hand::left ? 0:1;
                    if(!readers[slot]) {
                        try {readers[slot]=std::make_unique<Connection>(d);}
                        catch(const std::exception&) {std::cerr<<"Grip unavailable\n";}
                    }
                }
            }
        }
        for(unsigned i=0;i<2;++i) if(readers[i]) {
            auto e=readers[i]->poll();
            if(e==Event::input) session.event(i,true,readers[i]->sample()->buttons);
            if(e==Event::disconnected || e==Event::expired) {
                session.event(i,false,0);
                if(e==Event::disconnected) readers[i].reset();
            }
        }
        std::this_thread::sleep_for(1ms);
    }
    return 0;
}
}
int main(int argc,char** argv) try {
    if(argc==2) {
        std::string mode=argv[1];
        if(mode=="--replay") return replay();
        if(mode=="--grip") return grip();
        if(mode=="--self-test") {
            Session s;
            if(s.accept("disconnect 0") || s.accept("ghlive 2 ff")) return 1;
            if(!s.accept("ghlive 8 "+std::string(54,'0')) || !s.live[7]) return 1;
            s.reset();
            return s.live[7]?1:0;
        }
    }
    std::cerr<<"ucl_runtime --replay | --grip | --self-test\n";
    return 2;
} catch(const std::exception&) {return 1;}
