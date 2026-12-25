#include <ucl/core.hpp>
#include <iostream>

int main() {
    std::array<ucl::Byte,64> data{};
    data[4] = 8; // A
    data[54] = 0xf4;
    data[55] = 0xff;
    const auto report = ucl::decode_common(data.data(), data.size());
    if (!report || !report->pressed(ucl::Button::A) || !report->motion) return 1;
    std::cout << "A pressed, raw gyro X = " << report->motion->gyro[0] << '\n';
    return report->motion->gyro[0] == -12 ? 0 : 1;
}
