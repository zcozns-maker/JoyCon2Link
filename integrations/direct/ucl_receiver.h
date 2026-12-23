// SPDX-License-Identifier: MIT
#pragma once
#include <array>
#include <bit>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <functional>
#include <thread>
#include <utility>
#include <boost/asio.hpp>

namespace UclWire {
using Clock = std::chrono::steady_clock;
using Udp = boost::asio::ip::udp;
struct Frame {
    int side{};
    bool connected{}, motion{};
    std::uint32_t buttons{};
    std::array<float,8> axes{};
    std::uint64_t delta{};
};

template<class T>
T Read(const unsigned char* p) {
    static_assert(std::endian::native == std::endian::little);
    T v;
    std::memcpy(&v,p,sizeof(v));
    return v;
}

class Receiver {
    using Error = boost::system::error_code;
    boost::asio::io_context io;
    Udp::socket socket{io};
    Udp::endpoint from;
    boost::asio::steady_timer timer{io};
    std::array<unsigned char,128> data{};
    std::array<Clock::time_point,2> seen{};
    std::array<std::uint64_t,2> stamp{};
    Clock::time_point ack{};
    std::function<void(const Frame&)> publish;
    std::jthread thread;

    void Receive() {
        socket.async_receive_from(boost::asio::buffer(data),from,[this](Error ec,std::size_t n) {
            if (!ec && from.address().is_loopback() && n==52 && !std::memcmp(data.data(),"J2LK",4)
                && data[4]==1 && data[5]<2 && (data[6]==0 || data[6]==1 || data[6]==3)
                && data[7]==0) {
                Process();
            }
            if (!io.stopped()) Receive();
        });
    }
    void Process() {
        const auto now = Clock::now();
        const auto i = data[5];
        const auto time = Read<std::uint64_t>(&data[8]);
        if (time <= stamp[i]) return;
        Frame frame{};
        frame.side=i;
        frame.connected = (data[6]&1)!=0;
        frame.motion = (data[6]&2)!=0;
        if (frame.connected) {
            frame.buttons=Read<std::uint32_t>(&data[16]);
            for (std::size_t j=0;j<(frame.motion?8u:2u);++j) {
                const float v = Read<float>(&data[20+4*j]);
                if (!std::isfinite(v) || std::abs(v) > (j<2 ? 1.01f : 128.f)) return;
                frame.axes[j]=v;
            }
            if (stamp[i] && time-stamp[i]<=50000) frame.delta=time-stamp[i];
        }
        stamp[i]=time;
        seen[i]=now;
        publish(frame);
        if (now-ack >= std::chrono::milliseconds(200)) {
            Error ec;
            socket.send_to(boost::asio::buffer("UCL-OK/1",8),from,0,ec);
            ack=now;
        }
    }
    void Watch() {
        timer.expires_after(std::chrono::milliseconds(20));
        timer.async_wait([this](Error ec) {
            if (ec) return;
            for (int i=0;i<2;++i) {
                if (stamp[i] && Clock::now()-seen[i]>=std::chrono::milliseconds(250)) {
                    stamp[i]=0;
                    publish(Frame{i});
                }
            }
            Watch();
        });
    }
public:
    bool Start(std::uint16_t port,std::function<void(const Frame&)> callback) {
        Error ec;
        socket.open(Udp::v4(),ec);
        if (ec) return false;
        socket.bind({boost::asio::ip::address_v4::loopback(),port},ec);
        if (ec) return false;
        publish=std::move(callback);
        Receive();
        Watch();
        thread=std::jthread([this]{io.run();});
        return true;
    }
    ~Receiver() {
        io.stop();
        if (thread.joinable()) thread.join();
    }
};
} // namespace UclWire
