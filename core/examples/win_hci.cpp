// SPDX-License-Identifier: MIT
// UCL contributors. Windows x64 adapter worker. libusb API and Bluetooth
// USB transport references in core/CREDITS.md. No firmware or driver changes.
#define NOMINMAX
#include <windows.h>
#include <iostream>
#include <vector>
#include <array>
#include <atomic>
#include <thread>
#include <mutex>
#include <string>
#include <stdexcept>
#include <filesystem>
#include <fcntl.h>
#include <io.h>
#include "hci_scheduler.hpp"
#include "realtek.hpp"
#include "usb_adapter.hpp"
std::atomic<int> rom{-1};
ucl::Scheduler scheduler;

namespace {
using namespace ucl::adapter;
std::mutex output;
bool emit(const Packet& packet) {
    std::lock_guard guard(output);
    char header[]={char(packet.size()&255),char(packet.size()>>8)};
    std::cout.write(header,2).write(reinterpret_cast<const char*>(packet.data()),packet.size()).flush();
    return bool(std::cout);
}
void receive(std::stop_token stop,Usb* device,bool event) {
    auto read=event?device->interrupt:device->bulk;
    auto ep=event?device->ep.events:device->ep.rx;
    std::array<B,4097> data{};
    data[0]=event?4:2;
    while(!stop.stop_requested()) {
        int count=0;
        int status=read(device->handle,ep,data.data()+1,event?256:4096,&count,100);
        if(event && scheduler.expired()) break;
        if(status==-7 && !count) continue;
        if(status || count<0 || count>4095) break;
        if(!count) continue;
        Packet p(data.begin(),data.begin()+1+count);
        if(!valid(p,true)) break;
        if(event && p.size()>=8 && p[1]==14 && p[4]==0x6d && p[5]==0xfc && !p[6])
            rom.store(p[7]);
        if((event && !scheduler.event(p)) || !emit(p)) break;
    }
    if(!stop.stop_requested()) {scheduler.finish(); emit({0xff});}
}
int check() {
    ucl::Scheduler test;
    if(!test.reserve(0x0c03) || test.event({4,14,1,1}) ||
       !test.event({4,14,4,1,3,12,0}) || !test.reserve(0x200d) ||
       !test.event({4,15,4,12,1,13,32}) || !test.reserve(0x0c03)) return 8;
    test.finish();
    if(test.reserve(1)) return 9;
    Packet cfg={9,2,39,0,1,1,0,128,50,9,4,0,0,3,224,1,1,0,
        7,5,129,3,16,0,1,7,5,130,2,64,0,0,7,5,2,2,64,0,0};
    Pipes pipes;
    if(!endpoints(cfg,pipes)||pipes.events!=129||pipes.rx!=130||pipes.tx!=2) return 1;
    for(size_t n=0;n<cfg.size();++n) if(endpoints(Packet(cfg.begin(),cfg.begin()+n),pipes)) return 2;
    for(auto i:{9,13,14,15,16,18,20,21,25,27,32,34}) {
        auto bad=cfg;bad[i]=0;
        if(endpoints(bad,pipes)) return 3;
    }
    if(valid({1,3,12,1},false)||valid({4,1,0},false)||valid({1,3,12,0},true)
       ||valid({2,0,0,1,0},true)||!valid({4,14,4,1,3,12,0},true)) return 4;
    return 0;
}
}
int main(int argc,char** argv) try {
    if(argc!=2) return 1;
    std::string mode=argv[1];
    if(mode=="--self-test") return check();
    if(mode=="--firmware-test") {
        _setmode(_fileno(stdout),_O_BINARY);
        for(unsigned version:{0u,1u}) {
            ucl::Realtek plan;
            if(!plan.prepare("firmware",version)) return 31;
            unsigned count=0;
            while(!plan.complete()) {
                auto packet=plan.next(),bad=packet;
                bad[5]^=1;
                if(plan.accept(bad) || !plan.accept(packet)) return 32;
                std::cout.write(reinterpret_cast<const char*>(packet.data()),packet.size());
                ++count;
            }
            if(count!=(version?120:56) || plan.prepare("firmware",2)) return 33;
        }
        return 0;
    }
    bool mock=mode=="--loopback";
    if(!mock && mode!="--ub500" && mode!="--8761bu") return 2;
    if(GetFileType(GetStdHandle(STD_INPUT_HANDLE))!=FILE_TYPE_PIPE ||
       GetFileType(GetStdHandle(STD_OUTPUT_HANDLE))!=FILE_TYPE_PIPE) return 3;
    _setmode(_fileno(stdin),_O_BINARY);
    _setmode(_fileno(stdout),_O_BINARY);
    std::cin.tie(nullptr);
    Usb usb;
    ucl::Realtek init;
    bool preparing=false;
    std::jthread events,acl;
    if(!mock) usb.open(mode=="--ub500"?0x2357:0x0bda,mode=="--ub500"?0x0604:0x8771);
    if(!emit({0})) return 4;
    if(!mock) {
        events=std::jthread(receive,&usb,true);
        acl=std::jthread(receive,&usb,false);
    }
    char header[2];
    while(std::cin.read(header,2)) {
        unsigned size=B(header[0])+256u*B(header[1]);
        if(!size || size>4096) return 5;
        Packet p(size);
        if(!std::cin.read(reinterpret_cast<char*>(p.data()),size) || !valid(p,false)) return 5;
        if(!mock && p[0]==1 && p[1]==0x20 && p[2]==0xfc) {
            if(!preparing) {
                wchar_t executable[32768]{};
                auto n=GetModuleFileNameW(nullptr,executable,32768);
                auto folder=std::filesystem::path(executable).parent_path()/L"_internal"/L"firmware";
                if(!n || n>=32768 || rom.load()<0 || !init.prepare(folder,unsigned(rom.load()))) return 8;
                preparing=true;
            }
            if(!init.accept(p)) return 9;
        }
        // Host Number Of Completed Packets has no normal completion event.
        if(p[0]==1 && !(p[1]==0x35 && p[2]==0x0c) && !scheduler.reserve(p[1]+256*p[2])) return 7;
        if(mock) {
            if(p[0]==2) emit(p);
            else {
                Packet reply{4,14,4,1,p[1],p[2],0};
                if(!scheduler.event(reply) || !emit(reply)) return 7;
            }
        } else if(!usb.send(p)) return 6;
    }
    return std::cin.gcount()?5:0;
} catch(int code) {return 10+code;} catch(...) {return 20;}
