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
    struct Route { Key key; std::uint64_t generation; };
    using Time = std::chrono::steady_clock::time_point;
private:
    struct Entry {
        Key key{};
        InputState state{};
        std::uint64_t owner{};
        bool routed{};
        std::optional<Time> earliest;

        bool accept(const Report& report, Time now) noexcept {
            if (earliest && now < *earliest) return false;
            state.update(report, now);
            earliest = now;
            return true;
        }
        void reset_input() noexcept {
            state.disconnect();
            earliest.reset();
        }
    };
    std::array<std::array<Entry,3>, Players> assignments{};
    std::uint64_t next_generation = 1;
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
        if (!e || e->routed) return false;
        return e->accept(report, now);
    }
    // The host maps all aliases of one physical hand to one key. Only the
    // selected input path receives this token. Keep it with that connection.
    std::optional<Route> claim(Key key) noexcept {
        auto* e = find(key);
        if (!e || e->owner || !next_generation) return std::nullopt;
        e->reset_input();
        e->routed = true;
        e->owner = next_generation++;
        return Route{key, e->owner};
    }
    bool submit(Route route, const Report& report, Time now) noexcept {
        auto* e = find(route.key);
        if (!e || !route.generation || e->owner != route.generation) return false;
        return e->accept(report, now);
    }
    // Switch only when the replacement's first complete report is ready.
    // Old callbacks cannot close the replacement or overwrite its sample.
    [[nodiscard]] std::optional<Route> handoff(Route current, const Report& first,
                                                Time now) noexcept {
        auto* e = find(current.key);
        if (!e || !current.generation || e->owner != current.generation ||
            !next_generation || !e->accept(first, now)) return std::nullopt;
        e->owner = next_generation++;
        return Route{current.key, e->owner};
    }
    bool close(Route route) noexcept {
        auto* e = find(route.key);
        if (!e || !route.generation || e->owner != route.generation) return false;
        e->reset_input();
        e->owner = 0;
        return true;
    }
    void disconnect(Key key) noexcept {
        if (auto* e = find(key)) {
            e->owner = 0;
            e->reset_input();
        }
    }
    void release(Key key) noexcept {
        if (auto* e = find(key)) *e = Entry{};
    }
    void expire(Time now, std::chrono::milliseconds timeout = std::chrono::milliseconds(250)) noexcept {
        for (auto& group : assignments)
            for (auto& e : group)
                if (e.state.expire(now, timeout)) e.earliest = now;
    }
    std::optional<Report> sample(std::size_t player, Part part) const noexcept {
        auto index = static_cast<unsigned>(part);
        if (player >= Players || index >= 3) return std::nullopt;
        return assignments[player][index].state.sample();
    }
};
} // namespace ucl
