// SPDX-License-Identifier: MIT
// Fully synthetic ATT endpoint. Does not open a radio.
#include <iostream>
#include "../examples/classic_session.hpp"
using namespace ucl::dedicated;
struct Fake {
    unsigned stage=0;
    Packet request(const Packet& p) {
        switch(stage++) {
        case 0: if(p==Packet{2,247,0}) return {3,247,0};break;
        case 1: if(p==Packet{8,1,0,255,255,3,40}) {
            Packet result{9,21,4,0,16,5,0};
            for(auto b:wire("ab7de9be89fe49ad828f118f09df7fd2")) result.push_back(b);
            result.insert(result.end(),{9,0,4,10,0});
            for(auto b:wire("649d4ac98eb74e6caf441ea54fe5f005")) result.push_back(b);
            return result;
        }break;
        case 2: if(p==Packet{8,11,0,255,255,3,40}) return {};break;
        case 3: if(p==Packet{4,6,0,8,0}) return {5,1,6,0,2,41};break;
        case 4: if(p==Packet{18,6,0,1,0}) return {19};break;
        }
        throw 1;
    }
};
int main() try {
    ucl::classic::Channels pair;
    if(pair.open(pair.control)!=Packet{2,1,4,0,17,0,64,0}) return 10;
    if(pair.respond({3,1,8,0,72,0,64,0,0,0,0,0})!=Packet{4,2,4,0,72,0,0,0}) return 11;
    if(pair.respond({4,12,4,0,64,0,0,0})!=Packet{5,12,6,0,72,0,0,0,0,0}) return 12;
    if(pair.control.ready()) return 13;
    pair.respond({5,2,6,0,64,0,0,0,0,0});
    if(!pair.control.ready() || pair.interrupt.ready()) return 14;
    if(pair.open(pair.interrupt)!=Packet{2,3,4,0,19,0,65,0}) return 15;
    try {pair.respond({3,3,8,0,72,0,65,0,0,0,0,0});return 16;} catch(int e){if(e!=27) return 17;}
    auto report=ucl::classic::decode({0xa1,0x30,1,2,8,2,4,0,8,0x80,0,8,0x80});
    if(!report || report->buttons!=0x40208 || report->left->x!=2048) return 18;
    if(ucl::classic::decode({0xa1,0x30,0})) return 19;
    Fake server;
    auto g=setup(server);
    if(server.stage!=5 || g.input!=5 || g.command!=10 || g.cccd!=6) return 1;
    if(activate(g,true)!=Packet{82,10,0,12,145,1,4,0,4,0,0,255,0,0,0}) return 2;
    Assembly a;
    if(!a.receive({2,1,32,6,0,5,0,4,0,27,5},1).empty()) return 3;
    if(a.receive({2,1,16,3,0,0,12,13},1)!=Packet{27,5,0,12,13}) return 4;
    for(auto p:{Packet{2,1,16,1,0,0},Packet{2,1,32,1,0,0},Packet{2,1,32,4,0,255,255,4,0}}) {
        try {Assembly bad;bad.receive(p,1);return 5;} catch(int e){if(e!=26)return 6;}
    }
    for(auto p:{Packet{}, Packet{9,0},Packet{9,7,3,0,0,0,0,0,0}}) {
        try {g.declarations(p,1);return 7;} catch(int e){if(e!=25)return 8;}
    }
    return 0;
} catch(...) {return 9;}
