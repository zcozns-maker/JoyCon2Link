// SPDX-License-Identifier: MIT
#pragma once
#include "core.hpp"
#include <string_view>

namespace ucl {
enum class Face { South, East, West, North };
enum class Layout { Unknown, Nintendo, Xbox, PlayStation };

constexpr std::string_view label(Layout layout, Face position) noexcept {
    constexpr std::string_view names[][4] = {
        {"South","East","West","North"}, {"B","A","Y","X"},
        {"A","B","X","Y"}, {"Cross","Circle","Square","Triangle"}
    };
    auto row = static_cast<unsigned>(layout), col = static_cast<unsigned>(position);
    return row < 4 && col < 4 ? names[row][col] : "Unknown";
}

// Positions on an upright Nintendo controller. Leave remapping to the host.
inline bool pressed(const Report& sample, Face position) noexcept {
    constexpr Button buttons[] = {Button::B, Button::A, Button::Y, Button::X};
    auto i = static_cast<unsigned>(position);
    return i < 4 && sample.pressed(buttons[i]);
}

enum class Part { Left, Right, Full };

// One table per host session. Zero is reserved for an empty slot.
template<std::size_t Players = 4>
class PlayersTable {
public:
    using Key = std::uint64_t;
    using Time = std::chrono::steady_clock::time_point;
private:
    struct Entry {
        Key key{};
        InputState state{};
    };
    std::array<std::array<Entry,3>, Players> assignments{};
    Entry* find(Key key) noexcept {
        if (key)
            for (auto& player : assignments)
                for (auto& entry : player)
                    if (entry.key == key) return &entry;
        return nullptr;
    }
public:
    bool reserve(Key key, std::size_t player, Part part) noexcept {
        auto index = static_cast<unsigned>(part);
        if (!key || player >= Players || index >= 3) return false;
        auto& group = assignments[player];
        auto& target = group[index];
        if (target.key) return target.key == key;
        if (find(key)) return false;
        if (part == Part::Full ? (group[0].key || group[1].key) : group[2].key)
            return false;
        target.key = key;
        return true;
    }
    bool update(Key key, const Report& report, Time now) noexcept {
        auto* e = find(key);
        if (!e) return false;
        e->state.update(report, now);
        return true;
    }
    void disconnect(Key key) noexcept {
        if (auto* e = find(key)) e->state.disconnect();
    }
    void release(Key key) noexcept {
        if (auto* e = find(key)) *e = Entry{};
    }
    void expire(Time now, std::chrono::milliseconds timeout = std::chrono::milliseconds(250)) noexcept {
        for (auto& group : assignments)
            for (auto& e : group) e.state.expire(now, timeout);
    }
    std::optional<Report> sample(std::size_t player, Part part) const noexcept {
        auto index = static_cast<unsigned>(part);
        if (player >= Players || index >= 3) return std::nullopt;
        return assignments[player][index].state.sample();
    }
};
} // namespace ucl
