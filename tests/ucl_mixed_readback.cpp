#include "ucl_direct.h"
#include <iostream>
#include <string>
int main() {
    InputCommon::UclDirect d("ucl_direct");
    auto devices=d.GetInputDevices();
    if(devices.size()!=6) return 1;
    for (int slot=0;slot<4;++slot) {
        const auto& device=devices[slot+2];
        const auto check=[&](const auto& mapping, size_t count) {
            if (mapping.size()!=count) return false;
            for (const auto& [key,binding]:mapping) {
                const auto saved=Common::ParamPackage{binding.Serialize()};
                const int side=saved.Get("pad",-1);
                if (side<0 || side>1 || saved.Get("port",-1)!=slot ||
                    saved.Get("guid",std::string{})!=device.Get(side?"guid2":"guid",std::string{}))
                    return false;
            }
            return true;
        };
        if (!check(d.GetButtonMappingForDevice(device),22) ||
            !check(d.GetAnalogMappingForDevice(device),2) ||
            !check(d.GetMotionMappingForDevice(device),2)) return 2;
    }
    std::cout << "ready " << d.GetButtonMappingForDevice(devices[2]).size() << " "
              << d.GetAnalogMappingForDevice(devices[2]).size() << " "
              << d.GetMotionMappingForDevice(devices[2]).size() << std::endl;
    std::string line;
    while(std::getline(std::cin,line)) {
        if (line=="rumble") {
            PadIdentifier left{Common::UUID{devices[0].Get("guid",std::string{})},0,0};
            d.SetVibration(left,{.25f,160.f,.75f,320.f});
        }
        for(size_t slot=0;slot<4;++slot) for(size_t i=0;i<2;++i) {
            PadIdentifier id{Common::UUID{devices[slot+2].Get(i?"guid2":"guid",std::string{})},slot,i};
            auto m=d.GetMotion(id,0);
            std::cout << d.GetButton(id,i?3:17) << " " << d.GetButton(id,i?24:25)
                      << " " << d.GetAxis(id,0) << " " << d.GetAxis(id,1)
                      << " " << m.gyro_x << " " << m.accel_z << " " << d.GetAxis(id,2) << " ";
        }
        std::cout << std::endl;
    }
}
