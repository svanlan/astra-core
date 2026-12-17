#include "MediaController.h"
#include <QAudioBuffer>
#include <QAudioDevice>
#include <QCoreApplication>
#include <QGuiApplication>
#include <QCryptographicHash>
#include <QJsonArray>
#include <QJsonDocument>
#include <QRandomGenerator>
#include <QRegularExpression>
#include <QThread>
#include <algorithm>
#include <cmath>
#ifdef Q_OS_ANDROID
#include <QJniObject>
#endif

namespace {
#ifdef Q_OS_ANDROID
constexpr auto bridge = "org/astra/terminal/NativeMediaBridge";
void webCommand(const char *command, int value = 0) {
    const auto name = QJniObject::fromString(QString::fromLatin1(command));
    QJniObject::callStaticMethod<void>(bridge, "command", "(Ljava/lang/String;I)V", name.object(), value);
}
#else
void webCommand(const char *, int = 0) {}
#endif
bool playable(const QVariantMap &source) {
    const auto engine = source.value("engine").toString();
    return !source.value("id").toString().isEmpty() &&
        (engine == "recording" || engine == "sequence" || engine == "youtube" || engine == "radio" || engine == "music");
}
}

MediaController::MediaController(QObject *parent) : QObject(parent) {
    m_player.setAudioOutput(&m_output);
    m_player.setAudioBufferOutput(&m_buffers);
    m_output.setVolume(m_volume / 100.0);
    connect(&m_buffers, &QAudioBufferOutput::audioBufferReceived, this, &MediaController::processBuffer);
    connect(&m_player, &QMediaPlayer::playbackStateChanged, this, [this](QMediaPlayer::PlaybackState state) {
        const auto eng = m_current.value("engine").toString();
        if (eng != "radio" && eng != "recording" && eng != "music") return;
        if (state == QMediaPlayer::PlayingState && !m_wantPlay) { m_player.pause(); return; }
        if (state == QMediaPlayer::PlayingState) { m_attempts = 0; setState("Playing", eng == "music" ? tr("Playing Music Assistant stream") : tr("Native audio playback / actual decoded audio spectrum")); }
        else if (state == QMediaPlayer::PausedState) setState("Paused", tr("Playback paused"));
    });
    connect(&m_player, &QMediaPlayer::mediaStatusChanged, this, [this](QMediaPlayer::MediaStatus status) {
        const auto eng = m_current.value("engine").toString();
        if (eng != "radio" && eng != "recording" && eng != "music") return;
        if (status == QMediaPlayer::StalledMedia && m_wantPlay) {
            m_nativeDeadline.start(); setState("Buffering", tr("Waiting for audio stream…"));
        }
        if ((status == QMediaPlayer::LoadedMedia || status == QMediaPlayer::BufferedMedia) && m_resumePosition > 0 && m_player.isSeekable()) {
            m_player.setPosition(m_resumePosition); m_resumePosition = 0;
        }
        if (status == QMediaPlayer::EndOfMedia && m_wantPlay) {
            if (eng == "radio" || (eng == "music" && m_current.value("live").toBool())) recover(tr("Receiver ended the connection"));
            else if (m_repeat == "one") { m_resumePosition = 0; m_player.setPosition(0); m_player.play(); }
            else if (m_queue.size() > 1 && (m_repeat == "all" || m_shuffle || m_queue.last().toMap().value("id") != m_current.value("id"))) { m_resumePosition = 0; next(); }
            else { m_resumePosition = 0; pause(); }
        }
    });
    connect(&m_player, &QMediaPlayer::errorOccurred, this, [this](QMediaPlayer::Error, const QString &) {
        const auto eng = m_current.value("engine").toString();
        if (m_wantPlay && (eng == "radio" || eng == "recording" || eng == "music")) recover(tr("Audio unavailable or unsupported by this playback backend."));
    });
    connect(&m_player, &QMediaPlayer::positionChanged, this, [this](qint64 value) {
        if (value > 0 && m_wantPlay) {
            m_progressClock.restart();
            m_nativeDeadline.stop();
            if (m_resumePosition == 0 || m_player.position() > 1000) m_resumePosition = value;
        }
        emit changed();
    });
    connect(&m_player, &QMediaPlayer::durationChanged, this, [this] {
        if (m_resumePosition > 0 && m_player.isSeekable() && m_player.position() < 1000) {
            m_player.setPosition(m_resumePosition); m_resumePosition = 0;
        }
        emit changed();
    });
    m_sequenceTimer.setSingleShot(true);
    connect(&m_sequenceTimer, &QTimer::timeout, this, [this] {
        if (!m_wantPlay || frames().isEmpty()) return;
        m_frame = (m_frame + 1) % frames().size();
        emit changed();
        m_sequenceTimer.start(qRound(1000 / m_speed));
    });
    m_retryTimer.setSingleShot(true);
    connect(&m_retryTimer, &QTimer::timeout, this, &MediaController::resume);
    m_nativeDeadline.setSingleShot(true);
    m_nativeDeadline.setInterval(20000);
    connect(&m_nativeDeadline, &QTimer::timeout, this, [this] {
        if (m_wantPlay) recover(tr("The receiver stopped delivering playable audio."));
    });
    m_videoDeadline.setSingleShot(true);
    m_videoDeadline.setInterval(30000);
    connect(&m_videoDeadline, &QTimer::timeout, this, [this] {
        if (m_current.value("engine") == "youtube" && (m_state == "Preparing" || m_state == "Buffering")) {
            m_wantPlay = false;
            setState("Error", tr("The embedded provider did not become ready. Check network/provider availability and tap Retry."));
        }
    });
    m_androidPoll.setInterval(150);
    connect(&m_androidPoll, &QTimer::timeout, this, &MediaController::pollAndroid);
    m_androidPoll.start();
    m_saveTimer.setInterval(5000);
    connect(&m_saveTimer, &QTimer::timeout, this, &MediaController::persist);
    m_saveTimer.start();
    connect(&m_devices, &QMediaDevices::audioOutputsChanged, this, [this] {
        if (!QMediaDevices::audioOutputs().contains(m_output.device())) { pause(); m_output.setDevice(QMediaDevices::defaultAudioOutput()); }
        emit changed();
    });
    if (auto app = qobject_cast<QGuiApplication *>(QCoreApplication::instance()))
        connect(app, &QGuiApplication::applicationStateChanged, this, [this](Qt::ApplicationState state) {
            if (state != Qt::ApplicationActive) {
                if (m_current.value("engine") == "youtube") m_videoFresh = false;
                pause(); persist();
            } else if (m_core && m_current.value("engine") == "youtube" && !m_videoFresh) m_core->refreshMedia();
        });
}

MediaController::~MediaController() {
    persist();
    m_player.disconnect(this); m_buffers.disconnect(this); m_devices.disconnect(this);
    m_player.stop(); webCommand("stop"); abandonFocus();
}

void MediaController::attach(CoreClient *core) {
    m_core = core;
    m_origin = core->address();
    restore();
    connect(core, &CoreClient::mediaChanged, this, &MediaController::updateCatalog);
    connect(core, &CoreClient::configurationChanged, this, [this] {
        if (m_core->address() != m_origin) {
            persist(); stop(); m_videoFresh = false; m_origin = m_core->address(); m_current.clear(); m_queue.clear(); m_favorites.clear(); restore();
        }
    });
    connect(core, &CoreClient::mediaAudioReady, this, [this](const QString &id, const QString &url, const QString &error) {
        if (m_current.value("id") != id || !m_wantPlay) return;
        if (!error.isEmpty()) recover(error); else startNative(QUrl(url));
    });
    connect(core, &CoreClient::musicStreamReady, this, [this](const QString &uri, const QString &streamUrl, const QString &error) {
        if (m_current.value("engine") != "music" || m_current.value("id") != uri || !m_wantPlay) return;
        if (!error.isEmpty()) { recover(error); return; }
        m_current.insert("stream_url", streamUrl);
        startNative(QUrl(streamUrl));
    });
    connect(core, &CoreClient::observationImageReady, this, [this](const QString &key, const QString &, const QString &error) {
        if (!m_loadingLoop || !m_pendingFrames.remove(key)) return;
        if (!error.isEmpty()) { m_loadingLoop = false; m_wantPlay = false; setState("Error", tr("Loop preparation failed. Retry to fetch missing frames.")); return; }
        m_readyFrames.insert(key);
        QTimer::singleShot(0, this, &MediaController::prepareSequence);
    });
}

void MediaController::updateCatalog() {
    if (!m_core || m_current.value("engine") != "youtube") return;
    const auto catalog = m_core->mediaCatalog();
    const auto features = catalog.value("features").toMap();
    if (features.contains("youtube_embed") && !features.value("youtube_embed").toBool()) {
        m_videoFresh = false; pause(); setState("Error", tr("Embedded video is disabled by the Core feature flag.")); return;
    }
    if (catalog.value("cached").toBool()) return; // A transient metadata outage must not stop a verified active session.
    for (const auto &entry : catalog.value("sources").toList()) {
        const auto source = entry.toMap();
        if (source.value("id") != m_current.value("id")) continue;
        const bool changedUrl = source.value("embed_url") != m_current.value("embed_url");
        if (changedUrl && m_videoFresh) pause();
        const bool newlyVerified = !m_videoFresh;
        m_current = source; m_videoFresh = true;
        if (newlyVerified) setState("Ready", tr("Current official source verified. Tap Play inside the provider player."));
        emit changed(); persist(); return;
    }
}

QString MediaController::settingsKey() const {
    return "media/" + QString::fromLatin1(QCryptographicHash::hash(m_origin.toUtf8(), QCryptographicHash::Sha256).toHex());
}
void MediaController::persist() {
    if (m_origin.isEmpty()) return;
    QSettings settings;
    QJsonObject data{{"current", QJsonObject::fromVariantMap(m_current)}, {"queue", QJsonArray::fromVariantList(m_queue)},
                     {"favorites", QJsonArray::fromVariantList(m_favorites)}, {"position", double(position())},
                     {"volume", m_volume}, {"repeat", m_repeat}, {"shuffle", m_shuffle}};
    settings.setValue(settingsKey(), QJsonDocument(data).toJson(QJsonDocument::Compact));
    settings.sync();
}
void MediaController::restore() {
    const auto data = QJsonDocument::fromJson(QSettings().value(settingsKey()).toByteArray()).object();
    m_current = data.value("current").toObject().toVariantMap();
    m_queue = data.value("queue").toArray().toVariantList();
    m_favorites = data.value("favorites").toArray().toVariantList();
    m_resumePosition = qMax<qint64>(0, qint64(data.value("position").toDouble()));
    if (m_current.value("engine") == "sequence" && !frames().isEmpty())
        m_frame = qBound(0, int(m_resumePosition), int(frames().size()-1));
    setVolume(data.value("volume").toInt(40));
    m_repeat = data.value("repeat").toString("off"); m_shuffle = data.value("shuffle").toBool();
    if (!m_current.isEmpty()) setState("Paused", tr("Last source remembered. Tap Play; playback never starts automatically on launch."));
    emit changed();
}
void MediaController::setState(const QString &state, const QString &message) {
    m_state = state; m_status = message;
#ifdef Q_OS_ANDROID
    if (!m_current.isEmpty()) {
        const auto title = QJniObject::fromString(m_current.value("title").toString());
        QJniObject::callStaticMethod<void>(bridge, "session", "(Ljava/lang/String;ZJ)V", title.object(), jboolean(state == "Playing"), jlong(m_current.value("engine") == "recording" ? position() : 0));
    }
#endif
    emit changed();
}
bool MediaController::requestFocus() {
#ifdef Q_OS_ANDROID
    const auto context = QNativeInterface::QAndroidApplication::context();
    if (m_current.value("engine") == "youtube") {
        // Chromium owns focus for its player. A second request would pause our own WebView.
        QJniObject::callStaticMethod<void>(bridge,"prepare","(Landroid/content/Context;)V",context.object());
        return true;
    }
    if (!QJniObject::callStaticMethod<jboolean>(bridge,"requestFocus","(Landroid/content/Context;)Z",context.object())) {
        m_wantPlay = false; setState("Paused", tr("Android audio focus unavailable. Retry Play.")); return false;
    }
#endif
    return true;
}
void MediaController::abandonFocus() {
#ifdef Q_OS_ANDROID
    QJniObject::callStaticMethod<void>(bridge, "abandonFocus", "()V");
#endif
}
void MediaController::play(const QVariantMap &requested) {
    QVariantMap source = requested;
    bool foundCurrentSource = false;
    if (m_core) {
        for (const auto &item : m_core->mediaCatalog().value("sources").toList())
            if (item.toMap().value("id") == source.value("id")) { source = item.toMap(); foundCurrentSource = true; break; }
        if (source.value("engine") == "youtube" && !foundCurrentSource) {
            pause(); setState("Error", tr("Refresh official source discovery before selecting this video.")); return;
        }
        if (source.value("engine") == "youtube" && m_core->mediaCatalog().value("features").toMap().contains("youtube_embed")
                && !m_core->mediaCatalog().value("features").toMap().value("youtube_embed").toBool()) {
            pause(); setState("Error", tr("Embedded video is disabled by the Core feature flag.")); return;
        }
        if (source.value("engine") == "youtube" && m_core->mediaCatalog().value("cached").toBool()) {
            pause(); setState("Error", tr("Refresh official source discovery before playing video. Cached live links may have become archives.")); return;
        }
    }
    if (!playable(source)) { setState("Error", tr("This source has no verified playback adapter.")); return; }
    const bool sameSource = !m_current.isEmpty() && source.value("id") == m_current.value("id")
        && (source.value("engine") == "music" || source.value("engine") == "recording")
        && !source.value("live").toBool();
    const qint64 preservedPosition = sameSource ? qMax(m_resumePosition, m_player.position()) : 0;
    const QUrl previousUrl = m_player.source();
    if (sameSource && !previousUrl.isEmpty() && previousUrl == QUrl(source.value("stream_url").toString())
            && m_player.playbackState() == QMediaPlayer::PausedState) {
        m_current = source; enqueue(source); persist(); resume(); return;
    }
    stop();
    m_current = source; m_videoFresh = source.value("engine") == "youtube" && foundCurrentSource;
    m_attempts = 0; m_resumePosition = preservedPosition; m_frame = 0;
    enqueue(source); persist(); resume();
}
void MediaController::startNative(const QUrl &url) {
    const auto engine = m_current.value("engine").toString();
    bool allowed = engine == "recording" && url.isLocalFile();
    if (engine == "radio") {
        allowed = url.userInfo().isEmpty() && (url.scheme() == "http" || url.scheme() == "https") &&
            ((url.host() == "raps.mbo.org.au" && url.port() == 8000 && url.path() == "/jove.ogg") ||
             (url.host() == "aj4co.org" && url.port() == 88 && QRegularExpression("^/[A-Za-z0-9_.-]+\\.(mp3|ogg|wav)$").match(url.path()).hasMatch()));
    } else if (engine == "music") {
        const QUrl base(m_origin);
        allowed = !m_origin.isEmpty() && url.adjusted(QUrl::RemovePath) == base.adjusted(QUrl::RemovePath)
            && QRegularExpression("^/v1/music/stream/[A-Za-z0-9_-]{16,64}$").match(url.path()).hasMatch();
    }
    if (!allowed) { m_wantPlay = false; setState("Error", tr("Unapproved media URL; no playback attempted.")); return; }
    if (!requestFocus()) return;
    m_nativeDeadline.start();
    if (m_player.source() != url) m_player.setSource(url);
    m_player.play();
}
void MediaController::resume() {
    if (m_current.isEmpty()) return;
#ifdef Q_OS_ANDROID
    if (QGuiApplication::applicationState() != Qt::ApplicationActive) {
        setState("Paused", tr("Open ASTRA to resume foreground playback.")); return;
    }
#endif
    if (m_voiceActive) { m_voiceSuspended = true; setState("Paused", tr("Voice capture/speech owns audio. Playback will resume afterwards.")); return; }
    m_wantPlay = true;
    const auto engine = m_current.value("engine").toString();
    if (engine == "sequence") {
        m_loadingLoop = true; m_readyFrames.clear(); m_pendingFrames.clear(); prepareSequence();
    } else if (engine == "youtube") {
        if (!m_videoFresh) {
            m_wantPlay = false;
            if (m_core) m_core->refreshMedia();
            setState("Paused", tr("Verifying the current official source. Cached live URLs are not replayed as live video."));
            return;
        }
#ifdef Q_OS_ANDROID
        if (!requestFocus()) return;
        m_videoDeadline.start();
        const auto loaded = QJniObject::callStaticObjectMethod(bridge, "loadedUrl", "()Ljava/lang/String;").toString();
        if (loaded == m_current.value("embed_url").toString()) webCommand("play");
        setState("Preparing", tr("Tap Play inside the authorized embedded player. Provider restrictions remain in force."));
#else
        m_wantPlay = false; setState("Error", tr("This build uses the authorized Android WebView player. Test ISS playback on the Fire tablet."));
#endif
    } else if (engine == "recording" && m_core) {
        setState("Preparing", tr("Fetching the official recorded receiver audio…"));
        if (!m_player.source().isEmpty() && m_player.source().isLocalFile()) { if (requestFocus()) m_player.play(); }
        else m_core->prepareMediaAudio(m_current.value("id").toString());
    } else if (engine == "radio") {
        setState("Buffering", tr("Connecting to the published receiver stream…")); startNative(QUrl(m_current.value("stream_url").toString()));
    } else if (engine == "music") {
        const QString streamUrl = m_current.value("stream_url").toString();
        if (!m_player.source().isEmpty() && m_player.source() == QUrl(streamUrl)
                && m_player.playbackState() == QMediaPlayer::PausedState) {
            if (requestFocus()) { m_player.play(); setState("Playing", tr("Playing Music Assistant stream")); }
        } else if (streamUrl.isEmpty() && m_core && !m_current.value("live").toBool()) {
            setState("Buffering", tr("Requesting music stream…"));
            m_core->prepareMusicStream(m_current.value("id").toString(), m_current.value("title").toString(), m_current.value("source_name").toString());
        } else {
            setState("Buffering", tr("Connecting to Music Assistant stream…")); startNative(QUrl(streamUrl));
        }
    }
}
void MediaController::pause() {
    m_wantPlay = false; m_loadingLoop = false; m_voiceSuspended = false;
    if (m_player.position() > 0 && !m_current.value("live").toBool()) m_resumePosition = m_player.position();
    m_sequenceTimer.stop(); m_retryTimer.stop(); m_videoDeadline.stop(); m_nativeDeadline.stop(); m_player.pause(); webCommand("pause"); abandonFocus();
    if (!m_current.isEmpty()) setState("Paused", tr("Playback paused"));
    persist();
}
void MediaController::stop() {
    m_wantPlay = false; m_loadingLoop = false; m_voiceSuspended = false;
    m_sequenceTimer.stop(); m_retryTimer.stop(); m_videoDeadline.stop(); m_nativeDeadline.stop(); m_player.stop(); m_player.setSource({}); webCommand("stop"); abandonFocus();
    m_progressClock.invalidate();
    m_pendingFrames.clear(); m_spectrum.clear(); emit spectrumChanged(); setState("Stopped", tr("Playback stopped"));
}
void MediaController::dismiss() { stop(); m_current.clear(); emit changed(); persist(); }
void MediaController::retry() {
    m_attempts = 0;
    if (m_current.value("engine") == "youtube" || m_current.value("engine") == "sequence") { ++m_generation; emit changed(); }
    m_player.setSource({});
    if (m_current.value("engine") == "recording" && m_core) {
        if (m_voiceActive) { m_voiceSuspended = true; return; }
        m_wantPlay = true;
        setState("Preparing", tr("Retrying the official recording download…"));
        m_core->prepareMediaAudio(m_current.value("id").toString(), true);
    } else resume();
}
void MediaController::reportFrameFailure() {
    if (m_current.value("engine") != "sequence") return;
    m_wantPlay = false; m_sequenceTimer.stop();
    setState("Error", tr("A satellite frame could not be decoded. Retry reloads the public image; no replacement frame is generated."));
}
void MediaController::recover(const QString &message) {
    m_nativeDeadline.stop();
    const auto eng = m_current.value("engine").toString();
    if (m_wantPlay && eng == "music") {
        const int step = qMin(m_attempts, 3);
        const int delay = 1000 << step;
        ++m_attempts;
        if (!m_current.value("live").toBool()) m_current.remove("stream_url");
        setState("Buffering", tr("Retrying audio stream (attempt %1)…").arg(m_attempts));
        m_player.stop(); m_player.setSource({}); m_retryTimer.start(delay);
    } else if (m_attempts < 3 && m_wantPlay && eng == "radio") {
        const int delay = 1000 << m_attempts++;
        setState("Buffering", tr("%1 Reconnecting (%2/3)…").arg(message).arg(m_attempts));
        m_player.stop(); m_player.setSource({}); m_retryTimer.start(delay);
    } else { m_wantPlay = false; setState("Error", message + tr(" Tap Retry to try this source again.")); }
}
void MediaController::prepareSequence() {
    if (!m_loadingLoop || !m_core) return;
    const auto list = frames();
    if (list.isEmpty() || list.size() > 24) { m_wantPlay = false; setState("Error", tr("No supported satellite frame sequence.")); return; }
    for (const auto &frame : list) {
        const auto key = frame.toMap().value("media").toString();
        if (m_readyFrames.contains(key) || m_pendingFrames.contains(key) || m_pendingFrames.size() >= 4) continue;
        if (!QRegularExpression("^[a-f0-9]{64}$").match(key).hasMatch()) {
            m_loadingLoop = false; m_wantPlay = false; setState("Error", tr("Invalid satellite frame identifier.")); return;
        }
        m_pendingFrames.insert(key);
        const auto url = m_core->observationImage(key);
        if (!m_loadingLoop) return;
        if (!url.isEmpty()) { m_pendingFrames.remove(key); m_readyFrames.insert(key); }
    }
    if (std::all_of(list.cbegin(), list.cend(), [this](const QVariant &frame) {return m_readyFrames.contains(frame.toMap().value("media").toString());})) {
        m_loadingLoop = false;
        setState("Playing", tr("Satellite loop / all %1 real frames cached / one frame per %2 ms").arg(list.size()).arg(qRound(1000 / m_speed)));
        m_sequenceTimer.start(qRound(1000 / m_speed));
    } else setState("Preparing", tr("Preparing real satellite frames %1/%2…").arg(m_readyFrames.size()).arg(list.size()));
}
void MediaController::seek(qint64 value) {
    if (m_current.value("engine") == "sequence") {
        if (frames().isEmpty()) return;
        m_frame = qBound(0, int(value), int(frames().size()-1));
    }
    else if (seekable()) m_player.setPosition(qBound<qint64>(0, value, m_player.duration()));
    emit changed(); persist();
}
void MediaController::enqueue(const QVariantMap &source) {
    if (!playable(source) || m_queue.size() >= 250) return;
    for (int i=0; i<m_queue.size(); ++i) if (m_queue[i].toMap().value("id") == source.value("id")) { m_queue[i] = source; emit changed(); persist(); return; }
    m_queue.append(source); emit changed(); persist();
}
void MediaController::clearQueue() { m_queue.clear(); emit changed(); persist(); }
void MediaController::next(int direction) {
    if (m_current.value("engine") == "sequence") { seek((m_frame + direction + frames().size()) % qMax(1, frames().size())); return; }
    if (m_queue.isEmpty()) return;
    int index = 0;
    for (int i=0; i<m_queue.size(); ++i) if (m_queue[i].toMap().value("id") == m_current.value("id")) index=i;
    index = m_shuffle ? QRandomGenerator::global()->bounded(int(m_queue.size())) : (index+direction+m_queue.size())%m_queue.size();
    play(m_queue[index].toMap());
}
void MediaController::favorite(const QVariantMap &source) {
    if (!playable(source)) return;
    for (int i=0; i<m_favorites.size(); ++i) if (m_favorites[i].toMap().value("id") == source.value("id")) {
        m_favorites.removeAt(i); emit changed(); persist(); return;
    }
    if (m_favorites.size() < 100) m_favorites.prepend(source);
    emit changed(); persist();
}
void MediaController::applyMediaVolume()
{
    // Keep the persisted slider and the independent speech/monitor outputs untouched.
    const int level = m_speechDucking && !m_volumeOverridden ? m_volume / 4 : m_volume;
    m_output.setVolume(level / 100.0);
    webCommand("volume", level);
}

void MediaController::setSpeechDucking(bool enabled)
{
    if (m_speechDucking == enabled) return;
    m_speechDucking = enabled;
    m_volumeOverridden = false;
    applyMediaVolume();
}

void MediaController::setVolume(int volume)
{
    m_volume = qBound(0, volume, 100);
    m_volumeOverridden = m_speechDucking;
    applyMediaVolume();
    emit changed();
}
void MediaController::setSpeed(qreal value) { m_speed=qBound(0.25,value,4.0); emit changed(); }
void MediaController::setShuffle(bool value) { m_shuffle=value; emit changed(); persist(); }
void MediaController::setRepeat(const QString &mode) { if (QStringList{"off","one","all"}.contains(mode)) { m_repeat=mode; emit changed(); persist(); } }
QStringList MediaController::outputs() const { QStringList names; for(const auto &device:QMediaDevices::audioOutputs()) names << device.description(); return names; }
int MediaController::outputIndex() const { return QMediaDevices::audioOutputs().indexOf(m_output.device()); }
void MediaController::selectOutput(int index) { const auto devices=QMediaDevices::audioOutputs(); if(index>=0&&index<devices.size()) {m_output.setDevice(devices[index]); emit changed();} }
void MediaController::suspendForVoice() { m_voiceActive = true; if (!m_speechDucking && playing()) { pause(); m_voiceSuspended=true; } }
void MediaController::resumeAfterVoice() { if(!m_voiceActive)return; if(!playing())abandonFocus(); m_voiceActive = false; if (m_voiceSuspended) { m_voiceSuspended=false; resume(); } }
bool MediaController::handleVoiceCommand(const QString &text) {
    const auto command=text.trimmed().toLower();
    if (QStringList{"pause media","pause playback","pause radio"}.contains(command)) {pause(); return true;}
    if (QStringList{"stop media","stop playback","stop radio"}.contains(command)) {stop(); return true;}
    if (QStringList{"resume media","resume playback","resume radio"}.contains(command)) {resume(); return true;}
    if (command=="next media") {next(); return true;}
    const QHash<QString,QString> ids{{"play iss","nasa-iss"},{"play mbo radio","mbo-radio"},{"play aj4co radio","aj4co-radio"},
        {"play radio jove","jove-spectrograph"},{"play solar radio recording","jove-solar-2000"},
        {"play goes east","loop:goes-east"},{"play goes west","loop:goes-west"}};
    if (m_core && ids.contains(command)) {
        for (const auto &item:m_core->mediaCatalog().value("sources").toList()) if (item.toMap().value("id")==ids.value(command)) {play(item.toMap()); return true;}
        setState("Error", tr("Refresh media source discovery before this voice playback command."));
        return true;
    }
    return false;
}
void MediaController::pollAndroid() {
    if (m_current.value("engine") == "radio" && m_wantPlay && m_progressClock.isValid()
            && m_progressClock.elapsed() > 20000 && !m_retryTimer.isActive()) {
        m_progressClock.invalidate(); recover(tr("Receiver playback stopped advancing."));
    }
#ifdef Q_OS_ANDROID
    const auto value=QJniObject::callStaticObjectMethod(bridge,"poll","()Ljava/lang/String;").toString();
    const auto data=QJsonDocument::fromJson(value.toUtf8()).object();
    const auto action=data.value("action").toInt();
    if(action==1)resume(); if(action==2)pause(); if(action==3)stop(); if(action==4)next(); if(action==5)next(-1);
    if(data.value("focus").toInt()<0){if(m_voiceActive)emit voiceFocusLost();else pause();}
    if(m_current.value("engine")=="youtube") {
        if (data.value("embed_url").toString() != m_current.value("embed_url").toString()) return;
        const auto error=data.value("error").toString();
        const int state=data.value("state").toInt(-1);
        if (!error.isEmpty()) {
            m_videoDeadline.stop();
            if (m_state != "Error") {m_wantPlay=false;setState("Error",error+tr(". Provider restrictions are not bypassed. Retry or select another source."));}
            return;
        }
        if (((m_voiceActive && !m_speechDucking) || QGuiApplication::applicationState() != Qt::ApplicationActive) && (state == 1 || state == 3)) {
            webCommand("pause"); return;
        }
        if (data.value("ready").toBool() && (state == -1 || state == 5) && m_state == "Preparing") {
            m_videoDeadline.stop(); m_wantPlay=false;setState("Ready",tr("Tap Play inside the provider player to begin."));
        } else if (state==1 && m_state!="Playing") {
            if (!requestFocus()) {webCommand("pause");return;}
            m_videoDeadline.stop();m_wantPlay=true;setState("Playing",tr("Official embedded player is playing"));applyMediaVolume();
        } else if (state==2 && (m_state=="Playing" || m_state=="Buffering" || m_state=="Preparing")) {
            m_videoDeadline.stop();m_wantPlay=false;setState("Paused",tr("Provider player paused"));
        } else if (state==3 && m_state!="Buffering") {
            m_wantPlay=true;m_videoDeadline.start();setState("Buffering",tr("Provider player buffering…"));
        } else if (state==0 && m_wantPlay) {
            m_videoDeadline.stop();m_wantPlay=false;setState("Stopped",tr("Provider broadcast ended. Refresh discovery before selecting a current live source."));
        }
    }
#endif
}

void MediaController::processBuffer(const QAudioBuffer &buffer) {
    if(!buffer.isValid() || (m_spectrumClock.isValid() && m_spectrumClock.elapsed()<100)) return;
    m_spectrumClock.restart();
    const auto format=buffer.format();
    const int count=qMin(512,buffer.frameCount()),channels=format.channelCount();
    if(count<32||channels<1)return;
    QVector<double> samples(count);
    for(int frame=0;frame<count;++frame) {
        double sample=0;
        for(int channel=0;channel<channels;++channel) {
            const int index=frame*channels+channel;
            switch(format.sampleFormat()) {
            case QAudioFormat::Float: sample+=buffer.constData<float>()[index]; break;
            case QAudioFormat::Int16: sample+=buffer.constData<qint16>()[index]/32768.0; break;
            case QAudioFormat::Int32: sample+=buffer.constData<qint32>()[index]/2147483648.0; break;
            case QAudioFormat::UInt8: sample+=(buffer.constData<quint8>()[index]-128)/128.0; break;
            default:return;
            }
        }
        if (!std::isfinite(sample)) sample = 0;
        samples[frame]=sample/channels*(0.5-0.5*std::cos(2*M_PI*frame/(count-1)));
    }
    m_spectrum.clear(); m_sampleRate=format.sampleRate();
    for(int bin=1;bin<=64;++bin) {
        double real=0,imag=0,phase=0;
        const double step=M_PI*bin/64;
        for(double sample:samples) {real+=sample*std::cos(phase);imag-=sample*std::sin(phase);phase+=step;}
        const double magnitude=std::sqrt(real*real+imag*imag)/count;
        m_spectrum << qBound(0.0,(20*std::log10(qMax(1e-8,magnitude))+80)/80,1.0);
    }
    emit spectrumChanged();
}

bool MediaController::acquireVoiceFocus() {
    if (m_speechDucking && playing()) return true; // Keep the current media focus.
#ifdef Q_OS_ANDROID
    const auto context=QNativeInterface::QAndroidApplication::context();
    return QJniObject::callStaticMethod<jboolean>(bridge,"requestFocus","(Landroid/content/Context;)Z",context.object());
#else
    return true;
#endif
}

QVariantMap MediaController::captureSentinelState() const {
    return {
        {"id", m_current.value("id")},
        {"engine", m_current.value("engine")},
        {"wasPlaying", playing()},
        {"position", position()},
        {"live", m_current.value("live").toBool()},
        {"outputIndex", outputIndex()},
        {"shuffle", m_shuffle},
        {"repeat", m_repeat},
        {"current", m_current},
        {"queue", m_queue},
    };
}

void MediaController::suspendForSentinel() {
    if (playing())
        pause();
}

void MediaController::restoreFromSentinel(const QVariantMap &snapshot) {
    if (snapshot.isEmpty())
        return;
    const int savedOut = snapshot.value("outputIndex", -1).toInt();
    if (savedOut >= 0 && savedOut != outputIndex())
        selectOutput(savedOut);
    if (snapshot.contains("shuffle"))
        setShuffle(snapshot.value("shuffle").toBool());
    if (snapshot.contains("repeat"))
        setRepeat(snapshot.value("repeat").toString());

    const QString savedId = snapshot.value("id").toString();
    if (savedId.isEmpty() || !snapshot.value("wasPlaying").toBool())
        return;
    if (m_current.isEmpty() || m_current.value("id").toString() != savedId)
        return;

    const qint64 savedPos = qMax<qint64>(0, snapshot.value("position").toLongLong());
    const bool isLive = snapshot.value("live").toBool() || m_current.value("engine").toString() == "radio";
    if (!isLive && savedPos > 0)
        m_resumePosition = savedPos;

    if (m_player.source().isEmpty() && m_current.value("engine").toString() == "music" && !isLive)
        m_current.remove("stream_url");
    resume();
}
