// SPDX-License-Identifier: MIT
#pragma once
#include <algorithm>
#include <initializer_list>
#include <istream>
#include <iterator>
#include <set>
#include <string>
#include <string_view>
#include <vector>
#include <utility>

namespace ucl::catalog {
namespace detail {
inline bool digits(std::string_view s) {
    return !s.empty() && s.find_first_not_of("0123456789") == s.npos;
}

inline bool binding(std::string_view s) {
    if (s.empty()) return false;
    if (s.front() == 'b') return digits(s.substr(1));
    if (s.front() == 'h') {
        const auto dot = s.find('.');
        if (dot == s.npos || !digits(s.substr(1, dot-1))) return false;
        const auto mask = s.substr(dot+1);
        return digits(mask) && ((mask.size() == 1 && mask != "0") ||
                               (mask.size() == 2 && mask.front() == '1' && mask.back() <= '5'));
    }
    if (s.front() == '+' || s.front() == '-') s.remove_prefix(1);
    if (s.empty() || s.front() != 'a') return false;
    if (s.back() == '~') s.remove_suffix(1);
    return digits(s.substr(1));
}
} // namespace detail

struct Mapping {
    std::string guid, name, platform, hardware_id, line;

    // Logical SDL controls only. These views point to literals, not line.
    std::set<std::string_view> controls() const {
        static constexpr std::string_view keys[] = {
            "leftx", "lefty", "rightx", "righty", "a", "b", "x", "y",
            "leftshoulder", "rightshoulder", "lefttrigger", "righttrigger",
            "leftstick", "rightstick", "dpup", "dpright", "dpdown", "dpleft",
            "guide", "start", "back", "touchpad", "paddle1", "paddle2", "paddle3",
            "paddle4", "misc1", "misc2", "misc3", "misc4", "misc5", "misc6"
        };
        std::set<std::string_view> result, positive, negative;
        std::string_view rest(line);
        for (int i = 0; i < 2; ++i) {
            const auto comma = rest.find(',');
            if (comma == rest.npos) return {};
            rest.remove_prefix(comma+1);
        }
        while (!rest.empty()) {
            const auto comma = rest.find(',');
            const auto part = rest.substr(0, comma);
            rest.remove_prefix(comma == rest.npos ? rest.size() : comma+1);
            const auto colon = part.find(':');
            if (!colon || colon == part.npos || !detail::binding(part.substr(colon+1))) continue;
            auto key = part.substr(0, colon);
            const auto sign = key.front();
            const bool half = sign == '+' || sign == '-';
            if (half) key.remove_prefix(1);
            const auto found = std::find(std::begin(keys), std::end(keys), key);
            if (found == std::end(keys)) continue;
            if (!half) result.insert(*found);
            else if (key == "leftx" || key == "lefty" || key == "rightx" || key == "righty") {
                (sign == '+' ? positive : negative).insert(*found);
                if (positive.count(key) && negative.count(key)) result.insert(*found);
            }
        }
        return result;
    }

    bool has_control(std::string_view key) const { return controls().count(key) != 0; }

    // The source of a trigger or stick axis can be a digital button.
    std::vector<std::string_view> features() const {
        const auto bound = controls();
        std::vector<std::string_view> result;
        const auto group = [&](std::string_view name, std::initializer_list<std::string_view> required) {
            for (const auto key : required) if (!bound.count(key)) return;
            result.push_back(name);
        };
        group("Face buttons", {"a", "b", "x", "y"});
        group("D-pad", {"dpup", "dpright", "dpdown", "dpleft"});
        group("Left stick axes", {"leftx", "lefty"});
        group("Right stick axes", {"rightx", "righty"});
        group("Stick clicks", {"leftstick", "rightstick"});
        group("Triggers", {"lefttrigger", "righttrigger"});
        group("Shoulders", {"leftshoulder", "rightshoulder"});
        group("Guide button", {"guide"});
        group("Start and back", {"start", "back"});
        group("Four paddles", {"paddle1", "paddle2", "paddle3", "paddle4"});
        group("Touchpad button", {"touchpad"});
        if (bound.count("paddle1") || bound.count("paddle2") || bound.count("paddle3") ||
            bound.count("paddle4")) result.push_back("Paddles");
        return result;
    }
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
struct Device {
    std::string hardware_id, family, name, source;
};

inline std::vector<Device> load_devices(std::istream& input) {
    std::vector<Device> records;
    std::string line;
    while (std::getline(input, line)) {
        if (line.empty() || line.front() == '#') continue;
        if (line.back() == '\r') line.pop_back();
        auto a = line.find('\t');
        if (a != 9 || line[4] != ':') continue;
        auto b = line.find('\t', a+1);
        if (b == line.npos || b == a+1) continue;
        auto c = line.find('\t', b+1);
        if (c == line.npos || c == b+1 || c+1 == line.size() ||
            line.find('\t', c+1) != line.npos) continue;
        records.push_back({line.substr(0,a), line.substr(a+1,b-a-1),
                           line.substr(b+1,c-b-1), line.substr(c+1)});
    }
    return records;
}
// Merge reference evidence without turning product identifiers into device identities.
inline std::vector<Device> hardware_index(std::vector<Device> devices,
                                          const std::vector<Mapping>& mappings) {
    std::set<std::pair<std::string, std::string>> seen;
    for (const auto& d : devices) seen.emplace(d.hardware_id, d.name);
    for (const auto& m : mappings)
        if (!m.hardware_id.empty() && seen.emplace(m.hardware_id, m.name).second)
            devices.push_back({m.hardware_id, "Community mapping", m.name, "gamecontrollerdb.txt"});
    return devices;
}
} // namespace ucl::catalog
