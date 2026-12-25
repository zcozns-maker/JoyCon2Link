// SPDX-License-Identifier: MIT
#include <ucl/usb.hpp>
#include <stdexcept>
#include <system_error>
#if defined(__linux__)
#include <cerrno>
#include <filesystem>
#include <fstream>
#include <fcntl.h>
#include <linux/hidraw.h>
#include <linux/input.h>
#include <sys/ioctl.h>
#include <unistd.h>
#elif defined(_WIN32)
#define NOMINMAX
#include <windows.h>
#include <setupapi.h>
#include <hidsdi.h>
#include <hidpi.h>
#endif

namespace ucl::usb {
namespace {
std::optional<Hand> identify(unsigned vendor, unsigned product) {
    if (vendor == 0x057e) {
        if (product == 0x2067) return Hand::left;
        if (product == 0x2066) return Hand::right;
    }
    return {};
}
}

#if defined(__linux__)
namespace {
bool interface_zero(const std::filesystem::path& node) {
    std::string number;
    std::ifstream input(node / "device/../bInterfaceNumber");
    return (input >> number) && number == "00";
}
}
std::vector<Device> enumerate() {
    namespace fs = std::filesystem;
    std::vector<Device> results;
    std::error_code ec;
    fs::directory_iterator it("/sys/class/hidraw",ec), end;
    for (; !ec && it!=end; it.increment(ec)) {
        auto node = it->path();
        if (!interface_zero(node)) continue;
        std::ifstream props(node / "device/uevent");
        std::string line;
        while (std::getline(props,line)) {
            if (line == "HID_ID=0003:0000057E:00002067" ||
                line == "HID_ID=0003:0000057E:00002066") {
                results.push_back({line.back()=='7' ? Hand::left : Hand::right,
                                   "/dev/" + node.filename().string()});
            }
        }
    }
    if (ec && ec!=std::errc::no_such_file_or_directory)
        throw std::system_error(ec, "Cannot enumerate hidraw");
    return results;
}
struct Connection::Impl {
    int fd = -1;
    ~Impl() { if (fd>=0) ::close(fd); }
    void open(const Device& d) {
        if (d.path.rfind("/dev/hidraw",0)!=0 || d.path.size()<=11 ||
            d.path.find_first_not_of("0123456789",11)!=std::string::npos)
            throw std::runtime_error("Invalid hidraw node");
        fd = ::open(d.path.c_str(), O_RDONLY|O_NONBLOCK|O_CLOEXEC|O_NOFOLLOW);
        if (fd<0) throw std::system_error(errno,std::generic_category(),"Cannot open hidraw");
        hidraw_devinfo info{};
        if (::ioctl(fd,HIDIOCGRAWINFO,&info)<0 || info.bustype!=BUS_USB ||
            identify(info.vendor,info.product)!=d.hand ||
            !interface_zero(std::filesystem::path("/sys/class/hidraw") /
                            std::filesystem::path(d.path).filename()))
            throw std::runtime_error("USB device identity changed");
    }
    int read(Byte* data, int size) {
        const auto n = ::read(fd,data,size);
        if (n<0 && (errno==EAGAIN || errno==EINTR)) return 0;
        return n>0 ? static_cast<int>(n) : -1;
    }
};
#elif defined(_WIN32)
namespace {
struct Handle {
    HANDLE h = INVALID_HANDLE_VALUE;
    ~Handle() { if (h && h!=INVALID_HANDLE_VALUE) CloseHandle(h); }
};
std::optional<Hand> inspect(HANDLE h) {
    HIDD_ATTRIBUTES attr{};
    attr.Size=sizeof(attr);
    if (!HidD_GetAttributes(h,&attr)) return {};
    auto side = identify(attr.VendorID,attr.ProductID);
    PHIDP_PREPARSED_DATA pp = nullptr;
    if (!side || !HidD_GetPreparsedData(h,&pp)) return {};
    HIDP_CAPS caps{};
    auto status=HidP_GetCaps(pp,&caps);
    HidD_FreePreparsedData(pp);
    if (status!=HIDP_STATUS_SUCCESS || caps.UsagePage!=1 || caps.Usage!=5) return {};
    return side;
}
bool grip_path(std::string path) {
    for (char& c : path) if (c>='A' && c<='Z') c+=32;
    return path.rfind(R"(\\?\hid#vid_057e&pid_206)",0)==0 &&
           path.find("&mi_00")!=std::string::npos;
}
}
std::vector<Device> enumerate() {
    GUID guid{};
    HidD_GetHidGuid(&guid);
    struct List {
        HDEVINFO h;
        ~List() { if(h!=INVALID_HANDLE_VALUE) SetupDiDestroyDeviceInfoList(h); }
    } list{SetupDiGetClassDevsA(&guid,nullptr,nullptr,DIGCF_PRESENT|DIGCF_DEVICEINTERFACE)};
    if(list.h==INVALID_HANDLE_VALUE) throw std::system_error(GetLastError(),std::system_category());
    std::vector<Device> result;
    SP_DEVICE_INTERFACE_DATA entry{};
    entry.cbSize=sizeof(entry);
    for (DWORD i=0; SetupDiEnumDeviceInterfaces(list.h,nullptr,&guid,i,&entry); ++i) {
        DWORD size=0;
        SetupDiGetDeviceInterfaceDetailA(list.h,&entry,nullptr,0,&size,nullptr);
        if (size<sizeof(SP_DEVICE_INTERFACE_DETAIL_DATA_A)) continue;
        std::vector<Byte> buffer(size);
        auto detail=reinterpret_cast<SP_DEVICE_INTERFACE_DETAIL_DATA_A*>(buffer.data());
        detail->cbSize=sizeof(*detail);
        if(!SetupDiGetDeviceInterfaceDetailA(list.h,&entry,detail,size,nullptr,nullptr)) continue;
        if(!grip_path(detail->DevicePath)) continue;
        Handle handle{CreateFileA(detail->DevicePath,0,FILE_SHARE_READ|FILE_SHARE_WRITE,nullptr,
                                  OPEN_EXISTING,0,nullptr)};
        if(auto side=inspect(handle.h)) result.push_back({*side,detail->DevicePath});
    }
    return result;
}
struct Connection::Impl {
    Handle file, event;
    OVERLAPPED operation{};
    Byte buffer[256]{};
    bool pending=false;
    ~Impl() {
        if (pending) {
            CancelIoEx(file.h,&operation);
            DWORD ignored;
            GetOverlappedResult(file.h,&operation,&ignored,TRUE);
        }
    }
    void open(const Device& d) {
        if (!grip_path(d.path)) throw std::runtime_error("Invalid HID path");
        file.h=CreateFileA(d.path.c_str(),GENERIC_READ,FILE_SHARE_READ|FILE_SHARE_WRITE,
                           nullptr,OPEN_EXISTING,FILE_FLAG_OVERLAPPED,nullptr);
        if(file.h==INVALID_HANDLE_VALUE) throw std::system_error(GetLastError(),std::system_category());
        if(inspect(file.h)!=d.hand) throw std::runtime_error("USB device identity changed");
        event.h=CreateEventA(nullptr,TRUE,FALSE,nullptr);
        if(!event.h) throw std::system_error(GetLastError(),std::system_category());
    }
    int read(Byte* data,int size) {
        DWORD count=0;
        if (!pending) {
            operation={};
            operation.hEvent=event.h;
            ResetEvent(event.h);
            if (!ReadFile(file.h,buffer,sizeof(buffer),&count,&operation)) {
                if (GetLastError()!=ERROR_IO_PENDING) return -1;
                pending=true;
            }
        }
        if (pending) {
            if(!GetOverlappedResult(file.h,&operation,&count,FALSE)) {
                if(GetLastError()==ERROR_IO_INCOMPLETE) return 0;
                pending=false;
                return -1;
            }
            pending=false;
        }
        if (!count || count>static_cast<DWORD>(size)) return -1;
        CopyMemory(data,buffer,count);
        return static_cast<int>(count);
    }
};
#endif
Connection::Connection(const Device& d) : impl(std::make_unique<Impl>()),stream(d.hand) {
    impl->open(d);
}
Connection::~Connection() = default;
Event Connection::poll() {
    if (!impl) return Event::disconnected;
    Byte data[256];
    const int n=impl->read(data,sizeof(data));
    const auto now=std::chrono::steady_clock::now();
    if (n<0) {
        stream.reset();
        impl.reset();
        return Event::disconnected;
    }
    return n ? stream.accept(data,n,now) : stream.tick(now);
}
} // namespace ucl::usb
