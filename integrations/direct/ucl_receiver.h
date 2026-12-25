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
    int side{}, slot{};
    float trigger{};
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
    std::array<Clock::time_point,8> seen{};
    std::array<std::uint64_t,8> stamp{};
    Clock::time_point ack{};
    std::array<Udp::endpoint,2> hands{};
    std::array<std::uint16_t,2> sequences{};
    std::function<void(const Frame&)> publish;
    std::jthread thread;

    void Receive() {
        socket.async_receive_from(boost::asio::buffer(data),from,[this](Error ec,std::size_t n) {
            if (!ec && from.address().is_loopback() && !std::memcmp(data.data(),"J2LK",4)
                && ((n==52 && data[4]==1 && data[7]==0) ||
                    (n==56 && data[4]==2 && data[7]>=1 && data[7]<=3))
                && data[5]<2 && (data[6]==0 || data[6]==1 || data[6]==3)
                ) {
                Process();
            }
            // A returning player can renegotiate without a P1 frame or any input changes.
            if (!ec && n==8 && from.address().is_loopback() &&
                !std::memcmp(data.data(),"UCL-4P/?",8)) {
                Error error;
                socket.send_to(boost::asio::buffer("UCL-4P/2",8),from,0,error);
            }
            if (!io.stopped()) Receive();
        });
    }
    void Process() {
        const auto now = Clock::now();
        const auto i = data[7]*2 + data[5];
        const auto time = Read<std::uint64_t>(&data[8]);
        if (time <= stamp[i]) return;
        Frame frame{};
        frame.side=data[5];
        frame.slot=data[7];
        frame.connected = (data[6]&1)!=0;
        frame.motion = (data[6]&2)!=0;
        if (frame.connected) {
            if (frame.slot) {
                frame.trigger=Read<float>(&data[52]);
                if (!std::isfinite(frame.trigger) || frame.trigger<0 || frame.trigger>1) return;
            }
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
        if (!frame.slot) hands[i]=frame.connected ? from : Udp::endpoint{};
        publish(frame);
        if (now-ack >= std::chrono::milliseconds(200)) {
            Error ec;
            socket.send_to(boost::asio::buffer("UCL-OK/1",8),from,0,ec);
            socket.send_to(boost::asio::buffer("UCL-4P/2",8),from,0,ec);
            ack=now;
        }
    }
    void Watch() {
        timer.expires_after(std::chrono::milliseconds(20));
        timer.async_wait([this](Error ec) {
            if (ec) return;
            for (int i=0;i<8;++i) {
                if (seen[i]!=Clock::time_point{} && Clock::now()-seen[i]>=std::chrono::milliseconds(250)) {
                    seen[i]={}; // Keep timestamp to reject delayed frames after timeout.
                    publish(Frame{i%2,i/2});
                }
            }
            Watch();
        });
    }
public:
    // Serialize feedback with receive and timeout handling on the socket thread.
    void Rumble(int side, std::array<float,4> values) {
        if (side<0 || side>1) return;
        boost::asio::post(io,[this,side,values,queued=Clock::now()] {
            if (!hands[side].port() || Clock::now()-seen[side]>=std::chrono::milliseconds(250) ||
                Clock::now()-queued>=std::chrono::milliseconds(50)) return;
            std::array<unsigned char,28> packet{'J','2','L','R',1,
                static_cast<unsigned char>(side),0,0,180,0,0,0};
            const auto seq=++sequences[side];
            std::memcpy(packet.data()+6,&seq,2);
            std::memcpy(packet.data()+12,values.data(),16);
            Error ec;
            socket.send_to(boost::asio::buffer(packet),hands[side],0,ec);
        });
    }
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
