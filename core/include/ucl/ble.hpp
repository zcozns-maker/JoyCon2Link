// SPDX-License-Identifier: MIT
#pragma once
#include "core.hpp"

namespace ucl::ble {
enum class Model { Left, Right, Pro };
struct Advertisement { Model model; bool sync; };

// Pass the manufacturer field after the two-byte company ID.
inline std::optional<Advertisement> identify(std::uint16_t company, const Byte* p,
                                              std::size_t n) noexcept {
    if (company != 0x0553 || !p || n < 16 || p[0] != 1 || p[2] != 3 ||
        detail::word(p + 3) != 0x057e) return std::nullopt;
    Model model;
    switch (detail::word(p + 5)) {
        case 0x2067: model = Model::Left; break;
        case 0x2066: model = Model::Right; break;
        case 0x2069: model = Model::Pro; break;
        default: return std::nullopt;
    }
    for (int i = 10; i < 16; ++i)
        if (p[i]) return Advertisement{model, false};
    return Advertisement{model, true};
}

inline constexpr std::array<Byte,12> feature(bool activate) noexcept {
    return {12, 0x91, 1, Byte(activate ? 4 : 2), 0, 4, 0, 0, 255, 0, 0, 0};
}

enum class Phase { Idle, Connecting, Waiting, Activating, Streaming, Retry, End };
enum class Action { None, Connect, Activate, Close };

// Drive from a monotonic clock on the same thread as the transport.
// After Close, discard the old connection before calling tick again.
class Session {
    using Time = std::chrono::steady_clock::time_point;
    Phase phase_ = Phase::Idle;
    Time deadline{}, activated{};
    unsigned retries = 0;
    InputState input;
    std::uint64_t reports_ = 0;
public:
    Phase phase() const noexcept { return phase_; }
    const std::optional<Report>& sample() const noexcept { return input.sample(); }
    std::uint64_t reports() const noexcept { return reports_; }
    void stop() noexcept {
        input.disconnect();
        phase_ = Phase::End;
    }
    void begin(Time now, unsigned retry_limit = 0) noexcept {
        input.disconnect();
        reports_ = 0;
        retries = retry_limit;
        deadline = now;
        phase_ = Phase::Retry;
    }
    void failed(Time now) noexcept {
        if (phase_ == Phase::Idle || phase_ == Phase::End || phase_ == Phase::Retry) return;
        stop();
        if (retries) {
            --retries;
            phase_ = Phase::Retry;
            deadline = now + std::chrono::seconds(2);
        }
    }
    bool selected(Time now) noexcept {
        if (phase_ != Phase::Connecting || now >= deadline) return false;
        phase_ = Phase::Waiting;
        deadline = now + std::chrono::milliseconds(500);
        return true;
    }
    bool receive(const Byte* data, std::size_t size, Time now) noexcept {
        if ((phase_ != Phase::Activating && phase_ != Phase::Streaming) ||
            now < activated || now >= deadline) return false;
        auto sample = decode_common(data, size);
        if (!sample || !input.try_update(*sample, now)) return false;
        ++reports_;
        phase_ = Phase::Streaming;
        deadline = now + std::chrono::seconds(3);
        return true;
    }
    Action tick(Time now) noexcept {
        input.expire(now);
        if (now < deadline) return Action::None;
        switch (phase_) {
            case Phase::Retry:
                phase_ = Phase::Connecting;
                deadline = now + std::chrono::seconds(15);
                return Action::Connect;
            case Phase::Waiting:
                phase_ = Phase::Activating;
                activated = now;
                deadline = now + std::chrono::seconds(5);
                return Action::Activate;
            case Phase::Connecting:
            case Phase::Activating:
            case Phase::Streaming:
                failed(now);
                return Action::Close;
            default: return Action::None;
        }
    }
};
} // namespace ucl::ble
