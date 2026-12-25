// SPDX-License-Identifier: MIT
#pragma once
#include <istream>
#include <string>
#include <string_view>
#include <vector>

namespace ucl::catalog {
struct Mapping {
    std::string guid, name, platform, hardware_id, line;
};

// Only decode known SDL bus layouts with unambiguous, nonzero VID and PID.
// A VID:PID is a search hint, never a unique device or player identifier.
inline std::string hardware_id(std::string_view id) {
    if (id.size() != 32 || id.find_first_not_of("0123456789abcdef") != id.npos ||
        (id.substr(0,4) != "0300" && id.substr(0,4) != "0500") ||
        id.substr(12,4) != "0000" || id.substr(20,4) != "0000" ||
        id.substr(8,4) == "0000" || id.substr(16,4) == "0000") return {};
    return std::string(id.substr(10,2)) + std::string(id.substr(8,2)) + ":" +
           std::string(id.substr(18,2)) + std::string(id.substr(16,2));
}

inline std::vector<Mapping> load(std::istream& input) {
    std::vector<Mapping> records;
    std::string line;
    while (std::getline(input, line)) {
        if (line.empty() || line.front() == '#') continue;
        if (line.back() == '\r') line.pop_back();
        auto a = line.find(',');
        if (a == line.npos) continue;
        auto b = line.find(',', a+1);
        if (b == line.npos || b <= a+1) continue;
        auto id = line.substr(0,a);
        if (id != "xinput" && (a != 32 || id.find_first_not_of("0123456789abcdef") != id.npos)) continue;
        auto p = line.find(",platform:", b);
        if (p == line.npos) continue;
        p += 10;
        auto platform = line.substr(p, line.find(',', p)-p);
        if (platform.empty()) continue;
        records.push_back({id, line.substr(a+1,b-a-1), platform, hardware_id(id), line});
    }
    return records;
}
} // namespace ucl::catalog
