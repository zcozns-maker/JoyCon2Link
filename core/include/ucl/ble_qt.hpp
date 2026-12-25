// SPDX-License-Identifier: MIT
#pragma once
#include "ble.hpp"
#include <QBluetoothDeviceDiscoveryAgent>
#include <QBluetoothUuid>
#include <QLowEnergyController>
#include <QLowEnergyService>
#include <QLowEnergyCharacteristic>
#include <QLowEnergyDescriptor>
#include <QTimer>

namespace ucl::ble {
inline std::optional<Advertisement> identify(const QBluetoothDeviceInfo& info) {
    auto data = info.manufacturerData(0x0553);
    return identify(0x0553, reinterpret_cast<const Byte*>(data.constData()), data.size());
}

// One event-loop-bound connection per controller. Poll state() on its thread.
class QtConnection final : public QObject {
    using Clock = std::chrono::steady_clock;
    Session session;
    QTimer timer;
    QBluetoothDeviceInfo device;
    QLowEnergyController* link = nullptr;
    QLowEnergyService* input = nullptr;
    QLowEnergyService* output = nullptr;
    QLowEnergyCharacteristic rx, tx;
    bool subscribing = false;
    QString reason;

    void closeLink() {
        auto* old = link;
        link = nullptr;
        input = output = nullptr;
        rx = {};
        tx = {};
        subscribing = false;
        if (old) {
            old->disconnectFromDevice();
            old->deleteLater();
        }
    }
    void fail(const QString& error) {
        reason = error;
        session.failed(Clock::now());
        closeLink();
        if (session.phase() == Phase::End) timer.stop();
    }
    void writeFeature(bool activate) {
        auto bytes = feature(activate);
        output->writeCharacteristic(tx,
            QByteArray(reinterpret_cast<const char*>(bytes.data()), int(bytes.size())),
            QLowEnergyService::WriteWithoutResponse);
    }
    void inspect(QLowEnergyService* service) {
        if (subscribing || service->state() != QLowEnergyService::RemoteServiceDiscovered) return;
        const QBluetoothUuid inId(QStringLiteral("ab7de9be-89fe-49ad-828f-118f09df7fd2"));
        const QBluetoothUuid outId(QStringLiteral("649d4ac9-8eb7-4e6c-af44-1ea54fe5f005"));
        auto in = service->characteristic(inId);
        auto out = service->characteristic(outId);
        if (in.isValid() && in.properties().testFlag(QLowEnergyCharacteristic::Notify)) {
            input = service;
            rx = in;
        }
        if (out.isValid() && out.properties().testFlag(QLowEnergyCharacteristic::WriteNoResponse)) {
            output = service;
            tx = out;
        }
        if (!input || !output) return;
        const auto descriptor = rx.clientCharacteristicConfiguration();
        if (!descriptor.isValid()) return fail(QStringLiteral("Missing notification descriptor"));
        subscribing = true;
        auto* current = link;
        connect(input, &QLowEnergyService::characteristicChanged, this,
            [this,current](const QLowEnergyCharacteristic& c, const QByteArray& value) {
                if (current == link && c == rx &&
                    session.receive(reinterpret_cast<const Byte*>(value.constData()),
                                    value.size(), Clock::now())) reason.clear();
            });
        connect(input, &QLowEnergyService::descriptorWritten, this,
            [this,current,descriptor](const QLowEnergyDescriptor& d, const QByteArray& value) {
                if (current != link || d != descriptor ||
                    session.phase() != Phase::Connecting) return;
                if (value != QLowEnergyCharacteristic::CCCDEnableNotification)
                    return fail(QStringLiteral("Notifications declined"));
                writeFeature(false);
                if (current == link) session.selected(Clock::now());
            });
        input->writeDescriptor(descriptor, QLowEnergyCharacteristic::CCCDEnableNotification);
    }
    void openLink() {
        link = QLowEnergyController::createCentral(device, this);
        if (!link) return fail(QStringLiteral("No Bluetooth central"));
        auto* current = link;
        connect(link, &QLowEnergyController::connected, this, [this,current] {
            if (current == link) current->discoverServices();
        });
        connect(link, &QLowEnergyController::errorOccurred, this,
            [this,current](QLowEnergyController::Error) {
                if (current == link) fail(current->errorString());
            });
        connect(link, &QLowEnergyController::disconnected, this, [this,current] {
            if (current == link) fail(QStringLiteral("Disconnected"));
        });
        connect(link, &QLowEnergyController::discoveryFinished, this, [this,current] {
            const auto inputId = QBluetoothUuid(QStringLiteral("ab7de9be-89fe-49ad-828f-118f09df7fd0"));
            if (current != link) return;
            const auto ids = current->services();
            if (!ids.contains(inputId)) return fail(QStringLiteral("No controller input service"));
            for (const auto& id : ids) {
                if (current != link || subscribing) break;
                auto* s = current->createServiceObject(id, current);
                if (!s) continue;
                connect(s, &QLowEnergyService::stateChanged, this,
                    [this,current,s](QLowEnergyService::ServiceState) {
                        if (current == link) inspect(s);
                    });
                connect(s, &QLowEnergyService::errorOccurred, this,
                    [this,current,s](QLowEnergyService::ServiceError) {
                        if (current == link && (s == input || s == output))
                            fail(QStringLiteral("Controller GATT request failed"));
                    });
                if (s->state() == QLowEnergyService::RemoteService)
                    s->discoverDetails(QLowEnergyService::SkipValueDiscovery);
                else inspect(s);
            }
        });
        current->connectToDevice();
    }
    void poll() {
        switch (session.tick(Clock::now())) {
            case Action::Connect: openLink(); break;
            case Action::Activate: writeFeature(true); break;
            case Action::Close:
                reason = QStringLiteral("Controller setup or input timed out");
                closeLink();
                if (session.phase() == Phase::End) timer.stop();
                break;
            default: break;
        }
    }
public:
    QtConnection() {
        timer.setInterval(10);
        connect(&timer, &QTimer::timeout, this, [this] { poll(); });
    }
    ~QtConnection() override { stop(); }
    bool start(const QBluetoothDeviceInfo& info, unsigned retries = 0) {
        const auto adv = identify(info);
        if (!info.isValid() || !adv || !adv->sync || timer.isActive()) return false;
        device = info;
        reason.clear();
        session.begin(Clock::now(), retries);
        timer.start();
        return true;
    }
    void stop() {
        timer.stop();
        session.stop();
        closeLink();
    }
    const Session& state() const noexcept { return session; }
    QString lastError() const { return reason; }
};
} // namespace ucl::ble
