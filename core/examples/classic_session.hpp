// SPDX-License-Identifier: MIT
// UCL contributors. Bluetooth Core Vol 3 A, Vol 4 E and UCL hid_parse.py.
// Reconnect only. No PIN fallback, new bond, key export or downgrade.
#pragma once
#include "dedicated.hpp"
#include <wincrypt.h>
#include <iostream>

namespace ucl::classic {
using namespace ucl::dedicated;
struct Channel {
    unsigned local,remote=0;
    bool requested=false,received=false;
    bool ready() const {return remote && requested && received;}
};
struct Channels {
    Channel control{0x40},interrupt{0x41};
    static Packet signal(B op,B id,std::initializer_list<unsigned> words) {
        Packet p{op,id,B(words.size()*2),0};
        for(auto w:words) append(p,w);
        return p;
    }
    static Packet open(Channel& c) {
        return signal(2,c.local==64?1:3,{c.local==64?17u:19u,c.local});
    }
    Channel& lookup(unsigned local) {
        if(local==64) return control;
        if(local==65) return interrupt;
        throw 27;
    }
    Packet respond(const Packet& p) {
        if(p.size()<4 || !p[1] || word(p,2)+4!=p.size()) throw 27;
        auto id=p[1];
        if(p[0]==3 && p.size()==12) {
            auto& c=lookup(word(p,6));
            if(id!=(c.local==64?1:3) || c.remote) throw 27;
            if(word(p,8)==1) return {};
            auto remote=word(p,4);
            if(word(p,8)!=0 || remote<64 || remote==control.remote || remote==interrupt.remote) throw 27;
            c.remote=remote;
            return signal(4,B(id+1),{c.remote,0});
        }
        if(p[0]==4 && p.size()>=8) {
            auto& c=lookup(word(p,4));
            if(word(p,6) || !c.remote) throw 27;
            for(size_t i=8;i<p.size();) {
                if(i+2>p.size() || i+2+p[i+1]>p.size()) throw 27;
                if(p[i]==1) {if(p[i+1]!=2 || word(p,i+2)<48) throw 27;}
                else if(p[i]==4) {if(p[i+1]!=9 || p[i+2]!=0) throw 27;}
                else if(p[i]==2) {if(p[i+1]!=2) throw 27;}
                else if(!(p[i]&128)) throw 27;
                i+=2+p[i+1];
            }
            c.received=true;
            return signal(5,id,{c.remote,0,0});
        }
        if(p[0]==5 && p.size()>=10) {
            auto& c=lookup(word(p,4));
            if(id!=(c.local==64?2:4) || !c.remote || word(p,6) || word(p,8)) throw 27;
            c.requested=true;
            return {};
        }
        if(p[0]==10 && p.size()==6) {
            auto type=word(p,4);
            if(type==2) return signal(11,id,{2,0,0,0});
            if(type==1) return signal(11,id,{1,0,672});
            return signal(11,id,{type,1});
        }
        if(p[0]==8) {auto reply=p;reply[0]=9;return reply;}
        if(p[0]==2 && p.size()==8) return signal(3,id,{0,word(p,6),4,0});
        throw 27;
    }
};
inline std::optional<Report> decode(const Packet& p) {
    if(p.size()<13 || p[0]!=0xa1 || p[1]<0x30 || p[1]>0x33) return {};
    Report r;
    r.buttons=(p[4]&0xcf)|((p[5]&0x3fu)<<8)|((p[6]&0xcfu)<<16);
    r.left=detail::stick(p.data()+7);
    r.right=detail::stick(p.data()+10);
    return r;
}
struct Saved {
    Packet host,peer;
    std::array<B,16> key{};
    ~Saved(){SecureZeroMemory(key.data(),key.size());}
    void read_pipe() {
        // Only a per-user sealed record travels over the inherited pipe.
        unsigned char length[2]{};
        if(!std::cin.read(reinterpret_cast<char*>(length),2)) throw 28;
        unsigned size=length[0]+256u*length[1];
        if(!size || size>2048) throw 28;
        Packet cipher(size);
        if(!std::cin.read(reinterpret_cast<char*>(cipher.data()),size)) throw 28;
        DATA_BLOB in{size,cipher.data()},out{};
        if(!CryptUnprotectData(&in,nullptr,nullptr,nullptr,nullptr,CRYPTPROTECT_UI_FORBIDDEN,&out)) throw 28;
        bool ok=out.cbData==32 && !std::memcmp(out.pbData,"UCL1",4);
        if(ok) {
            host.assign(out.pbData+4,out.pbData+10);
            peer.assign(out.pbData+10,out.pbData+16);
            std::copy_n(out.pbData+16,16,key.begin());
        }
        SecureZeroMemory(out.pbData,out.cbData);
        LocalFree(out.pbData);
        if(!ok || host==peer || host==Packet(6,0) || peer==Packet(6,0)) throw 28;
    }
};
struct Classic {
    Radio& radio;
    Channels channels;
    bool encrypted=false;
    void establish(const Saved& saved) {
        Packet args=saved.peer;
        args.insert(args.end(),{0x18,0xcc,1,0,0,0,1});
        radio.command(0x0405,args);
        auto end=Clock::now()+15s;
        bool authenticated=false;
        while(Clock::now()<end) {
            auto e=radio.read(true);
            if(e.empty()) continue;
            if(e[1]==3) {
                if(e.size()!=14 || e[3] || e[12]!=1 ||
                   !std::equal(saved.peer.begin(),saved.peer.end(),e.begin()+6)) throw 28;
                radio.handle=word(e,4);
                if(radio.handle>0xeff) throw 28;
                radio.command(0x0411,{e[4],e[5]});
            } else if(e[1]==0x17) {
                if(e.size()!=9 || radio.handle>0xeff ||
                   !std::equal(saved.peer.begin(),saved.peer.end(),e.begin()+3)) throw 28;
                Packet reply{1,0x0b,4,22};
                reply.reserve(26);
                reply.insert(reply.end(),saved.peer.begin(),saved.peer.end());
                reply.insert(reply.end(),saved.key.begin(),saved.key.end());
                bool sent=radio.usb.send(reply);
                SecureZeroMemory(reply.data(),reply.size());
                if(!sent) throw 28;
            } else if(e[1]==6) {
                if(e.size()!=6 || e[3] || word(e,4)!=radio.handle) throw 28;
                authenticated=true;
                radio.command(0x0413,{e[4],e[5],1});
            } else if(e[1]==8) {
                if(!authenticated || e.size()!=7 || e[3] || word(e,4)!=radio.handle || !e[6]) throw 28;
                encrypted=true;
                return;
            } else if(e[1]==0x16 || e[1]==0x31 || e[1]==0x33) throw 28;
        }
        throw 28;
    }
    void send(unsigned cid,const Packet& payload) {
        if(!encrypted || payload.empty() || payload.size()>48) throw 27;
        Packet frame{2};
        append(frame,radio.handle|0x2000);
        append(frame,4+unsigned(payload.size()));
        append(frame,unsigned(payload.size()));
        append(frame,cid);
        frame.insert(frame.end(),payload.begin(),payload.end());
        if(!radio.usb.send(frame)) throw 21;
    }
    std::optional<Report> poll() {
        auto event=radio.read(true,1);
        if(!event.empty() && event[1]==8) {
            if(event.size()!=7 || event[3] || !event[6] || word(event,4)!=radio.handle) {
                encrypted=false;
                throw 28;
            }
        }
        auto raw=radio.read(false);
        if(raw.empty()) return {};
        unsigned cid=0;
        auto data=radio.assembly.receive(raw,radio.handle,&cid);
        if(data.empty()) return {};
        if(cid==1) {
            auto reply=channels.respond(data);
            if(!reply.empty()) send(1,reply);
        } else if(cid==64 && data[0]==0x15) throw 27;
        else if(cid==65 && encrypted && channels.control.ready() && channels.interrupt.ready())
            return decode(data);
        return {};
    }
    void start() {
        for(auto c:{&channels.control,&channels.interrupt}) {
            send(1,Channels::open(*c));
            auto end=Clock::now()+5s;
            while(!c->ready()) {
                if(Clock::now()>=end) throw 27;
                poll();
            }
        }
        send(channels.interrupt.remote,{0xa2,1,0,0,0,0,0,0,0,0,0,3,0x30});
    }
};
}
