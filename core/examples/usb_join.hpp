// SPDX-License-Identifier: MIT
// UCL contributors. HCI LE Advertising Report, Bluetooth Core Vol 4 E.
// Uses the same host exchange and advertisement checks as Windows BLE.
#pragma once
#include "dedicated.hpp"
#include "native_records.hpp"
namespace ucl::dedicated {
using namespace ucl::join;
inline const wchar_t* store(bool ub) {
    return ub?L"Software\\UCL\\NativeUSB\\2357_0604":L"Software\\UCL\\NativeUSB\\0bda_8771";
}
inline Address number(const B* p) {
    Address x=0;
    for(int i=5;i>=0;--i) x=(x<<8)|p[i];
    return x;
}
struct Scan {
    Selection target;
    int kind=-1;
    explicit Scan(Role role):target(role){}
    void event(const Packet& p,Address host) {
        if(p.size()<5 || p[0]!=4 || p[1]!=0x3e || p[3]!=2) return;
        if(p[2]!=p.size()-3 || !p[4]) throw 26;
        size_t i=5;
        for(unsigned row=0;row<p[4];++row){
            if(i+10>p.size()) throw 26;
            auto end=i+9+p[i+8];
            if(end>=p.size() || p[i+8]>31) throw 26;
            if(p[i]==0 && p[i+1]<=1) {
                auto peer=number(&p[i+2]);
                for(auto k=i+9;k<end && p[k];k+=1+p[k]) {
                    if(k+1+p[k]>end) throw 26;
                    if(p[k]<19 || p[k+1]!=255 || word(p,k+2)!=0x553) continue;
                    auto ad=ble::identify(0x553,&p[k+4],p[k]-3);
                    if(!ad || ad->model!=target.role || !valid(peer)) continue;
                    if((!host && ad->sync) || peer==target.peer) {
                        if(kind!=-1 && kind!=p[i+1]) throw 32;
                        kind=p[i+1];
                    }
                    target.observe(peer,&p[k+4],p[k]-3,host);
                }
            }
            i=end+1;
        }
        if(i!=p.size()) throw 26;
    }
    Address watch(Radio& r,Address host) {
        r.command(0x2001,{3,0,0,0,0,0,0,0});
        r.command(0x200b,{0,48,0,48,0,0,0});
        r.scanning=true;
        r.command(0x200c,{1,0});
        auto until=Clock::now()+(host?30s:8s);
        while(Clock::now()<until) {
            event(r.read(true,50),host);
            if(target.ambiguous || (host && target.selected(true))) break;
        }
        r.command(0x200c,{0,0});
        r.scanning=false;
        return target.selected(host!=0);
    }
};
inline Packet bytes_of(Address a) {
    auto b=wire_address(a);
    return Packet(b.begin(),b.end());
}
inline std::vector<Packet> fragments(unsigned handle,unsigned command,unsigned mtu,const B* data,unsigned n) {
    if(!data || !n || n>25 || !command || command>65535 || handle>0xeff || mtu<27) throw 25;
    Packet body;
    append(body,n+3);append(body,4);
    body.push_back(0x52);append(body,command);
    body.insert(body.end(),data,data+n);
    std::vector<Packet> packets;
    for(size_t i=0;i<body.size();) {
        unsigned count=unsigned((std::min)(body.size()-i,size_t(mtu)));
        Packet acl{2};append(acl,handle|(i?0x1000:0));append(acl,count);
        acl.insert(acl.end(),body.begin()+i,body.begin()+i+count);
        packets.push_back(std::move(acl));
        i+=count;
    }
    return packets;
}
inline int pair_usb(Radio& r,bool ub,Role role,Address host,volatile LONG* state) {
    Scan scan(role);
    auto peer=scan.watch(r,0);
    if(!peer || peer==host || scan.kind<0) return 32;
    r.connect(bytes_of(peer),B(scan.kind));
    auto g=setup(r);
    if(r.command(0x1009)!=bytes_of(host)) return 33;
    InterlockedExchange(state,11<<8);
    // setup() negotiated at least 67 ATT bytes. Split long HCI ACL writes
    // at the controller's supported data length.
    auto size=r.command(0x2002);
    if(size.size()!=3 || !size[2] || word(size,0)<27) return 33;
    bool sent=exchange(host,[&](const B* data,unsigned n) {
        if(WaitForSingleObject(r.stop,0)!=WAIT_TIMEOUT) return false;
        auto packets=fragments(r.handle,g.command,word(size,0),data,n);
        for(auto& acl:packets) {
            if(!r.usb.send(acl)) return false;
            if(size[2]==1) {
                auto deadline=Clock::now()+1s;
                for(;;) {
                    if(Clock::now()>=deadline) return false;
                    auto p=r.read(true);
                    if(p.size()==8 && p[1]==19 && p[3]==1 && word(p,4)==r.handle && word(p,6)) break;
                }
            }
        }
        return true;
    },[&]{return WaitForSingleObject(r.stop,150)==WAIT_TIMEOUT;});
    if(!sent) return 33;
    if(WaitForSingleObject(r.stop,300)!=WAIT_TIMEOUT) return 37;
    Packet disconnect{1,6,4,3,B(r.handle),B(r.handle>>8),0x13};
    if(!r.usb.send(disconnect)) return 21;
    auto until=Clock::now()+3s;
    try {while(Clock::now()<until) r.read(true,50);}
    catch(int code){if(code!=22) throw;}
    if(r.handle!=0xffff) return 34;
    InterlockedExchange(state,12<<8);
    if(scan.watch(r,host)!=peer || r.command(0x1009)!=bytes_of(host) ||
       WaitForSingleObject(r.stop,0)!=WAIT_TIMEOUT) return 34;
    return save(role,host,peer,store(ub),unsigned(scan.kind))?0:35;
}
inline bool scan_test() {
    for(unsigned mtu:{27,28,31,32,64,252}) {
        unsigned calls=0;
        if(!exchange(0x123456789abc,[&](const B* data,unsigned n) {
            ++calls;
            auto parts=fragments(0xabc,0x1234,mtu,data,n);
            Packet body;
            for(auto& p:parts) {
                if(p.size()>mtu+5 || word(p,3)+5!=p.size() ||
                   word(p,1)!=(body.empty()?0xabc:0x1abc)) return false;
                body.insert(body.end(),p.begin()+5,p.end());
            }
            return body.size()==n+7 && word(body,0)==n+3 && word(body,2)==4 &&
                   body[4]==0x52 && word(body,5)==0x1234 && std::equal(data,data+n,body.begin()+7);
        },[]{return true;}) || calls!=4) return false;
    }
    Packet p{4,0x3e,32,2,1,0,1,1,2,3,4,5,6,20,19,255,0x53,5,1,0,3,0x7e,5,0x67,0x20};
    p.resize(35);
    Scan a(Role::Left);
    a.event(p,0);
    if(a.target.selected()!=0x060504030201ULL || a.kind!=1 || a.target.selected(true)) return false;
    p[28]=9;
    a.event(p,8);
    if(a.target.selected(true)) return false;
    a.event(p,9);
    if(!a.target.selected(true)) return false;
    p[28]=0;p[7]=9;
    a.event(p,0);
    if(a.target.selected()) return false;
    p[14]=21;
    try {a.event(p,0);}catch(int code){return code==26;}
    return false;
}
}
