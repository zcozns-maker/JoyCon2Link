// SPDX-License-Identifier: MIT
// UCL contributors. SDL3 and ViGEmClient, see core/CREDITS.md.
// Explicit, per-session foreground worker. No elevated service installation.
#define NOMINMAX
#include <windows.h>
#include <ucl/game_output.hpp>
#include "dedicated.hpp"
#include "classic_session.hpp"
#include "usb_join.hpp"
#include "native_feedback.hpp"
#include <fcntl.h>
#include <io.h>
#include <ucl/sdl3.hpp>
#include <SDL3/SDL.h>
#include <filesystem>
#include <iostream>
#include <memory>
#include <string>
#include <chrono>
#include <thread>
#include <mutex>
#include <charconv>
#ifdef UCL_SERVICE_BLE
void native_ble_feed(std::stop_token,uint64_t,void*,void(*)(void*,const ucl::Report*),int,const ucl::MotorState*);
void native_ble_shutdown();
int native_sync(int,HANDLE,volatile LONG*);
bool native_recall(bool,uint64_t*);
#endif

namespace {
using namespace ucl::output;
using namespace std::chrono_literals;
using Ptr=void*;
using Code=unsigned;
constexpr Code success=0x20000000;
using Handle=std::unique_ptr<void,decltype(&CloseHandle)>;
int profile=0;
Frames mapped(ucl::Report r) {
    if(profile==1) r.buttons=(r.buttons&~15u)|((r.buttons&5)<<1)|((r.buttons&10)>>1);
    if(profile==2 && r.mapped) {
        for(auto stick:{&r.mapped->left,&r.mapped->right}) if(*stick)
            for(float& x:**stick) x=std::copysign((std::max)(0.f,(std::abs(x)-0.15f)/0.85f),x);
    }
    return convert(r);
}
struct Color {unsigned char r,g,b;};
using Byte8=unsigned char;
template<class Light> void CALLBACK rumble(Ptr,Ptr,Byte8 lo,Byte8 hi,Light,Ptr data) {
    if(data) static_cast<ucl::MotorState*>(data)->set(lo,hi);
}
struct Bus {
    ucl::MotorState motors[4];
    bool subscribed[4]{};
    using Notify=Code(*)(Ptr,Ptr,FARPROC,Ptr);
    Notify subscribe{};
    void (*unsubscribe)(Ptr){};
    HMODULE lib{};
    Ptr client{};
    Ptr targets[4]{};
    bool connected=false,sony=false;
    Ptr (*alloc)(){};
    void (*release)(Ptr){},(*disconnect)(Ptr){},(*destroy)(Ptr){};
    Code (*add)(Ptr,Ptr){},(*remove)(Ptr,Ptr){};
    Code (*xbox)(Ptr,Ptr,Xbox){};
    Code (*ds4)(Ptr,Ptr,Sony){};
    template<class T> T resolve(const char* name) {
        auto fn=GetProcAddress(lib,name);
        if(!fn) throw 11;
        return reinterpret_cast<T>(fn);
    }
    void open(bool ds) {
        sony=ds;
        wchar_t exe[32768]{};
        auto n=GetModuleFileNameW(nullptr,exe,32768);
        if(!n || n>=32768) throw 10;
        auto dir=std::filesystem::path(exe).parent_path();
        auto path=dir/L"_internal"/L"vgamepad"/L"win"/L"vigem"/L"client"/L"x64"/L"ViGEmClient.dll";
        lib=LoadLibraryExW(path.c_str(),nullptr,LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_SYSTEM32);
        if(!lib) throw 10;
        auto create=resolve<Ptr(*)()>("vigem_alloc");
        auto connect=resolve<Code(*)(Ptr)>("vigem_connect");
        release=resolve<decltype(release)>("vigem_free");
        disconnect=resolve<decltype(disconnect)>("vigem_disconnect");
        alloc=resolve<decltype(alloc)>(sony?"vigem_target_ds4_alloc":"vigem_target_x360_alloc");
        destroy=resolve<decltype(destroy)>("vigem_target_free");
        add=resolve<decltype(add)>("vigem_target_add");
        remove=resolve<decltype(remove)>("vigem_target_remove");
        xbox=resolve<decltype(xbox)>("vigem_target_x360_update");
        ds4=resolve<decltype(ds4)>("vigem_target_ds4_update");
        subscribe=reinterpret_cast<Notify>(GetProcAddress(lib,sony?"vigem_target_ds4_register_notification":"vigem_target_x360_register_notification"));
        unsubscribe=reinterpret_cast<decltype(unsubscribe)>(GetProcAddress(lib,sony?"vigem_target_ds4_unregister_notification":"vigem_target_x360_unregister_notification"));
        client=create();
        if(!client || connect(client)!=success) throw 12;
        connected=true;
    }
    bool publish(int i,const Frames& frame) {
        auto& target=targets[i];
        if(!target) {
            auto t=alloc();
            if(!t) return false;
            if(add(client,t)!=success) {destroy(t);return false;}
            target=t;
            if(subscribe && unsubscribe) {
                auto fn=sony?reinterpret_cast<FARPROC>(&rumble<Color>):reinterpret_cast<FARPROC>(&rumble<Byte8>);
                subscribed[i]=subscribe(client,t,fn,&motors[i])==success;
            }
        }
        return (sony?ds4(client,target,frame.d):xbox(client,target,frame.x))==success;
    }
    void drop(int i) {
        if(auto t=targets[i]) {
            publish(i,{});
            if(subscribed[i]) unsubscribe(t);
            subscribed[i]=false;
            motors[i].value=0;
            remove(client,t);
            destroy(t);
            targets[i]=nullptr;
        }
    }
    ~Bus(){
        for(int i=0;i<4;++i) drop(i);
        if(connected) disconnect(client);
        if(client) release(client);
        if(lib) FreeLibrary(lib);
    }
};
struct Channel {
    Handle stop{nullptr,CloseHandle},map{nullptr,CloseHandle};
    volatile LONG* state=nullptr;
    Channel(bool owner,bool demo) {
        auto event=demo?L"Local\\UCL.Core53.Test.Stop":L"Local\\UCL.Core53.Stop";
        auto info=demo?L"Local\\UCL.Core53.Test.State":L"Local\\UCL.Core53.State";
        if(owner) {
            stop.reset(CreateEventW(nullptr,TRUE,FALSE,event));
            if(!stop || GetLastError()==ERROR_ALREADY_EXISTS) throw 4;
            map.reset(CreateFileMappingW(INVALID_HANDLE_VALUE,nullptr,PAGE_READWRITE,0,4,info));
            if(!map || GetLastError()==ERROR_ALREADY_EXISTS) throw 4;
        } else {
            stop.reset(OpenEventW(EVENT_MODIFY_STATE,FALSE,event));
            map.reset(OpenFileMappingW(FILE_MAP_READ,FALSE,info));
            if(!map || !stop) throw 3;
        }
        state=static_cast<volatile LONG*>(MapViewOfFile(map.get(),owner?FILE_MAP_WRITE:FILE_MAP_READ,0,0,4));
        if(!state) throw 4;
    }
    ~Channel(){if(state) UnmapViewOfFile(const_cast<LONG*>(state));}
    void report(int mode,int mask) {InterlockedExchange(state,(mode<<8)|mask);}
};
using Pad=std::unique_ptr<SDL_Gamepad,decltype(&SDL_CloseGamepad)>;
struct Source {
    Pad pad{nullptr,SDL_CloseGamepad};
    SDL_JoystickID id{};
    unsigned last=0;
};
bool eligible(unsigned vendor,unsigned product,bool sony) {
    // Reject our output family even when the provider supplies no path marker.
    if(!vendor || !product || (!sony && vendor==0x045e && product==0x028e)) return false;
    if(sony && vendor==0x054c) return false;
    return vendor==0x057e || vendor==0x054c || vendor==0x0e6f || vendor==0x045e;
}
struct Hand {
    std::mutex lock;
    std::optional<ucl::Report> value;
    std::chrono::steady_clock::time_point time;
    static void publish(void* context,const ucl::Report* input) {
        auto& hand=*static_cast<Hand*>(context);
        std::lock_guard guard(hand.lock);
        hand.time=std::chrono::steady_clock::now();
        hand.value=input?std::optional<ucl::Report>(*input):std::nullopt;
    }
    bool merge(ucl::Report& out,bool left,bool right) {
        std::lock_guard guard(lock);
        if(!value || std::chrono::steady_clock::now()-time>=500ms) return false;
        auto axis=[](ucl::Stick stick) {
            return ucl::MappedAxes::Pair{(stick.x-2048)/2048.f,(stick.y-2048)/2048.f};
        };
        out.buttons|=value->buttons;
        if(!out.mapped) out.mapped.emplace();
        if(left && value->left) out.mapped->left=axis(*value->left);
        if(right && value->right) out.mapped->right=axis(*value->right);
        return true;
    }
};
#ifdef UCL_SERVICE_BLE
int play_ble(Bus& bus,Channel& channel,bool sony,bool pair,uint64_t* ids);
int ble_session(Bus& bus,Channel& channel,bool sony) {
    if(GetFileType(GetStdHandle(STD_INPUT_HANDLE))!=FILE_TYPE_PIPE) return 16;
    char line[40]{};
    if(!std::cin.getline(line,sizeof line)) return 16;
    std::string_view text(line);
    if(text.size()!=13 && text.size()!=25) return 16;
    const bool pair=text[0]=='J';
    if(pair!=(text.size()==25) || (!pair && text[0]!='P')) return 16;
    uint64_t ids[2]{};
    for(int i=0;i<(pair?2:1);++i) {
        auto first=text.data()+1+12*i;
        auto r=std::from_chars(first,first+12,ids[i],16);
        if(r.ec!=std::errc() || r.ptr!=first+12 || !ids[i] || (i && ids[0]==ids[1])) return 16;
    }
    return play_ble(bus,channel,sony,pair,ids);
}
int play_ble(Bus& bus,Channel& channel,bool sony,bool pair,uint64_t* ids) {
    bus.open(sony);
    Hand a,b;
    std::jthread first(native_ble_feed,ids[0],&a,Hand::publish,pair?0:2,&bus.motors[0]);
    std::jthread second;
    if(pair) second=std::jthread(native_ble_feed,ids[1],&b,Hand::publish,1,&bus.motors[0]);
    struct Cancel {~Cancel(){native_ble_shutdown();}} cancel;
    auto start=std::chrono::steady_clock::now();
    while(true) {
        auto result=WaitForSingleObject(channel.stop.get(),2);
        if(result!=WAIT_TIMEOUT) return result==WAIT_OBJECT_0?0:4;
        ucl::Report merged;
        bool online=a.merge(merged,true,!pair);
        if(pair) online=b.merge(merged,false,true) && online;
        if(online) {
            if(!bus.publish(0,mapped(merged))) return 14;
            start=std::chrono::steady_clock::now();
        } else {
            bus.drop(0);
            if(std::chrono::steady_clock::now()-start>60s) return 17;
        }
        channel.report(sony?5:4,online?1:0);
    }
}
#endif
int dedicated_session(Bus& bus,Channel& channel,bool sony,bool classic) {
    using namespace ucl::dedicated;
    if(GetFileType(GetStdHandle(STD_INPUT_HANDLE))!=FILE_TYPE_PIPE) return 16;
    if(classic) _setmode(_fileno(stdin),_O_BINARY);
    char line[32]{};
    if(!std::cin.getline(line,sizeof line)) return 16;
    std::string_view text(line);
    if(text.size()!=(classic?1u:26u) || (text[0]!='U' && text[0]!='R')) return 16;
    if(!classic && text[1]!='0' && text[1]!='1') return 16;
    ucl::classic::Saved saved;
    if(classic) saved.read_pipe();
    auto host=classic?saved.host:wire(text.substr(2,12));
    auto peer=classic?saved.peer:wire(text.substr(14));
    if(host.size()!=6 || peer.size()!=6 || host==peer ||
       host==Packet(6,0) || peer==Packet(6,0)) return 16;
    bool ub=text[0]=='U';
    Handle lease(CreateEventW(nullptr,TRUE,FALSE,ub?L"Local\\UCL.Radio.2357.0604":L"Local\\UCL.Radio.0bda.8771"),CloseHandle);
    if(!lease || GetLastError()==ERROR_ALREADY_EXISTS) return 2;
    wchar_t name[32768]{};
    auto size=GetModuleFileNameW(nullptr,name,32768);
    if(!size || size>=32768) return 24;
    auto dir=std::filesystem::path(name).parent_path()/L"_internal"/L"firmware";
    bus.open(sony);
    channel.report((classic?8:6)+int(sony),0);
    Radio radio;
    radio.stop=channel.stop.get();
    try {
        radio.usb.open(ub?0x2357:0x0bda,ub?0x0604:0x8771);
    } catch(...) {return 21;}
    radio.init(host,dir,classic);
    // Retry a confirmed link loss only. Do not retry auth failures or re-load firmware.
    auto stream=[&]() -> int {
        if(classic) {
            ucl::classic::Classic link{radio};
            link.establish(saved);
            link.start();
            auto last=Clock::now();
            Hand pad;
            bool live=false;
            while(WaitForSingleObject(radio.stop,0)==WAIT_TIMEOUT) {
                if(auto sample=link.poll()) {
                    Hand::publish(&pad,&*sample);
                    ucl::Report merged;
                    if(!pad.merge(merged,true,true) || !bus.publish(0,mapped(merged))) return 14;
                    channel.report(sony?9:8,1);
                    live=true;
                    last=Clock::now();
                }
                if(live && Clock::now()-last>500ms) {
                    bus.drop(0);
                    channel.report(sony?9:8,0);
                    live=false;
                }
                if(Clock::now()-last>5s) return 22;
            }
            return 0;
        }
        radio.connect(peer,B(text[1]-'0'));
        auto gatt=setup(radio);
        radio.send(activate(gatt,false));
        if(WaitForSingleObject(radio.stop,500)!=WAIT_TIMEOUT) return 0;
        radio.send(activate(gatt,true));
        auto last=Clock::now(),check=last;
        Hand pro;
        bool live=false;
        while(WaitForSingleObject(radio.stop,0)==WAIT_TIMEOUT) {
            auto now=Clock::now();
            if(now-check>=100ms) {radio.read(true);check=now;}
            auto p=radio.poll();
            if(p.size()>=19 && p[0]==0x1b && word(p,1)==gatt.input) {
                auto report=ucl::decode_common(p.data()+3,p.size()-3);
                if(!report) continue;
                Hand::publish(&pro,&*report);
                ucl::Report merged;
                if(!pro.merge(merged,true,true) || !bus.publish(0,mapped(merged))) return 14;
                channel.report(sony?7:6,1);
                live=true;
                last=now;
            }
            if(live && now-last>500ms) {
                bus.drop(0);
                channel.report(sony?7:6,0);
                live=false;
            }
            if(now-last>5s) return 22;
        }
        return 0;
    };
    for(unsigned attempt=0;;++attempt) {
        try {return stream();}
        catch(int code) {
            bus.drop(0);
            channel.report((classic?8:6)+int(sony),0);
            if(code!=22 || radio.handle!=0xffff || attempt>=2) throw;
            if(WaitForSingleObject(radio.stop,1000u<<attempt)!=WAIT_TIMEOUT) return 0;
        }
    }
}
struct DedicatedInput {
    using Role=ucl::join::Role;
    Handle lease{nullptr,CloseHandle};
    ucl::dedicated::Radio radio;
    ucl::dedicated::Packet host;
    uint64_t peer=0;
    unsigned kind=0;
    void open(bool ub,Channel& channel,Role role,bool pairing) {
        using namespace ucl::dedicated;
        lease.reset(CreateEventW(nullptr,TRUE,FALSE,ub?L"Local\\UCL.Radio.2357.0604":L"Local\\UCL.Radio.0bda.8771"));
        if(!lease || GetLastError()==ERROR_ALREADY_EXISTS) throw 2;
        radio.stop=channel.stop.get();
        try {radio.usb.open(ub?0x2357:0x0bda,ub?0x0604:0x8771);}
        catch(...) {throw 21;}
        host=radio.command(0x1009);
        if(host.size()!=6 || !valid(number(host.data()))) throw 24;
        if(!pairing) {
            peer=load(role,number(host.data()),store(ub),&kind);
            if(!peer) throw 36;
        }
        wchar_t path[32768]{};
        auto n=GetModuleFileNameW(nullptr,path,32768);
        if(!n || n>=32768) throw 24;
        radio.init(host,std::filesystem::path(path).parent_path()/L"_internal"/L"firmware");
    }
    void run(std::stop_token token,Hand& hand,std::atomic<int>& error) {
        using namespace ucl::dedicated;
        for(int attempt=0;!token.stop_requested();++attempt) try {
            radio.connect(bytes_of(peer),B(kind));
            auto g=setup(radio);
            radio.send(activate(g,false));
            if(WaitForSingleObject(radio.stop,500)!=WAIT_TIMEOUT) break;
            radio.send(activate(g,true));
            auto last=Clock::now(),check=last;
            bool led=false;
            while(!token.stop_requested()) {
                if(Clock::now()-check>=100ms) {radio.read(true);check=Clock::now();}
                auto p=radio.poll();
                if(p.size()>=19 && p[0]==0x1b && word(p,1)==g.input) {
                    if(auto sample=ucl::decode_common(p.data()+3,p.size()-3)) {
                        Hand::publish(&hand,&*sample);
                        last=Clock::now();
                        if(!led) {
                            ucl::Feedback f(false);
                            f.accept("L 1",last);
                            auto frame=f.next(last);
                            if(frame) {
                                Packet value{0x52,B(g.command),B(g.command>>8)};
                                value.insert(value.end(),frame->bytes.begin(),frame->bytes.end());
                                radio.send(value);
                            }
                            led=true;
                        }
                    }
                }
                if(Clock::now()-last>5s) throw 22;
            }
            break;
        } catch(int code) {
            Hand::publish(&hand,nullptr);
            if(code==30) break;
            if(code!=22 || radio.handle!=0xffff || attempt>=2) {error.store(code);break;}
            if(WaitForSingleObject(radio.stop,1000u<<attempt)!=WAIT_TIMEOUT) break;
        } catch(...) {error.store(15);break;}
        Hand::publish(&hand,nullptr);
    }
};
int dedicated_saved(Bus& bus,Channel& channel,bool sony,int action) {
    using namespace ucl::dedicated;
    bool ub=action<23;
    if(action==30 || action==31) return forget(store(action==30))?0:35;
    DedicatedInput a,b;
    if(action<26) {
        channel.report(10,0);
        auto role=Role((action-20)%3);
        a.open(ub,channel,role,true);
        return pair_usb(a.radio,ub,role,number(a.host.data()),channel.state);
    }
    bool pair=action<28;
    ub=action==26 || action==28;
    channel.report(sony?7:6,0);
    a.open(ub,channel,pair?Role::Left:Role::Pro,false);
    if(pair) {
        b.open(!ub,channel,Role::Right,false);
        if(a.host==b.host || a.peer==b.peer) return 36;
    }
    bus.open(sony);
    Hand l,r;
    std::atomic<int> error{0};
    std::jthread left([&](std::stop_token t){a.run(t,l,error);});
    std::jthread right;
    if(pair) right=std::jthread([&](std::stop_token t){b.run(t,r,error);});
    struct End {HANDLE stop; ~End(){SetEvent(stop);}} end{channel.stop.get()};
    while(WaitForSingleObject(channel.stop.get(),2)==WAIT_TIMEOUT) {
        if(auto code=error.load()) return code;
        ucl::Report report;
        bool ready=l.merge(report,true,!pair);
        if(pair) ready=r.merge(report,false,true) && ready;
        if(!ready) bus.drop(0);
        else if(!bus.publish(0,mapped(report))) return 14;
        channel.report(sony?7:6,ready?1:0);
    }
    return 0;
}
int service(bool sony,bool demo,bool ble=false,bool dedicated=false,bool classic=false,int action=0) {
    Handle guard(nullptr,CloseHandle);
    if(!demo) {
        guard.reset(CreateMutexW(nullptr,FALSE,L"Local\\JoyCon2Link.Radio"));
        if(!guard || GetLastError()==ERROR_ALREADY_EXISTS) return 2;
    }
    Channel channel(true,demo);
    if(demo) {
        channel.report(3,5);
        return WaitForSingleObject(channel.stop.get(),30000)==WAIT_FAILED?4:0;
    }
    Bus bus;
#ifdef UCL_SERVICE_BLE
    if(action>=20) return dedicated_saved(bus,channel,sony,action);
    if(action==6) return ucl::join::forget()?0:35;
    if(action>=1 && action<=3) {
        channel.report(10,0);
        return native_sync(action,channel.stop.get(),channel.state);
    }
    if(action==4 || action==5) {
        uint64_t ids[2]{};
        if(!native_recall(action==4,ids)) return 36;
        return play_ble(bus,channel,sony,action==4,ids);
    }
#endif
    if(dedicated) return dedicated_session(bus,channel,sony,classic);
#ifdef UCL_SERVICE_BLE
    if(ble) return ble_session(bus,channel,sony);
#endif
    bus.open(sony);
    SDL_SetHint(SDL_HINT_JOYSTICK_ALLOW_BACKGROUND_EVENTS,"1");
    if(!SDL_Init(SDL_INIT_GAMEPAD)) return 13;
    struct Cleanup { ~Cleanup(){SDL_Quit();} } cleanup;
    Source slots[4];
    auto scan=std::chrono::steady_clock::now();
    for(;;) {
        auto result=WaitForSingleObject(channel.stop.get(),2);
        if(result!=WAIT_TIMEOUT) return result==WAIT_OBJECT_0?0:4;
        SDL_Event e;
        while(SDL_PollEvent(&e)) if(e.type==SDL_EVENT_QUIT) return 0;
        SDL_UpdateGamepads();
        auto now=std::chrono::steady_clock::now();
        if(now>=scan) {
            scan=now+1s;
            int n=0;
            auto ids=SDL_GetGamepads(&n);
            for(int i=0;ids && i<n;++i) {
                auto id=ids[i];
                if(!eligible(SDL_GetGamepadVendorForID(id),SDL_GetGamepadProductForID(id),sony)) continue;
                if(std::any_of(std::begin(slots),std::end(slots),[&](auto& s){return s.id==id;})) continue;
                for(auto& s:slots) if(!s.pad) {
                    s.pad.reset(SDL_OpenGamepad(id));
                    if(s.pad) {
                        s.id=id;
                        s.last=0;
                    }
                    break;
                }
            }
            SDL_free(ids);
        }
        int mask=0;
        for(int i=0;i<4;++i) if(auto& s=slots[i];s.pad) {
            auto report=ucl::sdl3::read(s.pad.get(),ucl::sdl3::Purpose::VirtualOutput);
            if(!report || !report->mapped) {
                bus.drop(i);
                s.pad.reset();
                s.id=0;
            } else {
                if(!bus.publish(i,mapped(*report))) return 14;
                if(!s.last) {
                    SDL_SetGamepadPlayerIndex(s.pad.get(),i);
                    constexpr Byte8 colors[][3]={{68,148,255},{255,91,104},{76,214,151},{205,132,255}};
                    SDL_SetGamepadLED(s.pad.get(),colors[i][0],colors[i][1],colors[i][2]);
                    s.last=65536;
                }
                auto v=bus.motors[i].read();
                if((s.last&65535)!=v) {
                    SDL_RumbleGamepad(s.pad.get(),Uint16((v>>8)*257),Uint16((v&255)*257),v?300:0);
                    s.last=65536|v;
                }
                mask|=1<<i;
            }
        }
        channel.report(sony?2:1,mask);
    }
}
int check() {
    if(!ucl::join::self_test() || !ucl::dedicated::scan_test()) return 8;
    ucl::MotorState motor;
    rumble<Byte8>(nullptr,nullptr,123,45,0,&motor);
    if(motor.read()!=123*256+45) return 9;
    motor.value=static_cast<unsigned long long>(motor.now()-301)<<16 | 65535;
    if(motor.read()) return 10;
    ucl::Report test;
    test.buttons=4;
    test.mapped.emplace();
    test.mapped->left=ucl::MappedAxes::Pair{0.1f,-1.f};
    profile=1;if(mapped(test).x.buttons!=8192) return 11;
    profile=2;if(mapped(test).x.lx || mapped(test).x.ly!=-32768) return 12;
    profile=0;
    if(eligible(0x045e,0x028e,false) || eligible(0x054c,0x05c4,true) || !eligible(0x054c,0x05c4,false) ||
       !eligible(0x057e,0x2009,false)) return 1;
    Hand a,b;
    ucl::Report left,right,combined;
    left.left=ucl::Stick{0,2048};
    left.buttons=0x400000;
    right.right=ucl::Stick{2048,4095};
    right.buttons=4;
    Hand::publish(&a,&left);Hand::publish(&b,&right);
    if(!a.merge(combined,true,false) || !b.merge(combined,false,true)) return 5;
    auto joined=convert(combined);
    if(joined.x.lx!=-32768 || joined.x.ry<32000 || joined.x.buttons!=0x1100) return 6;
    Hand::publish(&b,nullptr);
    if(b.merge(combined,false,true)) return 7;
    for(unsigned i=0;i<65536;++i) {
        ucl::Report r;
        r.buttons=i;
        auto f=convert(r);
        if(bool(f.x.buttons&4096)!=bool(i&4) || bool(f.d.buttons&64)!=bool(i&8)) return 2;
    }
    ucl::Report r;
    r.mapped=ucl::MappedAxes{};
    r.mapped->left=ucl::MappedAxes::Pair{-1.f,1.f};
    r.mapped->zr=1.f;
    auto f=convert(r);
    return f.x.lx==-32768 && f.x.ly==32767 && f.d.ly==0 && f.x.rt==255 && f.d.rt==255?0:3;
}
}
int main(int argc,char** argv) try {
    if(argc==3 && (std::string_view(argv[2])=="--swap" || std::string_view(argv[2])=="--deadzone"))
        profile=std::string_view(argv[2])=="--swap"?1:2;
    std::string arg=argc==2 || profile?argv[1]:"";
    if(arg=="--self-test") return check();
    if(arg=="--classic-xbox" || arg=="--classic-ds4") return service(arg=="--classic-ds4",false,false,true,true);
    if(arg=="--usb-xbox" || arg=="--usb-ds4") return service(arg=="--usb-ds4",false,false,true);
#ifdef UCL_SERVICE_BLE
    const std::string_view radios[]={"--u-left","--u-right","--u-pro","--r-left","--r-right","--r-pro",
        "--ur-pair","--ru-pair","--u-saved","--r-saved","--u-forget","--r-forget"};
    for(int k=0;k<12;++k) {
        bool ds=k>=6 && k<=9 && arg==std::string(radios[k])+"-ds4";
        if(ds || arg==radios[k]) return service(ds,false,false,false,false,20+k);
    }
    const std::string_view operations[]={"--sync-left","--sync-right","--sync-pro","--saved-joycons","--saved-pro","--forget-native"};
    for(int i=0;i<6;++i) if(arg==operations[i]) return service(false,false,false,false,false,i+1);
    if(arg=="--saved-joycons-ds4" || arg=="--saved-pro-ds4")
        return service(true,false,false,false,false,arg=="--saved-joycons-ds4"?4:5);
    if(arg=="--ble-xbox" || arg=="--ble-ds4") return service(arg=="--ble-ds4",false,true);
#endif
    if(arg=="--xbox" || arg=="--ds4" || arg=="--demo") return service(arg=="--ds4",arg=="--demo");
    if(arg=="--status" || arg=="--stop" || arg=="--demo-status" || arg=="--demo-stop") {
        Channel channel(false,arg.starts_with("--demo-"));
        if(arg.ends_with("stop")) return SetEvent(channel.stop.get())?0:4;
        LONG value=*channel.state;
        std::cout<<(value>>8)<<" "<<(value&15)<<"\n";
        return 0;
    }
    return 1;
} catch(int code) {return code==30?0:code;} catch(...) {return 15;}
