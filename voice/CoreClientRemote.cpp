#include "CoreClient.h"
#include "PcmWav.h"
#include <QColor>
#include <QCryptographicHash>
#include <QDateTime>
#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QGuiApplication>
#include <QImage>
#include <QJsonArray>
#include <QJsonDocument>
#include <QJsonObject>
#include <QMediaDevices>
#include <QStandardPaths>
#include <QSysInfo>
#include <QElapsedTimer>
#include <QUuid>
#include <algorithm>
#include <cmath>
#include <vector>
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

void CoreClient::reportForge(const QVariantMap &fields)
{
    if (!m_connected || !kidsMode())
        return;
    send(QStringLiteral("/v1/junior/forge"),
         QJsonDocument(QJsonObject::fromVariantMap(fields)).toJson(QJsonDocument::Compact),
         QByteArray("application/json"), 8000, 256 * 1024,
         [this](const QByteArray &body, const QString &error) {
             if (!error.isEmpty())
                 return;
             const auto data = QJsonDocument::fromJson(body).object().toVariantMap();
             const auto current = m_juniorState.value(QStringLiteral("forge")).toMap();
             if (!data.isEmpty() && data.value(QStringLiteral("child")) == current.value(QStringLiteral("child"))) {
                 m_juniorState.insert(QStringLiteral("forge"), data);
                 emit juniorChanged();
             }
         });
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

void CoreClient::saveJuniorArtworkFile(const QString &title, const QString &pngFilePath)
{
    QString localPath = pngFilePath;
    if (localPath.startsWith(QStringLiteral("file://")))
        localPath = QUrl(localPath).toLocalFile();
    QFile f(localPath);
    if (localPath.isEmpty() || !f.open(QIODevice::ReadOnly)) {
        emit juniorArtworkSaved(false, QStringLiteral("Could not export drawing."));
        return;
    }
    const QByteArray bytes = f.readAll();
    f.close();
    QFile::remove(localPath);
    if (bytes.size() < 64) {
        emit juniorArtworkSaved(false, QStringLiteral("Could not export drawing."));
        return;
    }
    const QString dataUrl = QStringLiteral("data:image/png;base64,") + QString::fromLatin1(bytes.toBase64());
    saveJuniorArtwork(title, dataUrl);
}

QString CoreClient::kidsTempArtPath(const QString &prefix) const
{
    const QString baseDir = QStandardPaths::writableLocation(QStandardPaths::CacheLocation) + QStringLiteral("/kids_art");
    QDir dir(baseDir);
    dir.mkpath(QStringLiteral("."));
    const QFileInfoList existing = dir.entryInfoList(QStringList{QStringLiteral("*.png")}, QDir::Files, QDir::Time);
    for (int i = 36; i < existing.size(); ++i)
        QFile::remove(existing.at(i).absoluteFilePath());
    const QString safe = prefix.isEmpty() ? QStringLiteral("art") : prefix;
    return baseDir + QStringLiteral("/") + safe + QStringLiteral("_")
           + QUuid::createUuid().toString(QUuid::Id128).left(12) + QStringLiteral(".png");
}

QString CoreClient::kidsFloodFillFile(const QString &pngFilePath, double normX, double normY, const QString &hexColor) const
{
    QString localPath = pngFilePath;
    if (localPath.startsWith(QStringLiteral("file://")))
        localPath = QUrl(localPath).toLocalFile();
    QImage img(localPath);
    QFile::remove(localPath);
    if (img.isNull() || img.width() <= 0 || img.height() <= 0)
        return QString();
    if (img.format() != QImage::Format_RGBA8888)
        img = img.convertToFormat(QImage::Format_RGBA8888);

    const int w = img.width();
    const int h = img.height();
    const int x0 = std::clamp(static_cast<int>(normX * w), 0, w - 1);
    const int y0 = std::clamp(static_cast<int>(normY * h), 0, h - 1);

    const QColor fillCol(hexColor.isEmpty() ? QStringLiteral("#38BDF8") : hexColor);
    const uchar fr = static_cast<uchar>(fillCol.red());
    const uchar fg = static_cast<uchar>(fillCol.green());
    const uchar fb = static_cast<uchar>(fillCol.blue());
    const uchar fa = 255;

    const uchar *seedRow = img.constScanLine(y0);
    const uchar tr = seedRow[x0 * 4 + 0];
    const uchar tg = seedRow[x0 * 4 + 1];
    const uchar tb = seedRow[x0 * 4 + 2];
    const uchar ta = seedRow[x0 * 4 + 3];

    if (std::abs(int(tr) - int(fr)) < 12 && std::abs(int(tg) - int(fg)) < 12
        && std::abs(int(tb) - int(fb)) < 12 && std::abs(int(ta) - int(fa)) < 12) {
        return QString();
    }

    constexpr int tol = 48;
    auto matches = [&](const uchar *px) -> bool {
        return std::abs(int(px[0]) - int(tr)) <= tol
            && std::abs(int(px[1]) - int(tg)) <= tol
            && std::abs(int(px[2]) - int(tb)) <= tol
            && std::abs(int(px[3]) - int(ta)) <= tol;
    };

    std::vector<uint8_t> seen(static_cast<size_t>(w) * static_cast<size_t>(h), 0);
    std::vector<std::pair<int, int>> stack;
    stack.reserve(2048);
    stack.emplace_back(x0, y0);

    while (!stack.empty()) {
        const auto [sx, sy] = stack.back();
        stack.pop_back();
        uchar *row = img.scanLine(sy);
        const size_t rowOff = static_cast<size_t>(sy) * static_cast<size_t>(w);
        int lx = sx;
        while (lx >= 0 && !seen[rowOff + static_cast<size_t>(lx)] && matches(row + lx * 4))
            --lx;
        ++lx;

        const uchar *upRow = (sy > 0) ? img.constScanLine(sy - 1) : nullptr;
        const uchar *dnRow = (sy + 1 < h) ? img.constScanLine(sy + 1) : nullptr;
        const size_t upOff = (sy > 0) ? static_cast<size_t>(sy - 1) * static_cast<size_t>(w) : 0;
        const size_t dnOff = (sy + 1 < h) ? static_cast<size_t>(sy + 1) * static_cast<size_t>(w) : 0;
        bool spanUp = false;
        bool spanDn = false;

        while (lx < w && !seen[rowOff + static_cast<size_t>(lx)] && matches(row + lx * 4)) {
            seen[rowOff + static_cast<size_t>(lx)] = 1;
            uchar *px = row + lx * 4;
            px[0] = fr; px[1] = fg; px[2] = fb; px[3] = fa;

            if (upRow) {
                const bool m = !seen[upOff + static_cast<size_t>(lx)] && matches(upRow + lx * 4);
                if (!spanUp && m) { stack.emplace_back(lx, sy - 1); spanUp = true; }
                else if (spanUp && !m) spanUp = false;
            }
            if (dnRow) {
                const bool m = !seen[dnOff + static_cast<size_t>(lx)] && matches(dnRow + lx * 4);
                if (!spanDn && m) { stack.emplace_back(lx, sy + 1); spanDn = true; }
                else if (spanDn && !m) spanDn = false;
            }
            ++lx;
        }
    }

    const QString outPath = kidsTempArtPath(QStringLiteral("fill"));
    if (!img.save(outPath, "PNG"))
        return QString();
    return QUrl::fromLocalFile(outPath).toString();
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

void CoreClient::exploreKids(const QVariantMap &patch)
{
    if (!kidsMode() || !connected()) { emit exploreReady({}); return; }
    const auto origin = address();
    const auto body = patch.isEmpty() ? QByteArray{} : QJsonDocument::fromVariant(patch).toJson(QJsonDocument::Compact);
    send("/v1/junior/explore", body, body.isEmpty() ? QByteArray{} : QByteArray("application/json"),
         10000, 1024 * 1024, [this, origin](const QByteArray &bytes, const QString &error) {
        if (origin != address() || !kidsMode()) { emit exploreReady({}); return; }
        emit exploreReady(error.isEmpty() ? QJsonDocument::fromJson(bytes).object().toVariantMap() : QVariantMap{});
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
             const QString atype = action.value(QStringLiteral("type")).toString();
             if (atype == QStringLiteral("launch_explore") && kidsMode() && action.contains("discovery")) {
                 emit exploreRequested(action.value("discovery").toString());
                 return;
             }
             if (atype == QStringLiteral("play_bedtime_story")) {
                 emit juniorStoryPlayRequested(action.value(QStringLiteral("story")).toObject().toVariantMap());
             } else if (atype == QStringLiteral("open_challenges")) {
                 refreshJuniorChallenges(false);
                 emit juniorChallengeVoiceOpen(action.value(QStringLiteral("tab")).toString(),
                                               action.value(QStringLiteral("challenge_id")).toString());
             } else if (atype == QStringLiteral("challenge_completed")) {
                 refreshJuniorChallenges(false);
                 emit juniorChallengeResult(action.value(QStringLiteral("result")).toObject().toVariantMap());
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

    const quint64 seq = ++m_kidsSpeechSeq;
    stop(m_kidsTtsReply);
#ifdef Q_OS_ANDROID
    QJniObject::callStaticMethod<void>("org/astra/terminal/KidsSpeech", "stop", "()V");
#endif

    const QString cacheDir = QStandardPaths::writableLocation(QStandardPaths::CacheLocation) + QStringLiteral("/kids_tts");
    QDir().mkpath(cacheDir);
    const QString keySrc = (m_voice.isEmpty() ? QStringLiteral("default") : m_voice) + QStringLiteral("|") + clean;
    const QString key = QString::fromLatin1(QCryptographicHash::hash(keySrc.toUtf8(), QCryptographicHash::Sha256).toHex().left(24));
    const QString cachePath = cacheDir + QStringLiteral("/") + key + QStringLiteral(".wav");

    auto playLocalWav = [](const QString &path) {
#ifdef Q_OS_ANDROID
        const auto context = QNativeInterface::QAndroidApplication::context();
        const auto jpath = QJniObject::fromString(path);
        QJniObject::callStaticMethod<void>(
            "org/astra/terminal/KidsSpeech", "playFile",
            "(Landroid/content/Context;Ljava/lang/String;)V",
            context.object(), jpath.object());
#else
        Q_UNUSED(path);
#endif
    };

    auto fallbackTts = [](const QString &msg) {
#ifdef Q_OS_ANDROID
        const auto context = QNativeInterface::QAndroidApplication::context();
        const auto jtext = QJniObject::fromString(msg);
        QJniObject::callStaticMethod<void>(
            "org/astra/terminal/KidsSpeech", "speak",
            "(Landroid/content/Context;Ljava/lang/String;)V",
            context.object(), jtext.object());
#else
        Q_UNUSED(msg);
#endif
    };

    const QFileInfo cachedInfo(cachePath);
    if (cachedInfo.isFile() && cachedInfo.size() > 64) {
        playLocalWav(cachePath);
        return;
    }

    if (!m_connected || clean.size() > 6000) {
        fallbackTts(clean);
        return;
    }

    m_kidsTtsReply = send(
        QStringLiteral("/v1/junior/tts?text=") + QString::fromUtf8(QUrl::toPercentEncoding(clean)),
        {}, {}, clean.size() > 480 ? 90000 : 15000, 32 * 1024 * 1024,
        [this, seq, cachePath, clean, playLocalWav, fallbackTts](const QByteArray &body, const QString &error) {
            if (seq != m_kidsSpeechSeq)
                return;
            if (error.isEmpty() && body.size() > 64 && body.startsWith("RIFF")) {
                const QString tmpPath = cachePath + QStringLiteral(".tmp");
                QFile f(tmpPath);
                if (f.open(QIODevice::WriteOnly)) {
                    f.write(body);
                    f.close();
                    QFile::remove(cachePath);
                    QFile::rename(tmpPath, cachePath);
                    QDir cache(QFileInfo(cachePath).absolutePath());
                    qint64 retained = 0;
                    for (const auto &file : cache.entryInfoList({"*.wav"}, QDir::Files, QDir::Time)) {
                        retained += file.size();
                        if (retained > 64 * 1024 * 1024 && file.absoluteFilePath() != cachePath)
                            QFile::remove(file.absoluteFilePath());
                    }
                    playLocalWav(cachePath);
                    return;
                }
            }
            fallbackTts(clean);
        });
}

void CoreClient::stopKidsSpeech()
{
    ++m_kidsSpeechSeq;
    stop(m_kidsTtsReply);
#ifdef Q_OS_ANDROID
    QJniObject::callStaticMethod<void>("org/astra/terminal/KidsSpeech", "stop", "()V");
#endif
}

void CoreClient::refreshJuniorChallenges(bool markDadAnnounced)
{
    if (!m_connected)
        return;
    const QString path = markDadAnnounced
        ? QStringLiteral("/v1/junior/challenges/state?mark_dad=1")
        : QStringLiteral("/v1/junior/challenges/state");
    send(path, {}, {}, 10000, 2 * 1024 * 1024,
         [this](const QByteArray &body, const QString &error) {
             if (!error.isEmpty())
                 return;
             const auto obj = QJsonDocument::fromJson(body).object();
             if (!obj.isEmpty()) {
                 m_juniorChallenges = obj.toVariantMap();
                 emit juniorChallengesChanged();
             }
         });
}

void CoreClient::juniorChallengeAction(const QString &action, const QVariantMap &fields)
{
    if (!m_connected || action.trimmed().isEmpty())
        return;
    QJsonObject payload = QJsonObject::fromVariantMap(fields);
    payload.insert(QStringLiteral("action"), action.trimmed());
    send(QStringLiteral("/v1/junior/challenges/action"),
         QJsonDocument(payload).toJson(QJsonDocument::Compact),
         QByteArray("application/json"), 12000, 2 * 1024 * 1024,
         [this, action](const QByteArray &body, const QString &error) {
             const auto obj = QJsonDocument::fromJson(body).object();
             if (!error.isEmpty()) {
                 const auto errObj = obj.value(QStringLiteral("error")).toObject();
                 const QString msg = errObj.value(QStringLiteral("message")).toString();
                 QVariantMap fail;
                 fail.insert(QStringLiteral("ok"), false);
                 fail.insert(QStringLiteral("action"), action);
                 fail.insert(QStringLiteral("error"), msg.isEmpty() ? error : msg);
                 emit juniorChallengeResult(fail);
                 return;
             }
             const auto st = obj.value(QStringLiteral("state")).toObject();
             if (!st.isEmpty()) {
                 m_juniorChallenges = st.toVariantMap();
                 emit juniorChallengesChanged();
             }
             QVariantMap res = obj.toVariantMap();
             res.insert(QStringLiteral("action"), action);
             emit juniorChallengeResult(res);
         });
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

QString CoreClient::startParentVoiceRecord()
{
    if (m_parentVoiceRecording)
        return QString();
    const auto dev = QMediaDevices::defaultAudioInput();
    if (dev.isNull())
        return QStringLiteral("No microphone available on this tablet.");
    const QString err = m_parentMic.start(dev);
    if (!err.isEmpty())
        return err;
    m_parentVoiceRecording = true;
    emit parentVoiceRecordingChanged();
    return QString();
}

void CoreClient::cancelParentVoiceRecord()
{
    if (!m_parentVoiceRecording)
        return;
    m_parentMic.discard();
    m_parentVoiceRecording = false;
    emit parentVoiceRecordingChanged();
}

void CoreClient::stopAndSendParentVoiceReply(const QString &text)
{
    if (!m_parentVoiceRecording) {
        if (!text.trimmed().isEmpty())
            sendParentTextReply(text);
        return;
    }
    const qint64 durMs = m_parentMic.durationUs() / 1000;
    const auto buf = m_parentMic.take();
    m_parentVoiceRecording = false;
    emit parentVoiceRecordingChanged();

    const QByteArray wav = encodePcmWav(buf);
    if (wav.size() <= 44) {
        emit kidsReplySent(false, QStringLiteral("No audio captured — hold or speak a little longer."));
        return;
    }
    if (!m_connected) {
        emit kidsReplySent(false, QStringLiteral("Not connected to ASTRA Core."));
        return;
    }
    QJsonObject obj;
    obj.insert(QStringLiteral("message"), text.trimmed().isEmpty() ? QStringLiteral("Voice message from Dad!") : text.trimmed());
    obj.insert(QStringLiteral("sender_name"), m_name.isEmpty() ? QStringLiteral("Dad (ATLAS)") : (QStringLiteral("Dad (") + m_name + QStringLiteral(")")));
    obj.insert(QStringLiteral("audio_b64"), QString::fromLatin1(wav.toBase64()));
    obj.insert(QStringLiteral("audio_mime"), QStringLiteral("audio/wav"));
    obj.insert(QStringLiteral("duration_ms"), static_cast<qint64>(durMs));
    send(QStringLiteral("/v1/relay/kids-reply"),
         QJsonDocument(obj).toJson(QJsonDocument::Compact),
         QByteArray("application/json"), 20000, 128 * 1024,
         [this](const QByteArray &, const QString &error) {
             emit kidsReplySent(error.isEmpty(), error.isEmpty() ? QStringLiteral("Voice reply sent to Jensen!") : error);
         });
}

void CoreClient::sendParentTextReply(const QString &text)
{
    const QString clean = text.trimmed();
    if (clean.isEmpty() || !m_connected)
        return;
    QJsonObject obj;
    obj.insert(QStringLiteral("message"), clean);
    obj.insert(QStringLiteral("sender_name"), m_name.isEmpty() ? QStringLiteral("Dad (ATLAS)") : (QStringLiteral("Dad (") + m_name + QStringLiteral(")")));
    send(QStringLiteral("/v1/relay/kids-reply"),
         QJsonDocument(obj).toJson(QJsonDocument::Compact),
         QByteArray("application/json"), 12000, 65536,
         [this](const QByteArray &, const QString &error) {
             emit kidsReplySent(error.isEmpty(), error.isEmpty() ? QStringLiteral("Reply sent to Jensen!") : error);
         });
}

void CoreClient::ackKidsMessages()
{
    if (!m_connected)
        return;
    send(QStringLiteral("/v1/relay/kids-messages/ack"), QByteArray("{}"), QByteArray("application/json"), 8000, 16384, [](const QByteArray &, const QString &) {});
}

void CoreClient::ackKidsDadMessages(const QString &msgId)
{
    if (!m_connected)
        return;
    QJsonObject obj;
    if (!msgId.trimmed().isEmpty())
        obj.insert(QStringLiteral("id"), msgId.trimmed());
    send(QStringLiteral("/v1/junior/messages/ack"), QJsonDocument(obj).toJson(QJsonDocument::Compact), QByteArray("application/json"), 8000, 16384, [](const QByteArray &, const QString &) {});
}

void CoreClient::checkKidsPendingDadMessages()
{
    if (!m_connected)
        return;
    send(QStringLiteral("/v1/relay/kids-messages"), {}, {}, 10000, 128 * 1024,
         [this](const QByteArray &body, const QString &error) {
             if (!error.isEmpty())
                 return;
             const auto obj = QJsonDocument::fromJson(body).object();
             const auto latest = obj.value(QStringLiteral("latest_from_dad")).toObject();
             if (!latest.isEmpty()) {
                 QVariantMap mapped = latest.toVariantMap();
                 if (mapped.value(QStringLiteral("audio_url")).toString().isEmpty())
                     mapped.insert(QStringLiteral("audio_url"), latest.value(QStringLiteral("relay_audio_url")).toString());
                 emit kidsPendingDadMessage(mapped);
             }
         });
}

void CoreClient::sendKidsMessageToDad(const QString &text)
{
    if (!m_connected)
        return;
    QJsonObject obj;
    obj.insert(QStringLiteral("message"), text.trimmed());
    send(QStringLiteral("/v1/junior/talk-to-dad"),
         QJsonDocument(obj).toJson(QJsonDocument::Compact),
         QByteArray("application/json"), 12000, 65536,
         [this](const QByteArray &, const QString &error) {
             emit kidsReplySent(error.isEmpty(), error.isEmpty() ? QStringLiteral("Message sent to Dad.") : error);
         });
}

void CoreClient::playJuniorAudioUrl(const QString &path)
{
    const QString clean = path.trimmed();
    if (!m_connected || clean.isEmpty())
        return;
    const QString apiPath = clean.startsWith(QLatin1Char('/')) ? clean : (QLatin1Char('/') + clean);
    const quint64 seq = ++m_kidsSpeechSeq;
    send(apiPath, {}, {}, 15000, 4 * 1024 * 1024,
         [this, seq](const QByteArray &body, const QString &error) {
             if (seq != m_kidsSpeechSeq || !error.isEmpty() || body.size() < 64)
                 return;
             const QString tmp = QStandardPaths::writableLocation(QStandardPaths::CacheLocation) + QStringLiteral("/kids_voice_msg.wav");
             QDir().mkpath(QFileInfo(tmp).absolutePath());
             QFile f(tmp);
             if (f.open(QIODevice::WriteOnly)) {
                 f.write(body);
                 f.close();
#ifdef Q_OS_ANDROID
                 const auto jpath = QJniObject::fromString(tmp);
                 const auto context = QNativeInterface::QAndroidApplication::context();
                 QJniObject::callStaticMethod<void>("org/astra/terminal/KidsSpeech", "playFile",
                     "(Landroid/content/Context;Ljava/lang/String;)V", context.object(), jpath.object());
#endif
             }
         });
}
