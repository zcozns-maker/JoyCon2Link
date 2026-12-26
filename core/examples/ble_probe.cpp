// SPDX-License-Identifier: MIT
#include <ucl/ble_qt.hpp>
#include <ucl/player.hpp>
#include <QCoreApplication>
#include <QBluetoothAddress>
#include <iostream>
#include <csignal>
#include "ble_stream.hpp"
using namespace ucl::ble;
using Agent = QBluetoothDeviceDiscoveryAgent;

static QString name(Model m) {
    return m == Model::Left ? QStringLiteral("left") :
           m == Model::Right ? QStringLiteral("right") : QStringLiteral("pro");
}

static volatile std::sig_atomic_t stopping=0;
static void stop(int) { stopping=1; }

// The caller explicitly requests a model or a left/right pair. Do not
// connect until the entire scan has produced exactly one of each.
static int stream(QCoreApplication& app,const QString& mode) {
    using namespace std::chrono_literals;
    std::signal(SIGINT,stop);
    std::signal(SIGTERM,stop);
    Agent scanner;
    scanner.setLowEnergyDiscoveryTimeout(8000);
    const int count=mode=="pair"?2:1;
    std::array<QtConnection,2> links;
    std::array<Output,2> output;
    bool started=false;
    QTimer watch;
    watch.setTimerType(Qt::PreciseTimer);
    QObject::connect(&scanner,&Agent::errorOccurred,&app,[&](Agent::Error){app.exit(1);});
    QObject::connect(&scanner,&Agent::finished,&app,[&] {
        if(started) return;
        std::array<QBluetoothDeviceInfo,2> targets;
        for(int i=0;i<count;++i) {
            const QString wanted=count==1?mode:(i==0?QStringLiteral("left"):QStringLiteral("right"));
            int matches=0;
            for(const auto& d:scanner.discoveredDevices()) {
                auto ad=identify(d);
                if(ad && ad->sync && name(ad->model)==wanted) {targets[i]=d;++matches;}
            }
            if(matches!=1) return app.exit(3);
        }
        for(int i=0;i<count;++i) if(!links[i].start(targets[i],3)) return app.exit(3);
        started=true;
    });
    QObject::connect(&watch,&QTimer::timeout,&app,[&] {
        if(stopping || !std::cout) return app.exit(0);
        if(!started) return;
        int ended=0;
        for(int i=0;i<count;++i) {
            const auto& session=links[i].state();
            output[i].update(std::cout,i+1,session);
            if(session.phase()==Phase::End) ++ended;
        }
        if(ended==count) app.exit(4);
    });
    QTimer::singleShot(15000,&app,[&] { if(!started) app.exit(5); });
    QTimer::singleShot(0,&app,[&] { scanner.start(Agent::LowEnergyMethod); });
    watch.start(4);
    int code=app.exec();
    for(int i=0;i<count;++i) {
        output[i].clear(std::cout,i+1);
        links[i].stop();
    }
    return code;
}

int main(int argc, char** argv) {
    QCoreApplication app(argc, argv);
    auto args = app.arguments();
    QtConnection connection;
    if (args.size() == 2 && args[1] == "--self-test") {
        QBluetoothDeviceInfo device(QBluetoothAddress(quint64(1)), "test", 0);
        device.setManufacturerData(0x0553, QByteArray::fromHex("0100037e056720000000000000000001"));
        if (!identify(device) || connection.start(device)) return 1;
        QBluetoothDeviceInfo sync(QBluetoothAddress(quint64(2)), "test", 0);
        sync.setManufacturerData(0x0553, QByteArray::fromHex("0100037e056720000000000000000000"));
        if (!connection.start(sync) || connection.start(sync)) return 1;
        connection.stop(); // No event loop entered, no radio calls.
        return connection.state().phase() == Phase::End ? 0 : 1;
    }
    if(args.size()==3 && args[1]=="--stream" &&
       (args[2]=="left" || args[2]=="right" || args[2]=="pair" || args[2]=="pro"))
        return stream(app,args[2]);
    const bool read = args.size() == 3 && args[1] == "--read" &&
        (args[2] == "left" || args[2] == "right" || args[2] == "pro");
    if (args.size() != 1 && !read) {
        std::cerr << "Usage: ucl_ble_probe [--read left|right|pro] [--stream left|right|pair|pro]\n";
        return 2;
    }
    Agent scanner;
    scanner.setLowEnergyDiscoveryTimeout(8000);
    QTimer watch;
    QObject::connect(&watch, &QTimer::timeout, &app, [&] {
        if (connection.state().phase() == Phase::End) {
            std::cerr << connection.lastError().toStdString() << '\n';
            app.exit(4);
        } else if (connection.state().sample()) {
            watch.stop();
            QTimer::singleShot(5000, &app, [&] {
                auto& state = connection.state();
                std::cout << "Reports: " << state.reports() << '\n';
                app.exit(state.sample() && state.reports() > 1 ? 0 : 5);
            });
        }
    });
    QObject::connect(&scanner, &Agent::errorOccurred, &app, [&](Agent::Error) {
        std::cerr << scanner.errorString().toStdString() << '\n';
        app.exit(1);
    });
    QObject::connect(&scanner, &Agent::finished, &app, [&] {
        int matches = 0;
        QBluetoothDeviceInfo target;
        for (auto device : scanner.discoveredDevices()) {
            auto ad = identify(device);
            if (!ad) continue;
            std::cout << name(ad->model).toStdString() << (ad->sync ? " SYNC" : " busy") << '\n';
            if (read && ad->sync && name(ad->model) == args[2]) {
                ++matches;
                target = device;
            }
        }
        if (!read) return app.exit(0);
        if (matches != 1 || !connection.start(target)) {
            std::cerr << "Need exactly one matching device in SYNC mode\n";
            return app.exit(3);
        }
        watch.start(20);
    });
    QTimer::singleShot(0, &app, [&] { scanner.start(Agent::LowEnergyMethod); });
    QTimer::singleShot(40000, &app, [&] { app.exit(5); });
    return app.exec();
}
