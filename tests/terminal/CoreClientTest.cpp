#include "CoreClient.h"
#include <QtTest>
#include <QTcpServer>
#include <QTcpSocket>
#include <QTemporaryDir>
#include <QBuffer>
#include <QImage>
#include <QJsonDocument>
#include <QJsonArray>
#include <QStandardPaths>
#include <memory>

class CoreClientTest : public QObject {
    Q_OBJECT
private slots:
    void observatoryCacheFavoritesAndServerIsolation() {
        QTemporaryDir settings;
        QVERIFY(settings.isValid());
        QCoreApplication::setOrganizationName("ASTRA tests");
        QCoreApplication::setApplicationName("isolated-observatory-terminal");
        QStandardPaths::setTestModeEnabled(true);
        QSettings::setDefaultFormat(QSettings::IniFormat);
        QSettings::setPath(QSettings::IniFormat, QSettings::UserScope, settings.path());
        const QString key(64, 'a');
        const QVariantMap item{{"id", "synthetic-earth"}, {"title", "Test Earth"}, {"thumbnail", key}, {"full", key}};
        const auto catalog = QJsonDocument(QJsonObject{{"items", QJsonArray{QJsonObject::fromVariantMap(item)}},
            {"sources", QJsonArray{}}, {"fetched_at", "2026-11-18T10:00:00Z"}}).toJson();
        QImage image(32, 32, QImage::Format_RGB32);
        image.fill(Qt::red);
        QBuffer encoded;
        encoded.open(QIODevice::WriteOnly);
        QVERIFY(image.save(&encoded, "PNG"));
        QTcpServer server;
        QVERIFY(server.listen(QHostAddress::LocalHost));
        const QString address = "http://127.0.0.1:" + QString::number(server.serverPort());
        int imageReads = 0;
        connect(&server, &QTcpServer::newConnection, this, [&] {
            auto socket = server.nextPendingConnection();
            auto buffer = std::make_shared<QByteArray>();
            connect(socket, &QTcpSocket::readyRead, this, [&, socket, buffer] {
                buffer->append(socket->readAll());
                if (!buffer->contains("\r\n\r\n")) return;
                QByteArray payload;
                if (buffer->startsWith("GET /v1/observatory/catalog ")) payload = catalog;
                if (buffer->startsWith("GET /v1/observatory/media/")) { payload = encoded.data(); ++imageReads; }
                const QByteArray status = payload.isEmpty() ? "401 Unauthorized" : "200 OK";
                socket->write("HTTP/1.1 " + status + "\r\nContent-Length: " + QByteArray::number(payload.size())
                              + "\r\nConnection: close\r\n\r\n" + payload);
                socket->disconnectFromHost();
            });
            connect(socket, &QTcpSocket::disconnected, socket, &QObject::deleteLater);
        });
        QString identity, local;
        {
            CoreClient client;
            QVERIFY(client.configure(address, "Observatory test", "Media", "synthetic-test-token-only").isEmpty());
            identity = client.terminalId();
            client.refreshObservatory();
            QTRY_VERIFY(!client.observatoryBusy());
            QCOMPARE(client.observatory().value("items").toList().size(), 1);
            client.favoriteObservation(item);
            QCOMPARE(client.observationFavorites().size(), 1);
            QSignalSpy ready(&client, &CoreClient::observationImageReady);
            QVERIFY(client.observationImage(key).isEmpty());
            QTRY_COMPARE(ready.count(), 1);
            QVERIFY(ready.first().at(2).toString().isEmpty());
            local = ready.first().at(1).toString();
            QVERIFY(QFile::exists(QUrl(local).toLocalFile()));
            QCOMPARE(client.observationImage(key), local);
            QCOMPARE(imageReads, 1);
            QFile damaged(QUrl(local).toLocalFile());
            QVERIFY(damaged.open(QIODevice::WriteOnly | QIODevice::Truncate));
            damaged.write("damaged image cache");
            damaged.close();
            QVERIFY(client.observationImage(key, true).isEmpty());
            QTRY_COMPARE(ready.count(), 2);
            QVERIFY(ready.last().at(2).toString().isEmpty());
            QCOMPARE(imageReads, 2);
            QVERIFY(client.observationImage("../not-a-media-key").isEmpty());
        }
        server.close();
        CoreClient reopened;
        QCOMPARE(reopened.terminalId(), identity);
        QCOMPARE(reopened.observationFavorites().size(), 1);
        QCOMPARE(reopened.observatory().value("items").toList().size(), 1);
        QVERIFY(reopened.observatory().value("items").toList().first().toMap().value("stale").toBool());
        QCOMPARE(reopened.observationImage(key), local); // Offline startup needs no network for cached imagery.
        QVERIFY(reopened.configure("http://localhost:1", "Observatory test", "Media", "").isEmpty());
        QVERIFY(reopened.observationFavorites().isEmpty());
        QVERIFY(reopened.observatory().isEmpty());
        QCOMPARE(reopened.terminalId(), identity);
    }
    void persistenceAndOriginIsolation() {
        QTemporaryDir settings;
        QVERIFY(settings.isValid());
        QCoreApplication::setOrganizationName("ASTRA tests");
        QCoreApplication::setApplicationName("isolated-terminal");
        QSettings::setDefaultFormat(QSettings::IniFormat);
        QSettings::setPath(QSettings::IniFormat, QSettings::UserScope, settings.path());
        QTcpServer server;
        QVERIFY(server.listen(QHostAddress::LocalHost));
        const QString address = "http://127.0.0.1:" + QString::number(server.serverPort());
        QList<QByteArray> requests;
        connect(&server, &QTcpServer::newConnection, this, [&] {
            auto socket = server.nextPendingConnection();
            auto buffer = std::make_shared<QByteArray>();
            connect(socket, &QTcpSocket::readyRead, this, [&, socket, buffer] {
                buffer->append(socket->readAll());
                if (!buffer->contains("\r\n\r\n")) return;
                requests.append(*buffer);
                socket->write("HTTP/1.1 401 Unauthorized\r\nContent-Length: 0\r\nConnection: close\r\n\r\n");
                socket->disconnectFromHost();
            });
            connect(socket, &QTcpSocket::disconnected, socket, &QObject::deleteLater);
        });
        QString identity;
        {
            CoreClient client;
            identity = client.terminalId();
            QVERIFY(!identity.isEmpty());
            QVERIFY(client.configure(address + "/", "Test", "Command", "synthetic-test-token-only").isEmpty());
            QTRY_VERIFY(!requests.isEmpty());
            QVERIFY(requests.last().contains("Authorization: Bearer synthetic-test-token-only"));
            QTRY_VERIFY(!client.connected());
            auto count = requests.size();
            QVERIFY(client.configure(address, "Test", "Command", "").isEmpty());
            QTRY_VERIFY(requests.size() > count);
            QVERIFY(requests.last().contains("Authorization: Bearer synthetic-test-token-only"));
            // Repeated network/authentication failures do not discard the session token.
            count = requests.size();
            client.reconnect();
            QTRY_VERIFY(requests.size() > count);
            QVERIFY(requests.last().contains("Authorization: Bearer synthetic-test-token-only"));
            QVERIFY(client.forgetCredentials().isEmpty());
            QVERIFY(!client.connected());
            count = requests.size();
            QVERIFY(client.configure(address, "Test", "Command", "").isEmpty());
            QTRY_VERIFY(requests.size() > count);
            QVERIFY(!requests.last().contains("Authorization:"));
            QVERIFY(client.configure(address, "Test", "Command", "synthetic-test-token-only").isEmpty());
            const QString changed = "http://localhost:" + QString::number(server.serverPort());
            count = requests.size();
            QVERIFY(client.configure(changed, "Test", "Command", "").isEmpty());
            QTRY_VERIFY(requests.size() > count);
            QVERIFY(!requests.last().contains("Authorization:"));
            QCOMPARE(client.terminalId(), identity);
        }
        CoreClient reopened;
        QCOMPARE(reopened.terminalId(), identity);
        QCOMPARE(reopened.terminalName(), QString("Test"));
        QVERIFY(!reopened.address().isEmpty());
        QSettings persisted;
        QVERIFY(!persisted.allKeys().join(' ').contains("token", Qt::CaseInsensitive));
        QFile file(persisted.fileName());
        QVERIFY(file.open(QIODevice::ReadOnly));
        QVERIFY(!file.readAll().contains("synthetic-test-token-only"));
    }
};
QTEST_GUILESS_MAIN(CoreClientTest)
#include "CoreClientTest.moc"
