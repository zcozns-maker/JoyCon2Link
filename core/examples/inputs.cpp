// SPDX-License-Identifier: MIT
// UCL contributors. SDL3 public gamepad and HID APIs, see core/CREDITS.md.
// No physical enumeration in the default, replay or self-test paths.
#include <ucl/sdl3.hpp>
#include <ucl/controller.hpp>
#include <SDL3/SDL.h>
#include <SDL3/SDL_hidapi.h>
#include <chrono>
#include <iostream>
#include <memory>
#include <thread>
#include <csignal>
#include <sstream>
#include <charconv>

namespace {
using Clock=std::chrono::steady_clock;
using namespace std::chrono_literals;
volatile std::sig_atomic_t stopping=0;
void stop(int) { stopping=1; }

struct State {
    unsigned buttons{};
    std::array<float,6> axes{};
    bool operator==(const State& other) const { return buttons==other.buttons && axes==other.axes; }
};

// Slot records contain no USB identifiers. A missing input resets every axis.
struct Slot {
    unsigned id=0;
    State previous{};
    bool online=false;
    Clock::time_point last{};
    void publish(unsigned index,State state,bool active,Clock::time_point now) {
        last=now;
        if (online==active && state==previous) return;
        online=active;
        previous=state;
        std::cout<<"{\"v\":2,\"slot\":"<<index+1<<",\"online\":"<<(online?"true":"false")
                 <<",\"buttons\":"<<state.buttons<<",\"axes\":[";
        for(unsigned i=0;i<6;++i) std::cout<<(i?",":"")<<state.axes[i];
        std::cout<<"]}\n"<<std::flush;
    }
};
struct Router {
    std::array<Slot,8> slots{};
    int find(unsigned id) const {
        for(int i=0;i<8;++i) if(slots[i].id==id) return i;
        return -1;
    }
    int claim(unsigned id) {
        if(!id || find(id)>=0) return -1;
        int i=find(0);
        if(i>=0) slots[i].id=id;
        return i;
    }
    void release(unsigned i) {
        slots[i].publish(i,{},false,Clock::now());
        slots[i]={};
    }
    void close() {for(unsigned i=0;i<8;++i) release(i);}
    bool guitar(unsigned i,const unsigned char* data,size_t n,Clock::time_point now) {
        auto result=ucl::decode_ghlive(data,n);
        if(!result) {slots[i].publish(i,{},false,now);return false;}
        State state{result->buttons};
        state.axes[2]=float(result->tilt);
        state.axes[3]=float(result->whammy);
        slots[i].publish(i,state,true,now);
        return true;
    }
    void expire(Clock::time_point now) {
        for(unsigned i=0;i<8;++i) {
            auto& s=slots[i];
            if(s.online && now-s.last>=500ms) s.publish(i,{},false,now);
        }
    }
};

int pads() {
    if(!SDL_Init(SDL_INIT_GAMEPAD)) return 1;
    SDL_SetGamepadEventsEnabled(false);
    SDL_SetJoystickEventsEnabled(false);
    std::array<SDL_Gamepad*,8> handles{};
    Router router;
    auto scan=Clock::now();
    while(!stopping && std::cout) {
        SDL_Event event;
        while(SDL_PollEvent(&event)) if(event.type==SDL_EVENT_QUIT) stopping=1;
        SDL_UpdateGamepads();
        auto now=Clock::now();
        if(now>=scan) {
            scan=now+1s;
            int count=0;
            auto ids=SDL_GetGamepads(&count);
            for(int k=0;ids && k<count;++k) {
                int i=router.claim(ids[k]);
                if(i<0) continue;
                auto pad=SDL_OpenGamepad(ids[k]);
                if(!pad) {router.release(i);continue;}
                if(!ucl::sdl3::read(pad,ucl::sdl3::Purpose::VirtualOutput)) {
                    SDL_CloseGamepad(pad);
                    router.release(i);
                    continue;
                }
                handles[i]=pad;
            }
            SDL_free(ids);
        }
        for(unsigned i=0;i<8;++i) if(auto pad=handles[i]) {
            auto r=ucl::sdl3::read(pad,ucl::sdl3::Purpose::VirtualOutput);
            if(!r || !r->mapped) {
                router.release(i);
                SDL_CloseGamepad(pad);
                handles[i]=nullptr;
                continue;
            }
            State s{r->buttons};
            const auto& m=*r->mapped;
            if(m.left) {s.axes[0]=m.left->at(0);s.axes[1]=m.left->at(1);}
            if(m.right) {s.axes[2]=m.right->at(0);s.axes[3]=m.right->at(1);}
            s.axes[4]=m.zl.value_or(0);
            s.axes[5]=m.zr.value_or(0);
            router.slots[i].publish(i,s,true,now);
        }
        std::this_thread::sleep_for(2ms);
    }
    router.close();
    for(auto h:handles) if(h) SDL_CloseGamepad(h);
    SDL_Quit();
    return 0;
}

bool supported(const SDL_hid_device_info* d) {
    return d && d->vendor_id==0x12ba && d->product_id==0x074b &&
        (d->interface_number==0 || d->interface_number==-1) &&
        (d->usage_page==0 || (d->usage_page==1 && (d->usage==4 || d->usage==5)));
}

// UCL contributors. Vendor-defined HID input only. Never open interface zero.
bool valve(const SDL_hid_device_info* d) {
    return d && d->vendor_id==0x28de && d->product_id==0x1142 &&
        d->interface_number>=1 && d->interface_number<=4 && d->usage_page>=0xff00;
}
struct Observation {
    int count[2]{};
    int changed=0;
    std::array<unsigned char,512> ref{};
    std::array<bool,512> varying{};
    int size=0;
    void add(int phase,const unsigned char* data,int n) {
        if(n<=0 || n>512) return;
        ++count[phase];
        if(!phase && !size) {
            std::copy(data,data+n,ref.begin());
            size=n;
        }
        bool different=n!=size;
        for(int i=0;i<n;++i) if(ref[i]!=data[i]) {
            if(!phase) varying[i]=true;
            else if(!varying[i]) different=true;
        }
        if(phase && different) ++changed;
    }
};
int observe() {
    if(SDL_hid_init()!=0) return 1;
    struct Cleanup {~Cleanup(){SDL_hid_exit();}} cleanup;
    using Handle=std::unique_ptr<SDL_hid_device,decltype(&SDL_hid_close)>;
    std::array<Handle,4> handles{{{nullptr,SDL_hid_close},{nullptr,SDL_hid_close},
                                   {nullptr,SDL_hid_close},{nullptr,SDL_hid_close}}};
    std::array<Observation,4> stats{};
    auto list=SDL_hid_enumerate(0x28de,0x1142);
    std::unique_ptr<SDL_hid_device_info,decltype(&SDL_hid_free_enumeration)> guard(list,SDL_hid_free_enumeration);
    for(auto d=list;d;d=d->next) {
        if(!valve(d) || !d->path) continue;
        auto& h=handles[d->interface_number-1];
        if(h) return 3;
        h.reset(SDL_hid_open_path(d->path));
        if(!h) return 4;
        auto info=SDL_hid_get_device_info(h.get());
        if(!valve(info) || info->interface_number!=d->interface_number) return 4;
    }
    if(std::any_of(handles.begin(),handles.end(),[](const auto& h){return !h;})) return 3;
    for(int phase=0;phase<2;++phase) {
        std::cout<<(phase?"sync":"idle")<<std::endl;
        auto until=Clock::now()+(phase?14s:6s);
        while(Clock::now()<until) {
            if(stopping || !std::cout) return 5;
            for(int i=0;i<4;++i) for(int burst=0;burst<16;++burst) {
                unsigned char buf[512];
                int n=SDL_hid_read_timeout(handles[i].get(),buf,sizeof(buf),0);
                if(n<0) return 4;
                if(!n) break;
                stats[i].add(phase,buf,n);
            }
            std::this_thread::sleep_for(2ms);
        }
    }
    for(int i=0;i<4;++i) {
        auto& x=stats[i];
        std::cout<<"result "<<i+1<<" "<<x.count[0]<<" "<<x.count[1]<<" "<<x.changed<<std::endl;
    }
    return 0;
}
int guitars() {
    if(SDL_hid_init()!=0) return 1;
    Router router;
    std::array<SDL_hid_device*,8> handles{};
    std::array<std::string,8> paths{};
    auto scan=Clock::now();
    while(!stopping && std::cout) {
        auto now=Clock::now();
        if(now>=scan) {
            scan=now+1s;
            auto list=SDL_hid_enumerate(0x12ba,0x074b);
            for(auto d=list;d;d=d->next) {
                if(!supported(d)|| !d->path || !*d->path ||
                   std::find(paths.begin(),paths.end(),d->path)!=paths.end()) continue;
                auto it=std::find(handles.begin(),handles.end(),nullptr);
                if(it==handles.end()) break;
                auto h=SDL_hid_open_path(d->path);
                if(!h) continue;
                if(!supported(SDL_hid_get_device_info(h))) {SDL_hid_close(h);continue;}
                paths[it-handles.begin()]=d->path;
                *it=h;
            }
            SDL_hid_free_enumeration(list);
        }
        for(unsigned i=0;i<8;++i) if(auto h=handles[i]) {
            for(int burst=0;burst<16;++burst) {
                unsigned char data[256];
                int n=SDL_hid_read_timeout(h,data,sizeof data,0);
                if(n<0) {
                    router.release(i);
                    SDL_hid_close(h);
                    handles[i]=nullptr;
                    paths[i].clear();
                    break;
                }
                if(!n) break;
                router.guitar(i,data,n,Clock::now());
            }
        }
        router.expire(Clock::now());
        std::this_thread::sleep_for(2ms);
    }
    router.close();
    for(auto h:handles) if(h) SDL_hid_close(h);
    SDL_hid_exit();
    return 0;
}

int replay() {
    Router r;
    char line[160];
    long long last=0,t;
    int slot;
    while(std::cin.getline(line,sizeof line)) {
        std::istringstream in(line);
        std::string hex,extra;
        if(!(in>>t>>slot>>hex) || in>>extra || slot<1 || slot>8 || t<last || t>604800000) {
            r.close();return 2;
        }
        last=t;
        auto now=Clock::time_point{}+std::chrono::milliseconds(t);
        r.expire(now);
        if(hex=="-") {r.release(slot-1);continue;}
        if(hex.size()!=54 && hex.size()!=56) {r.close();return 2;}
        unsigned char bytes[28]{};
        for(size_t i=0;i<hex.size();i+=2) {
            auto p=hex.data()+i;
            auto result=std::from_chars(p,p+2,bytes[i/2],16);
            if(result.ec!=std::errc{} || result.ptr!=p+2) {r.close();return 2;}
        }
        if(!r.guitar(slot-1,bytes,hex.size()/2,now)) {r.close();return 2;}
    }
    r.close();return std::cin.eof()?0:2;
}
int stress() {
    Router r;
    unsigned char b[27]{};
    auto start=Clock::now(), deadline=start+std::chrono::minutes(3);
    unsigned long long count=0;
    while(!stopping && std::cout && Clock::now()<deadline) {
        auto now=Clock::now();
        unsigned i=count%8;
        b[0]=(count/8)%64;
        b[4]=(count%3==0 ? 0 : count%3==1 ? 128 : 255);
        b[19]=count%256;
        b[6]=255-b[19];
        if(!r.guitar(i,b,27,now) || !r.slots[i].online) return 1;
        if(++count%1024==0) {
            r.release(i);
            std::this_thread::sleep_for(20ms);
        }
    }
    r.close();
    std::cerr<<count<<" synthetic reports processed\n";
    return stopping || !std::cout ? 1:0;
}
int check() {
    Router r;
    for(int i=0;i<8;++i) if(r.claim(i+1)!=i) return 1;
    if(r.claim(9)!=-1 || r.claim(1)!=-1) return 1;
    r.release(4);
    if(r.claim(9)!=4 || r.find(6)!=5) return 1;
    SDL_hid_device_info d{};
    d.vendor_id=0x28de;d.product_id=0x1142;
    if(supported(&d) || valve(&d)) return 1;
    d.usage_page=0xff00;
    if(valve(&d)) return 1;
    d.interface_number=4;
    if(!valve(&d)) return 1;
    d.usage_page=1;
    if(valve(&d)) return 1;
    Observation activity;
    unsigned char idle[]={1,0},tick[]={1,1},change[]={2,1};
    activity.add(0,idle,2);activity.add(0,tick,2);
    activity.add(1,tick,2);activity.add(1,change,2);
    if(activity.changed!=1 || activity.count[1]!=2) return 1;
    d={};
    d.vendor_id=0x12ba;d.product_id=0x074b;
    if(!supported(&d)) return 1;
    unsigned char bytes[28]{};
    auto t=Clock::now();
    for(int i=0;i<8;++i) {
        bytes[1]=1<<i%6;
        if(!r.guitar(i,bytes,28,t)) return 1;
    }
    r.guitar(2,bytes,28,t+499ms);
    r.expire(t+500ms);
    for(int i=0;i<8;++i) if(r.slots[i].online!=(i==2)) return 1;
    r.close();return 0;
}
}
int main(int argc,char** argv) {
    std::signal(SIGINT,stop);
    std::signal(SIGTERM,stop);
    std::string mode=argc==2 ? argv[1] : "";
    if(mode=="--valve-observe") return observe();
    if(mode=="--stress") return stress();
    if(mode=="--self-test") return check();
    if(mode=="--replay") return replay();
    if(mode=="--gamepads") return pads();
    if(mode=="--ghlive-usb") return guitars();
    std::cerr<<"ucl_inputs --self-test | --stress | --replay | --gamepads | --ghlive-usb\n";
    return 2;
}
