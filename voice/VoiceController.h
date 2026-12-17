#pragma once

#include "MicrophoneCapture.h"
#include "HandsFreeController.h"
#include "CoreClient.h"
#include "RelayClient.h"
#include "MediaController.h"

#include <QAudioOutput>
#include <QBuffer>
#include <QMediaPlayer>
#include <QVariantList>

#include <QElapsedTimer>
#include <QMediaDevices>
#include <QPermissions>
#include <QStringList>
#include <QTimer>
#include <QtQml/qqmlregistration.h>

class VoiceController final : public QObject
{
    friend class VoiceTest;
    Q_OBJECT
    QML_ELEMENT
    QML_SINGLETON

    Q_PROPERTY(bool handsFreeInteraction READ handsFreeInteraction NOTIFY statusChanged)
    Q_PROPERTY(QString recognizedCommand READ recognizedCommand NOTIFY statusChanged)
    Q_PROPERTY(HandsFreeController *handsFree READ handsFree CONSTANT)
    Q_PROPERTY(MediaController *media READ media CONSTANT)
    Q_PROPERTY(CoreClient *core READ core CONSTANT)
    Q_PROPERTY(RelayClient *relay READ relay CONSTANT)
    Q_PROPERTY(bool retryAvailable READ retryAvailable NOTIFY statusChanged)
    Q_PROPERTY(bool busy READ busy NOTIFY statusChanged)
    Q_PROPERTY(QVariantList history READ history NOTIFY historyChanged)
    Q_PROPERTY(QStringList outputOptions READ outputOptions NOTIFY devicesChanged)
    Q_PROPERTY(int outputIndex READ outputIndex NOTIFY devicesChanged)
    Q_PROPERTY(int speechVolume READ speechVolume WRITE setSpeechVolume NOTIFY preferencesChanged)
    Q_PROPERTY(qreal speechRate READ speechRate WRITE setSpeechRate NOTIFY preferencesChanged)
    Q_PROPERTY(int conversationTimeout READ conversationTimeout WRITE setConversationTimeout NOTIFY preferencesChanged)
    Q_PROPERTY(bool bargeInEnabled READ bargeInEnabled WRITE setBargeInEnabled NOTIFY preferencesChanged)
    Q_PROPERTY(bool monitoringPriority READ monitoringPriority WRITE setMonitoringPriority NOTIFY statusChanged)
    Q_PROPERTY(State state READ state NOTIFY statusChanged)
    Q_PROPERTY(QString stateLabel READ stateLabel NOTIFY statusChanged)
    Q_PROPERTY(bool recording READ recording NOTIFY statusChanged)
    Q_PROPERTY(bool requesting READ requesting NOTIFY statusChanged)
    Q_PROPERTY(QString message READ message NOTIFY statusChanged)
    Q_PROPERTY(QString lastError READ lastError NOTIFY statusChanged)
    Q_PROPERTY(QString permissionLabel READ permissionLabel NOTIFY statusChanged)
    Q_PROPERTY(bool available READ available NOTIFY devicesChanged)
    Q_PROPERTY(QString selectedDevice READ selectedDevice NOTIFY devicesChanged)
    Q_PROPERTY(QStringList inputOptions READ inputOptions NOTIFY devicesChanged)
    Q_PROPERTY(int inputIndex READ inputIndex NOTIFY devicesChanged)
    Q_PROPERTY(QString audioFormat READ audioFormat NOTIFY devicesChanged)
    Q_PROPERTY(qreal level READ level NOTIFY meterChanged)
    Q_PROPERTY(QString elapsed READ elapsed NOTIFY meterChanged)

public:
    enum State { Idle, Activated, Listening, Finalizing, Transcribing, Review, Thinking, Speaking, FollowUp, Error, Cancelled };
    Q_ENUM(State)

    explicit VoiceController(QObject *parent = nullptr);

    bool handsFreeInteraction()const{return !m_wakeEvent.isEmpty();}
    QString recognizedCommand()const{return m_recognizedCommand;}
    HandsFreeController *handsFree() { return &m_handsFree; }
    MediaController *media() { return &m_media; }
    CoreClient *core() { return &m_core; }
    RelayClient *relay() { return &m_relay; }
    Q_INVOKABLE void continueConversation();
    Q_INVOKABLE void pauseForHandoff();
    bool busy() const { return m_state == Activated || m_state == Finalizing || m_state == Transcribing || m_state == Review ||
        m_state == Thinking || m_state == Speaking; }
    QVariantList history() const;
    bool retryAvailable() const { return m_state == Error && (handsFreeInteraction() || !m_turnId.isEmpty() || !m_speechText.isEmpty()); }
    QStringList outputOptions() const;
    int outputIndex() const;
    int speechVolume() const { return m_volume; }
    qreal speechRate() const { return m_rate; }
    void setSpeechVolume(int volume);
    void setSpeechRate(qreal rate);
    int conversationTimeout() const { return m_conversationTimeout; }
    bool bargeInEnabled() const { return m_bargeInEnabled; }
    bool monitoringPriority() const { return m_monitoringPriority; }
    void setMonitoringPriority(bool active);
    void setConversationTimeout(int seconds);
    void setBargeInEnabled(bool enabled);

    State state() const { return m_state; }
    QString stateLabel() const;
    bool recording() const { return m_state == Listening || m_state == FollowUp; }
    bool requesting() const { return m_requesting; }
    QString message() const { return m_message; }
    QString lastError() const { return m_lastError; }
    QString permissionLabel() const;
    bool available() const { return !selected().isNull(); }
    QString selectedDevice() const;
    QStringList inputOptions() const;
    int inputIndex() const;
    QString audioFormat() const;
    qreal level() const { return m_level; }
    QString elapsed() const;

    Q_INVOKABLE void pushToTalk();
    Q_INVOKABLE void sendText(const QString &text, bool allowCloud = false);
    Q_INVOKABLE void retry();
    Q_INVOKABLE void confirmWakeTranscript();
    Q_INVOKABLE void confirmAction(const QString &id, bool accepted);
    Q_INVOKABLE void completeNavigation(const QString &id, bool success);
    Q_INVOKABLE bool speakResponse(const QString &text, bool duckMedia = false);
    Q_INVOKABLE bool acceptCortexTurn(const QVariantMap &turn);
    Q_INVOKABLE void cancelCortexAction();
    Q_INVOKABLE void cancel();
    Q_INVOKABLE void selectInput(int index);
    Q_INVOKABLE void selectOutput(int index);

    Q_INVOKABLE void completeCinemaAction(const QString &id, const QString &outcome);

signals:
    void responseSpeechFinished(bool success);
    void displayCommand(const QString &action, int value);
    void statusChanged();
    void devicesChanged();
    void meterChanged();
    void historyChanged();
    void preferencesChanged();
    void channelsRequested(const QString &command);
    void cinemaRequested(const QVariantMap &item, bool play, const QString &id);
    void observatoryRequested(const QString &category, const QString &id);

private:
    QSet<QString> m_cortexActions;
    QAudioDevice selected() const;
    void begin();
    void playback(const QByteArray &wav);
    void stopPlayback();
    void transition(State state, const QString &message);
    void submitTurn(const QString &text, const QString &language, bool allowCloud, bool spoken);
    void sendTurn();
    void receiveTurn(const QVariantMap &turn);
    void nextSpeech();
    void prefetchSpeech();
    QString takeSpeechChunk();
    void startFollowUp(bool automatic);
    QTimer m_followUpGuard;
    int m_conversationTimeout=12,m_followUpAttempts=0;
    bool m_bargeInEnabled=true,m_monitoringPriority=false;
    bool priorityBlocked() const { return m_monitoringPriority || m_relay.active(); }
    void transcribeWake(const QByteArray &wav);
    bool cloudPermitted() const;
    void processAction();
    void finishAction(const QString &outcome);
    QString actionKey() const;
    QAudioDevice selectedOutput() const;
    void finish();
    void fail(const QString &message);
    void refreshPermission();
    void sample();
    void resetMeter();

    HandsFreeController m_handsFree;
    bool m_wakeCapture=false,m_wakeGranted=false,m_streaming=false,m_receivedChunks=false,m_ttsPending=false;
    bool m_confirmedCapture = false, m_followUpIdleAllowed = false;
    QString m_wakeEvent,m_liveResponse,m_liveProvider,m_interruptedResponse;
    QString m_recognizedCommand, m_reviewLanguage;
    QElapsedTimer m_transcriptionClock;
    QByteArray m_pendingWakeAudio;
    QElapsedTimer m_turnClock;
    CoreClient m_core;
    RelayClient m_relay;
    MediaController m_media;
    QMediaDevices m_devices;
    QBuffer m_playback;
    QAudioOutput m_audioOutput;
    QMediaPlayer m_player;
    QTimer m_playbackDeadline;
    QList<QAudioDevice> m_outputs;
    QByteArray m_outputId;
    QByteArray m_playingOutputId;
    QTimer m_actionDeadline, m_timerPoll;
    QVariantMap m_action;
    bool m_actionStarted = false;
    QString m_confirmation, m_pendingConfirmation;
    QElapsedTimer m_confirmationClock;
    bool m_confirmed = false;
    QString m_turnId;
    QString m_turnText;
    QString m_turnLanguage;
    QString m_speechText;
    QString m_remainingSpeech;
    QByteArray m_prefetchedSpeech;
    QString m_synthesisText, m_prefetchedText;
    bool m_firstSpeechChunk = true;
    bool m_allowCloud = false;
    bool m_duckMedia = false;
    bool m_spoken = false;
    int m_volume = 65;
    qreal m_rate = 1.0;
    QList<QAudioDevice> m_inputs;
    QByteArray m_selectedId;
    QByteArray m_activeId;
    MicrophoneCapture m_capture;
    QTimer m_meter;
    QElapsedTimer m_captureClock;
    bool m_startAfterPermission = false;
    State m_state = Idle;
    Qt::PermissionStatus m_permission = Qt::PermissionStatus::Undetermined;
    QString m_message;
    QString m_lastError;
    bool m_requesting = false;
    qreal m_level = 0;
    qint64 m_durationUs = 0;
    int m_permissionTicks = 0;
};
