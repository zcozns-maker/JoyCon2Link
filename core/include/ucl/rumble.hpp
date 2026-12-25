// SPDX-License-Identifier: MIT
#pragma once
#include "core.hpp"

namespace ucl {
// One instance per connected motor, driven by the host's transport thread.
// Packet layout and amplitudes come from ucl::rumble (see Core credits).
class RumbleStream {
public:
    using Time = std::chrono::steady_clock::time_point;
    using Packet = std::array<Byte, 17>;
    static constexpr std::chrono::milliseconds refresh{12};

    explicit RumbleStream(Motor motor = Motor::JoyCon) noexcept : motor_(motor) {}

    // Replacing an effect must not postpone the next refresh indefinitely.
    void set(int high, int low, Time until) noexcept {
        high_ = high;
        low_ = low;
        deadline_ = until;
        requested_ = true;
    }

    [[nodiscard]] std::optional<Packet> poll(Time now) noexcept {
        if (!requested_) return std::nullopt;
        if (now >= deadline_ || (high_ <= 0 && low_ <= 0)) {
            // Drop effects which expired before their first write.
            requested_ = false;
            if (!playing_) return std::nullopt;
            return stop();
        }
        if (playing_ && now - last_ < refresh) return std::nullopt;
        playing_ = true;
        last_ = now;
        return rumble(++counter_, high_, low_, motor_);
    }

    // Always emit an explicit stop, including after a failed write.
    [[nodiscard]] Packet stop() noexcept {
        playing_ = requested_ = false;
        return rumble(++counter_, 0, 0, motor_);
    }

    // A lost connection cannot accept writes. Discard all pending feedback.
    void disconnect() noexcept {
        playing_ = requested_ = false;
        counter_ = 0;
    }

private:
    Motor motor_;
    Byte counter_ = 0;
    int high_ = 0, low_ = 0;
    bool requested_ = false, playing_ = false;
    Time last_{}, deadline_{};
};
} // namespace ucl
