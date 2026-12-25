// SPDX-License-Identifier: MIT
#include <ucl/catalog.hpp>
#include <fstream>
#include <set>
#include <sstream>

int main(int argc, char** argv) {
    using namespace ucl::catalog;
    if (argc != 3) return 1;
    std::ifstream device_file(argv[2]);
    auto devices = load_devices(device_file);
    bool guitar = false;
    for (const auto& device : devices)
        if (device.hardware_id == "12ba:074b" && device.name.find("Guitar Hero Live") != std::string::npos)
            guitar = true;
    if (devices.size() < 664 || !guitar) return 5;
    std::ifstream input(argv[1]);
    auto db = load(input);
    std::set<std::string> names;
    bool valve = false;
    for (const auto& row : db) {
        names.insert(row.name);
        if (row.hardware_id == "28de:11ff" && row.name == "Steam Virtual Gamepad") valve = true;
    }
    if (db.size() < 2310 || names.size() < 963 || !valve) return 2;
    if (!hardware_id("xinput").empty() || !hardware_id("bad").empty()) return 3;
    std::istringstream data("# comment\ninvalid\nxinput,Gamepad,platform:Windows,\r\n");
    auto parsed = load(data);
    return parsed.size() == 1 && parsed.front().platform == "Windows" ? 0 : 4;
}
