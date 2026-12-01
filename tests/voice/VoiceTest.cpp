#include "VoiceController.h"
#include <QtTest>
#include <QTcpServer>
#include <QTcpSocket>
#include <QTemporaryDir>
#include <QJsonDocument>
#include <QJsonArray>
#include <QUuid>

class Server : public QTcpServer {
public:
    QPointer<QTcpSocket> pending;
    QJsonObject payload;
    QString pendingPath;
    bool cloud = true;
    bool acceptingRegistration = true;
    int registrations = 0, homeReads = 0;
    QString mode = "AUTO";
    int turns = 0, speech = 0, claims = 0, transcriptions = 0;
    QString transcript = "ASTRA, turn off the bedroom lights.";
    QString claim = QUuid::createUuid().toString(QUuid::WithoutBraces);
    Server() {
        connect(this,&QTcpServer::newConnection,this,[this]{
            auto socket=nextPendingConnection();
            auto data=std::make_shared<QByteArray>();
            connect(socket,&QTcpSocket::readyRead,this,[this,socket,data]{
                data->append(socket->readAll());
                const auto split=data->indexOf("\r\n\r\n");if(split<0)return;
                const auto head=data->left(split);const auto lines=head.split('\n');int length=0;
                for(const auto &line:lines)if(line.toLower().startsWith("content-length:"))length=line.mid(15).trimmed().toInt();
                if(data->size()<split+4+length)return;
                const auto path=QString::fromUtf8(lines.first().split(' ').value(1));
                const auto body=data->mid(split+4,length);data->clear();
                if(path.startsWith("/v1/ai/turn") || path=="/v1/tts") {
                    pending=socket;payload=QJsonDocument::fromJson(body).object();pendingPath=path;
                    if(path.startsWith("/v1/ai/turn"))++turns;else ++speech;
                    return;
                }
                QJsonObject response;
                if(path=="/health")response={{"status","ok"}};
                else if(path=="/version")response={{"service","ASTRA Core"},{"version","0.8"},{"api",1}};
                else if(path=="/v1/voice/claim"){++claims;response={{"accepted",true},{"claim",claim}};}
                else if(path=="/v1/stt"){++transcriptions;response={{"status","ok"},{"text",transcript},{"language","en"}};}
                else if(path=="/v1/voices")response={{"voices",QJsonArray{"am_michael"}},{"default","am_michael"}};
                else if(path=="/v1/ai/state")response={{"preferences",QJsonObject{{"mode",mode},{"cloud_allowed",cloud}}},{"history",QJsonArray{}},{"cloud_available",true}};
                else if(path=="/v1/media/plex/browse/picks/1/0")response={{"status","connected"}};
                else if(path=="/v1/home"){++homeReads;response={{"status","connected"}};}
                else if(path=="/v1/terminals"){
                    ++registrations;
                    if(!acceptingRegistration){socket->abort();return;}
                    response={{"status","registered"},{"id",QJsonDocument::fromJson(body).object().value("id")}};
                }
                reply(socket,QJsonDocument(response).toJson());
            });
            connect(socket,&QTcpSocket::disconnected,socket,&QObject::deleteLater);
        });
        listen(QHostAddress::LocalHost);
    }
    QString url()const{return QString("http://127.0.0.1:%1").arg(serverPort());}
    static void reply(QTcpSocket *socket,const QByteArray &body){
        socket->write("HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: "+QByteArray::number(body.size())+"\r\nConnection: close\r\n\r\n"+body);socket->disconnectFromHost();
    }
};

class VoiceTest : public QObject {
    Q_OBJECT
    QTemporaryDir settings;
private slots:
    void initTestCase(){
        QCoreApplication::setOrganizationName("ASTRA isolated voice tests");
        QCoreApplication::setApplicationName("Voice lifecycle");
        QSettings::setDefaultFormat(QSettings::IniFormat);
        QSettings::setPath(QSettings::IniFormat,QSettings::UserScope,settings.path());
    }
    void init(){QSettings().clear();}
    void ambiguousWakeWaitsForExplicitTranscriptApproval(){
        Server server;server.transcript="The master volume is low.";VoiceController voice;
        QVERIFY(voice.core()->configure(server.url(),"Fixture","Command","only-for-testing").isEmpty());
        QTRY_VERIFY(voice.core()->connected());
        emit voice.handsFree()->activated(-20);
        QTRY_COMPARE(server.claims,1);
        emit voice.handsFree()->commandReady("synthetic-wav");
        QTRY_COMPARE(server.transcriptions,1);
        QTRY_COMPARE(voice.state(),VoiceController::Review);
        QCOMPARE(voice.recognizedCommand(), QString("The master volume is low."));
        QVERIFY(voice.handsFreeInteraction());
        QCOMPARE(server.turns,0);
        voice.confirmWakeTranscript();
        QTRY_COMPARE(server.turns,1);
        voice.cancel();
    }
    void spokenClockQuestionDoesNotRequireRepeatedWakeWord() {
        Server server; server.transcript="What time is it?"; VoiceController voice;
        QVERIFY(voice.core()->configure(server.url(),"Fixture","Command","only-for-testing").isEmpty());
        QTRY_VERIFY(voice.core()->connected());
        emit voice.handsFree()->activated(-20);
        QTRY_COMPARE(server.claims,1);
        emit voice.handsFree()->commandReady("synthetic-wav");
        QTRY_COMPARE(server.turns,1);
        QCOMPARE(server.payload.value("text").toString(), QString("What time is it?"));
        QCOMPARE(server.payload.value("wake_claim").toString(), server.claim);
        voice.cancel();
    }
    void emptyWakeTranscriptLeavesVisibleRecoverableError() {
        Server server; server.transcript="ASTRA."; VoiceController voice;
        QVERIFY(voice.core()->configure(server.url(),"Fixture","Command","only-for-testing").isEmpty());
        QTRY_VERIFY(voice.core()->connected());
        emit voice.handsFree()->activated(-20);
        QTRY_COMPARE(server.claims,1);
        emit voice.handsFree()->commandReady("synthetic-wav");
        QTRY_COMPARE(voice.state(),VoiceController::Error);
        QVERIFY(voice.handsFreeInteraction());
        QVERIFY(voice.retryAvailable());
        QCOMPARE(server.turns,0);
        voice.cancel();
        QVERIFY(!voice.handsFreeInteraction());
    }
    void verifiedWakeKeepsTurnClaimAndNormalizesOnlyWholeName(){
        Server server;server.transcript="ASDRA, turn off the bedroom lights.";VoiceController voice;
        QVERIFY(voice.core()->configure(server.url(),"Fixture","Command","only-for-testing").isEmpty());
        QTRY_VERIFY(voice.core()->connected());
        emit voice.handsFree()->activated(-20);
        QTRY_COMPARE(server.claims,1);
        emit voice.handsFree()->commandReady("synthetic-wav");
        QTRY_COMPARE(server.turns,1);
        QCOMPARE(server.payload.value("text").toString(),QString("turn off the bedroom lights."));
        QCOMPARE(server.payload.value("wake_claim").toString(),server.claim);
        voice.cancel();QCOMPARE(voice.state(),VoiceController::Idle);
    }
    void stopCancelsPendingTurnAndIgnoresLateReply(){
        Server server;VoiceController voice;
        QVERIFY(voice.core()->configure(server.url(),"Fixture","Command","only-for-testing").isEmpty());
        QTRY_VERIFY(voice.core()->connected());
        QTRY_VERIFY(voice.core()->ai().contains("preferences"));
        voice.sendText("What is a black hole?");
        QTRY_COMPARE(server.turns,1);QCOMPARE(voice.state(),VoiceController::Thinking);
        const auto id=server.payload.value("id").toString();
        voice.sendText("ASTRA, stop talking.");QCOMPARE(voice.state(),VoiceController::Idle);
        emit voice.core()->conversationReady({{"id",id},{"response","Late reply"}});
        QTest::qWait(40);QCOMPARE(voice.state(),VoiceController::Idle);QCOMPARE(server.speech,0);
        QVERIFY(!voice.recording());
    }
    void cinemaPicksUseAuthenticatedBrowseRoute(){
        Server server;
        CoreClient core;
        QVERIFY(core.configure(server.url(),"Fixture","Command","only-for-testing").isEmpty());
        QTRY_VERIFY(core.connected());
        QSignalSpy pages(&core,&CoreClient::cinemaPageReady);
        const QString path = "/v1/media/plex/browse/picks/1/0";
        core.fetchCinema(path);
        QTRY_COMPARE(pages.size(),1);
        QCOMPARE(pages.first().at(0).toString(),path);
        QCOMPARE(pages.first().at(1).toMap().value("status").toString(),QString("connected"));
    }
    void interruptedTurnReconnectsWithoutReplay(){
        Server server;
        VoiceController voice;
        auto *core=voice.core();
        QVERIFY(core->configure(server.url(),"Fixture","Command","only-for-testing").isEmpty());
        QTRY_VERIFY(core->connected());
        core->watchHome(true);
        QTRY_COMPARE(server.homeReads,1);
        QTRY_VERIFY(core->ai().contains("preferences"));
        voice.sendText("What is a black hole?");
        QTRY_COMPARE(server.turns,1);
        server.acceptingRegistration=false;
        QVERIFY(server.pending);
        server.pending->abort();
        QTRY_VERIFY(!core->connected());
        QTRY_VERIFY(server.registrations>=2);
        server.acceptingRegistration=true;
        QTRY_VERIFY_WITH_TIMEOUT(core->connected(),4500);
        QTRY_VERIFY(server.homeReads>=2);
        QCOMPARE(server.turns,1);
        QCOMPARE(voice.state(),VoiceController::Error);
    }
    void streamedTextAppearsBeforeFinalAndDoesNotDuplicate(){
        Server server;VoiceController voice;voice.core()->configure(server.url(),"Fixture","Command","only-for-testing");
        QTRY_VERIFY(voice.core()->ai().contains("preferences"));voice.sendText("Explain black holes");QTRY_COMPARE(server.turns,1);
        const auto id=server.payload.value("id").toString();auto socket=server.pending;
        socket->write("HTTP/1.1 200 OK\r\nContent-Type: application/x-ndjson\r\nConnection: close\r\n\r\n");
        auto delta=QJsonDocument(QJsonObject{{"type","delta"},{"id",id},{"text","First sentence. "},{"provider","ollama"}}).toJson(QJsonDocument::Compact)+"\n";
        socket->write(delta);socket->flush();QTRY_COMPARE(voice.history().size(),1);QCOMPARE(voice.history().last().toMap().value("response").toString(),QString("First sentence. "));
        QCOMPARE(voice.state(),VoiceController::Thinking);
        QJsonObject result{{"id",id},{"heard","Explain black holes"},{"response","First sentence."},{"provider","ollama"}};
        socket->write(QJsonDocument(QJsonObject{{"type","final"},{"turn",result}}).toJson(QJsonDocument::Compact)+"\n");socket->disconnectFromHost();
        QTRY_COMPARE(voice.state(),VoiceController::Idle);QCOMPARE(voice.history().size(),1);QCOMPARE(voice.history().last().toMap().value("response").toString(),QString("First sentence."));
    }
    void autoModeUsesSavedPermission(){
        Server server;VoiceController voice;
        voice.core()->configure(server.url(),"Fixture","Command","only-for-testing");
        QTRY_VERIFY(voice.core()->ai().contains("preferences"));
        voice.sendText("Explain a neutron star");QTRY_COMPARE(server.turns,1);
        QCOMPARE(server.payload.value("allow_cloud").toBool(),true);voice.cancel();
    }
    void localOnlyNeverAuthorizesCloud(){
        Server server;server.mode="LOCAL_ONLY";VoiceController voice;
        voice.core()->configure(server.url(),"Fixture","Command","only-for-testing");
        QTRY_VERIFY(voice.core()->ai().contains("preferences"));
        voice.sendText("Debug my program");QTRY_COMPARE(server.turns,1);
        QCOMPARE(server.payload.value("allow_cloud").toBool(),false);voice.cancel();
    }
    void cancelledSynthesisDoesNotRestartPlayback(){
        Server server;VoiceController voice;
        voice.core()->configure(server.url(),"Fixture","Command","only-for-testing");
        QTRY_VERIFY(voice.core()->connected());
        QTRY_VERIFY(voice.core()->ai().contains("preferences"));
        QTRY_VERIFY(!voice.core()->aiBusy());
        voice.speakResponse("ASTRA is ready.");QTRY_COMPARE(server.speech,1);
        QCOMPARE(voice.state(),VoiceController::Thinking);voice.cancel();
        emit voice.core()->speechReady(QByteArray("RIFFinvalid"));
        QTest::qWait(40);QCOMPARE(voice.state(),VoiceController::Idle);QVERIFY(!voice.busy());
    }
};
QTEST_MAIN(VoiceTest)
#include "VoiceTest.moc"
