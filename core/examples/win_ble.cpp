// SPDX-License-Identifier: MIT
// UCL contributors. C++/WinRT transport using the Windows SDK, see CREDITS.md.
// Only live stream and bridge modes open Bluetooth devices.
#include "ble_stream.hpp"
#include "host_sequence.hpp"
#include <ucl/feedback.hpp>
#include "native_feedback.hpp"
#include <winrt/Windows.Foundation.Collections.h>
#include <winrt/Windows.Devices.Bluetooth.Advertisement.h>
#include <winrt/Windows.Devices.Bluetooth.GenericAttributeProfile.h>
#include <winrt/Windows.Storage.Streams.h>
#include <iostream>
#include <sstream>
#include <mutex>
#include <thread>
#include <set>
#include <map>
#include <vector>
#include <csignal>
#include <charconv>
#include <windows.h>
#include <atomic>
#include <deque>

namespace {
using namespace ucl::ble;
using namespace winrt::Windows::Devices::Bluetooth;
using namespace winrt::Windows::Devices::Bluetooth::Advertisement;
using namespace GenericAttributeProfile;
using namespace winrt::Windows::Storage::Streams;
using namespace std::chrono_literals;
using Clock=std::chrono::steady_clock;
std::atomic_bool stopping{false};
void stop(int) {stopping=1;}
std::mutex console;

struct Targets {
    std::mutex lock;
    std::map<Model,std::set<uint64_t>> addresses;
    void add(uint64_t id,const std::vector<uint8_t>& data) {
        auto ad=identify(0x553,data.data(),data.size());
        if(!id || !ad || !ad->sync) return;
        std::lock_guard guard(lock);
        auto& ids=addresses[ad->model];
        if(ids.size()<2) ids.insert(id);
    }
    uint64_t unique(Model model) {
        std::lock_guard guard(lock);
        auto& ids=addresses[model];
        return ids.size()==1?*ids.begin():0;
    }
};

std::vector<uint8_t> bytes(IBuffer const& buffer) {
    if(!buffer || !buffer.Length() || buffer.Length()>512) return {};
    std::vector<uint8_t> data(buffer.Length());
    auto factory=winrt::try_get_activation_factory<DataReader,winrt::Windows::Storage::Streams::IDataReaderStatics>();
    if(!factory) return {};
    auto reader=factory.FromBuffer(buffer);
    if(!reader) return {};
    reader.ReadBytes(data);
    return data;
}

template<class Operation> auto wait(Operation op) {
    if(!op) throw std::runtime_error("Missing Windows BLE operation");
    using winrt::Windows::Foundation::AsyncStatus;
    for(int i=0;i<80 && !stopping;++i) {
        auto status=op.Status();
        if(status==AsyncStatus::Completed) return op.GetResults();
        if(status!=AsyncStatus::Started) throw std::runtime_error("BLE operation failed");
        std::this_thread::sleep_for(50ms);
    }
    op.Cancel();
    throw std::runtime_error("BLE timeout");
}

struct Inbox {
    std::mutex lock;
    std::deque<std::vector<uint8_t>> frames;
    void push(std::vector<uint8_t> frame) {
        std::lock_guard guard(lock);
        if(frames.size()==64) frames.pop_front();
        frames.push_back(std::move(frame));
    }
    auto drain() {
        std::lock_guard guard(lock);
        return std::exchange(frames,{});
    }
};

void write(GattCharacteristic const& tx,bool activate) {
    DataWriter writer;
    writer.WriteBytes(feature(activate));
    if(wait(tx.WriteValueAsync(writer.DetachBuffer(),GattWriteOption::WriteWithoutResponse))
        !=GattCommunicationStatus::Success) throw std::runtime_error("Write failed");
}

struct Link {
    BluetoothLEDevice device{nullptr};
    GattDeviceService service{nullptr};
    GattCharacteristic rx{nullptr},tx{nullptr};
    std::shared_ptr<Inbox> inbox=std::make_shared<Inbox>();
    GattCharacteristic::ValueChanged_revoker subscription;
    GattCharacteristic vib{nullptr};
    winrt::Windows::Foundation::IAsyncOperation<GattCommunicationStatus> pending{nullptr};
    std::optional<ucl::Feedback> controls;
    Clock::time_point sent{};
    bool vibrating=false,writing_motor=false;
    std::string line;
    void warn(bool motor) {
        std::cout<<(motor?"warning rumble\n":"warning led\n")<<std::flush;
    }
    void failed_write() {
        try {if(pending) pending.Cancel();} catch(...) {}
        pending=nullptr;
        controls->failed(writing_motor);
        warn(writing_motor);
        // One best-effort neutral packet. Never wait on the input thread.
        if(writing_motor && vib) try {
            DataWriter writer;
            writer.WriteBytes(controls->stop());
            neutral=vib.WriteValueAsync(writer.DetachBuffer());
        } catch(...) {}
    }
    winrt::Windows::Foundation::IAsyncOperation<GattCommunicationStatus> neutral{nullptr};
    std::optional<ucl::HostSequence> claim;
    winrt::Windows::Foundation::IAsyncOperation<GattCommunicationStatus> host_op{nullptr};
    void cancel_claim() {
        if(host_op) {
            try {host_op.Cancel();} catch(...) {}
            host_op=nullptr;
        }
        claim.reset();
        std::cout<<"claim failed\n"<<std::flush;
    }
    void host_tick() {
        auto now=Clock::now();
        if(claim->expired(now)) return cancel_claim();
        if(host_op) {
            if(host_op.Status()==winrt::Windows::Foundation::AsyncStatus::Started) return;
            if(host_op.GetResults()!=GattCommunicationStatus::Success || !claim->complete(now))
                return cancel_claim();
            host_op=nullptr;
            if(claim->step==4) {
                claim.reset();
                std::cout<<"claim sent\n"<<std::flush;
                return;
            }
        }
        if(claim->request(now)) std::cout<<"claim "<<claim->step<<"\n"<<std::flush;
    }
    void host_line() {
        if(line=="cancel") return cancel_claim();
        auto data=claim->accept(line,Clock::now());
        if(data.empty()) return cancel_claim();
        DataWriter writer;
        writer.WriteBytes(data);
        host_op=tx.WriteValueAsync(writer.DetachBuffer(),GattWriteOption::WriteWithoutResponse);
    }
    void pump() {
        if(!controls) return;
        HANDLE pipe=GetStdHandle(STD_INPUT_HANDLE);
        DWORD available=0,n=0;
        if(!PeekNamedPipe(pipe,nullptr,0,nullptr,&available,nullptr)) {stopping=true;return;}
        if(available) {
            char buf[512];
            if(!ReadFile(pipe,buf,(std::min)(available,DWORD(sizeof buf)),&n,nullptr)) {stopping=true;return;}
            for(DWORD i=0;i<n;++i) {
                if(buf[i]=='\n') {
                    if(claim) {
                        try {host_line();} catch(...) {cancel_claim();}
                    } else if(!controls->accept(line,Clock::now())) {stopping=true;return;}
                    line.clear();
                } else if(line.size()<(claim?52:48)) line+=buf[i];
                else {stopping=true;return;}
            }
        }
        if(claim) {
            try {host_tick();} catch(...) {cancel_claim();}
            return;
        }
        try {dispatch();} catch(...) {failed_write();}
    }
    void dispatch() {
        auto now=Clock::now();
        if(pending) {
            using winrt::Windows::Foundation::AsyncStatus;
            if(pending.Status()==AsyncStatus::Started) {
                if(now-sent<300ms) return;
                failed_write();
                return;
            }
            bool ok=false;
            try {ok=pending.GetResults()==GattCommunicationStatus::Success;} catch(...) {}
            pending=nullptr;
            if(!ok) {
                failed_write();
                return;
            }
        }
        auto frame=controls->next(now);
        if(!frame || (frame->vibration && !vib)) return;
        writing_motor=frame->vibration;
        DataWriter writer;
        writer.WriteBytes(frame->bytes);
        sent=now;
        if(writing_motor) vibrating=true;
        pending=(writing_motor?vib:tx).WriteValueAsync(writer.DetachBuffer(),
            writing_motor?GattWriteOption::WriteWithResponse:GattWriteOption::WriteWithoutResponse);
    }
    void open(uint64_t address,const std::string& model) {
        auto factory=winrt::try_get_activation_factory<BluetoothLEDevice,winrt::Windows::Devices::Bluetooth::IBluetoothLEDeviceStatics>();
        if(!factory) throw std::runtime_error("Windows BLE unavailable");
        device=wait(factory.FromBluetoothAddressAsync(address));
        if(!device) throw std::runtime_error("Device unavailable");
        auto services=wait(device.GetGattServicesForUuidAsync(
            winrt::guid("ab7de9be-89fe-49ad-828f-118f09df7fd0"),BluetoothCacheMode::Uncached));
        if(services.Status()!=GattCommunicationStatus::Success || services.Services().Size()!=1)
            throw std::runtime_error("No unique input service");
        service=services.Services().GetAt(0);
        auto find=[&](winrt::guid id) {
            auto result=wait(service.GetCharacteristicsForUuidAsync(id));
            if(result.Status()!=GattCommunicationStatus::Success || result.Characteristics().Size()!=1)
                throw std::runtime_error("No unique characteristic");
            return result.Characteristics().GetAt(0);
        };
        rx=find(winrt::guid("ab7de9be-89fe-49ad-828f-118f09df7fd2"));
        tx=find(winrt::guid("649d4ac9-8eb7-4e6c-af44-1ea54fe5f005"));
        if(!model.empty()) {
            controls.emplace(model=="pro");
            try {
                const char* uuid=model=="left"?"289326cb-a471-485d-a8f4-240c14f18241":
                    model=="right"?"fa19b0fb-cd1f-46a7-84a1-bbb09e00c149":"cc483f51-9258-427d-a939-630c31f72b05";
                vib=find(winrt::guid(uuid));
            } catch(...) {warn(true);}
        }
        subscription=rx.ValueChanged(winrt::auto_revoke,[q=inbox](auto const&,auto const& args) {
            try { q->push(bytes(args.CharacteristicValue())); } catch(...) {}
        });
        if(wait(rx.WriteClientCharacteristicConfigurationDescriptorAsync(
              GattClientCharacteristicConfigurationDescriptorValue::Notify))!=GattCommunicationStatus::Success)
            throw std::runtime_error("Subscription failed");
        write(tx,false);
    }
    ~Link() {
        if(host_op) try {host_op.Cancel();} catch(...) {}
        subscription.revoke();
        try {if(pending) pending.Cancel();} catch(...) {}
        if(vibrating && vib && controls) try {
            DataWriter writer;
            writer.WriteBytes(controls->stop());
            auto op=vib.WriteValueAsync(writer.DetachBuffer());
            for(int i=0;i<40 && op.Status()==winrt::Windows::Foundation::AsyncStatus::Started;++i)
                std::this_thread::sleep_for(5ms);
        } catch(...) {}
        try {if(service) service.Close();} catch(...) {}
        try {if(device) device.Close();} catch(...) {}
    }
};

// The desktop owns discovery and retry. A child owns exactly one GATT link.
// No address in process arguments, stdout or logs. EOF from the parent ends the link.
bool parent_alive() {
    DWORD pending=0;
    return PeekNamedPipe(GetStdHandle(STD_INPUT_HANDLE),nullptr,0,nullptr,&pending,nullptr) ;
}
void send_report(const std::vector<uint8_t>& frame) {
    constexpr char hex[]="0123456789abcdef";
    std::string line="input ";
    line.reserve(7+2*frame.size());
    for(auto byte:frame) {line+=hex[byte>>4];line+=hex[byte&15];}
    std::cout<<line<<'\n'<<std::flush;
}
void run(uint64_t address,unsigned slot,std::string model={},bool claiming=false) {
    const bool bridge=!model.empty();
    try {winrt::init_apartment();} catch(...) {return;}
    Session state;
    Output output;
    std::unique_ptr<Link> link;
    state.begin(Clock::now(),bridge?0:3);
    bool live=false;
    while(!stopping && state.phase()!=Phase::End && (!bridge || parent_alive())) {
        try {
            switch(state.tick(Clock::now())) {
            case Action::Connect:
                link=std::make_unique<Link>();
                link->open(address,model);
                if(claiming) link->claim.emplace();
                if(!state.selected(Clock::now())) throw std::runtime_error("Setup timeout");
                break;
            case Action::Activate: write(link->tx,true);break;
            case Action::Close: link.reset();break;
            default: break;
            }
            if(link) for(auto& frame:link->inbox->drain()) {
                if(state.receive(frame.data(),frame.size(),Clock::now())) {
                    std::lock_guard guard(console);
                    if(bridge) {send_report(frame);live=true;}
                    else output.update(std::cout,slot,state);
                }
            }
            if(bridge && live && link) link->pump();
        } catch(...) {state.failed(Clock::now());link.reset();}
        {
            std::lock_guard guard(console);
            if(!bridge) output.update(std::cout,slot,state);
            else if(live && !state.sample()) break;
            if(!std::cout) stopping=1;
        }
        std::this_thread::sleep_for(2ms);
    }
    state.stop();
    link.reset();
    std::lock_guard guard(console);
    if(!bridge) output.clear(std::cout,slot);
}

// Discovery is confined to the private bridge. Only recognized controller
// manufacturer fields are forwarded. No device names or unrelated beacons.
bool discovery_row(uint64_t address,const std::vector<uint8_t>& p) {
    if(!address || address>>48 || p.size()<16 || p[0]!=1 || p[2]!=3 ||
       p[3]!=0x7e || p[4]!=5 || p[6]!=0x20 ||
       (p[5]!=0x66 && p[5]!=0x67 && p[5]!=0x69 && p[5]!=0x73)) return false;
    const char* hex="0123456789abcdef";
    std::string row="adv ";
    for(int i=44;i>=0;i-=4) row+=hex[(address>>i)&15];
    row+=' ';
    for(size_t i=0;i<16;++i) {row+=hex[p[i]>>4];row+=hex[p[i]&15];}
    std::lock_guard guard(console);
    std::cout<<row<<"\n"<<std::flush;
    return true;
}
int discover() {
    if(!parent_alive() || GetFileType(GetStdHandle(STD_OUTPUT_HANDLE))!=FILE_TYPE_PIPE) return 2;
    winrt::init_apartment();
    BluetoothLEAdvertisementWatcher watcher;
    watcher.ScanningMode(BluetoothLEScanningMode::Active);
    auto sub=watcher.Received(winrt::auto_revoke,[](auto const&,auto const& args) {
        try {
            for(auto const& f:args.Advertisement().ManufacturerData())
                if(f.CompanyId()==0x553 && discovery_row(args.BluetoothAddress(),bytes(f.Data()))) break;
        } catch(...) {}
    });
    watcher.Start();
    while(parent_alive() && !stopping && watcher.Status()==BluetoothLEAdvertisementWatcherStatus::Started)
        std::this_thread::sleep_for(100ms);
    sub.revoke();
    watcher.Stop();
    return 0;
}
int stream(std::string mode) {
    winrt::init_apartment();
    auto targets=std::make_shared<Targets>();
    BluetoothLEAdvertisementWatcher watcher;
    auto sub=watcher.Received(winrt::auto_revoke,[targets](auto const&,auto const& args) {
        try {
            for(auto const& field:args.Advertisement().ManufacturerData())
                if(field.CompanyId()==0x553) targets->add(args.BluetoothAddress(),bytes(field.Data()));
        } catch(...) {}
    });
    watcher.Start();
    for(int i=0;i<80 && !stopping;++i) std::this_thread::sleep_for(100ms);
    if(watcher.Status()!=BluetoothLEAdvertisementWatcherStatus::Started) return 1;
    watcher.Stop();
    sub.revoke();
    if(stopping) return 0;
    auto first=targets->unique(mode=="pro"?Model::Pro:mode=="right"?Model::Right:Model::Left);
    auto second=mode=="pair"?targets->unique(Model::Right):0;
    if(!first || (mode=="pair" && (!second || first==second))) return 3;
    if(second) {
        std::jthread left(run,first,1,std::string{},false);
        run(second,2);
        left.join();
    } else run(first,1);
    return stopping?0:4;
}
int test() {
    Targets t;
    std::vector<uint8_t> b(16);
    b[0]=1;b[2]=3;b[3]=0x7e;b[4]=5;b[5]=0x67;b[6]=0x20;
    t.add(1,b);t.add(1,b);
    if(t.unique(Model::Left)!=1) return 1;
    b[15]=1;t.add(2,b);
    if(t.unique(Model::Left)!=1) return 1;
    b[15]=0;t.add(2,b);
    if(t.unique(Model::Left)) return 1;
    Inbox q;
    for(int i=0;i<100;++i) q.push(b);
    if(q.drain().size()!=64 || !q.drain().empty()) return 1;
    Session s;
    Clock::time_point now{};
    s.begin(now,1);
    if(s.tick(now)!=Action::Connect || !s.selected(now) ||
        s.tick(now+500ms)!=Action::Activate) return 1;
    b[0]=0x15;b[4]=8;
    if(!s.receive(b.data(),b.size(),now+501ms)) return 1;
    Output o;
    o.update(std::cout,1,s);
    s.tick(now+751ms);
    o.update(std::cout,1,s);
    return o.online?1:0;
}
}
#ifdef UCL_SERVICE_BLE
#include "native_records.hpp"
#include <winrt/Windows.Devices.Bluetooth.h>
namespace {
struct Apartment {
    Apartment(){winrt::init_apartment();}
    ~Apartment(){winrt::uninit_apartment();}
};
uint64_t default_host() {
    auto adapter=wait(BluetoothAdapter::GetDefaultAsync());
    if(!adapter || !adapter.IsLowEnergySupported() || !ucl::join::valid(adapter.BluetoothAddress())) throw 31;
    return adapter.BluetoothAddress();
}
uint64_t observe_target(std::shared_ptr<ucl::join::Selection> target,HANDLE stop_event,uint64_t host) {
    BluetoothLEAdvertisementWatcher watcher;
    watcher.ScanningMode(BluetoothLEScanningMode::Active);
    auto sub=watcher.Received(winrt::auto_revoke,[target,host](auto const&,auto const& args) {
        try {
            for(auto const& f:args.Advertisement().ManufacturerData()) if(f.CompanyId()==0x553) {
                auto data=bytes(f.Data());
                target->observe(args.BluetoothAddress(),data.data(),data.size(),host);
            }
        } catch(...) {}
    });
    watcher.Start();
    for(int i=0;i<(host?300:80);++i) {
        if(WaitForSingleObject(stop_event,100)!=WAIT_TIMEOUT) {watcher.Stop();throw 37;}
        if(watcher.Status()!=BluetoothLEAdvertisementWatcherStatus::Started || (host && target->selected(true))) break;
    }
    bool valid=watcher.Status()==BluetoothLEAdvertisementWatcherStatus::Started;
    watcher.Stop();
    sub.revoke();
    return valid?target->selected(host!=0):0;
}
}
int native_sync(int type,HANDLE stop_event,volatile LONG* state) {
    using namespace ucl::join;
    Apartment apartment;
    auto host=default_host();
    auto role=type==1?Role::Left:type==2?Role::Right:Role::Pro;
    auto target=std::make_shared<Selection>(role);
    auto peer=observe_target(target,stop_event,0);
    if(!peer || peer==host) return 32;
    auto deadline=Clock::now()+20s;
    auto allowed=[&]{return Clock::now()<deadline && WaitForSingleObject(stop_event,0)==WAIT_TIMEOUT;};
    if(!allowed()) return 37;
    {
        Link link;
        link.open(peer,{});
        if(default_host()!=host || !allowed() || target->selected()!=peer) return 33;
        InterlockedExchange(state,11<<8);
        bool ok=exchange(host,[&](const uint8_t* data,unsigned n) {
            if(!allowed()) return false;
            DataWriter writer;
            writer.WriteBytes(winrt::array_view<const uint8_t>(data,data+n));
            return wait(link.tx.WriteValueAsync(writer.DetachBuffer(),GattWriteOption::WriteWithoutResponse))==
                   GattCommunicationStatus::Success;
        },[&]{return WaitForSingleObject(stop_event,150)==WAIT_TIMEOUT;});
        if(!ok) return 33;
    }
    InterlockedExchange(state,12<<8);
    if(observe_target(target,stop_event,host)!=peer || default_host()!=host ||
       WaitForSingleObject(stop_event,0)!=WAIT_TIMEOUT) return 34;
    return save(role,host,peer)?0:35;
}
bool native_recall(bool pair,uint64_t* ids) {
    using namespace ucl::join;
    Apartment apartment;
    auto host=default_host();
    ids[0]=load(pair?Role::Left:Role::Pro,host);
    ids[1]=pair?load(Role::Right,host):0;
    return ids[0] && (!pair || (ids[1] && ids[1]!=ids[0]));
}
// Reuse the exact GATT connection, subscription and expiry path without a bridge pipe.
void native_ble_feed(std::stop_token token,uint64_t address,void* context,
                     void (*publish)(void*,const ucl::Report*),int role,const ucl::MotorState* motor) {
    ucl::MotorSink sink;
    try {winrt::init_apartment();} catch(...) {return;}
    Session state;
    state.begin(Clock::now(),3);
    std::unique_ptr<Link> link;
    bool online=false;
    while(!token.stop_requested() && !stopping) {
        // The owner enforces a 60 s loss limit. Renew an exhausted retry
        // budget instead of silently quitting after three transient drops.
        if(state.phase()==Phase::End) {
            link.reset();
            for(int i=0;i<40 && !token.stop_requested() && !stopping;++i)
                std::this_thread::sleep_for(50ms);
            if(token.stop_requested() || stopping) break;
            state.begin(Clock::now(),3);
        }
        try {
            switch(state.tick(Clock::now())) {
            case Action::Connect:
                link=std::make_unique<Link>();
                link->open(address,role==0?"left":role==1?"right":"pro");
                sink.previous=0;
                if(!state.selected(Clock::now())) throw std::runtime_error("Setup timeout");
                break;
            case Action::Activate: write(link->tx,true);break;
            case Action::Close: link.reset();break;
            default: break;
            }
            if(link) for(auto& frame:link->inbox->drain()) {
                if(state.receive(frame.data(),frame.size(),Clock::now()) && state.sample()) {
                    if(!online) link->controls->accept("L 1",Clock::now());
                    publish(context,&*state.sample());
                    online=true;
                }
            }
            if(online && link && state.sample()) {
                sink.update(*link->controls,motor->read());
                try {link->dispatch();} catch(...) {link->failed_write();}
            }
        } catch(...) { state.failed(Clock::now());link.reset(); }
        if(online && !state.sample()) {publish(context,nullptr);online=false;}
        std::this_thread::sleep_for(2ms);
    }
    if(online) publish(context,nullptr);
    link.reset();
    winrt::uninit_apartment();
}
void native_ble_shutdown() {stopping=true;}
#else
int main(int argc,char** argv) try {
    if(argc==2 && std::string(argv[1])=="--discover") return discover();
    if(argc==2 && std::string(argv[1])=="--discover-test") {
        std::vector<uint8_t> row(24);
        if(discovery_row(1,row)) return 1;
        row[0]=1;row[2]=3;row[3]=0x7e;row[4]=5;row[6]=0x20;
        for(auto id:{0x66,0x67,0x69,0x73}) {
            row[5]=uint8_t(id);
            if(!discovery_row(id,row)) return 2;
        }
        return 0;
    }
    if(argc==2 && std::string(argv[1])=="--feedback-test") {
        for(bool pro:{false,true}) {
            ucl::Feedback f(pro);
            auto t=Clock::time_point{};
            if(f.accept("L 16",t) || f.accept("R 454 0 0",t) || f.accept("raw 15",t)) return 1;
            for(auto command:{"L 3","G","R 123 234 24"}) {
                if(!f.accept(command,t)) return 1;
                auto packet=f.next(t);
                if(!packet) return 1;
                send_report(packet->bytes);
            }
            if(f.next(t+11ms) || !f.next(t+12ms)) return 1;
            auto stop=f.next(t+24ms);
            if(!stop || f.next(t+25ms)) return 1;
            send_report(stop->bytes);
            f.failed(true);
            if(!f.accept("R 100 100 100",t) || f.next(t)) return 1;
            if(!f.accept("L 3",t) || !f.next(t)) return 1;
            ucl::Feedback second(pro);
            second.failed(false);
            if(!second.accept("G",t) || second.next(t)) return 1;
            if(!second.accept("R 100 100 100",t) || !second.next(t)) return 1;
        }
        return 0;
    }
    if(argc==2 && std::string(argv[1])=="--bridge-test") {
        std::vector<uint8_t> frame(64);
        frame[0]=0x15;frame[4]=8;
        send_report(frame);
        frame[4]=0;frame[0]=0x16;
        send_report(frame);
        return 0;
    }
    if(argc==2 && std::string(argv[1])=="--claim-test") {
        // Exercise the same request parser without initializing WinRT.
        ucl::HostSequence state;
        auto now=Clock::time_point{};
        for(int i=0;i<4;++i) {
            if(!state.request(now) || state.request(now)) return 3;
            std::cout<<"claim "<<i<<"\n"<<std::flush;
            std::string input;
            if(!std::getline(std::cin,input) || state.accept(input,now).empty()) return 2;
            if(!state.complete(now) || state.request(now+149ms)) return 3;
            now+=150ms;
        }
        if(state.request(now)) return 3;
        std::cout<<"claim sent\n";
        return 0;
    }
    if(argc==2 && (std::string(argv[1])=="--bridge" || std::string(argv[1])=="--claim-bridge")) {
        std::string id;
        if(!std::getline(std::cin,id) || id.size()>19 || id.size()<16 || id[12]!=' ') return 2;
        auto model=id.substr(13);
        if(model!="left" && model!="right" && model!="pro") return 2;
        id.resize(12);
        uint64_t address{};
        auto end=id.data()+id.size();
        auto result=std::from_chars(id.data(),end,address,16);
        if(result.ec!=std::errc{} || result.ptr!=end || !address || !parent_alive()) return 2;
        run(address,1,model,std::string(argv[1])=="--claim-bridge");
        return 0;
    }
    if(argc==2 && std::string(argv[1])=="--self-test") return test();
    if(argc==3 && std::string(argv[1])=="--stream") {
        std::string mode=argv[2];
        if(mode=="left" || mode=="right" || mode=="pair" || mode=="pro") {
            std::signal(SIGINT,stop);
            return stream(mode);
        }
    }
    std::cerr<<"ucl_win_ble --self-test | --stream left|right|pair|pro\n";
    return 2;
} catch(...) {return 1;}

#endif
