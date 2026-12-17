#pragma once
#include "CoreClient.h"
#include <QAudioBufferOutput>
#include <QAudioOutput>
#include <QElapsedTimer>
#include <QMediaDevices>
#include <QMediaPlayer>
#include <QSet>
#include <QtQml/qqmlregistration.h>

class MediaController : public QObject {
    Q_OBJECT
    QML_ANONYMOUS
    Q_PROPERTY(QVariantMap current READ current NOTIFY changed)
    Q_PROPERTY(QVariantList queue READ queue NOTIFY changed)
    Q_PROPERTY(QVariantList favorites READ favorites NOTIFY changed)
    Q_PROPERTY(QString state READ state NOTIFY changed)
    Q_PROPERTY(QString status READ status NOTIFY changed)
    Q_PROPERTY(bool playing READ playing NOTIFY changed)
    Q_PROPERTY(qint64 position READ position NOTIFY changed)
    Q_PROPERTY(qint64 duration READ duration NOTIFY changed)
    Q_PROPERTY(bool seekable READ seekable NOTIFY changed)
    Q_PROPERTY(int volume READ volume WRITE setVolume NOTIFY changed)
    Q_PROPERTY(int frameIndex READ frameIndex NOTIFY changed)
    Q_PROPERTY(qreal speed READ speed WRITE setSpeed NOTIFY changed)
    Q_PROPERTY(int videoGeneration READ videoGeneration NOTIFY changed)
    Q_PROPERTY(bool shuffle READ shuffle WRITE setShuffle NOTIFY changed)
    Q_PROPERTY(QString repeat READ repeat WRITE setRepeat NOTIFY changed)
    Q_PROPERTY(QStringList outputs READ outputs NOTIFY changed)
    Q_PROPERTY(int outputIndex READ outputIndex NOTIFY changed)
    Q_PROPERTY(QVariantList spectrum READ spectrum NOTIFY spectrumChanged)
    Q_PROPERTY(int sampleRate READ sampleRate NOTIFY spectrumChanged)
public:
    explicit MediaController(QObject *parent = nullptr);
    ~MediaController() override;
    void attach(CoreClient *core);
    QVariantMap current() const { auto value = m_current; if (value.value("engine") == "youtube" && !m_videoFresh) value.remove("embed_url"); return value; }
    QVariantList queue() const { return m_queue; }
    QVariantList favorites() const { return m_favorites; }
    QString state() const { return m_state; }
    QString status() const { return m_status; }
    bool playing() const { return m_wantPlay && (m_state == "Playing" || m_state == "Buffering" || m_state == "Preparing"); }
    qint64 position() const { return m_current.value("engine") == "sequence" ? m_frame : (m_player.source().isEmpty() ? m_resumePosition : m_player.position()); }
    qint64 duration() const { return m_current.value("engine") == "sequence" ? qMax<qint64>(0, frames().size()-1) : m_player.duration(); }
    bool seekable() const { return m_current.value("engine") == "sequence" || ((m_current.value("engine") == "recording" || (m_current.value("engine") == "music" && !m_current.value("live").toBool())) && (m_player.isSeekable() || m_player.duration() > 0)); }
    int volume() const { return m_volume; }
    int frameIndex() const { return m_frame; }
    qreal speed() const { return m_speed; }
    int videoGeneration() const { return m_generation; }
    bool shuffle() const { return m_shuffle; }
    QString repeat() const { return m_repeat; }
    QStringList outputs() const;
    int outputIndex() const;
    QVariantList spectrum() const { return m_spectrum; }
    int sampleRate() const { return m_sampleRate; }
    Q_INVOKABLE void play(const QVariantMap &source);
    Q_INVOKABLE void pause();
    Q_INVOKABLE void resume();
    Q_INVOKABLE void stop();
    Q_INVOKABLE void retry();
    Q_INVOKABLE void reportFrameFailure();
    Q_INVOKABLE void dismiss();
    Q_INVOKABLE void next(int direction = 1);
    Q_INVOKABLE void seek(qint64 value);
    Q_INVOKABLE void enqueue(const QVariantMap &source);
    Q_INVOKABLE void clearQueue();
    Q_INVOKABLE void favorite(const QVariantMap &source);
    Q_INVOKABLE void selectOutput(int index);
    Q_INVOKABLE bool handleVoiceCommand(const QString &text);
    Q_INVOKABLE QVariantMap captureSentinelState() const;
    Q_INVOKABLE void suspendForSentinel();
    Q_INVOKABLE void restoreFromSentinel(const QVariantMap &snapshot);
    void setVolume(int volume);
    void setSpeed(qreal speed);
    void setShuffle(bool enabled);
    void setRepeat(const QString &mode);
    bool acquireVoiceFocus();
    void cancelVoiceResume() {m_voiceSuspended=false;m_voiceActive=false;}
    void setSpeechDucking(bool enabled);
    void suspendForVoice();
    void resumeAfterVoice();
    void processBuffer(const QAudioBuffer &buffer);
signals:
    void changed();
    void spectrumChanged();
    void voiceFocusLost();
private:
    friend class VoiceTest;
    QVariantList frames() const { return m_current.value("frames").toList(); }
    void setState(const QString &state, const QString &message);
    void prepareSequence();
    void updateCatalog();
    void startNative(const QUrl &url);
    bool requestFocus();
    void abandonFocus();
    void pollAndroid();
    void recover(const QString &message);
    void persist();
    void restore();
    QString settingsKey() const;
    CoreClient *m_core = nullptr;
    QString m_origin;
    QMediaPlayer m_player;
    QAudioOutput m_output;
    QAudioBufferOutput m_buffers;
    QMediaDevices m_devices;
    QVariantMap m_current;
    QVariantList m_queue, m_favorites, m_spectrum;
    QString m_state = "Idle", m_status = "Select a real media source", m_repeat = "off";
    int m_volume = 40, m_frame = 0, m_generation = 0, m_attempts = 0, m_sampleRate = 0;
    qint64 m_resumePosition = 0;
    qreal m_speed = 1;
    void applyMediaVolume();
    bool m_speechDucking = false, m_volumeOverridden = false;
    bool m_voiceActive = false, m_videoFresh = false;
    bool m_wantPlay = false, m_shuffle = false, m_voiceSuspended = false, m_loadingLoop = false;
    QSet<QString> m_readyFrames, m_pendingFrames;
    QTimer m_sequenceTimer, m_retryTimer, m_androidPoll, m_saveTimer, m_videoDeadline, m_nativeDeadline;
    QElapsedTimer m_spectrumClock, m_progressClock;
};
