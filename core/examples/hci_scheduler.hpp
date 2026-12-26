// SPDX-License-Identifier: MIT
// UCL contributors. Bluetooth Core Vol 4 Part E, sections 4.4, 7.7.14 and 7.7.15.
// One in-flight command per worker. ACL credits remain with the connection owner.
#pragma once
#include <chrono>
#include <condition_variable>
#include <mutex>
#include <vector>

namespace ucl {
class Scheduler {
    using Clock=std::chrono::steady_clock;
    std::mutex lock;
    std::condition_variable changed;
    unsigned credits=1;
    int pending=-1;
    bool closed=false;
    Clock::time_point deadline{};
public:
    bool reserve(unsigned opcode) {
        std::unique_lock guard(lock);
        if (!changed.wait_for(guard,std::chrono::seconds(3),[&]{
            return closed || (credits && pending<0);
        }) || closed) return false;
        --credits;
        pending=int(opcode);
        deadline=Clock::now()+std::chrono::seconds(3);
        return true;
    }
    bool expired() {
        std::lock_guard guard(lock);
        return pending>=0 && Clock::now()>=deadline;
    }
    void finish() {
        std::lock_guard guard(lock);
        closed=true;
        changed.notify_all();
    }
    bool event(const std::vector<unsigned char>& p) {
        if (p.size()<3 || p[0]!=4 || p.size()!=3u+p[2]) return false;
        if (p[1]!=14 && p[1]!=15) return true;
        unsigned i=p[1]==14?3:4;
        if (p.size()<i+3) return false;
        int opcode=p[i+1]+256*p[i+2];
        std::lock_guard guard(lock);
        if (opcode && opcode!=pending) return true; // late event from before claim
        if (opcode) pending=-1;
        credits=p[i];
        changed.notify_all();
        return true;
    }
};
}
