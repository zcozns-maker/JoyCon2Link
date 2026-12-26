// SPDX-License-Identifier: MIT
// UCL contributors. Shared Windows libusb adapter. See core/CREDITS.md.
#pragma once
#include <windows.h>
#include <vector>
#include <filesystem>
#include <stdexcept>
namespace ucl::adapter {
using B=unsigned char;
using Packet=std::vector<B>;
using Ptr=void*;
struct Pipes { B events{},rx{},tx{}; };
inline bool endpoints(const Packet& cfg,Pipes& pipes) {
    if(cfg.size()<9 || cfg[0]!=9 || cfg[1]!=2 ||
       size_t(cfg[2]+256*cfg[3])!=cfg.size()) return false;
    Pipes out;
    bool active=false,found=false;
    for(size_t i=9;i<cfg.size();) {
        if(cfg.size()-i<2 || cfg[i]<2 || cfg[i]>cfg.size()-i) return false;
        if(cfg[i+1]==4) {
            if(cfg[i]<9) return false;
            active=cfg[i+2]==0 && cfg[i+3]==0;
            if(active) {
                if(found || cfg[i+4]!=3 || cfg[i+5]!=0xe0 || cfg[i+6]!=1 || cfg[i+7]!=1) return false;
                found=true;
            }
        } else if(active && cfg[i+1]==5) {
            if(cfg[i]<7) return false;
            B address=cfg[i+2],type=cfg[i+3]&3;
            if(!(address&15) || (address&0x70)) return false;
            auto slot=type==2?(address&128?&out.rx:&out.tx):
                      type==3 && (address&128)?&out.events:nullptr;
            if(!slot || *slot) return false;
            *slot=address;
        }
        i+=cfg[i];
    }
    if(!out.events || !out.rx || !out.tx || out.rx==out.events) return false;
    pipes=out;
    return true;
}
inline bool valid(const Packet& p,bool inbound) {
    if(p.empty() || p.size()>4096) return false;
    if(p[0]==2) return p.size()>=5 && p.size()==size_t(5+p[3]+256*p[4]);
    if(inbound) return p[0]==4 && p.size()>=3 && p.size()==size_t(3+p[2]);
    return p[0]==1 && p.size()>=4 && p.size()==size_t(4+p[3]);
}
struct Usb {
    HMODULE dll{};
    Ptr ctx{},handle{};
    Ptr* list{};
    bool claimed=false;
    Pipes ep;
    template<class F> F fn(const char* name) {
        auto p=GetProcAddress(dll,name);
        if(!p) throw std::runtime_error("missing USB function");
        return reinterpret_cast<F>(p);
    }
    using Transfer=int(*)(Ptr,B,B*,int,int*,unsigned);
    using Control=int(*)(Ptr,B,B,unsigned short,unsigned short,B*,unsigned short,unsigned);
    Transfer bulk{},interrupt{};
    Control control{};
    void open(unsigned vid,unsigned pid) {
        static_assert(sizeof(void*)==8);
        wchar_t path[32768]{};
        auto n=GetModuleFileNameW(nullptr,path,32768);
        if(!n || n==32768) throw 1;
        auto dir=std::filesystem::path(path).parent_path();
        for(auto file:{dir/L"_internal"/L"libusb-1.0.dll",dir/L"libusb-1.0.dll"}) {
            dll=LoadLibraryExW(file.c_str(),nullptr,LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR|LOAD_LIBRARY_SEARCH_SYSTEM32);
            if(dll) break;
        }
        if(!dll) throw 1;
        bulk=fn<Transfer>("libusb_bulk_transfer");
        interrupt=fn<Transfer>("libusb_interrupt_transfer");
        control=fn<Control>("libusb_control_transfer");
        if(fn<int(*)(Ptr*)>("libusb_init")(&ctx)) throw 2;
        auto count=fn<intptr_t(*)(Ptr,Ptr**)>("libusb_get_device_list")(ctx,&list);
        Ptr match=nullptr;
        for(intptr_t i=0;i<count;++i) {
            alignas(8) B d[32]{};
            if(fn<int(*)(Ptr,B*)>("libusb_get_device_descriptor")(list[i],d)) continue;
            if(d[8]+256u*d[9]!=vid || d[10]+256u*d[11]!=pid) continue;
            if(match || d[17]!=1) throw 3;
            match=list[i];
        }
        if(!match || fn<int(*)(Ptr,Ptr*)>("libusb_open")(match,&handle)) throw 4;
        Packet cfg(4096);
        int size=control(handle,128,6,0x200,0,cfg.data(),4096,700);
        if(size<9) throw 5;
        cfg.resize(size);
        int current=0;
        if(!endpoints(cfg,ep) || fn<int(*)(Ptr,int*)>("libusb_get_configuration")(handle,&current)
           || current!=cfg[5] || !current) throw 5;
        if(fn<int(*)(Ptr,int)>("libusb_claim_interface")(handle,0)) throw 6;
        claimed=true;
    }
    ~Usb() {
        try {
            if(claimed) fn<int(*)(Ptr,int)>("libusb_release_interface")(handle,0);
            if(handle) fn<void(*)(Ptr)>("libusb_close")(handle);
            if(list) fn<void(*)(Ptr*,int)>("libusb_free_device_list")(list,1);
            if(ctx) fn<void(*)(Ptr)>("libusb_exit")(ctx);
        } catch(...) {}
        if(dll) FreeLibrary(dll);
    }
    bool send(Packet& p) {
        int size=int(p.size())-1,written=0;
        if(p[0]==1) return control(handle,32,0,0,0,p.data()+1,static_cast<unsigned short>(size),1000)==size;
        return !bulk(handle,ep.tx,p.data()+1,size,&written,1000) && written==size;
    }
};
}
