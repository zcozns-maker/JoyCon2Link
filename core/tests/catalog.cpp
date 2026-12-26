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
    if (devices.size() < 708 || !guitar) return 5;
    bool turntable = false, pro2 = false;
    for (const auto& device : devices) {
        if (device.hardware_id == "1430:1715" && device.name.find("DJ Hero") != std::string::npos)
            turntable = true;
        if (device.hardware_id == "057e:2069" && device.family == "Switch2ProController")
            pro2 = true;
    }
    if (!turntable || !pro2) return 9;
    std::ifstream input(argv[1]);
    auto db = load(input);
    const auto index = hardware_index(devices, db);
    if (index.size() <= devices.size() || hardware_index(index, db).size() != index.size()) return 8;
    std::set<std::string> names;
    bool valve = false;
    for (const auto& row : db) {
        names.insert(row.name);
        if (row.hardware_id == "28de:11ff" && row.name == "Steam Virtual Gamepad" &&
            row.has_control("lefttrigger") && row.has_control("righttrigger")) valve = true;
    }
    if (db.size() < 2310 || names.size() < 963 || !valve) return 2;
    if (!hardware_id("xinput").empty() || !hardware_id("bad").empty()) return 3;
    std::istringstream data("# comment\ninvalid\nxinput,Gamepad,platform:Windows,\r\n");
    auto parsed = load(data);
    if (parsed.size() != 1 || parsed.front().platform != "Windows" ||
        !parsed.front().controls().empty()) return 4;
    std::istringstream mixed("xinput,Test,+rightx:b1,-rightx:b2,righty:a5~,+leftx:b3,"
                             "lefttrigger:-a2,righttrigger:b4,paddle1:b5,dpup:h0.1,"
                             "a:b0,a:b0,guide:,touchpad:bad,dpdown:h0.0,gyro:b6,platform:Linux,");
    const auto test = load(mixed);
    if (test.size() != 1) return 6;
    const std::set<std::string_view> controls{
        "rightx", "righty", "lefttrigger", "righttrigger", "paddle1", "dpup", "a"};
    const std::vector<std::string_view> features{"Right stick axes", "Triggers", "Paddles"};
    return test.front().controls() == controls && test.front().features() == features ? 0 : 7;
}
