// SPDX-License-Identifier: MIT
// A synthetic controller behind the actual USB transfer interface. No libusb load.
#include <iostream>
#include <deque>
#include "../examples/classic_session.hpp"
using namespace ucl::dedicated;
namespace {
std::deque<Packet> events;
unsigned fragments=0;
bool wrong=false, authentication_error=false;
const Packet saved_address{1,2,3,4,5,6},peer{7,8,9,10,11,12};
int control(void*,B request,B,unsigned short,unsigned short,B* p,unsigned short n,unsigned) {
    if(request!=32 || n<3 || n!=3u+p[2]) return -1;
    auto op=p[0]+256u*p[1];
    Packet done{14,4,1,p[0],p[1],0};
    Packet status{15,4,0,1,p[0],p[1]};
    switch(op) {
    case 0x0c03: break;
    case 0x1001: done.insert(done.end(),{10,11,0,10,0x5d,0,0x61,0x87});break;
    case 0x1009: done.insert(done.end(),saved_address.begin(),saved_address.end());break;
    case 0xfc6d: done.push_back(1);break;
    case 0xfc20:
        if(n!=256 || (p[3]&127)!=fragments || (p[3]>=128)!=(fragments==119)) return -1;
        ++fragments;
        done.push_back(p[3]);
        break;
    case 0x0c01:case 0x2001: if(n!=11) return -1;break;
    case 0x200d:
        if(n!=28 || p[8]!=1 || !std::equal(peer.begin(),peer.end(),p+9) ||
           p[15]!=0 || p[16]!=6 || p[18]!=6 || p[22]!=200) return -1;
        events.push_back(status);
        events.push_back({62,19,1,0,42,0,0,1,7,8,9,10,11,12,6,0,0,0,200,0,0});
        if(wrong) events.back()[8]=0;
        return n;
    case 0x0405:
        events.push_back(status);
        events.push_back({3,11,0,42,0,7,8,9,10,11,12,1,0});
        return n;
    case 0x0411:
        events.push_back(status);
        events.push_back({0x17,6,7,8,9,10,11,12});
        return n;
    case 0x040b:
        if(n!=25 || !std::equal(peer.begin(),peer.end(),p+3) ||
           !std::all_of(p+9,p+25,[](B b){return b==0x44;})) return -1;
        events.push_back(done);
        events.push_back({6,3,B(authentication_error?5:0),42,0});
        return n;
    case 0x0413:
        if(authentication_error || n!=6 || p[5]!=1) return -1;
        events.push_back(status);
        events.push_back({8,4,0,42,0,1});
        return n;
    default:return -1;
    }
    done[1]=B(done.size()-2);
    events.push_back(done);
    return n;
}
int interrupt(void*,B,B* buf,int cap,int* count,unsigned) {
    if(events.empty() || int(events.front().size())>cap) return -1;
    auto& e=events.front();
    std::copy(e.begin(),e.end(),buf);
    *count=int(e.size());
    events.pop_front();
    return 0;
}
}
int main() try {
    Radio radio;
    radio.stop=CreateEventW(nullptr,TRUE,FALSE,nullptr);
    if(!radio.stop) return 1;
    radio.usb.control=control;
    radio.usb.interrupt=interrupt;
    try {radio.init(peer,"firmware");return 2;} catch(int e){if(e!=24 || fragments) return 3;}
    radio.init(saved_address,"firmware");
    if(fragments!=120 || !events.empty()) return 4;
    wrong=true;
    try {radio.connect(peer,1);return 5;} catch(int e){if(e!=22)return 6;}
    wrong=false;
    radio.connect(peer,1);
    if(radio.handle!=42) return 7;
    radio.handle=0xffff;
    ucl::classic::Saved saved;
    saved.peer=peer;
    saved.key.fill(0x44);
    ucl::classic::Classic classic{radio};
    authentication_error=true;
    try {classic.establish(saved);return 8;} catch(int e){if(e!=28 || classic.encrypted)return 9;}
    authentication_error=false;
    radio.handle=0xffff;
    classic.establish(saved);
    if(!classic.encrypted || !events.empty()) return 10;
    events.push_back({5,4,0,42,0,19});
    try {radio.read(true);return 13;} catch(int e){if(e!=22 || radio.handle!=65535)return 14;}
    radio.connect(peer,1);
    if(radio.handle!=42 || fragments!=120) return 15;
    SetEvent(radio.stop);
    try {radio.read(true);return 11;} catch(int e){if(e!=30)return 12;}
    CloseHandle(radio.stop);
    return 0;
} catch(int error){std::cerr<<"Simulation error "<<error<<"\n";return error;}
