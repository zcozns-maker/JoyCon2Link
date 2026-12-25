#include <ucl/usb.hpp>
#include <iostream>
#include <thread>

int main(int argc, char** argv) try {
    using namespace ucl::usb;
    const auto devices=enumerate();
    std::cout << "USB Joy-Con interfaces: " << devices.size() << '\n';
    if (argc==1) return 0;
    if (argc!=2 || std::string(argv[1])!="--read") return 2;
    if (devices.empty()) return 3;
    std::vector<std::unique_ptr<Connection>> connections;
    std::vector<int> counts(devices.size());
    for(const auto& d:devices) connections.emplace_back(std::make_unique<Connection>(d));
    using namespace std::chrono_literals;
    auto end=std::chrono::steady_clock::now()+5s;
    while(std::chrono::steady_clock::now()<end) {
        for(std::size_t i=0;i<devices.size();++i) {
            auto event=connections[i]->poll();
            if (event==Event::disconnected) return 4;
            if (event==Event::input) ++counts[i];
        }
        std::this_thread::sleep_for(1ms);
    }
    int status=0;
    for(std::size_t i=0;i<devices.size();++i) {
        std::cout << (devices[i].hand==Hand::left ? "Left" : "Right") << " reports: " << counts[i] << '\n';
        if (!counts[i]) status=5;
    }
    return status;
} catch (const std::exception& e) {
    std::cerr << "USB access failed: " << e.what() << '\n';
    return 1;
}
