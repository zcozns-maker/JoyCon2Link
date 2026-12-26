// SPDX-License-Identifier: MIT
// UCL contributors. Bluetooth Core Vol 4 E (HCI), Vol 3 A/F/G (L2CAP, ATT, GATT).
// One selected LE peripheral per radio. Host changes require explicit SYNC mode.
#pragma once
#include "usb_adapter.hpp"
#include "realtek.hpp"
#include <ucl/ble.hpp>
#include <ucl/host.hpp>
#include <thread>
#include <chrono>
#include <algorithm>
#include <string_view>
#include <charconv>

namespace ucl::dedicated {
using namespace std::chrono_literals;
using Clock=std::chrono::steady_clock;
using adapter::Packet;
using adapter::B;
inline unsigned word(const Packet& p,size_t pos) {
    if(pos+2>p.size()) throw 25;
    return p[pos]+256u*p[pos+1];
}
inline void append(Packet& p,unsigned value) {
    p.push_back(B(value));
    p.push_back(B(value>>8));
}
inline Packet wire(std::string_view s) {
    Packet result;
    while(!s.empty()) {
        if(s.front()=='-') {s.remove_prefix(1);continue;}
        if(s.size()<2) throw 16;
        unsigned value=0;
        auto r=std::from_chars(s.data(),s.data()+2,value,16);
        if(r.ec!=std::errc{} || r.ptr!=s.data()+2) throw 16;
        result.push_back(B(value));
        s.remove_prefix(2);
    }
    std::reverse(result.begin(),result.end());
    return result;
}
struct Gatt {
    unsigned input=0,command=0,limit=65535,cccd=0;
    unsigned declarations(const Packet& p,unsigned first) {
        if(p.size()<2 || p[0]!=9 || (p[1]!=7 && p[1]!=21) ||
           p.size()==2 || (p.size()-2)%p[1]) throw 25;
        unsigned last=first-1;
        const auto rx=wire("ab7de9be-89fe-49ad-828f-118f09df7fd2");
        const auto tx=wire("649d4ac9-8eb7-4e6c-af44-1ea54fe5f005");
        for(size_t i=2;i<p.size();i+=p[1]) {
            auto h=word(p,i),value=word(p,i+3);
            if(h<=last || value<=h) throw 25;
            if(input && limit==65535) limit=h-1;
            last=value;
            if(p[1]!=21) continue;
            if(std::equal(rx.begin(),rx.end(),p.begin()+i+5)) {
                if(input || !(p[i+2]&16)) throw 25;
                input=value;
            } else if(std::equal(tx.begin(),tx.end(),p.begin()+i+5)) {
                if(command || !(p[i+2]&4)) throw 25;
                command=value;
            }
        }
        return last+1;
    }
    unsigned descriptors(const Packet& p,unsigned first) {
        if(p.size()<2 || p[0]!=5 || (p[1]!=1 && p[1]!=2)) throw 25;
        unsigned stride=p[1]==1?4:18,last=first-1;
        if(p.size()==2 || (p.size()-2)%stride) throw 25;
        for(size_t i=2;i<p.size();i+=stride) {
            unsigned h=word(p,i);
            if(h<=last || h>limit) throw 25;
            if(stride==4 && word(p,i+2)==0x2902) cccd=h;
            last=h;
        }
        return last+1;
    }
};
struct Assembly {
    Packet partial;
    unsigned needed=0;
    Packet receive(const Packet& frame,unsigned handle,unsigned* cid=nullptr) {
        if(!adapter::valid(frame,true) || frame[0]!=2 || (word(frame,1)&4095)!=handle) throw 26;
        auto flag=frame[2]>>4;
        if(flag==2 || flag==0) {
            if(needed || frame.size()<9) throw 26;
            needed=4+word(frame,5);
            if(needed>1024) throw 26;
        } else if(flag!=1 || !needed) throw 26;
        partial.insert(partial.end(),frame.begin()+5,frame.end());
        if(partial.size()>needed) throw 26;
        if(partial.size()!=needed) return {};
        needed=0;
        Packet complete;
        complete.swap(partial);
        if(cid) *cid=word(complete,2);
        else if(word(complete,2)!=4) return {};
        return Packet(complete.begin()+4,complete.end());
    }
};
struct Radio {
    adapter::Usb usb;
    unsigned handle=0xffff;
    bool dialing=false,scanning=false;
    Assembly assembly;
    HANDLE stop{};
    Packet read(bool event,int wait_ms=10) {
        if(WaitForSingleObject(stop,0)!=WAIT_TIMEOUT) throw 30;
        Packet pkt(4097);
        int len=0;
        auto fn=event?usb.interrupt:usb.bulk;
        auto rc=fn(usb.handle,event?usb.ep.events:usb.ep.rx,pkt.data()+1,event?256:4096,&len,event?wait_ms:15);
        if(rc==-7 && !len) return {};
        if(rc || len<=0 || len>4095) throw 21;
        pkt[0]=event?4:2;
        pkt.resize(len+1);
        if(!adapter::valid(pkt,true)) throw 21;
        if(event && pkt[1]==5 && pkt.size()==7 && !pkt[3] && word(pkt,4)==handle) {
            handle=0xffff;
            assembly=Assembly{};
            throw 22;
        }
        return pkt;
    }
    Packet command(unsigned opcode,const Packet& args={}) {
        if(args.size()>255) throw 23;
        Packet p{1,B(opcode),B(opcode>>8),B(args.size())};
        p.insert(p.end(),args.begin(),args.end());
        if(!usb.send(p)) throw 21;
        auto end=Clock::now()+2s;
        while(Clock::now()<end) {
            auto e=read(true);
            if(e.size()>=7 && e[1]==14 && word(e,4)==opcode) {
                if(e[6] || !e[3]) throw 23;
                return Packet(e.begin()+7,e.end());
            }
            if(e.size()==7 && e[1]==15 && word(e,5)==opcode) {
                if(e[3] || !e[4] || (opcode!=0x200d && opcode!=0x0405 && opcode!=0x0411 && opcode!=0x0413)) throw 23;
                return {};
            }
        }
        throw 23;
    }
    void init(const Packet& expected,const std::filesystem::path& dir,bool classic=false) {
        if(command(0x1009)!=expected) throw 24;
        command(0x0c03);
        auto version=command(0x1001);
        if(version.size()!=8 || version[0]!=10 || word(version,1)!=11 ||
           word(version,4)!=0x5d || word(version,6)!=0x8761) throw 24;
        if(command(0x1009)!=expected) throw 24;
        auto rom=command(0xfc6d);
        Realtek plan;
        if(rom.size()!=1 || !plan.prepare(dir,rom[0])) throw 24;
        while(!plan.complete()) {
            auto p=plan.next();
            auto ack=command(0xfc20,Packet(p.begin()+4,p.end()));
            if(ack.size()!=1 || (ack[0]&127)!=(p[4]&127) || !plan.accept(p)) throw 24;
        }
        command(0x0c03);
        if(command(0x1009)!=expected) throw 24;
        if(classic) {
            command(0x0c01,{0xff,0xff,0xfb,0xff,0x07,0xf8,0xbf,0x3d});
            return;
        }
        command(0x0c01,{0x90,0xe0,4,0,0,0,0,0x20});
        command(0x2001,{1,0,0,0,0,0,0,0});
    }
    void connect(const Packet& peer,B kind) {
        if(peer.size()!=6 || kind>1) throw 16;
        Packet args{0x30,0,0x30,0,0,kind};
        args.insert(args.end(),peer.begin(),peer.end());
        args.push_back(0);
        for(unsigned x:{6,6,0,200,0,0}) append(args,x);
        command(0x200d,args);
        dialing=true;
        auto end=Clock::now()+12s;
        while(Clock::now()<end) {
            auto e=read(true);
            if(e.size()!=22 || e[1]!=0x3e || e[3]!=1) continue;
            dialing=false;
            if(e[4] || e[7]!=0 || e[8]!=kind || !std::equal(peer.begin(),peer.end(),e.begin()+9)) throw 22;
            handle=word(e,5);
            if(handle>0xeff) throw 22;
            return;
        }
        dialing=false;
        command(0x200e);
        throw 22;
    }
    void send(const Packet& payload) {
        if(payload.empty() || payload.size()>23) throw 25;
        Packet p{2};
        append(p,handle);
        append(p,4+unsigned(payload.size()));
        append(p,unsigned(payload.size()));
        append(p,4);
        p.insert(p.end(),payload.begin(),payload.end());
        if(!usb.send(p)) throw 21;
    }
    Packet poll() {
        auto p=read(false);
        return p.empty()?Packet{}:assembly.receive(p,handle);
    }
    Packet request(const Packet& p) {
        send(p);
        auto end=Clock::now()+2s;
        while(Clock::now()<end) {
            auto answer=poll();
            if(answer.empty() || answer[0]==0x1b) continue;
            if(answer[0]==1 && answer.size()==5 && answer[1]==p[0] && answer[4]==10) return {};
            if(answer[0]!=p[0]+1) throw 25;
            return answer;
        }
        throw 25;
    }
    ~Radio() {
        if(usb.claimed && scanning) { Packet off{1,12,32,2,0,0};usb.send(off); }
        if(usb.claimed && dialing) {
            Packet cancel{1,14,32,0};
            usb.send(cancel);
        }
        if(usb.claimed && handle<=0xeff) {
            Packet disconnect{1,6,4,3,B(handle),B(handle>>8),0x13};
            usb.send(disconnect);
        }
    }
};
template<class Client> Gatt setup(Client& client) {
    auto mtu=client.request({2,247,0});
    if(mtu.size()!=3 || word(mtu,1)<67) throw 25;
    Gatt g;
    for(unsigned h=1,count=0;h<=65535;++count) {
        if(count>=128) throw 25;
        auto response=client.request({8,B(h),B(h>>8),255,255,3,0x28});
        if(response.empty()) break;
        h=g.declarations(response,h);
    }
    if(!g.input || !g.command) throw 25;
    for(unsigned h=g.input+1,count=0;!g.cccd && h<=g.limit;++count) {
        if(count>=32) throw 25;
        auto response=client.request({4,B(h),B(h>>8),B(g.limit),B(g.limit>>8)});
        if(response.empty()) break;
        h=g.descriptors(response,h);
    }
    if(!g.cccd || client.request({0x12,B(g.cccd),B(g.cccd>>8),1,0})!=Packet{0x13}) throw 25;
    return g;
}
inline Packet activate(const Gatt& g,bool enabled) {
    auto feature=ble::feature(enabled);
    Packet p{0x52,B(g.command),B(g.command>>8)};
    p.insert(p.end(),feature.begin(),feature.end());
    return p;
}
}
