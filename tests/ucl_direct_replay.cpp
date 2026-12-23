// SPDX-License-Identifier: MIT
#include "../integrations/direct/ucl_receiver.h"
#include <iostream>
int main() {
    UclWire::Receiver service;
    if (!service.Start(0x6896, [](const UclWire::Frame& f) {
        std::cout << f.side << " " << f.connected << " " << f.motion << " " << f.buttons;
        for (const auto v : f.axes) std::cout << " " << v;
        std::cout << std::endl;
    })) return 2;
    std::cout << "ready" << std::endl;
    std::string line;
    std::getline(std::cin,line);
}
