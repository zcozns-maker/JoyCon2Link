// SPDX-License-Identifier: MIT
#include <ucl/ble_qt.hpp>
#include <ucl/player.hpp>
#include <QCoreApplication>
#include <QBluetoothAddress>
#include <iostream>
using namespace ucl::ble;
using Agent = QBluetoothDeviceDiscoveryAgent;

static QString name(Model m) {
    return m == Model::Left ? QStringLiteral("left") :
           m == Model::Right ? QStringLiteral("right") : QStringLiteral("pro");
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
    const bool read = args.size() == 3 && args[1] == "--read" &&
        (args[2] == "left" || args[2] == "right" || args[2] == "pro");
    if (args.size() != 1 && !read) {
        std::cerr << "Usage: ucl_ble_probe [--read left|right|pro]\n";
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
