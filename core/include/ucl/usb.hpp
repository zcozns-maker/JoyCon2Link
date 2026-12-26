// SPDX-License-Identifier: MIT
#pragma once
#include "core.hpp"
#include <memory>
#include <string>
#include <vector>

namespace ucl::usb {
enum class Hand { left, right };
enum class Event { idle, input, expired, disconnected, invalid };
struct Device {
    Hand hand;
    std::string path; // OS handle locator. Do not publish or persist across boots.
};

// Enumerates Nintendo charging-grip HID interfaces. Results may require user access.
std::vector<Device> enumerate();

class Stream {
    Hand hand;
    UsbDecoder decoder;
    InputState state;
public:
    explicit Stream(Hand side) : hand(side) {}
    using Time = std::chrono::steady_clock::time_point;
    Event accept(const Byte* data, std::size_t n, Time now) {
        // The per-hand decoder advances its counter as it parses.
        if (!state.can_update(now)) return Event::invalid;
        if (data && n && ((data[0]==5 && n==64) ||
            (data[0]==(hand==Hand::left ? 7 : 8) && n>=9))) {
            if (auto r = decoder.decode(data,n)) {
                state.update(*r,now);
                return Event::input;
            }
        }
        return state.expire(now) ? Event::expired : Event::invalid;
    }
    Event tick(Time now) { return state.expire(now) ? Event::expired : Event::idle; }
    void reset() { state.disconnect(); decoder.reset(); }
    const std::optional<Report>& sample() const { return state.sample(); }
};

// Single-threaded ownership. Open on a device worker and call poll regularly.
class Connection {
    struct Impl;
    std::unique_ptr<Impl> impl;
    Stream stream;
public:
    // Throws std::system_error or std::runtime_error on access/identity failure.
    explicit Connection(const Device&);
    ~Connection();
    Connection(const Connection&) = delete;
    Connection& operator=(const Connection&) = delete;
    Event poll();
    const std::optional<Report>& sample() const { return stream.sample(); }
};
} // namespace ucl::usb
