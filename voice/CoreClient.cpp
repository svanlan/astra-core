#include "CoreClient.h"
#include <QElapsedTimer>
#include <QGuiApplication>
#include <QDebug>
#include <memory>

#include <QJsonArray>
#include <QJsonDocument>
#include <QNetworkReply>
#include <QNetworkRequest>
#include <QRegularExpression>
#include <QRandomGenerator>
#include <QUuid>
#ifdef Q_OS_ANDROID
#include <QCoreApplication>
#include <QJniObject>
#endif
#include <memory>
#include <algorithm>

namespace {
const QStringList profiles{QStringLiteral("Command"), QStringLiteral("Media"),
                           QStringLiteral("Lighting"), QStringLiteral("Bedside"),
                           QStringLiteral("Primary Command"), QStringLiteral("Secondary Command")};

QByteArray json(const QJsonObject &data)
{
    return QJsonDocument(data).toJson(QJsonDocument::Compact);
}
#ifdef Q_OS_ANDROID
constexpr auto tokenStoreClass = "org/astra/terminal/CoreTokenStore";

QJsonObject savedToken(const QUrl &address)
{
    if (address.isEmpty())
        return {};
    const auto context = QNativeInterface::QAndroidApplication::context();
    const auto origin = QJniObject::fromString(address.toString(QUrl::FullyEncoded));
    const auto result = QJniObject::callStaticObjectMethod(tokenStoreClass, "restore",
            "(Landroid/content/Context;Ljava/lang/String;)Ljava/lang/String;",
            context.object(), origin.object());
    return QJsonDocument::fromJson(result.toString().toUtf8()).object();
}

bool saveToken(const QUrl &address, const QString &token)
{
    const auto context = QNativeInterface::QAndroidApplication::context();
    const auto origin = QJniObject::fromString(address.toString(QUrl::FullyEncoded));
    const auto value = QJniObject::fromString(token);
    return QJniObject::callStaticMethod<jboolean>(tokenStoreClass, "save",
            "(Landroid/content/Context;Ljava/lang/String;Ljava/lang/String;)Z",
            context.object(), origin.object(), value.object());
}
#endif

}

CoreClient::CoreClient(QObject *parent) : QObject(parent)
{
    m_id = m_settings.value("terminal/id").toString();
    if (QUuid(m_id).isNull()) {
        m_id = QUuid::createUuid().toString(QUuid::WithoutBraces);
        m_settings.setValue("terminal/id", m_id);
    }
    m_proof = m_settings.value("terminal/proof").toByteArray();
    if (m_proof.size() != 64) {
        QByteArray bytes(32, Qt::Uninitialized);
        for (char &byte : bytes)
            byte = char(QRandomGenerator::system()->bounded(256));
        m_proof = bytes.toHex();
        m_settings.setValue("terminal/proof", m_proof);
        m_settings.sync();
    }
    m_base = m_settings.value("terminal/coreAddress").toUrl();
#ifdef Q_OS_ANDROID
    restoreCredentials(m_base);
#endif
#ifndef Q_OS_ANDROID
    m_authenticationStatus = tr("Authentication is kept for this session only.");
#endif
    loadObservatoryCache();
    m_name = m_settings.value("terminal/name", QStringLiteral("ASTRA Terminal")).toString();
    m_profile = m_settings.value("terminal/profile", profiles.first()).toString();
    m_voice = m_settings.value("voice/coreVoice").toString();
    m_status = m_credentialsBlocked ? m_authenticationStatus : tr("Core not configured");
    m_cameraHealthClock.start();
    m_cameraHealthTimer.setInterval(1000);
    connect(&m_cameraHealthTimer, &QTimer::timeout, this, &CoreClient::updateCameraMonitoringHealth);
    m_cameraListenerRetry.setSingleShot(true);
    connect(&m_cameraListenerRetry, &QTimer::timeout, this, &CoreClient::listenForCameraSound);
    connect(this, &CoreClient::connectionChanged, this, &CoreClient::restartCameraListener);
    if (auto *gui = qobject_cast<QGuiApplication *>(QCoreApplication::instance())) {
        connect(gui, &QGuiApplication::applicationStateChanged, this, [this](Qt::ApplicationState state) {
            restartCameraListener();
            if (state == Qt::ApplicationActive && !m_connected)
                reconnect();
        });
    }
    m_retry.setSingleShot(true);
    connect(&m_retry, &QTimer::timeout, this, &CoreClient::reconnect);
    QTimer::singleShot(0, this, [this] {
        restartCameraListener();
        reconnect();
    });
    m_observatoryPoll.setInterval(600000);
    connect(&m_observatoryPoll, &QTimer::timeout, this, &CoreClient::refreshObservatory);
    m_homePoll.setInterval(5000);
    connect(&m_homePoll, &QTimer::timeout, this, &CoreClient::refreshHome);
    connect(this, &CoreClient::connectionChanged, this, [this] {
        if (m_observatoryVisible && m_connected)
            refreshObservatory();
        if (m_homeVisible && m_connected)
            refreshHome();
    });
}

QString CoreClient::configure(const QString &address, const QString &name, const QString &profile,
                              const QString &token)
{
    QUrl url(address.trimmed(), QUrl::StrictMode);
    const auto label = name.trimmed();
    if (!url.isValid() || (url.scheme() != "http" && url.scheme() != "https") ||
        url.host().isEmpty() || !url.userInfo().isEmpty() || url.hasQuery() || url.hasFragment() ||
        (url.path() != "" && url.path() != "/"))
        return tr("Enter a Core base URL with http:// or https:// and no path.");
    if (label.isEmpty() || label.size() > 60 || std::any_of(label.cbegin(), label.cend(),
            [](QChar character) { return character.category() == QChar::Other_Control; }) ||
        !profiles.contains(profile))
        return tr("Enter a printable terminal name and choose a profile.");

    static const QRegularExpression tokenPattern(QStringLiteral("^[A-Za-z0-9._~+/-]{16,256}$"));
    if (!token.isEmpty() && !tokenPattern.match(token).hasMatch())
        return tr("Enter a valid Core API token or leave it empty for a local Core without authentication.");

    stop(m_registration);
    stop(m_voiceRequest);
    stop(m_aiRequest);
    stop(m_memoryRequest);
    stop(m_timerRequest);
    m_memory.clear(); m_timers.clear(); m_timerAckQueue.clear();
    m_clockState.clear();m_clockQueue.clear();syncClockAlerts(true,false);emit clockChanged();
    emit memoryChanged(); emit timersChanged();
    stop(m_homeRead);
    stop(m_homeAction);
    m_home.clear();
    m_homeFeedback.clear();
    m_pendingHomeConfirmation.clear();
    emit homeChanged();
    m_ai.clear();
    m_aiStatus.clear();
    emit aiChanged();
    cancelSpeech();
    url.setPath(QString());
    QString storageWarning;
    m_credentialsBlocked = false;
    bool persistToken = !token.isEmpty();
#ifdef Q_OS_ANDROID
    // Retry a failed secure write without asking the user to type the session token again.
    persistToken = persistToken || (m_base == url && !m_token.isEmpty() && !m_savedAuthentication);
#endif
    if (persistToken) {
        if (!token.isEmpty())
            m_token = token.toLatin1();
#ifdef Q_OS_ANDROID
        m_savedAuthentication = saveToken(url, QString::fromLatin1(m_token));
        m_authenticationStatus = m_savedAuthentication
            ? tr("Authentication saved securely for this Core address.")
            : tr("Secure save failed. The current token is session-only; any prior saved token remains. Tap Save and connect to retry.");
        if (!m_savedAuthentication)
            storageWarning = m_authenticationStatus;
#endif
    } else if (m_base != url || m_token.isEmpty()) {
#ifdef Q_OS_ANDROID
        restoreCredentials(url);
#else
        m_token.clear();
#endif
    }
    const bool changedCore = m_base != url;
    if (changedCore)
        stopObservatory();
    stop(m_cameraListener);
    m_cameraListenerRetry.stop();
    m_retry.stop();
    m_retryDelay = 1000;
    resetAdultBrowser();
    ++m_connectionEpoch;
    m_network.clearConnectionCache();
    if (m_base != url) resetCameraDelivery();
    m_base = url;
    if (changedCore)
        loadObservatoryCache();
    m_name = label;
    m_profile = profile;
    m_settings.setValue("terminal/coreAddress", m_base);
    m_settings.setValue("terminal/name", m_name);
    m_settings.setValue("terminal/profile", m_profile);
    m_settings.sync();
    m_voices.clear();
    connection(false, m_credentialsBlocked ? m_authenticationStatus : tr("Connecting to Core…"));
    emit configurationChanged();
    emit voicesChanged();
    reconnect();
    return storageWarning;
}

void CoreClient::restoreCredentials(const QUrl &address)
{
    m_token.clear();
    m_savedAuthentication = false;
    m_credentialsBlocked = false;
#ifdef Q_OS_ANDROID
    const auto result = savedToken(address);
    const auto status = result.value("status").toString();
    if (status == "restored") {
        m_token = result.value("token").toString().toLatin1();
        m_savedAuthentication = !m_token.isEmpty();
        m_authenticationStatus = tr("Saved authentication restored for this Core address.");
    } else if (status == "missing" || address.isEmpty()) {
        m_authenticationStatus = tr("No saved authentication for this Core address. Enter a token once if required.");
    } else {
        m_credentialsBlocked = true;
        m_authenticationStatus = status == "invalidated"
            ? tr("Saved authentication is no longer decryptable. Enter the token again or choose Forget Credentials.")
            : tr("Android could not access saved authentication. It has been preserved. Tap Save and connect to retry.");
    }
#else
    Q_UNUSED(address);
#endif
}

QString CoreClient::forgetCredentials()
{
#ifdef Q_OS_ANDROID
    const auto context = QNativeInterface::QAndroidApplication::context();
    const auto origin = QJniObject::fromString(m_base.toString(QUrl::FullyEncoded));
    if (!QJniObject::callStaticMethod<jboolean>(tokenStoreClass, "forget",
            "(Landroid/content/Context;Ljava/lang/String;)Z", context.object(), origin.object())) {
        m_authenticationStatus = tr("Android could not remove saved authentication. Please retry Forget Credentials.");
        emit configurationChanged();
        return m_authenticationStatus;
    }
#endif
    stopObservatory();
    resetAdultBrowser();
    m_retry.stop();
    ++m_connectionEpoch;
    // Abort in-flight operations so stale callbacks cannot restore a connected state.
    stop(m_registration);
    stop(m_voiceRequest);
    stop(m_aiRequest);
    stop(m_memoryRequest);
    stop(m_timerRequest);
    m_memory.clear(); m_timers.clear(); m_timerAckQueue.clear();
    m_clockState.clear();m_clockQueue.clear();syncClockAlerts(true,false);emit clockChanged();
    emit memoryChanged(); emit timersChanged();
    stop(m_homeRead);
    stop(m_homeAction);
    cancelSpeech();
    m_token.fill('\0');
    m_token.clear();
    m_savedAuthentication = false;
    m_credentialsBlocked = true;
    m_home.clear();
    m_ai.clear();
    emit homeChanged();
    emit aiChanged();
    m_authenticationStatus = tr("Credentials forgotten for this Core address. Terminal identity is unchanged.");
    connection(false, tr("Credentials forgotten. Enter a token and tap Save and connect."));
    emit configurationChanged();
    return {};
}

void CoreClient::connection(bool connected, const QString &text)
{
    if (m_connected == connected && m_status == text)
        return;
    m_connected = connected;
    m_status = text;
    emit connectionChanged();
}

void CoreClient::invalidateInterruptedRequests()
{
    stop(m_homeRead);
    const bool interruptedAction = !m_homeAction.isNull() || !m_pendingHomeConfirmation.isEmpty();
    stop(m_homeAction);
    m_pendingHomeConfirmation.clear();
    m_home.insert("stale", true);
    m_home.insert("status", "error");
    if (interruptedAction)
        m_homeFeedback = tr("Connection lost before confirmation. Check the current device state.");
    emit homeChanged();

    const bool interruptedVoice = m_speech || m_turnStream || m_wakeRequest || !m_wakeClaim.isEmpty();
    stop(m_wakeRequest);
    cancelSpeech();
    m_wakeClaim.clear();
    if (interruptedVoice)
        emit speechFailed(tr("Connection lost. Start a new request when Core reconnects."));

    // Discard pending acknowledgements. Registration and refreshes are the only recovery requests.
    m_timerAckQueue.clear();
    stop(m_timerRequest);
    stop(m_aiRequest);
    stop(m_voiceRequest);
    emit aiChanged();
}

void CoreClient::connectionFailed(const QString &message)
{
    const bool wasConnected = m_connected;
    if (wasConnected)
        ++m_connectionEpoch;
    connection(false, message);
    if (wasConnected) {
        resetAdultBrowser();
        stopRemoteCommandPolling();
        stop(m_registration);
        invalidateInterruptedRequests();
        qInfo() << "ASTRA_CORE connection_lost";
    }
    if (!m_credentialsBlocked && (!m_retry.isActive() || wasConnected)) {
        m_retry.start(m_retryDelay);
        m_retryDelay = std::min(m_retryDelay * 2, 30000);
    }
}

void CoreClient::setAudioEndpointRoom(const QString &room, bool available, bool aec)
{
    // Invalid preferences must never prevent ordinary terminal registration.
    static const QRegularExpression invalid(QStringLiteral(R"(\p{C})"));
    QString normalized = room.simplified();
    if (normalized.size() > 60 || normalized.contains(invalid))
        normalized.clear();
    const QJsonObject microphone{{"available", available}, {"aec", available && aec}};
    if (m_audioEndpointRoom == normalized && m_roomMicrophone == microphone)
        return;
    m_audioEndpointRoom = normalized;
    m_roomMicrophone = microphone;
    if (m_connected)
        reconnect();
}

void CoreClient::reconnect()
{
    if (m_base.isEmpty() || m_registration || m_credentialsBlocked)
        return;
    m_retry.stop();
    if (!m_connected)
        m_network.clearConnectionCache();
    const QString room = m_audioEndpointRoom;
    const auto microphone = m_roomMicrophone;
    QJsonObject registration{{"id", m_id}, {"name", m_name}, {"profile", m_profile}};
    if (!room.isEmpty())
        registration.insert("audio", QJsonObject{{"room", room}, {"available", true}, {"microphone", microphone}});
    m_registration = send(QStringLiteral("/v1/terminals"),
        json(registration), "application/json",
        7000, 8192, [this, room, microphone](const QByteArray &body, const QString &message) {
        m_registration = nullptr;
        const auto data = QJsonDocument::fromJson(body).object();
        if (!message.isEmpty() || data.value("status") != QJsonValue("registered") ||
            data.value("id").toString() != m_id) {
            connectionFailed(message.isEmpty() ? tr("Invalid terminal registration response") : message);
            return;
        }
        const bool wasConnected = m_connected;
        m_retryDelay = 1000;
        // Serialize changes behind the outstanding heartbeat so the newest room wins.
        m_retry.start(room == m_audioEndpointRoom && microphone == m_roomMicrophone ? 30000 : 0);
        connection(true, tr("Connected to ASTRA Core"));
        refreshVoices();
        refreshAdultBrowser();
        startRemoteCommandPolling();
        if (!wasConnected) {
            qInfo() << "ASTRA_CORE registered";
            aiRequest(QStringLiteral("/v1/ai/state"));
            if (cameraMonitoring())
                refreshCameras();
        } else if (m_ai.isEmpty() && !m_speech) {
            aiRequest(QStringLiteral("/v1/ai/state"));
        }
    });
}

void CoreClient::refreshVoices()
{
    if (m_voiceRequest)
        return;
    m_voiceRequest = send(QStringLiteral("/v1/voices"), {}, {}, 7000, 16384,
        [this](const QByteArray &body, const QString &message) {
        m_voiceRequest = nullptr;
        if (!message.isEmpty())
            return;
        const auto data = QJsonDocument::fromJson(body).object();
        const auto entries = data.value("voices").toArray();
        QStringList available;
        for (const auto &entry : entries) {
            if (entry.isString() && !entry.toString().isEmpty())
                available.append(entry.toString());
        }
        m_voices = available;
        if (!m_voices.contains(m_voice))
            m_voice = data.value("default").toString();
        emit voicesChanged();
    });
}

void CoreClient::chooseVoice(const QString &voice)
{
    if (m_voices.contains(voice)) {
        m_voice = voice;
        m_settings.setValue("voice/coreVoice", m_voice);
        emit voicesChanged();
    }
}

void CoreClient::watchHome(bool active)
{
    m_homeVisible = active;
    if (active) {
        m_homePoll.start();
        refreshHome();
    } else {
        m_homePoll.stop();
        stop(m_homeRead);
    }
}

void CoreClient::refreshHome()
{
    if (!m_homeVisible || !m_connected || m_homeRead || m_homeAction)
        return;
    m_homeRead = send(QStringLiteral("/v1/home"), {}, {}, 65000, 2 * 1024 * 1024,
                      [this](const QByteArray &body, const QString &error) {
        m_homeRead = nullptr;
        QVariantMap value = QJsonDocument::fromJson(body).object().toVariantMap();
        if (!error.isEmpty() || !value.contains("status")) {
            value = m_home;
            value.insert("status", "error");
            value.insert("stale", true);
            value.insert("message", error.isEmpty() ? tr("Core returned invalid lighting data.") : error);
        }
        const bool confirmed = !m_pendingHomeConfirmation.isEmpty()
            && value.value("confirmed_request").toString() == m_pendingHomeConfirmation;
        if (confirmed) {
            m_pendingHomeConfirmation.clear();
            m_homeFeedback = tr("Home Assistant reported the requested state.");
        }
        if (m_home != value || confirmed) {
            m_home = value;
            emit homeChanged();
        }
    });
}

void CoreClient::changeLights(const QVariantMap &target, const QVariantMap &change)
{
    if (m_homeAction || !m_connected || m_home.value("status") != "connected")
        return;
    stop(m_homeRead);
    auto payload = QJsonObject::fromVariantMap(target);
    const auto requestId = QUuid::createUuid().toString(QUuid::WithoutBraces);
    payload.insert("request_id", requestId);
    m_pendingHomeConfirmation.clear();
    payload.insert("change", QJsonObject::fromVariantMap(change));
    m_homeFeedback = tr("Waiting for Home Assistant…");
    m_homeAction = send(QStringLiteral("/v1/home/control"), json(payload), "application/json",
                        135000, 1024 * 1024, [this, requestId](const QByteArray &body, const QString &error) {
        m_homeAction = nullptr;
        const auto response = QJsonDocument::fromJson(body).object();
        const auto results = response.value("results").toArray();
        const auto outcome = response.value("status").toString();
        bool canConfirmLate = !results.isEmpty() && (outcome == "unconfirmed" || outcome == "partial");
        for (const auto &result : results)
            canConfirmLate = canConfirmLate && result.toObject().value("accepted") == QJsonValue(true);
        if (error.isEmpty() && canConfirmLate)
            m_pendingHomeConfirmation = requestId;
        if (!error.isEmpty()) {
            m_homeFeedback = error;
        } else if (outcome == "confirmed") {
            m_homeFeedback = tr("Home Assistant reported the requested state for %n light(s).",
                                nullptr, results.size());
        } else if (results.isEmpty()) {
            m_homeFeedback = tr("Core returned no lighting results.");
        } else {
            QStringList details;
            for (const auto &result : results) {
                const auto item = result.toObject();
                if (item.value("status").toString() != "confirmed" && details.size() < 4) {
                    details.append(item.value("name").toString() + QStringLiteral(" — ")
                                   + item.value("message").toString());
                }
            }
            m_homeFeedback = (outcome == "partial" ? tr("Partial result. ") : QString())
                             + details.join(QStringLiteral("\n"));
        }
        // Keep controls disabled until the post-command snapshot can reconcile the displayed state.
        m_home.insert("status", "reconciling");
        m_home.insert("stale", true);
        emit homeChanged();
        refreshHome();
    });
    emit homeChanged();
}

void CoreClient::aiRequest(const QString &path, const QJsonObject &data)
{
    if (m_aiRequest)
        return;
    if (!m_connected) {
        m_aiStatus = tr("Connect to ASTRA Core first.");
        emit aiChanged();
        return;
    }
    m_aiStatus.clear();
    m_aiRequest = send(path, data.isEmpty() ? QByteArray{} : json(data),
                       data.isEmpty() ? QByteArray{} : QByteArray("application/json"),
                       22000, 2 * 1024 * 1024, [this](const QByteArray &body, const QString &error) {
        m_aiRequest = nullptr;
        if (!error.isEmpty()) {
            m_aiStatus = error;
        } else {
            const auto result = QJsonDocument::fromJson(body).object();
            if (result.value("preferences").isObject()) {
                m_ai = result.toVariantMap();
                m_aiStatus = tr("AI settings and history are up to date.");
            } else if (result.value("status") == QJsonValue("ready")) {
                m_aiStatus = tr("%1 is ready.").arg(result.value("provider").toString());
            } else {
                m_aiStatus = tr("Core returned an invalid AI settings response.");
            }
        }
        emit aiChanged();
    });
    emit aiChanged();
}

void CoreClient::saveAiPreferences(const QVariantMap &settings)
{
    aiRequest(QStringLiteral("/v1/ai/preferences"), QJsonObject::fromVariantMap(settings));
}

void CoreClient::aiOperation(const QString &action)
{
    aiRequest(QStringLiteral("/v1/ai/operation"), {{"action", action}});
}

void CoreClient::claimWake(const QString &event,float levelDb,int priority)
{
    stop(m_wakeRequest);
    if(!m_connected){emit wakeDecision(event,false,{},tr("Core unavailable. Wake listening remains local."));return;}
    m_wakeRequest=send("/v1/voice/claim",json({{"event",event},{"level_dbfs",double(levelDb)},{"priority",priority}}),"application/json",5000,8192,
        [this,event](const QByteArray &body,const QString &error){m_wakeRequest=nullptr;const auto r=QJsonDocument::fromJson(body).object();emit wakeDecision(event,error.isEmpty()&&r.value("accepted").toBool()&&!QUuid(r.value("claim").toString()).isNull(),r.value("claim").toString(),error.isEmpty()?tr("Another terminal is responding."):error);});
}
void CoreClient::releaseWake()
{
    if(m_wakeClaim.isEmpty())return;const auto claim=m_wakeClaim;m_wakeClaim.clear();
    send("/v1/voice/release",json({{"claim",claim}}),"application/json",5000,8192,[](const QByteArray&,const QString&){});
}
void CoreClient::converse(const QString &id,const QString &text,const QString &language,bool allowCloud,const QString &confirmation,bool confirmed,const QString &interruptedResponse)
{
    if(!m_connected){emit speechFailed(tr("Connect to ASTRA Core before sending a message."));return;}
    cancelSpeech();
    QJsonObject payload{{"id",id},{"text",text},{"language",language},{"allow_cloud",allowCloud}};
    if(!m_visualContext.isEmpty())payload.insert("visual_context",m_visualContext.left(2000));
    if(!interruptedResponse.isEmpty())payload.insert("interrupted_response",interruptedResponse.left(1200));
    if(!confirmation.isEmpty()){payload.insert("confirmation",confirmation);payload.insert("confirmed",confirmed);}
    if(!m_wakeClaim.isEmpty())payload.insert("wake_claim",m_wakeClaim);
    auto url=m_base;url.setPath("/v1/ai/turn/stream");QNetworkRequest request(url);
    request.setRawHeader("X-Astra-Speech-Delivery", "clauses-v1");
    request.setAttribute(QNetworkRequest::RedirectPolicyAttribute,QNetworkRequest::ManualRedirectPolicy);
    request.setHeader(QNetworkRequest::ContentTypeHeader,"application/json");request.setTransferTimeout(120000);
    request.setRawHeader("X-Astra-Terminal",m_id.toLatin1());request.setRawHeader("X-Astra-Terminal-Secret",m_proof);
    if(!m_token.isEmpty())request.setRawHeader("Authorization","Bearer "+m_token);
    auto reply=m_network.post(request,json(payload));m_turnStream=reply;reply->setReadBufferSize(32768);
    struct State{QByteArray pending;qsizetype bytes=0;int characters=0;bool final=false,first=true;QString error;QElapsedTimer clock;};
    auto state=std::make_shared<State>();state->clock.start();
    connect(reply,&QNetworkReply::readyRead,this,[this,reply,id,state]{
        if(m_turnStream!=reply)return;auto data=reply->readAll();state->bytes+=data.size();state->pending+=data;
        if(state->bytes>256*1024){state->error=tr("Stream exceeded the reply limit.");reply->abort();return;}
        while(state->pending.contains('\n')){
            if(m_turnStream!=reply)return;
            const int n=state->pending.indexOf('\n');const auto line=state->pending.left(n);state->pending.remove(0,n+1);
            QJsonParseError parse;const auto packet=QJsonDocument::fromJson(line,&parse).object();
            if(parse.error!=QJsonParseError::NoError){state->error=tr("Core returned invalid streamed data.");reply->abort();return;}
            const auto type=packet.value("type").toString();
            if(type=="delta"&&!state->final){
                if(packet.value("id").toString()!=id){state->error=tr("Reply identity mismatch.");reply->abort();return;}
                const auto chunk=packet.value("text").toString();state->characters+=chunk.size();if(state->characters>6000){state->error=tr("Reply exceeded the text limit.");reply->abort();return;}
                if(state->first){state->first=false;qInfo().noquote()<<"ASTRA_PERF first_text_signal_ms="<<state->clock.elapsed();}
                emit conversationChunk(id,chunk,packet.value("provider").toString());
            }else if(type=="final"&&!state->final){
                const auto turn=packet.value("turn").toObject();
                if(turn.value("id").toString()!=id||turn.value("response").toString().isEmpty()){state->error=tr("Core returned an invalid completed reply.");reply->abort();return;}
                state->final=true;auto history=m_ai.value("history").toList();
                if(history.isEmpty()||history.last().toMap().value("id")!=id){if(history.size()>=40)history.removeFirst();history.append(turn.toVariantMap());m_ai.insert("history",history);emit aiChanged();}
                const auto timings = turn.value("timings").toObject();
                QStringList spans;
                for (const auto &name : QStringList{"classification_ms", "context_retrieval_ms",
                     "context_construction_ms", "tool_execution_ms", "first_token_ms", "load_ms",
                     "prompt_ms", "generation_ms", "total_ms"}) {
                    const auto value = timings.value(name);
                    if (value.isDouble())
                        spans.append(name + "=" + QString::number(value.toDouble(), 'f', 1));
                }
                if (!spans.isEmpty())
                    qInfo().noquote() << "ASTRA_PERF core_turn" << spans.join(' ');
                emit conversationReady(turn.toVariantMap());
            }else if(type=="error"){state->error=packet.value("error").toObject().value("message").toString(tr("The streamed reply was interrupted."));reply->abort();return;}
        }
    });
    connect(reply,&QNetworkReply::finished,this,[this,reply,state]{
        if(m_turnStream!=reply){reply->deleteLater();return;}m_turnStream=nullptr;
        if (!state->final) {
            const auto status = reply->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt();
            if (status == 401 || (!status && reply->error() != QNetworkReply::OperationCanceledError))
                connectionFailed(tr("ASTRA Core is unreachable or rejected authentication."));
            emit speechFailed(state->error.isEmpty() ? tr("The reply was interrupted before completion.") : state->error);
        }
        qInfo().noquote()<<"ASTRA_PERF turn_complete_ms="<<state->clock.elapsed();reply->deleteLater();
    });
}

void CoreClient::transcribe(const QByteArray &wav)
{
    if (!m_connected) {
        emit speechFailed(tr("Connect to ASTRA Core in Settings before sending a recording."));
        return;
    }
    cancelSpeech();
    const auto generation=m_speechGeneration;
    m_speech = send(QStringLiteral("/v1/stt"), wav, "audio/wav", 120000, 128 * 1024,
        [this,generation](const QByteArray &body, const QString &error) {
        if(generation!=m_speechGeneration)return;
        m_speech = nullptr;
        if (!error.isEmpty()) {
            emit speechFailed(error);
            return;
        }
        const auto data = QJsonDocument::fromJson(body).object();
        const auto status = data.value("status").toString();
        if (status != "ok" && status != "no_speech") {
            emit speechFailed(tr("ASTRA Core returned an invalid transcription."));
            return;
        }
        emit transcriptionReady(data.value("text").toString(), data.value("language").toString());
    });
}

void CoreClient::synthesize(const QString &text, qreal rate)
{
    stop(m_speech);
    const auto generation=++m_speechGeneration;
    QJsonObject data{{"text", text}, {"speed", rate}};
    if (m_voices.contains(m_voice))
        data.insert("voice", m_voice);
    m_speech = send(QStringLiteral("/v1/tts"), json(data), "application/json", 90000, 12 * 1024 * 1024,
        [this,generation](const QByteArray &body, const QString &error) {
        if(generation!=m_speechGeneration)return;
        m_speech = nullptr;
        if (!error.isEmpty())
            emit speechFailed(error);
        else if (!body.startsWith("RIFF") || body.mid(8, 4) != "WAVE")
            emit speechFailed(tr("ASTRA Core returned invalid speech audio."));
        else
            emit speechReady(body);
    });
}

QNetworkReply *CoreClient::send(const QString &path, const QByteArray &payload, const QByteArray &type,
                                 int timeoutMs, qsizetype limit, Completion completion)
{
    QUrl url = m_base;
    const int queryIndex = path.indexOf(QLatin1Char('?'));
    if (queryIndex >= 0) {
        url.setPath(path.left(queryIndex));
        url.setQuery(path.mid(queryIndex + 1), QUrl::TolerantMode);
    } else {
        url.setPath(path);
    }
    QNetworkRequest request(url);
    request.setAttribute(QNetworkRequest::RedirectPolicyAttribute, QNetworkRequest::ManualRedirectPolicy);
    if(path=="/v1/stt")request.setRawHeader("X-Astra-Transcription-Language",fastEnglish()?"en":"auto");
    request.setRawHeader("X-Astra-Terminal", m_id.toLatin1());
    request.setRawHeader("X-Astra-Terminal-Secret", m_proof);
    if (!m_token.isEmpty())
        request.setRawHeader("Authorization", "Bearer " + m_token);
    if (!type.isEmpty())
        request.setHeader(QNetworkRequest::ContentTypeHeader, type);
    auto clock=std::make_shared<QElapsedTimer>();clock->start();
    auto *reply = type.isEmpty() ? m_network.get(request) : m_network.post(request, payload);
    reply->setReadBufferSize(64 * 1024);
    auto bytes = std::make_shared<QByteArray>();
    const auto drain = [reply, bytes, limit] {
        bytes->append(reply->readAll());
        if (bytes->size() > limit && !reply->isFinished())
            reply->abort();
    };
    connect(reply, &QNetworkReply::readyRead, this, drain);
    QTimer::singleShot(timeoutMs, reply, [reply] {
        if (!reply->isFinished()) {
            reply->setProperty("astraTimeout", true);
            reply->abort();
        }
    });
    const auto epoch = m_connectionEpoch;
    connect(reply, &QNetworkReply::finished, this, [reply, bytes, limit, drain, clock, path, epoch, completion = std::move(completion), this] {
        drain();
        const int status = reply->attribute(QNetworkRequest::HttpStatusCodeAttribute).toInt();
        QString error;
        if (reply->property("astraTimeout").toBool())
            error = tr("ASTRA Core timed out.");
        else if (bytes->size() > limit)
            error = tr("ASTRA Core response exceeded the size limit.");
        else if (status < 200 || status >= 300 || reply->error() != QNetworkReply::NoError) {
            const auto details = QJsonDocument::fromJson(*bytes).object().value("error").toObject();
            error = details.value("message").toString().left(250);
            if (error.isEmpty())
                error = status >= 300 ? tr("ASTRA Core returned HTTP %1.").arg(status)
                                      : tr("ASTRA Core is unreachable. Check its address and network.");
        }
        if (path == "/v1/stt" || path == "/v1/tts" || path == "/v1/voice/claim") {
            const auto timing = QString::fromLatin1(reply->rawHeader("Server-Timing"));
            static const QRegularExpression allowed(R"((?:^|[, ])(upload|decode|stt|tts);dur=([0-9]{1,9}(?:\.[0-9]{1,4})?))");
            QStringList spans;
            auto matches = allowed.globalMatch(timing.left(512));
            while (matches.hasNext()) {
                const auto match = matches.next();
                spans.append(match.captured(1) + "_ms=" + match.captured(2));
            }
            qInfo().noquote() << "ASTRA_PERF" << path << "round_trip_ms=" << clock->elapsed()
                              << "response_bytes=" << bytes->size() << spans.join(' ');
        }
        reply->deleteLater();
        completion(*bytes, error);
        if (epoch == m_connectionEpoch && path != "/v1/terminals" && (status == 401 ||
                (status == 0 && reply->error() != QNetworkReply::NoError &&
                 reply->error() != QNetworkReply::OperationCanceledError)))
            connectionFailed(error);
    });
    return reply;
}

void CoreClient::stop(QPointer<QNetworkReply> &reply)
{
    if (reply) {
        reply->disconnect(this);
        reply->abort();
        reply->deleteLater();
        reply = nullptr;
    }
}

void CoreClient::cancelSpeech()
{
    ++m_speechGeneration;
    stop(m_turnStream);
    stop(m_speech);
}

void CoreClient::searchMemory(const QString &query)
{
    if (!m_connected || m_memoryRequest) return;
    const auto path=QStringLiteral("/v1/ai/memory?q=")+QString::fromLatin1(QUrl::toPercentEncoding(query.left(200)));
    m_memoryRequest=send(path,{}, {},22000,512*1024,[this](const QByteArray &body,const QString &error){
        m_memoryRequest=nullptr;
        if(error.isEmpty()) m_memory=QJsonDocument::fromJson(body).object().toVariantMap();
        else { m_memory.clear(); m_memory.insert("error",error); }
        emit memoryChanged();
    });
}
void CoreClient::manageMemory(const QString &action,const QString &id,const QString &name)
{
    QJsonObject data{{"action",action}};
    if(!id.isEmpty()) data.insert("id",id);
    if(!name.isEmpty()) data.insert("name",name);
    aiRequest(QStringLiteral("/v1/ai/memory"),data);
}
void CoreClient::refreshTimers(const QString &acknowledge)
{
    if(!m_connected || !m_ai.contains("capabilities")) return;
    if(m_timerRequest){if(!acknowledge.isEmpty() && !m_timerAckQueue.contains(acknowledge))m_timerAckQueue.append(acknowledge);return;}
    const QJsonObject data=acknowledge.isEmpty()?QJsonObject{}:QJsonObject{{"action","acknowledge"},{"id",acknowledge}};
    m_timerRequest=send(QStringLiteral("/v1/ai/timers"),data.isEmpty()?QByteArray{}:json(data),data.isEmpty()?QByteArray{}:QByteArray("application/json"),12000,64*1024,[this,acknowledge](const QByteArray &body,const QString &error){
        m_timerRequest=nullptr;
        if(error.isEmpty()) {m_timers=QJsonDocument::fromJson(body).object().value("timers").toArray().toVariantList();emit timersChanged();if(!acknowledge.isEmpty())QTimer::singleShot(0,this,[this]{refreshClock();});}
        if(!m_timerAckQueue.isEmpty()){const auto next=m_timerAckQueue.takeFirst();QTimer::singleShot(0,this,[this,next]{refreshTimers(next);});}
    });
}
void CoreClient::acknowledgeAction(const QString &id,const QString &outcome)
{
    cancelSpeech();
    m_speech=send(QStringLiteral("/v1/ai/action-ack"),json({{"id",id},{"outcome",outcome}}),"application/json",22000,128*1024,
        [this,id](const QByteArray &body,const QString &error){
        m_speech=nullptr;
        if(!error.isEmpty()){emit speechFailed(error);return;}
        const auto turn=QJsonDocument::fromJson(body).object().toVariantMap();
        if(turn.value("id")!=id){emit speechFailed(tr("Invalid action acknowledgement."));return;}
        auto history=m_ai.value("history").toList();
        for(auto &item:history) if(item.toMap().value("id")==id)item=turn;
        m_ai.insert("history",history);emit aiChanged();emit conversationReady(turn);
    });
}


QString CoreClient::monitoredCamera() const
{
    return m_settings.value("camera/monitorEntity/" + address()).toString();
}

void CoreClient::setMonitoredCamera(const QString &entity)
{
    static const QRegularExpression cameraId("^camera\\.[a-z0-9_]{1,200}$");
    if ((!entity.isEmpty() && !cameraId.match(entity).hasMatch()) || entity == monitoredCamera()) return;
    m_settings.setValue("camera/monitorEntity/" + address(), entity);
    if (entity.isEmpty()) m_settings.setValue("camera/monitorEnabled/" + address(), false);
    resetCameraDelivery();
    emit cameraMonitoringChanged();
    restartCameraListener();
}

bool CoreClient::cameraMonitoring() const
{
    return m_settings.value("camera/monitorEnabled/" + address(), false).toBool() && !monitoredCamera().isEmpty();
}

void CoreClient::setCameraMonitoring(bool enabled)
{
    if ((enabled && monitoredCamera().isEmpty()) || enabled == cameraMonitoring()) return;
    m_settings.setValue("camera/monitorEnabled/" + address(), enabled);
    resetCameraDelivery();
    emit cameraMonitoringChanged();
    restartCameraListener();
}

QString CoreClient::cameraMonitoringStatus() const
{
    using State = SentinelHealth::State;
    switch (m_cameraHealthState) {
    case State::Disarmed: return tr("Disarmed");
    case State::Listening: return tr("Armed · listening");
    case State::Reconnecting: return tr("Reconnecting");
    case State::Degraded: return tr("Monitoring degraded · verify camera video");
    case State::Unavailable:
        return connected() ? tr("Monitoring unavailable · detection source") : tr("Monitoring unavailable · Core offline");
    case State::Unknown: return tr("Monitoring health unknown or stale");
    }
    return {};
}

bool CoreClient::cameraMonitoringWarning() const
{
    return m_cameraHealthState != SentinelHealth::State::Disarmed
        && m_cameraHealthState != SentinelHealth::State::Listening;
}

void CoreClient::captureCameraHealth()
{
    if (!cameraMonitoring() || !m_cameras.contains("cameras")) return;
    const auto now = m_cameraHealthClock.elapsed();
    m_cameraSound = SentinelHealth::Source::Unavailable;
    m_cameraSoundAt = now;
    for (const auto &item : m_cameras.value("cameras").toList()) {
        const auto row = item.toMap();
        if (row.value("id").toString() != monitoredCamera()) continue;
        const auto health = row.value("health").toMap();
        const auto sound = health.value("sound").toMap();
        const auto status = sound.value("status").toString();
        if (status == "available") m_cameraSound = SentinelHealth::Source::Available;
        else if (status != "unavailable" && status != "not_configured")
            m_cameraSound = SentinelHealth::Source::Unknown;
        m_cameraSoundAt = now - qint64(sound.value("age_seconds").toDouble() * 1000);
        const auto video = health.value("video").toMap();
        const auto videoStatus = video.value("status").toString();
        const auto reachability = health.value("reachability").toMap().value("status").toString();
        if (videoStatus == "unavailable" || reachability == "unavailable")
            m_cameraVideoFailed = true;
        else if (videoStatus == "operational")
            m_cameraVideoFailed = false;
        break;
    }
    updateCameraMonitoringHealth();
}

void CoreClient::updateCameraMonitoringHealth()
{
    const auto now = m_cameraHealthClock.elapsed();
    const bool armed = cameraMonitoring();
    const auto sound = m_cameraSoundAt != -1 && SentinelHealth::fresh(now - m_cameraSoundAt, 30000)
        ? m_cameraSound : SentinelHealth::Source::Unknown;
    const bool listener = (m_cameraListenerReady && SentinelHealth::fresh(now - m_cameraListenerAt, 45000))
        || (m_cameraListener != nullptr && m_cameraListenerDelay == 1000);
    const auto state = SentinelHealth::classify(armed, connected(), listener, sound, m_cameraVideoFailed);
    if (state != m_cameraHealthState) {
        m_cameraHealthState = state;
        emit cameraMonitoringStatusChanged();
    }
    if (m_cameraHealth.shouldNotify(state, now, m_cameraWarningMuted)) {
#ifdef Q_OS_ANDROID
        QJniObject::callStaticMethod<void>("org/astra/terminal/TabletStatus", "soundMonitoringWarning", "()V");
#endif
    }
    if (armed && connected() && (m_cameraHealthRequestedAt < 0 || now - m_cameraHealthRequestedAt >= 10000)) {
        m_cameraHealthRequestedAt = now;
        refreshCameras();
    }
}

void CoreClient::resetCameraDelivery()
{
    m_cameraArm.clear();
    m_cameraCoreSession.clear();
    m_cameraCursor = 0;
    m_cameraSoundAt = m_cameraHealthRequestedAt = m_cameraListenerAt = -1;
    m_cameraVideoFailed = false;
    m_cameraHealth = {};
}

void CoreClient::restartCameraListener()
{
    m_cameraListenerRetry.stop();
    stop(m_cameraListener);
    m_cameraListenerDelay = 1000;
    m_cameraListenerReady = false;
    if (!connected()) {
        m_cameraSoundAt = m_cameraHealthRequestedAt = -1;
        stop(m_cameraInventory);
    }
    if (cameraMonitoring()) m_cameraHealthTimer.start();
    else m_cameraHealthTimer.stop();
    updateCameraMonitoringHealth();
    m_cameraListenerRetry.start(250);
}

void CoreClient::listenForCameraSound()
{
    if (m_cameraListener || !connected() || !cameraMonitoring()) return;
    const auto entity = monitoredCamera();
    if (m_cameraArm.isEmpty())
        m_cameraArm = QUuid::createUuid().toString(QUuid::Id128);
    const auto arm = m_cameraArm;
    const auto path = "/v1/cameras/listen/" + entity + "?arm=" + arm
        + "&core_session=" + m_cameraCoreSession + "&ack=" + QString::number(m_cameraCursor);
    m_cameraListener = send(path, {}, {}, 35000, 4096,
        [this, entity, arm](const QByteArray &body, const QString &error) {
            m_cameraListener = nullptr;
            if (!connected() || !cameraMonitoring() || entity != monitoredCamera() || arm != m_cameraArm) return;
            const auto result = QJsonDocument::fromJson(body).object();
            const auto activity = result.value("activity");
            const bool legacy = !result.contains("core_session") && !result.contains("cursor")
                && !result.contains("event_id");
            const auto session = result.value("core_session").toString();
            bool cursorOk = false, eventOk = false;
            const auto cursor = result.value("cursor").toString().toLongLong(&cursorOk);
            const auto event = result.value("event_id").toString().toLongLong(&eventOk);
            static const QRegularExpression sessionId("^[0-9a-f]{32}$");
            const bool listening = error.isEmpty() && activity.isBool() &&
                (legacy || (sessionId.match(session).hasMatch() && cursorOk && cursor >= 0 &&
                            (!activity.toBool() || (session == m_cameraCoreSession && eventOk && event > cursor))));
            if (listening) m_cameraListenerAt = m_cameraHealthClock.elapsed();
            if (m_cameraListenerReady != listening) {
                m_cameraListenerReady = listening;
                if (listening)
                    qInfo() << "ASTRA_CORE camera_subscription_restored";
            }
            updateCameraMonitoringHealth();
            if (listening) {
                m_cameraListenerDelay = 1000;
                if (!legacy && session != m_cameraCoreSession) {
                    m_cameraCoreSession = session;
                    m_cameraCursor = cursor;
                }
                if (activity.toBool() && (legacy || event > m_cameraCursor)) {
                    emit cameraSoundDetected(entity);
                    // QML processes the signal synchronously. Acknowledgement
                    // says nothing about playback, speakers or physical alerts.
                    if (arm != m_cameraArm) return;
                    if (!legacy)
                        m_cameraCursor = event;
                }
                m_cameraListenerRetry.start(0);
            } else {
                m_cameraListenerRetry.start(m_cameraListenerDelay);
                m_cameraListenerDelay = std::min(m_cameraListenerDelay * 2, 30000);
            }
        });
}
