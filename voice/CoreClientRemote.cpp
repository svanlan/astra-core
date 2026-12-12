#include "CoreClient.h"
#include <QDateTime>
#include <QGuiApplication>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QSysInfo>
#include <QElapsedTimer>
#include <QUuid>
#ifdef Q_OS_ANDROID
#include <QCoreApplication>
#include <QJniObject>
#endif

namespace {
constexpr int kMaxExecutedCommands = 200;
}

void CoreClient::clockRequest(const QJsonObject &data)
{
    if(!m_connected)return;
    if(m_clockBusy){if(!data.isEmpty())m_clockQueue.prepend(data);return;}
    m_clockBusy=true;emit clockChanged();
    send("/v1/clock",data.isEmpty()?QByteArray{}:QJsonDocument(data).toJson(QJsonDocument::Compact),
         data.isEmpty()?QByteArray{}:QByteArray("application/json"),12000,128*1024,
         [this](const QByteArray &body,const QString &error){
        m_clockBusy=false;m_clockStatus=error;
        if(error.isEmpty()){
            m_clockState=QJsonDocument::fromJson(body).object().toVariantMap();
            m_clockOffset=m_clockState.value("server_time").toDouble()-QDateTime::currentMSecsSinceEpoch()/1000.0;
            m_clockState.insert("client_offset",m_clockOffset);
            m_timers=m_clockState.value("timers").toList();emit timersChanged();
        }
        emit clockChanged();
        if(!error.isEmpty())m_clockQueue.clear();
        else if(!m_clockQueue.isEmpty()){const auto next=m_clockQueue.takeFirst();QTimer::singleShot(0,this,[this,next]{clockRequest(next);});}
    });
}
void CoreClient::refreshClock(){clockRequest({});}
void CoreClient::clockCommand(const QString &action,const QVariantMap &fields){
    auto args=QJsonObject::fromVariantMap(fields);args.insert("action",action);
    args.insert("request_id",QUuid::createUuid().toString(QUuid::WithoutBraces));
    if(!m_connected){m_clockStatus=tr("Connect to Core to change timers and alarms.");emit clockChanged();return;}
    if(m_clockBusy){if(m_clockQueue.size()<64)m_clockQueue.append(args);return;}
    clockRequest(args);
}
qint64 CoreClient::monotonicMilliseconds() const {
#ifdef Q_OS_ANDROID
    return QJniObject::callStaticMethod<jlong>("android/os/SystemClock","elapsedRealtime","()J");
#else
    QElapsedTimer timer;timer.start();return timer.msecsSinceReference();
#endif
}
void CoreClient::syncClockAlerts(bool priority,bool enabled){
#ifdef Q_OS_ANDROID
    auto ctx=QNativeInterface::QAndroidApplication::context();
    QJsonObject payload=QJsonObject::fromVariantMap(m_clockState);
    payload.insert("priority",priority);payload.insert("enabled",enabled);
    payload.insert("offset",m_clockOffset);
    payload.insert("terminal",m_id);
    const auto data=QJniObject::fromString(QString::fromUtf8(QJsonDocument(payload).toJson(QJsonDocument::Compact)));
    QJniObject::callStaticMethod<void>("org/astra/terminal/ClockAlerts","sync","(Landroid/content/Context;Ljava/lang/String;)V",ctx.object(),data.object());
#else
    Q_UNUSED(priority);Q_UNUSED(enabled);
#endif
}
QString CoreClient::clockBackgroundStatus() const {
#ifdef Q_OS_ANDROID
    auto ctx=QNativeInterface::QAndroidApplication::context();
    return QJniObject::callStaticObjectMethod("org/astra/terminal/ClockAlerts","status","(Landroid/content/Context;)Ljava/lang/String;",ctx.object()).toString();
#else
    return tr("Foreground Clock alerts only on this platform.");
#endif
}
void CoreClient::requestClockPermission(){
#ifdef Q_OS_ANDROID
    auto ctx=QNativeInterface::QAndroidApplication::context();
    QJniObject::callStaticMethod<void>("org/astra/terminal/ClockAlerts","permissions","(Landroid/content/Context;)V",ctx.object());
#endif
}

void CoreClient::cortexRequest(const QString &action, const QString &id, const QString &text)
{
    if (!m_connected) return;
    if(m_cortexBusy) {
        if(action=="state")return;
        if(action!="cancel"){m_cortexState.insert("error",tr("A task request is in progress. Wait for its result."));emit cortexChanged();return;}
        ++m_cortexEpoch;
        if(m_cortexRequest)m_cortexRequest->abort();
    }
    const auto epoch=++m_cortexEpoch;
    m_cortexBusy = true;
    const QJsonObject args{{"action",action},{"id",id},{"text",text}};
    m_cortexRequest=send(QStringLiteral("/v1/cortex/control"),QJsonDocument(args).toJson(QJsonDocument::Compact),
         "application/json",35000,256*1024,[this,epoch](const QByteArray &body,const QString &error){
        if(epoch!=m_cortexEpoch)return;
        m_cortexBusy=false;
        m_cortexRequest=nullptr;
        if(error.isEmpty())m_cortexState=QJsonDocument::fromJson(body).object().toVariantMap();
        else m_cortexState.insert("error",error);
        emit cortexChanged();
    });
    emit cortexChanged();
}

void CoreClient::startRemoteCommandPolling()
{
    if (!m_remoteCommandPoll.isActive()) {
        m_remoteCommandPoll.setInterval(5000);
        connect(&m_remoteCommandPoll, &QTimer::timeout, this, &CoreClient::pollRemoteCommands, Qt::UniqueConnection);
        m_remoteCommandPoll.start();
    }
    pollRemoteCommands();
    fetchRemoteSettings();
}

void CoreClient::stopRemoteCommandPolling()
{
    m_remoteCommandPoll.stop();
    stop(m_remoteCommandRequest);
    stop(m_remoteSettingsRequest);
}

void CoreClient::pollRemoteCommands()
{
    if (!m_connected || m_remoteCommandRequest)
        return;
    m_remoteCommandRequest = send(QStringLiteral("/v1/terminals/commands"), {}, {}, 10000, 128 * 1024,
        [this](const QByteArray &body, const QString &error) {
        m_remoteCommandRequest = nullptr;
        if (!error.isEmpty())
            return;
        const auto obj = QJsonDocument::fromJson(body).object();
        const auto list = obj.value(QStringLiteral("commands")).toArray();
        const auto nowUtc = QDateTime::currentDateTimeUtc();
        for (const auto &entry : list) {
            const auto cmdObj = entry.toObject();
            const auto id = cmdObj.value(QStringLiteral("id")).toString();
            const auto command = cmdObj.value(QStringLiteral("command")).toString();
            const auto expiresStr = cmdObj.value(QStringLiteral("expires_at")).toString();
            const auto args = cmdObj.value(QStringLiteral("args")).toObject().toVariantMap();
            if (id.isEmpty() || command.isEmpty())
                continue;
            // Replay / duplicate execution guard
            if (m_executedCommandIds.contains(id)) {
                ackRemoteCommand(id, QStringLiteral("failed"), QStringLiteral("Duplicate command ID rejected by terminal replay guard."));
                continue;
            }
            // Client-side TTL expiration guard
            if (!expiresStr.isEmpty()) {
                const auto exp = QDateTime::fromString(expiresStr, Qt::ISODate);
                if (exp.isValid() && exp.toUTC() < nowUtc) {
                    ackRemoteCommand(id, QStringLiteral("failed"), QStringLiteral("Command expired before execution on terminal."));
                    continue;
                }
            }
            if (m_executedCommandOrder.size() >= kMaxExecutedCommands) {
                const auto oldest = m_executedCommandOrder.takeFirst();
                m_executedCommandIds.remove(oldest);
            }
            m_executedCommandIds.insert(id);
            m_executedCommandOrder.append(id);
            emit remoteCommandReceived(id, command, args);
        }
    });
}

void CoreClient::fetchRemoteSettings()
{
    if (!m_connected || m_remoteSettingsRequest)
        return;
    m_remoteSettingsRequest = send(QStringLiteral("/v1/terminals/settings"), {}, {}, 10000, 64 * 1024,
        [this](const QByteArray &body, const QString &error) {
        m_remoteSettingsRequest = nullptr;
        if (!error.isEmpty())
            return;
        const auto obj = QJsonDocument::fromJson(body).object();
        const int rev = obj.value(QStringLiteral("revision")).toInt(0);
        const auto settings = obj.value(QStringLiteral("settings")).toObject().toVariantMap();
        if (rev > 0 && rev != m_lastAppliedSettingsRev && !settings.isEmpty()) {
            m_lastAppliedSettingsRev = rev;
            emit remoteSettingsReceived(settings, rev);
        }
    });
}

void CoreClient::ackRemoteCommand(const QString &commandId, const QString &status,
                                  const QString &message, const QVariantMap &appliedState)
{
    if (!m_connected || commandId.isEmpty())
        return;
    QJsonObject payload;
    payload.insert(QStringLiteral("status"), status);
    payload.insert(QStringLiteral("message"), message.left(290));
    payload.insert(QStringLiteral("applied_state"), QJsonObject::fromVariantMap(appliedState));
    const auto path = QStringLiteral("/v1/terminals/commands/") + commandId + QStringLiteral("/ack");
    send(path, QJsonDocument(payload).toJson(QJsonDocument::Compact), "application/json", 12000, 16 * 1024,
         [](const QByteArray &, const QString &) {});
}

void CoreClient::reportTerminalState(const QVariantMap &state, int appliedRevision)
{
    if (!m_connected)
        return;
    QJsonObject payload;
    payload.insert(QStringLiteral("applied_revision"), appliedRevision > 0 ? appliedRevision : m_lastAppliedSettingsRev);
    payload.insert(QStringLiteral("state"), QJsonObject::fromVariantMap(state));
    send(QStringLiteral("/v1/terminals/state"), QJsonDocument(payload).toJson(QJsonDocument::Compact),
         "application/json", 10000, 16 * 1024, [](const QByteArray &, const QString &) {});
}

int CoreClient::currentAudioVolume() const
{
#ifdef Q_OS_ANDROID
    const auto context = QNativeInterface::QAndroidApplication::context();
    if (!context.isValid())
        return -1;
    const QJniObject contextObj(context.object());
    const auto serviceName = QJniObject::getStaticObjectField<jstring>("android/content/Context", "AUDIO_SERVICE");
    const auto audio = contextObj.callObjectMethod("getSystemService", "(Ljava/lang/String;)Ljava/lang/Object;", serviceName.object());
    if (!audio.isValid())
        return -1;
    constexpr jint streamMusic = 3;
    const jint cur = audio.callMethod<jint>("getStreamVolume", "(I)I", streamMusic);
    const jint maxVol = audio.callMethod<jint>("getStreamMaxVolume", "(I)I", streamMusic);
    if (maxVol <= 0)
        return -1;
    return qRound((double(cur) / double(maxVol)) * 100.0);
#else
    return -1;
#endif
}

int CoreClient::setAudioVolume(int percent)
{
#ifdef Q_OS_ANDROID
    const auto context = QNativeInterface::QAndroidApplication::context();
    if (!context.isValid())
        return -1;
    const QJniObject contextObj(context.object());
    const auto serviceName = QJniObject::getStaticObjectField<jstring>("android/content/Context", "AUDIO_SERVICE");
    const auto audio = contextObj.callObjectMethod("getSystemService", "(Ljava/lang/String;)Ljava/lang/Object;", serviceName.object());
    if (!audio.isValid())
        return -1;
    constexpr jint streamMusic = 3;
    const jint maxVol = audio.callMethod<jint>("getStreamMaxVolume", "(I)I", streamMusic);
    if (maxVol <= 0)
        return -1;
    const int clamped = qBound(0, percent, 100);
    const jint target = qRound((double(clamped) / 100.0) * double(maxVol));
    audio.callMethod<void>("setStreamVolume", "(III)V", streamMusic, target, 0);
    return currentAudioVolume();
#else
    Q_UNUSED(percent)
    return -1;
#endif
}

bool CoreClient::setAudioMuted(bool muted)
{
#ifdef Q_OS_ANDROID
    const auto context = QNativeInterface::QAndroidApplication::context();
    if (!context.isValid())
        return false;
    const QJniObject contextObj(context.object());
    const auto serviceName = QJniObject::getStaticObjectField<jstring>("android/content/Context", "AUDIO_SERVICE");
    const auto audio = contextObj.callObjectMethod("getSystemService", "(Ljava/lang/String;)Ljava/lang/Object;", serviceName.object());
    if (!audio.isValid())
        return false;
    constexpr jint streamMusic = 3;
    constexpr jint adjustMute = -100;
    constexpr jint adjustUnmute = 100;
    audio.callMethod<void>("adjustStreamVolume", "(III)V", streamMusic, muted ? adjustMute : adjustUnmute, 0);
    return true;
#else
    Q_UNUSED(muted)
    return false;
#endif
}

QVariantMap CoreClient::deviceDiagnostics() const
{
    QVariantMap out;
    out.insert(QStringLiteral("terminal_id"), m_id);
    out.insert(QStringLiteral("terminal_name"), m_name);
    out.insert(QStringLiteral("profile"), m_profile);
    out.insert(QStringLiteral("app_version"), QStringLiteral(ASTRA_VERSION));
    out.insert(QStringLiteral("build_code"), ASTRA_BUILD_CODE);
    out.insert(QStringLiteral("os"), QSysInfo::prettyProductName());
    out.insert(QStringLiteral("cpu_arch"), QSysInfo::currentCpuArchitecture());
    out.insert(QStringLiteral("connected"), m_connected);
    out.insert(QStringLiteral("core_address"), m_base.toString());
    out.insert(QStringLiteral("audio_volume_pct"), currentAudioVolume());
    out.insert(QStringLiteral("selected_voice"), m_voice);
    out.insert(QStringLiteral("sentinel_armed"), cameraMonitoring());
    out.insert(QStringLiteral("sentinel_camera"), monitoredCamera());
    out.insert(QStringLiteral("sentinel_status"), cameraMonitoringStatus());
    out.insert(QStringLiteral("applied_settings_revision"), m_lastAppliedSettingsRev);
    return out;
}

bool CoreClient::restartApplication()
{
#ifdef Q_OS_ANDROID
    const auto context = QNativeInterface::QAndroidApplication::context();
    if (!context.isValid())
        return false;
    const QJniObject ctx(context.object());
    const auto pm = ctx.callObjectMethod("getPackageManager", "()Landroid/content/pm/PackageManager;");
    const auto pkg = ctx.callObjectMethod("getPackageName", "()Ljava/lang/String;");
    if (!pm.isValid() || !pkg.isValid())
        return false;
    const auto intent = pm.callObjectMethod("getLaunchIntentForPackage",
        "(Ljava/lang/String;)Landroid/content/Intent;", pkg.object<jstring>());
    if (!intent.isValid())
        return false;
    const auto comp = intent.callObjectMethod("getComponent", "()Landroid/content/ComponentName;");
    if (!comp.isValid())
        return false;
    const auto restartIntent = QJniObject::callStaticObjectMethod("android/content/Intent",
        "makeRestartActivityTask", "(Landroid/content/ComponentName;)Landroid/content/Intent;", comp.object());
    if (!restartIntent.isValid())
        return false;
    ctx.callMethod<void>("startActivity", "(Landroid/content/Intent;)V", restartIntent.object());
    QTimer::singleShot(300, qGuiApp, &QCoreApplication::quit);
    return true;
#else
    return false;
#endif
}

bool CoreClient::kidsMode() const
{
    const QString live = m_juniorState.value(QStringLiteral("mode")).toString();
    if (!live.isEmpty())
        return live == QStringLiteral("kids");
    return m_settings.value(QStringLiteral("junior/operatingMode"), QStringLiteral("standard")).toString() == QStringLiteral("kids");
}

void CoreClient::applyJuniorPayload(const QVariantMap &payload)
{
    if (payload.isEmpty())
        return;
    m_juniorState = payload;
    const QString mode = payload.value(QStringLiteral("mode")).toString();
    if (mode == QStringLiteral("kids") || mode == QStringLiteral("standard")) {
        m_settings.setValue(QStringLiteral("junior/operatingMode"), mode);
        m_settings.sync();
    }
    emit juniorChanged();
}

void CoreClient::refreshJuniorState(bool force)
{
    if (!m_connected)
        return;
    m_juniorBusy = true;
    emit juniorChanged();
    const QString path = force ? QStringLiteral("/v1/junior/state?force=1") : QStringLiteral("/v1/junior/state");
    send(path, {}, {}, 15000, 1024 * 1024,
         [this](const QByteArray &body, const QString &error) {
             m_juniorBusy = false;
             if (!error.isEmpty()) {
                 emit juniorChanged();
                 return;
             }
             const auto obj = QJsonDocument::fromJson(body).object();
             if (!obj.isEmpty())
                 applyJuniorPayload(obj.toVariantMap());
             else
                 emit juniorChanged();
         });
}

void CoreClient::toggleJuniorRoutine(const QString &rid)
{
    if (!m_connected || rid.trimmed().isEmpty())
        return;
    send(QStringLiteral("/v1/junior/routine/") + QString::fromUtf8(QUrl::toPercentEncoding(rid)) + QStringLiteral("/toggle"),
         QByteArray("{}"), QByteArray("application/json"), 8000, 256 * 1024,
         [this](const QByteArray &body, const QString &error) {
             if (!error.isEmpty())
                 return;
             const auto obj = QJsonDocument::fromJson(body).object();
             if (!obj.isEmpty())
                 applyJuniorPayload(obj.toVariantMap());
         });
}

void CoreClient::toggleJuniorFavorite(const QString &id, const QString &title, const QString &kind, const QString &coverUrl)
{
    if (!m_connected || id.trimmed().isEmpty())
        return;
    QJsonObject payload;
    payload.insert(QStringLiteral("id"), id);
    payload.insert(QStringLiteral("title"), title);
    payload.insert(QStringLiteral("kind"), kind);
    payload.insert(QStringLiteral("cover_url"), coverUrl);
    send(QStringLiteral("/v1/junior/favorites/toggle"),
         QJsonDocument(payload).toJson(QJsonDocument::Compact), QByteArray("application/json"), 8000, 256 * 1024,
         [this](const QByteArray &body, const QString &error) {
             if (!error.isEmpty())
                 return;
             const auto obj = QJsonDocument::fromJson(body).object();
             if (!obj.isEmpty())
                 applyJuniorPayload(obj.toVariantMap());
         });
}

void CoreClient::saveJuniorArtwork(const QString &title, const QString &pngBase64)
{
    if (!m_connected || pngBase64.isEmpty()) {
        emit juniorArtworkSaved(false, QStringLiteral("Core offline — drawing kept on canvas."));
        return;
    }
    QJsonObject payload;
    payload.insert(QStringLiteral("title"), title.trimmed().isEmpty() ? QStringLiteral("My Drawing") : title.trimmed());
    payload.insert(QStringLiteral("image_base64"), pngBase64);
    send(QStringLiteral("/v1/junior/artwork"),
         QJsonDocument(payload).toJson(QJsonDocument::Compact), QByteArray("application/json"), 15000, 1024 * 1024,
         [this](const QByteArray &body, const QString &error) {
             if (!error.isEmpty()) {
                 emit juniorArtworkSaved(false, QStringLiteral("Could not save drawing."));
                 return;
             }
             const auto obj = QJsonDocument::fromJson(body).object();
             const auto j = obj.value(QStringLiteral("junior")).toObject();
             if (!j.isEmpty())
                 applyJuniorPayload(j.toVariantMap());
             emit juniorArtworkSaved(obj.value(QStringLiteral("ok")).toBool(true), QStringLiteral("Saved to My Stuff!"));
         });
}

void CoreClient::deleteJuniorArtwork(const QString &artId)
{
    if (!m_connected || artId.trimmed().isEmpty())
        return;
    send(QStringLiteral("/v1/junior/artwork/") + QString::fromUtf8(QUrl::toPercentEncoding(artId)) + QStringLiteral("/delete"),
         QByteArray("{}"), QByteArray("application/json"), 8000, 1024 * 1024,
         [this](const QByteArray &body, const QString &error) {
             if (!error.isEmpty())
                 return;
             const auto obj = QJsonDocument::fromJson(body).object();
             if (!obj.isEmpty())
                 applyJuniorPayload(obj.toVariantMap());
         });
}

void CoreClient::transformJuniorArtwork(const QString &title, const QString &style, const QString &pngBase64)
{
    if (!m_connected || pngBase64.isEmpty()) {
        emit juniorMagicArtReady(false, QString(), QString(), QStringLiteral("Not connected to ASTRA Core."));
        return;
    }
    QJsonObject payload;
    payload.insert(QStringLiteral("title"), title.isEmpty() ? QStringLiteral("My Drawing") : title);
    payload.insert(QStringLiteral("style"), style.isEmpty() ? QStringLiteral("pixar") : style);
    payload.insert(QStringLiteral("png_base64"), pngBase64);
    send(QStringLiteral("/v1/junior/artwork/magic"),
         QJsonDocument(payload).toJson(QJsonDocument::Compact), QByteArray("application/json"), 55000, 2 * 1024 * 1024,
         [this](const QByteArray &body, const QString &error) {
             const auto obj = QJsonDocument::fromJson(body).object();
             if (!error.isEmpty()) {
                 const auto errObj = obj.value(QStringLiteral("error")).toObject();
                 const QString msg = errObj.value(QStringLiteral("message")).toString();
                 emit juniorMagicArtReady(false, QString(), QString(), msg.isEmpty() ? error : msg);
                 return;
             }
             const auto st = obj.value(QStringLiteral("state")).toObject();
             if (!st.isEmpty())
                 applyJuniorPayload(st.toVariantMap());
             const QString mUrl = juniorFullUrl(obj.value(QStringLiteral("magic")).toObject().value(QStringLiteral("image_url")).toString());
             const QString oUrl = juniorFullUrl(obj.value(QStringLiteral("original")).toObject().value(QStringLiteral("image_url")).toString());
             if (mUrl.isEmpty()) {
                 emit juniorMagicArtReady(false, QString(), QString(), QStringLiteral("Magic Art did not return an image."));
                 return;
             }
             emit juniorMagicArtReady(true, mUrl, oUrl, QStringLiteral("Magic Art saved to My Stuff!"));
         });
}

void CoreClient::verifyJuniorPin(const QString &pin)
{
    if (!m_connected) {
        emit juniorPinResult(false);
        return;
    }
    QJsonObject payload;
    payload.insert(QStringLiteral("pin"), pin);
    send(QStringLiteral("/v1/junior/verify-pin"),
         QJsonDocument(payload).toJson(QJsonDocument::Compact), QByteArray("application/json"), 6000, 8192,
         [this](const QByteArray &body, const QString &error) {
             if (!error.isEmpty()) {
                 emit juniorPinResult(false);
                 return;
             }
             const auto obj = QJsonDocument::fromJson(body).object();
             emit juniorPinResult(obj.value(QStringLiteral("ok")).toBool(false));
         });
}

void CoreClient::checkJuniorVoiceCommand(const QString &text)
{
    if (!m_connected || text.trimmed().isEmpty())
        return;
    QJsonObject payload;
    payload.insert(QStringLiteral("text"), text);
    payload.insert(QStringLiteral("profile"), m_ai.value(QStringLiteral("profile"), QStringLiteral("family")).toString());
    send(QStringLiteral("/v1/junior/voice-command"),
         QJsonDocument(payload).toJson(QJsonDocument::Compact), QByteArray("application/json"), 6000, 65536,
         [this](const QByteArray &body, const QString &error) {
             if (!error.isEmpty())
                 return;
             const auto obj = QJsonDocument::fromJson(body).object();
             if (!obj.value(QStringLiteral("handled")).toBool(false))
                 return;
             const auto action = obj.value(QStringLiteral("action")).toObject();
             if (action.value(QStringLiteral("type")).toString() == QStringLiteral("play_bedtime_story")) {
                 emit juniorStoryPlayRequested(action.value(QStringLiteral("story")).toObject().toVariantMap());
             }
             const QString msg = obj.value(QStringLiteral("response")).toString();
             if (!msg.isEmpty())
                 emit juniorVoiceHandled(msg);
         });
}

QString CoreClient::juniorFullUrl(const QString &path) const
{
    if (path.isEmpty())
        return QString();
    if (path.startsWith(QStringLiteral("http://")) || path.startsWith(QStringLiteral("https://")))
        return path;
    QString base = m_base.toString();
    while (base.endsWith('/'))
        base.chop(1);
    return base + (path.startsWith('/') ? path : (QStringLiteral("/") + path));
}

void CoreClient::speakKids(const QString &text)
{
    const QString clean = text.trimmed();
    if (clean.isEmpty())
        return;
#ifdef Q_OS_ANDROID
    const auto context = QNativeInterface::QAndroidApplication::context();
    const auto jtext = QJniObject::fromString(clean);
    QJniObject::callStaticMethod<void>(
        "org/astra/terminal/KidsSpeech", "speak",
        "(Landroid/content/Context;Ljava/lang/String;)V",
        context.object(), jtext.object());
#endif
}

void CoreClient::stopKidsSpeech()
{
#ifdef Q_OS_ANDROID
    QJniObject::callStaticMethod<void>("org/astra/terminal/KidsSpeech", "stop", "()V");
#endif
}

void CoreClient::loadKidsPlexEpisodes(const QString &showId)
{
    const QString cleanId = showId.trimmed();
    if (!m_connected || cleanId.isEmpty()) {
        emit kidsPlexEpisodesLoaded(cleanId, {}, QStringLiteral("Not connected to ASTRA Core."));
        return;
    }
    send(QStringLiteral("/v1/media/plex/episodes/") + QString::fromUtf8(QUrl::toPercentEncoding(cleanId)),
         {}, {}, 15000, 2 * 1024 * 1024,
         [this, cleanId](const QByteArray &body, const QString &error) {
             if (!error.isEmpty()) {
                 emit kidsPlexEpisodesLoaded(cleanId, {}, error);
                 return;
             }
             const auto obj = QJsonDocument::fromJson(body).object();
             const auto status = obj.value(QStringLiteral("status")).toString();
             const auto arr = obj.value(QStringLiteral("items")).toArray();
             if (arr.isEmpty() && status != QStringLiteral("connected")) {
                 emit kidsPlexEpisodesLoaded(cleanId, {}, QStringLiteral("Could not load episodes from Plex."));
                 return;
             }
             emit kidsPlexEpisodesLoaded(cleanId, arr.toVariantList(), QString());
         });
}

void CoreClient::startKidsPlexPlay(const QString &mediaId, const QString &title)
{
    const QString cleanId = mediaId.trimmed();
    if (!m_connected || cleanId.isEmpty()) {
        emit kidsPlexPlayReady(QString(), title, QStringLiteral("Not connected to ASTRA Core."));
        return;
    }
    send(QStringLiteral("/v1/media/plex/play/") + QString::fromUtf8(QUrl::toPercentEncoding(cleanId)),
         QByteArray("{}"), QByteArray("application/json"), 12000, 65536,
         [this, title](const QByteArray &body, const QString &error) {
             const auto obj = QJsonDocument::fromJson(body).object();
             if (!error.isEmpty()) {
                 const QString msg = obj.value(QStringLiteral("message")).toString();
                 emit kidsPlexPlayReady(QString(), title, msg.isEmpty() ? error : msg);
                 return;
             }
             const QString path = obj.value(QStringLiteral("path")).toString();
             if (path.isEmpty()) {
                 const QString msg = obj.value(QStringLiteral("message")).toString();
                 emit kidsPlexPlayReady(QString(), title, msg.isEmpty() ? QStringLiteral("Plex could not start this video.") : msg);
                 return;
             }
             emit kidsPlexPlayReady(juniorFullUrl(path), title, QString());
         });
}
