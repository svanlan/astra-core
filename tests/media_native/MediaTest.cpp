#include "MediaController.h"
#include <QtTest>
#include <QAudioBuffer>
#include <QAudioFormat>
#include <QFile>
#include <QBuffer>
#include <QImage>
#include <QTcpServer>
#include <QTcpSocket>
#include <QTemporaryDir>
#include <QStandardPaths>
#include <cmath>
#include <memory>

class MediaTest : public QObject {
    Q_OBJECT
private slots:
    void sentinelPreservesUserVolume() {
        MediaController media;
        for (const int initial : {0, 25, 50, 75}) {
            media.setVolume(initial);
            auto snapshot = media.captureSentinelState();
            QVERIFY(!snapshot.contains("volume"));
            media.suspendForSentinel();
            QCOMPARE(media.volume(), initial);
            media.setVolume(50);
            // Old in-memory snapshots must not restore a pre-monitoring volume.
            snapshot.insert("volume", initial);
            media.restoreFromSentinel(snapshot);
            QCOMPARE(media.volume(), 50);
            const auto subsequent = media.captureSentinelState();
            media.suspendForSentinel();
            media.restoreFromSentinel(subsequent);
            QCOMPARE(media.volume(), 50);
        }
    }
    void initTestCase() {
        QCoreApplication::setOrganizationName("ASTRA isolated media tests");
        QCoreApplication::setApplicationName("media-probe");
        QStandardPaths::setTestModeEnabled(true);
    }
    void actualPcmSpectrum() {
        MediaController media;
        QAudioFormat format;format.setSampleRate(8000);format.setChannelCount(1);format.setSampleFormat(QAudioFormat::Int16);
        QByteArray bytes(512*2,Qt::Uninitialized);
        auto samples=reinterpret_cast<qint16 *>(bytes.data());
        for(int i=0;i<512;++i)samples[i]=qint16(std::sin(2*M_PI*1000*i/8000)*16000);
        media.processBuffer(QAudioBuffer(bytes,format));
        QCOMPARE(media.spectrum().size(),64);
        int peak=0;
        for(int i=0;i<64;++i){const auto value=media.spectrum()[i].toDouble();QVERIFY(value>=0&&value<=1);if(value>media.spectrum()[peak].toDouble())peak=i;}
        QCOMPARE(peak,15); // Actual 1 kHz PCM -> bin 16 at 8 kHz sample rate.
        QCOMPARE(media.sampleRate(),8000);
    }
    void queueFavoritesAndVoiceHooks() {
        QTemporaryDir directory;
        QSettings::setDefaultFormat(QSettings::IniFormat);
        QSettings::setPath(QSettings::IniFormat,QSettings::UserScope,directory.path());
        CoreClient core;
        QVERIFY(core.configure("http://127.0.0.1:1","Media test","Media","").isEmpty());
        MediaController media;media.attach(&core);
        const QVariantMap source{{"id","test-recording"},{"engine","recording"},{"title","Test source"}};
        media.enqueue(source);media.favorite(source);
        QCOMPARE(media.queue().size(),1);QCOMPARE(media.favorites().size(),1);
        media.setVolume(1000);QCOMPARE(media.volume(),100);
        media.setSpeed(100);QCOMPARE(media.speed(),4.0);
        QVERIFY(media.handleVoiceCommand("pause media"));QVERIFY(!media.playing());
        QVERIFY(!media.handleVoiceCommand("what is Jupiter?"));
        MediaController reopened;reopened.attach(&core);
        QCOMPARE(reopened.queue().size(),1);QCOMPARE(reopened.favorites().size(),1);
        media.favorite(source);QVERIFY(media.favorites().isEmpty());
        QVERIFY(core.configure("http://localhost:1","Media test","Media","").isEmpty());
        QVERIFY(media.queue().isEmpty());QVERIFY(media.favorites().isEmpty());
    }
    void satellitePreparationNavigationAndPlayback() {
        QTemporaryDir directory;
        QSettings::setDefaultFormat(QSettings::IniFormat);
        QSettings::setPath(QSettings::IniFormat,QSettings::UserScope,directory.path());
        QImage image(16,16,QImage::Format_RGB32);image.fill(Qt::green);
        QBuffer encoded;encoded.open(QIODevice::WriteOnly);QVERIFY(image.save(&encoded,"PNG"));
        QTcpServer server;QVERIFY(server.listen(QHostAddress::LocalHost));int reads=0;
        connect(&server,&QTcpServer::newConnection,this,[&]{
            auto socket=server.nextPendingConnection();auto buffer=std::make_shared<QByteArray>();
            connect(socket,&QTcpSocket::readyRead,this,[&,socket,buffer]{
                buffer->append(socket->readAll());if(!buffer->contains("\r\n\r\n"))return;
                const bool frame=buffer->startsWith("GET /v1/observatory/media/");
                const auto body=frame?encoded.data():QByteArray();if(frame)++reads;
                socket->write("HTTP/1.1 "+QByteArray(frame?"200 OK":"401 Unauthorized")+"\r\nContent-Length: "+QByteArray::number(body.size())+"\r\nConnection: close\r\n\r\n"+body);
                socket->disconnectFromHost();
            });
            connect(socket,&QTcpSocket::disconnected,socket,&QObject::deleteLater);
        });
        CoreClient core;QVERIFY(core.configure("http://127.0.0.1:"+QString::number(server.serverPort()),"Loop test","Media","").isEmpty());
        MediaController media;media.attach(&core);media.setSpeed(4);
        QVariantList frames{QVariantMap{{"media",QString(64,'a')},{"observed_at","2026-11-19T10:00:00Z"}},
                            QVariantMap{{"media",QString(64,'b')},{"observed_at","2026-11-19T10:10:00Z"}}};
        media.play({{"id","loop-test"},{"engine","sequence"},{"title","Synthetic satellite contract fixture"},{"frames",frames}});
        core.watchObservatory(false); // Navigation must not cancel the shared player's preparation.
        QTRY_COMPARE_WITH_TIMEOUT(media.state(),QString("Playing"),5000);
        QCOMPARE(reads,2);
        QTRY_COMPARE_WITH_TIMEOUT(media.frameIndex(),1,2000);
        media.pause();QVERIFY(!media.playing());
        media.resume();QCOMPARE(media.state(),QString("Playing"));QCOMPARE(reads,2);
        media.seek(0);QCOMPARE(media.frameIndex(),0);
        media.play({{"id","bad-native-source"},{"engine","radio"},{"stream_url","https://www.youtube.com/watch?v=abcdefghijk"}});
        QCOMPARE(media.state(),QString("Error")); // A watch URL is never handed to QMediaPlayer.
    }
    void realNasaAudioDecodeThroughCoreContract() {
        QFile sample(QStringLiteral(ASTRA_TEST_ROOT)+"/build/jove-solar-2000.mp3");
        if(!sample.open(QIODevice::ReadOnly))QSKIP("Fetch the public NASA recording with the live media check to enable this integration test.");
        const auto data=sample.readAll();QVERIFY(data.startsWith("ID3"));
        QTemporaryDir directory;
        QSettings::setDefaultFormat(QSettings::IniFormat);
        QSettings::setPath(QSettings::IniFormat,QSettings::UserScope,directory.path());
        QTcpServer server;QVERIFY(server.listen(QHostAddress::LocalHost));
        connect(&server,&QTcpServer::newConnection,this,[&]{
            auto socket=server.nextPendingConnection();auto buffer=std::make_shared<QByteArray>();
            connect(socket,&QTcpSocket::readyRead,this,[&,socket,buffer]{
                buffer->append(socket->readAll());if(!buffer->contains("\r\n\r\n"))return;
                const bool audio=buffer->startsWith("GET /v1/media/audio/jove-solar-2000 ");
                const auto body=audio?data:QByteArray();
                socket->write("HTTP/1.1 "+QByteArray(audio?"200 OK":"401 Unauthorized")+"\r\nContent-Length: "+QByteArray::number(body.size())+"\r\nConnection: close\r\n\r\n"+body);
                socket->disconnectFromHost();
            });
            connect(socket,&QTcpSocket::disconnected,socket,&QObject::deleteLater);
        });
        CoreClient core;
        const auto url="http://127.0.0.1:"+QString::number(server.serverPort());
        QVERIFY(core.configure(url,"Decode test","Media","synthetic-media-test-token").isEmpty());
        MediaController media;media.attach(&core);media.setVolume(0);
        media.play({{"id","jove-solar-2000"},{"engine","recording"},{"title","Actual NASA archived receiver audio"}});
        QTRY_VERIFY_WITH_TIMEOUT(media.sampleRate()>0&&media.spectrum().size()==64,15000);
        QVERIFY(media.state()=="Playing"||media.state()=="Paused");
        const auto hasSignal=[&media] { for(const auto &bin:media.spectrum()) if(bin.toDouble()>0) return true; return false; };
        QTRY_VERIFY_WITH_TIMEOUT(hasSignal(),10000);
        media.pause();QVERIFY(!media.playing());
        media.stop();QCOMPARE(media.state(),QString("Stopped"));
    }
};
QTEST_MAIN(MediaTest)
#include "MediaTest.moc"
