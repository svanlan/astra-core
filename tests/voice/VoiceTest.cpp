#include "VoiceController.h"
#include <QtTest>
#include "WakeWordEngine.h"
#include "StopCommands.h"
#include <QDir>
#include <QFileInfo>
#include <QTcpServer>
#include <QTcpSocket>
#include <QTemporaryDir>
#include <QJsonDocument>
#include <QJsonArray>
#include <QUuid>
#include <QDateTime>

class Server : public QTcpServer {
public:
    QPointer<QTcpSocket> pending;
    QJsonObject payload;
    QString pendingPath;
    bool cloud = true;
    bool acceptingRegistration = true;
    QJsonObject registration;
    bool authenticatedRegistration = false;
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
                    registration = QJsonDocument::fromJson(body).object();
                    authenticatedRegistration = head.toLower().contains("authorization: bearer only-for-testing")
                        && head.toLower().contains("x-astra-terminal-secret: ");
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
    void naturalStopCommandsNeverCallInferenceOrSpeak(){
        for(const auto &text:QStringList{"stop", "ASTRA, cancel", "Please shut the fuck up now!", "stop fucking talking", "be quiet", "enough", "shut up, ASTRA"}){
            QVERIFY2(StopCommands::matches(text),qPrintable(text));
            VoiceController voice;voice.m_state=VoiceController::Speaking;voice.m_streaming=true;
            voice.m_prefetchedSpeech="queued";voice.m_remainingSpeech="More speech.";
            QSignalSpy finished(&voice,&VoiceController::responseSpeechFinished);
            voice.sendText(text);QCOMPARE(voice.state(),VoiceController::Idle);
            QVERIFY(voice.m_prefetchedSpeech.isEmpty());QVERIFY(voice.m_remainingSpeech.isEmpty());
            QVERIFY(!voice.m_streaming);QCOMPARE(finished.size(),1);
            emit voice.core()->speechReady("RIFFstale");QCOMPARE(voice.state(),VoiceController::Idle);
        }
        QVERIFY(!StopCommands::matches("Stop the music"));
        QVERIFY(!StopCommands::matches("Cancel my timer"));
        QVERIFY(!StopCommands::matches("Explain how stop signs work"));
    }
    void earlySpeechKeepsEveryWordAndNaturalBoundary(){
        VoiceController voice;voice.m_streaming=true;
        const QString first="Stars produce their own light through nuclear fusion,";
        const QString tail=" while planets reflect the light of nearby stars.";
        voice.m_remainingSpeech=first;
        QCOMPARE(voice.takeSpeechChunk(),first);
        voice.m_remainingSpeech=tail;
        QCOMPARE(voice.takeSpeechChunk(),tail.trimmed());
        voice.m_firstSpeechChunk=true;voice.m_remainingSpeech="A short fragment";
        QVERIFY(voice.takeSpeechChunk().isEmpty());
        voice.m_remainingSpeech="The ratio is 1,000 to 2.4 and the result is useful.";
        const auto numeric=voice.m_remainingSpeech;QCOMPARE(voice.takeSpeechChunk(),numeric);
    }
    void prefetchIsBoundedAndCancelledAudioCannotReplay(){
        Server server;VoiceController voice;
        voice.core()->configure(server.url(),"Fixture","Command","only-for-testing");
        QTRY_VERIFY(voice.core()->connected());QTRY_VERIFY(voice.core()->ai().contains("preferences"));
        voice.m_state=VoiceController::Speaking;voice.m_firstSpeechChunk=false;
        voice.m_playback.setData("fixture");QVERIFY(voice.m_playback.open(QIODevice::ReadOnly));
        voice.m_remainingSpeech="A complete second sentence. A complete third sentence.";
        voice.prefetchSpeech();QTRY_COMPARE(server.speech,1);QVERIFY(voice.m_ttsPending);
        voice.prefetchSpeech();QCOMPARE(server.speech,1);
        emit voice.core()->speechReady("RIFFfixture");
        QCOMPARE(voice.m_prefetchedSpeech,QByteArray("RIFFfixture"));
        voice.prefetchSpeech();QCOMPARE(server.speech,1);
        voice.cancel();QVERIFY(voice.m_prefetchedSpeech.isEmpty());QVERIFY(!voice.m_ttsPending);
        QVERIFY(!voice.m_playback.isOpen());
        emit voice.core()->speechReady("RIFFlate");QVERIFY(voice.m_prefetchedSpeech.isEmpty());
        QCOMPARE(voice.state(),VoiceController::Idle);
    }
    void initTestCase(){
        QCoreApplication::setOrganizationName("ASTRA isolated voice tests");
        QCoreApplication::setApplicationName("Voice lifecycle");
        QSettings::setDefaultFormat(QSettings::IniFormat);
        QSettings::setPath(QSettings::IniFormat,QSettings::UserScope,settings.path());
    }
    void init(){QSettings().clear();}
    void followUpTimeoutUsesConfiguredWindow(){
        const auto path=QDir(QFileInfo(QString::fromUtf8(__FILE__)).absolutePath()).absoluteFilePath("../../assets/wake");
        WakeWordEngine engine(path.toStdString());QVERIFY(engine.valid());
        float silence[512]{};
        engine.startFollowUp(2);
        for(int i=0;i<60;++i)QVERIFY(engine.feed(silence,512).empty());
        bool expired=false;
        for(int i=0;i<5;++i)for(const auto &event:engine.feed(silence,512))expired|=event.type==WakeWordEngine::Event::Timeout;
        QVERIFY(expired);
        engine.startFollowUp(5);
        for(int i=0;i<125;++i)QVERIFY(engine.feed(silence,512).empty());
        expired=false;
        for(int i=0;i<35;++i)for(const auto &event:engine.feed(silence,512))expired|=event.type==WakeWordEngine::Event::Timeout;
        QVERIFY(expired);
    }
    void echoSettingsPersistAndMonitoringWins(){
        {VoiceController voice;voice.setConversationTimeout(90);QCOMPARE(voice.conversationTimeout(),60);
         voice.setBargeInEnabled(false);voice.setMonitoringPriority(true);
         voice.speakResponse("Must not interrupt monitoring.");QCOMPARE(voice.state(),VoiceController::Idle);}
        VoiceController restored;QCOMPARE(restored.conversationTimeout(),60);QVERIFY(!restored.bargeInEnabled());
        restored.setConversationTimeout(-1);QCOMPARE(restored.conversationTimeout(),0);
    }
    void cortexUsesExistingActionPathWithoutSpeechAndMonitoringPreempts(){
        Server server;VoiceController voice;
        voice.core()->configure(server.url(),"Fixture","Command","only-for-testing");
        QTRY_VERIFY(voice.core()->connected());
        QTRY_VERIFY(!voice.core()->aiBusy());
        QSignalSpy navigation(&voice,&VoiceController::observatoryRequested);
        const auto id=QUuid::createUuid().toString(QUuid::WithoutBraces);
        const QVariantMap action{{"id",id},{"action","open_observatory"},{"state","pending"},
            {"expires",QDateTime::currentSecsSinceEpoch()+60},{"arguments",QVariantMap{{"category","Earth"}}}};
        const QVariantMap turn{{"id",id},{"heard","show earth"},{"tool",QVariantMap{{"terminal_action",action}}}};
        QVERIFY(voice.acceptCortexTurn(turn));QCOMPARE(navigation.count(),1);
        QVERIFY(!voice.acceptCortexTurn(turn));QCOMPARE(server.speech,0);
        voice.setMonitoringPriority(true);
        QVERIFY(!voice.acceptCortexTurn(turn));QCOMPARE(server.speech,0);
    }
    void spokenSentenceStartsBeforeGenerationCompletes(){
        Server server;server.transcript="ASTRA, explain black holes.";VoiceController voice;
        voice.core()->configure(server.url(),"Fixture","Command","only-for-testing");
        QTRY_VERIFY(voice.core()->connected());
        emit voice.handsFree()->activated(-20);QTRY_COMPARE(server.claims,1);
        emit voice.handsFree()->commandReady("synthetic-wav");QTRY_COMPARE(server.turns,1);
        const auto id=server.payload.value("id").toString();const auto stream=server.pending;
        stream->write("HTTP/1.1 200 OK\r\nContent-Type: application/x-ndjson\r\nConnection: close\r\n\r\n");
        stream->write(QJsonDocument(QJsonObject{{"type","delta"},{"id",id},{"text","First complete sentence. "},{"provider","ollama"}}).toJson(QJsonDocument::Compact)+"\n");stream->flush();
        QTRY_COMPARE(server.speech,1);QVERIFY(voice.busy());
        voice.cancel();QCOMPARE(voice.state(),VoiceController::Idle);
        emit voice.core()->conversationChunk(id,"Obsolete sentence.","ollama");
        QTest::qWait(30);QCOMPARE(server.speech,1);
    }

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
    void audioEndpointRegistration(){
        Server server;
        CoreClient core;
        core.setAudioEndpointRoom("  Living   Room ");
        QVERIFY(core.configure(server.url(),"Fixture","Command","only-for-testing").isEmpty());
        QTRY_VERIFY(core.connected());
        QVERIFY(server.authenticatedRegistration);
        QCOMPARE(server.registration.value("id").toString(), core.terminalId());
        const QJsonObject audio{{"room","Living Room"},{"available",true},
                                {"microphone",QJsonObject{{"available",false},{"aec",false}}}};
        QCOMPARE(server.registration.value("audio").toObject(), audio);

        core.reconnect();
        core.setAudioEndpointRoom("Office");
        core.setAudioEndpointRoom("Hall", true, true);
        QTRY_COMPARE(server.registrations, 3);
        QCOMPARE(server.registration.value("audio").toObject().value("room").toString(), "Hall");
        const auto mic = server.registration["audio"].toObject()["microphone"].toObject();
        QVERIFY(mic["available"].toBool() && mic["aec"].toBool());
        core.setAudioEndpointRoom("   ");
        QTRY_COMPARE(server.registrations, 4);
        QVERIFY(!server.registration.contains("audio"));
        QVERIFY(server.authenticatedRegistration);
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
        core->setAudioEndpointRoom("Kitchen");
        server.acceptingRegistration=true;
        QTRY_VERIFY_WITH_TIMEOUT(core->connected(),4500);
        QCOMPARE(server.registration.value("audio").toObject().value("room").toString(), "Kitchen");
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
    void roomSpeechDucking(){
        VoiceController voice;
        auto *media = voice.media();
        media->setVolume(80);
        const auto speech = voice.m_audioOutput.volume();
        auto start = [&] {
            media->m_state = "Playing";
            media->m_wantPlay = true;
            media->setSpeechDucking(true);
            voice.transition(VoiceController::Speaking, "Announcement");
            QVERIFY(media->playing());
            QCOMPARE(media->volume(), 80);
            QCOMPARE(media->m_output.volume(), 0.2f);
            QCOMPARE(voice.m_audioOutput.volume(), speech);
        };
        start();
        voice.nextSpeech();
        QCOMPARE(media->m_output.volume(), 0.8f);
        start();
        voice.fail("Fixture failure");
        QCOMPARE(media->m_output.volume(), 0.8f);
        start();
        voice.cancel();
        QCOMPARE(media->m_output.volume(), 0.8f);
        start();
        media->setVolume(60);
        media->setSpeechDucking(true);
        QCOMPARE(media->m_output.volume(), 0.6f);
        voice.setMonitoringPriority(true);
        QCOMPARE(media->m_output.volume(), 0.6f);
        QVERIFY(!voice.speakResponse("Blocked", true));
        QCOMPARE(voice.state(), VoiceController::Idle);
        QCOMPARE(voice.m_audioOutput.volume(), speech);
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
