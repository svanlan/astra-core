#include "VoiceController.h"
#include "StopCommands.h"
#include "PcmWav.h"

#include <QGuiApplication>
#include <QDebug>
#include <QUuid>
#include <QCryptographicHash>
#include <QRegularExpression>
#include <cmath>
#include <algorithm>
#include <utility>

VoiceController::VoiceController(QObject *parent)
    : QObject(parent), m_relay(&m_core), m_inputs(QMediaDevices::audioInputs()),
      m_message(tr("Ready for push to talk."))
{
    connect(&m_relay,&RelayClient::changed,this,[this]{
        const bool active=m_relay.active();
        if(active!=property("relayWasActive").toBool()){
            setProperty("relayWasActive",active);
            if(active){cancel();m_media.suspendForVoice();}
            else if(!m_monitoringPriority)m_media.resumeAfterVoice();
            m_handsFree.setSuspended(priorityBlocked());
        }
    });
    m_conversationTimeout=std::clamp(QSettings().value("voice/conversationTimeout",12).toInt(),0,60);
    m_bargeInEnabled=QSettings().value("voice/bargeInEnabled",true).toBool();
    m_followUpGuard.setSingleShot(true);
    connect(&m_followUpGuard,&QTimer::timeout,this,[this]{
        if(priorityBlocked() || m_state!=Idle || m_conversationTimeout<=0 || !m_handsFree.enabled()){
            if(!priorityBlocked()&&m_state==Idle)m_media.resumeAfterVoice();
            return;
        }
        m_handsFree.setSuspended(false);
        if(!m_handsFree.active()){
            if(++m_followUpAttempts<20)m_followUpGuard.start(100);
            else m_media.resumeAfterVoice();
            return;
        }
        startFollowUp(true);
    });
    connect(&m_handsFree, &HandsFreeController::activated, this, [this](float db) {
        const bool interrupt=busy() && m_bargeInEnabled && m_handsFree.echoCancellation() && m_spoken;
        if(interrupt){
            m_interruptedResponse=m_liveResponse.left(1200);
            m_core.cancelSpeech();m_core.releaseWake();stopPlayback();m_ttsPending=false;m_streaming=false;
            m_remainingSpeech.clear();m_turnId.clear();m_action.clear();m_actionDeadline.stop();
            m_wakeEvent=QUuid::createUuid().toString(QUuid::WithoutBraces);
            m_wakeCapture=true;m_wakeGranted=true;m_confirmedCapture=true;
            m_captureClock.start();m_turnClock.start();
            transition(Listening,tr("Listening to your interruption."));return;
        }

        if (recording() || busy()) {
            m_handsFree.cancelCapture();
            return;
        }
        m_spoken = true;
        m_wakeCapture = true;
        m_wakeGranted = false;
        m_confirmedCapture = false;
        m_followUpIdleAllowed = false;
        m_pendingWakeAudio.clear();
        m_recognizedCommand.clear();
        m_lastError.clear();
        m_turnId.clear();
        m_speechText.clear();
        m_wakeEvent = QUuid::createUuid().toString(QUuid::WithoutBraces);
        m_turnClock.start();
        m_captureClock.start();
        qInfo().noquote() << "ASTRA_VOICE wake_detected session=" << m_wakeEvent;
        transition(Activated, tr("ASTRA heard."));
        transition(Listening, tr("Listening for your command."));
        m_core.claimWake(m_wakeEvent, db, m_handsFree.priority());
    });
    connect(&m_core, &CoreClient::wakeDecision, this, [this](const QString &event, bool accepted,
                                                           const QString &claim, const QString &message) {
        if (event != m_wakeEvent || (!m_wakeCapture && m_pendingWakeAudio.isEmpty())) return;
        if (!accepted) {
            fail(message);
            return;
        }
        m_wakeGranted = true;
        m_core.setWakeClaim(claim);
        if (!m_pendingWakeAudio.isEmpty()) {
            const auto wav = std::exchange(m_pendingWakeAudio, {});
            transcribeWake(wav);
        }
    });
    connect(&m_handsFree, &HandsFreeController::activity, this, [this](float level) {
        if (!m_wakeCapture || !recording()) return;
        m_level = std::max<qreal>(level, m_level * 0.72);
        m_durationUs = m_captureClock.elapsed() * 1000;
        emit meterChanged();
    });
    connect(&m_handsFree, &HandsFreeController::captureTiming, this, [this](int speechMs, const QString &reason) {
        if (m_wakeCapture)
            qInfo().noquote() << "ASTRA_VOICE capture_complete session=" << m_wakeEvent
                              << "recording_ms=" << m_captureClock.elapsed() << "speech_ms=" << speechMs
                              << "reason=" << reason;
    });
    connect(&m_handsFree, &HandsFreeController::commandReady, this, [this](const QByteArray &wav) {
        if (!m_wakeCapture || !recording()) return;
        if (wav.isEmpty()) {
            fail(tr("No audio samples were captured. Try again."));
            return;
        }
        if (!m_wakeGranted) {
            m_pendingWakeAudio = wav;
            transition(Finalizing, tr("Finishing the recording."));
            return;
        }
        transcribeWake(wav);
    });
    connect(&m_handsFree, &HandsFreeController::fault, this, [this](const QString &message) {
        if (m_wakeCapture) fail(message);
    });
    connect(&m_handsFree, &HandsFreeController::stopRequested, this, &VoiceController::cancel);
    connect(&m_handsFree, &HandsFreeController::expired, this, [this] {
        if (!m_wakeCapture || !recording()) return;
        m_wakeCapture = false;
        if (m_followUpIdleAllowed) transition(Idle, tr("Follow-up window ended. Listening for ASTRA."));
        else fail(tr("I didn’t hear a command. Try speaking again."));
        resetMeter();
    });
    connect(&m_core,&CoreClient::conversationChunk,this,[this](const QString &id,const QString &text,const QString &provider){
        if(id!=m_turnId||!m_streaming)return;
        if (!m_receivedChunks)
            qInfo().noquote() << "ASTRA_VOICE first_reply session=" << m_wakeEvent << "elapsed_ms=" << m_turnClock.elapsed();
        m_liveResponse+=text;m_liveProvider=provider;m_receivedChunks=true;emit historyChanged();
        if(m_spoken){m_remainingSpeech+=text;if(m_playback.isOpen())prefetchSpeech();else if(!m_ttsPending)nextSpeech();}
    });
    m_media.attach(&m_core);
    m_actionDeadline.setSingleShot(true);
    connect(&m_actionDeadline,&QTimer::timeout,this,[this]{finishAction("failed");});
    connect(&m_media,&MediaController::changed,this,&VoiceController::processAction);
    connect(&m_core,&CoreClient::mediaChanged,this,&VoiceController::processAction);
    connect(this, &VoiceController::responseSpeechFinished, this, [this] {
        m_duckMedia = false;
        m_media.setSpeechDucking(false);
    });
    connect(&m_media,&MediaController::voiceFocusLost,this,[this]{if(busy())cancel();});
    m_timerPoll.setInterval(5000);
    connect(&m_timerPoll,&QTimer::timeout,this,[this]{
        if(qGuiApp->applicationState()==Qt::ApplicationActive)m_core.refreshClock();
    });
    m_timerPoll.start();
    m_outputs = QMediaDevices::audioOutputs();
    const QSettings settings;
    m_outputId = settings.value("voice/outputDevice").toByteArray();
    setSpeechVolume(settings.value("voice/speechVolume", 65).toInt());
    setSpeechRate(settings.value("voice/speechRate", 1.0).toDouble());
    m_audioOutput.setVolume(m_volume / 100.0);
    m_player.setAudioOutput(&m_audioOutput);
    m_playbackDeadline.setSingleShot(true);
    connect(&m_playbackDeadline, &QTimer::timeout, this, [this] {
        if (m_state == Speaking || m_state == Thinking)
            fail(tr("Speech playback timed out."));
    });
    connect(&m_player, &QMediaPlayer::playbackStateChanged, this, [this](QMediaPlayer::PlaybackState state) {
        if (m_state == Thinking && state == QMediaPlayer::PlayingState) {
            m_playbackDeadline.start(90000);
            qInfo().noquote()<<"ASTRA_PERF playback_started_ms="<<(m_turnClock.isValid()?m_turnClock.elapsed():0);
            transition(Speaking, tr("Playing ASTRA’s response."));
            prefetchSpeech();
        }
    });
    connect(&m_player, &QMediaPlayer::mediaStatusChanged, this, [this](QMediaPlayer::MediaStatus status) {
        if (m_state == Speaking && status == QMediaPlayer::EndOfMedia) {
            qInfo().noquote() << "ASTRA_VOICE playback_complete session=" << m_wakeEvent;
            const auto ready = m_prefetchedSpeech;
            const auto readyText = m_prefetchedText;
            const auto pendingText = m_synthesisText;
            stopPlayback();
            if (!ready.isEmpty()) {
                transition(Thinking, tr("Preparing speech for ASTRA’s response."));
                m_synthesisText=readyText;
                playback(ready);
            } else if (m_ttsPending) {
                m_synthesisText=pendingText;
                transition(Thinking, tr("Preparing speech for ASTRA’s response."));
            } else nextSpeech();
        }
    });
    connect(&m_player, &QMediaPlayer::errorOccurred, this, [this](QMediaPlayer::Error, const QString &error) {
        if (m_state == Speaking || m_state == Thinking)
            QTimer::singleShot(0, this, [this, error] {
                if ((m_state == Speaking || m_state == Thinking) && m_player.error() != QMediaPlayer::NoError)
                    fail(tr("Could not play speech: %1").arg(error));
            });
    });
    connect(&m_devices, &QMediaDevices::audioOutputsChanged, this, [this] {
        m_outputs = QMediaDevices::audioOutputs();
        if (m_playback.isOpen() && std::none_of(m_outputs.cbegin(), m_outputs.cend(),
                [this](const auto &device) { return device.id() == m_playingOutputId; }))
            fail(tr("The speech output device was disconnected."));
        emit devicesChanged();
    });
    connect(&m_core, &CoreClient::transcriptionReady, this, [this](const QString &text, const QString &language) {
        if (m_state != Transcribing) return;
        static const QRegularExpression wakePrefix(
            "^(?:astra|asdra|astro|aster|asra)(?=$|[\\s,.:!?])[, .:!?]*",
            QRegularExpression::CaseInsensitiveOption);
        static const QRegularExpression safeQuestion(
            "^(?:what time is it|what is the time|what's the time|tell me the time|what is your name|what's your name|"
            "what can you do|tell me a joke|what lights are currently on|what lights are on|"
            "(?:and )?(?:what(?:'s| is) (?:today's date|the date|today)|what (?:day|date) is it(?: today)?))[.?! ]*$",
            QRegularExpression::CaseInsensitiveOption);
        QString command = text.trimmed();
        const bool hasPrefix = handsFreeInteraction() && wakePrefix.match(command).hasMatch();
        if (hasPrefix) command.remove(wakePrefix);
        command = command.trimmed().left(3000);
        qInfo().noquote() << "ASTRA_VOICE transcription_complete session=" << m_wakeEvent
                          << "elapsed_ms=" << m_transcriptionClock.elapsed() << "empty=" << command.isEmpty();
        if (command.isEmpty()) {
            fail(tr("I didn’t catch a command. Try speaking again."));
            return;
        }
        if(StopCommands::matches(command)){cancel();return;}
        m_recognizedCommand = command;
        if (handsFreeInteraction() && !hasPrefix && !m_confirmedCapture && !safeQuestion.match(command).hasMatch()) {
            m_reviewLanguage = language;
            qInfo().noquote() << "ASTRA_VOICE transcript_review session=" << m_wakeEvent;
            transition(Review, tr("Review what ASTRA heard, then send it or try again."));
            return;
        }
        submitTurn(command, language, cloudPermitted(), true);
    });
    connect(&m_core, &CoreClient::conversationReady, this, &VoiceController::receiveTurn);
    connect(&m_core, &CoreClient::aiChanged, this, &VoiceController::historyChanged);
    connect(&m_core, &CoreClient::speechReady, this, &VoiceController::playback);
    connect(&m_core, &CoreClient::speechFailed, this, &VoiceController::fail);
    connect(&m_core, &CoreClient::configurationChanged, this, [this]{m_pendingConfirmation.clear();cancel();});
    refreshPermission();
    connect(qGuiApp, &QGuiApplication::applicationStateChanged, this, [this](Qt::ApplicationState state) {
        if (state == Qt::ApplicationActive)
            refreshPermission();
        else if ((state == Qt::ApplicationSuspended || state == Qt::ApplicationHidden) && (recording() || busy())) {
            if (handsFreeInteraction()) fail(tr("Voice capture was interrupted when ASTRA went into the background."));
            else cancel();
        }
    });
    connect(&m_devices, &QMediaDevices::audioInputsChanged, this, [this] {
        m_inputs = QMediaDevices::audioInputs();
        if (recording() && !m_wakeCapture && std::none_of(m_inputs.cbegin(), m_inputs.cend(), [this](const auto &device) {
                return device.id() == m_activeId;
            }))
            fail(tr("The active microphone was disconnected."));
        if (inputIndex() == 0)
            m_selectedId.clear();
        emit devicesChanged();
    });
    connect(&m_capture, &MicrophoneCapture::interrupted, this, &VoiceController::fail);
    m_meter.setInterval(40);
    connect(&m_meter, &QTimer::timeout, this, &VoiceController::sample);
}

QString VoiceController::stateLabel() const
{
    switch (m_state) {
    case Idle: return tr("IDLE");
    case Activated: return tr("ACTIVATED");
    case Listening: return tr("LISTENING");
    case Finalizing: return tr("FINALIZING");
    case Review: return tr("REVIEW TRANSCRIPT");
    case FollowUp: return tr("FOLLOW-UP LISTENING");
    case Cancelled: return tr("CANCELLED");
    case Transcribing: return tr("TRANSCRIBING");
    case Thinking: return tr("THINKING");
    case Speaking: return tr("SPEAKING");
    case Error: return tr("ERROR");
    }
    return {};
}

QString VoiceController::permissionLabel() const
{
    if (m_requesting)
        return tr("Waiting for system permission");
    switch (m_permission) {
    case Qt::PermissionStatus::Granted: return tr("Granted");
    case Qt::PermissionStatus::Denied: return tr("Denied");
    case Qt::PermissionStatus::Undetermined: return tr("Not requested");
    }
    return {};
}

void VoiceController::refreshPermission()
{
    const auto status = qApp->checkPermission(QMicrophonePermission{});
    if (m_permission == status)
        return;
    m_permission = status;
    if (recording() && status != Qt::PermissionStatus::Granted)
        fail(tr("Microphone access was revoked. Audio was discarded."));
    else
        emit statusChanged();
}

void VoiceController::pushToTalk()
{
    if (recording()) {
        if(m_wakeCapture){m_handsFree.finishCapture();return;}
        finish();
        return;
    }
    if (m_state == Speaking || !m_speechText.isEmpty()) cancel();
    if (m_requesting || busy() || m_core.aiBusy())
        return;
    m_turnId.clear();
    m_speechText.clear();
    if (!available()) {
        fail(tr("No microphone is available. Connect an input and try again."));
        return;
    }

    refreshPermission();
    if (m_permission == Qt::PermissionStatus::Granted) {
        begin();
        return;
    }

    m_startAfterPermission = true;
    m_requesting = true;
    emit statusChanged();
    qApp->requestPermission(QMicrophonePermission{}, this, [this](const QPermission &result) {
        m_requesting = false;
        m_permission = result.status();
        if (!m_startAfterPermission)
            emit statusChanged();
        else if (m_permission == Qt::PermissionStatus::Granted)
            begin();
        else
            fail(tr("Microphone access denied. Allow ASTRA microphone access in system settings and try again."));
    });
}

void VoiceController::begin()
{
    if(priorityBlocked())return;
    const auto device = selected();
    if (device.isNull()) {
        fail(tr("No microphone is available."));
        return;
    }
    m_lastError.clear();m_recognizedCommand.clear();m_spoken=true;m_turnClock.start();
    m_handsFree.setSuspended(true);
    m_media.suspendForVoice();
    const QString error = m_capture.start(device);
    if (!error.isEmpty()) {
        fail(error);
        return;
    }
    m_activeId = device.id();
    m_state = Listening;
    m_message = tr("Recording microphone input.");
    m_permissionTicks = 0;
    resetMeter();
    m_captureClock.start();
    m_meter.start();
    emit statusChanged();
}

void VoiceController::sample()
{
    if (++m_permissionTicks == 25) {
        m_permissionTicks = 0;
        refreshPermission();
        if (!recording())
            return;
    }
    if(m_wakeCapture){m_durationUs=m_captureClock.elapsed()*1000;emit meterChanged();return;}
    m_level = std::max(m_capture.readLevel(), m_level * 0.68);
    m_durationUs = m_capture.durationUs();
    emit meterChanged();
    if (m_durationUs == 0 && m_captureClock.elapsed() >= 5000)
        fail(tr("The microphone produced no audio data."));
    else if (m_captureClock.elapsed() >= MicrophoneCapture::limitSeconds * 1000)
        finish();
}

void VoiceController::finish()
{
    refreshPermission();
    if (!recording())
        return;
    m_meter.stop();
    const QAudioBuffer buffer = m_capture.take();
    if (!buffer.isValid() || buffer.frameCount() == 0) {
        fail(tr("No audio samples were captured. Check the microphone and try again."));
        return;
    }

    m_durationUs = buffer.duration();
    m_level = 0;
    emit meterChanged();
    const QByteArray wav = encodePcmWav(buffer);
    if (wav.isEmpty()) {
        fail(tr("The microphone format could not be converted to PCM WAV."));
        return;
    }
    m_handsFree.setSuspended(false);
    m_transcriptionClock.start();
    transition(Transcribing, tr("Sending recording to ASTRA Core for transcription."));
    m_core.transcribe(wav);
}

void VoiceController::transcribeWake(const QByteArray &wav)
{
    transition(Finalizing, tr("Finishing the recording."));
    m_wakeCapture = false;
    resetMeter();
    m_transcriptionClock.start();
    transition(Transcribing, tr("Transcribing locally on ASTRA Core."));
    m_core.transcribe(wav);
}

void VoiceController::startFollowUp(bool automatic)
{
    m_core.releaseWake();
    m_wakeEvent = QUuid::createUuid().toString(QUuid::WithoutBraces);
    m_turnId.clear();
    m_speechText.clear();
    m_recognizedCommand.clear();
    m_lastError.clear();
    m_wakeCapture = true;
    m_wakeGranted = true;
    m_confirmedCapture = true;
    m_followUpIdleAllowed = automatic;
    m_captureClock.start();
    m_turnClock.start();
    transition(automatic ? FollowUp : Listening,
               automatic ? tr("Listening for a follow-up.") : tr("Listening again."));
    if (!m_handsFree.startFollowUp(automatic ? m_conversationTimeout : 8)) {
        m_wakeCapture = false;
        if (automatic) transition(Idle, tr("Response complete."));
        else fail(tr("The hands-free microphone is unavailable. Try push to talk."));
    }
}

void VoiceController::confirmWakeTranscript()
{
    if (m_state != Review || m_recognizedCommand.isEmpty()) return;
    m_core.releaseWake();
    submitTurn(m_recognizedCommand, m_reviewLanguage, cloudPermitted(), true);
}

void VoiceController::transition(State state, const QString &message)
{
    if (state == Listening || state == FollowUp || state == Speaking)
        m_media.suspendForVoice();
    if ((state == Idle || state == Error) && !priorityBlocked() && !m_followUpGuard.isActive())
        m_media.resumeAfterVoice();
    if(state!=Idle)m_followUpGuard.stop();
    m_state = state;
    m_handsFree.setBargeIn(!priorityBlocked() && m_bargeInEnabled && m_spoken && (state==Speaking||state==Thinking));
    m_handsFree.setSuspended(priorityBlocked() || (state==Idle&&m_followUpGuard.isActive()));
    m_handsFree.setBusy(state == Speaking || state == Review ||
                        ((state == Thinking || state == Transcribing) && m_spoken));
    if (state == Idle || state == Error || state == Cancelled) {
        m_handsFree.setSuspended(priorityBlocked() || (state==Idle&&m_followUpGuard.isActive()));
        m_core.releaseWake();
        if (!m_wakeEvent.isEmpty())
            qInfo().noquote() << "ASTRA_VOICE interaction_state session=" << m_wakeEvent << "state=" << stateLabel();
        if (state != Error) m_wakeEvent.clear();
    }
    m_message = message;
    emit statusChanged();
}

void VoiceController::sendText(const QString &text, bool allowCloud)
{
    if(StopCommands::matches(text)){cancel();return;}
    if (priorityBlocked() || recording() || busy() || m_requesting || m_core.aiBusy() || text.trimmed().isEmpty()) return;
    submitTurn(text.trimmed(), {}, allowCloud || cloudPermitted(), false);
}

void VoiceController::submitTurn(const QString &text, const QString &language, bool allowCloud, bool spoken)
{
    if(StopCommands::matches(text)){cancel();return;}
    const auto command = text.trimmed().toLower().remove(QRegularExpression("[.!?]+$"));
    if (spoken && m_core.kidsMode() && QRegularExpression(
            "^(?:astra[, ]+)?(?:show me (?:a |the )?(?:bugatti|lamborghini|biggest animal|largest animal|dinosaur|monster truck)"
            "|how big (?:is|was) (?:a |the )?t[ -]?rex|tell me something cool|what does a volcano do|surprise me)$")
            .match(command).hasMatch()) {
        m_wakeCapture = false;
        transition(Idle, tr("Explore"));
        m_core.checkJuniorVoiceCommand(command);
        return;
    }
    const auto tv = QRegularExpression(
        "^(?:astra[, ]+)?(?:(?:put on|tune to|watch) (?:the )?(.{1,80}) channel|what(?:['’]s| is) on (tv|next)|"
        "(change (?:the )?channel|next channel|previous channel)|start (?:this|the) (?:movie|show|program) (over))$").match(command);
    if (spoken && m_pendingConfirmation.isEmpty() && tv.hasMatch()) {
        m_wakeCapture = false;
        transition(Idle, tr("Channels"));
        emit channelsRequested(tv.captured(1).isEmpty() ? tv.captured(2)+tv.captured(3)+tv.captured(4)
                                                       : "tune:" + tv.captured(1));
        return;
    }
    const auto brightness = QRegularExpression("^(?:set (?:the )?(?:screen )?brightness to )([1-9][0-9]?|100) ?(?:percent|%)$").match(command);
    if (spoken && m_pendingConfirmation.isEmpty() &&
        (brightness.hasMatch() || command == "enter clock mode" || command == "exit clock mode"
         || command == "dim the screen" || command == "brighten the screen")) {
        m_wakeCapture = false;
        transition(Idle, tr("Display command handled locally."));
        if (brightness.hasMatch()) emit displayCommand("set", brightness.captured(1).toInt());
        else if (command == "enter clock mode") emit displayCommand("clock", 0);
        else if (command == "exit clock mode") emit displayCommand("normal", 0);
        else emit displayCommand("adjust", command == "dim the screen" ? -10 : 10);
        return;
    }
    m_confirmation.clear();
    m_lastError.clear();
    m_turnId = m_wakeEvent.isEmpty()?QUuid::createUuid().toString(QUuid::WithoutBraces):m_wakeEvent;
    m_turnText = text;
    QString confirmationCommand=m_turnText.trimmed().toLower();
    confirmationCommand.remove(QRegularExpression("[.!?]+$"));
    if(spoken&&!m_pendingConfirmation.isEmpty()&&m_confirmationClock.isValid()&&m_confirmationClock.elapsed()<120000
       &&(confirmationCommand=="confirm action"||confirmationCommand=="cancel action")){
        m_confirmation=m_pendingConfirmation;m_confirmed=confirmationCommand=="confirm action";
        m_pendingConfirmation.clear();
    }
    m_turnLanguage = language;
    m_allowCloud = allowCloud;
    m_spoken = spoken;
    m_speechText.clear();m_remainingSpeech.clear();m_liveResponse.clear();m_liveProvider.clear();m_streaming=true;m_receivedChunks=false;m_firstSpeechChunk=true;m_prefetchedSpeech.clear();
    if(!m_turnClock.isValid()||!spoken)m_turnClock.start();
    sendTurn();
}

void VoiceController::sendTurn()
{
    m_lastError.clear();
    transition(Thinking, m_allowCloud ? tr("Generating a reply. Cloud processing is allowed for this message.")
                                     : tr("Generating a local reply."));
    m_core.converse(m_turnId, m_turnText, m_turnLanguage, m_allowCloud, m_confirmation, m_confirmed, m_interruptedResponse);
}

void VoiceController::receiveTurn(const QVariantMap &turn)
{
    if ((m_state != Thinking && m_state != Speaking) || turn.value("id").toString() != m_turnId)
        return;
    qInfo().noquote() << "ASTRA_VOICE reply_complete session=" << m_wakeEvent
                      << "provider=" << turn.value("provider").toString() << "elapsed_ms=" << m_turnClock.elapsed();
    const auto action=turn.value("tool").toMap().value("terminal_action").toMap();
    if(action.value("state")=="pending") {
        m_action=action;m_actionStarted=false;
        const auto saved=QSettings().value(actionKey()).toString();
        if(!saved.isEmpty()) {finishAction(saved=="started"?"failed":saved);return;}
        if(QDateTime::currentMSecsSinceEpoch()/1000.0>action.value("expires").toDouble()){finishAction("expired");return;}
        m_actionDeadline.start(45000);
        const auto name = action.value("action").toString();
        if (name == "cinema_details" || name == "cinema_play") {
            m_actionStarted = true;
            QSettings settings;
            settings.setValue(actionKey(), "started");
            settings.sync();
            if (settings.status() != QSettings::NoError) { finishAction("failed"); return; }
            m_media.cancelVoiceResume();
            m_media.pause();
            emit cinemaRequested(action.value("arguments").toMap().value("item").toMap(),
                                 name == "cinema_play", m_turnId);
        } else if (name == "open_observatory") {
            m_actionStarted=true;
            QSettings settings;settings.setValue(actionKey(),"started");settings.sync();
            if(settings.status()!=QSettings::NoError){finishAction("failed");return;}
            emit observatoryRequested(action.value("arguments").toMap().value("category").toString(),m_turnId);
        } else {m_core.refreshMedia();processAction();}
        return;
    }
    m_action.clear();m_actionDeadline.stop();
    m_core.refreshTimers();
    const auto confirmation=turn.value("tool").toMap().value("confirmation").toMap();
    if(!confirmation.value("id").toString().isEmpty()){
        m_pendingConfirmation=confirmation.value("id").toString();m_confirmationClock.start();
    }
    m_streaming=false;m_liveResponse.clear();m_interruptedResponse.clear();
    m_turnId.clear();
    m_turnText.clear();
    if (m_spoken) {
        m_speechText = turn.value("response").toString();
        if(!m_receivedChunks)m_remainingSpeech=m_speechText;
        if(!confirmation.isEmpty())m_remainingSpeech+=tr(" Say ASTRA, confirm action, or ASTRA, cancel action.");
        if(m_playback.isOpen())prefetchSpeech();else if(!m_ttsPending)nextSpeech();
    } else {
        transition(Idle, tr("Response ready."));
    }
}

bool VoiceController::speakResponse(const QString &text, bool duckMedia)
{
    if (priorityBlocked() || recording() || busy() || m_requesting || m_core.aiBusy() || text.trimmed().isEmpty())
        return false;
    m_duckMedia = duckMedia;
    m_turnId.clear();
    m_turnText.clear();
    m_spoken=true;m_streaming=false;m_turnClock.start();
    m_speechText = text.left(6000);
    m_remainingSpeech = m_speechText;
    m_firstSpeechChunk=true;m_prefetchedSpeech.clear();
    nextSpeech();
    return true;
}

bool VoiceController::acceptCortexTurn(const QVariantMap &turn)
{
    const auto id=turn.value("id").toString();
    if(id.isEmpty() || !m_core.connected() || priorityBlocked() || busy() || recording() || m_requesting || m_core.aiBusy()
       || m_cortexActions.contains(id)
       || turn.value("tool").toMap().value("terminal_action").toMap().value("state")!="pending")return false;
    if(m_cortexActions.size()>=128)m_cortexActions.clear();
    m_cortexActions.insert(id);
    m_turnId=id;m_turnText=turn.value("heard").toString();m_spoken=false;m_streaming=false;m_turnClock.start();
    transition(Thinking,tr("Executing reviewed task action."));
    receiveTurn(turn);
    return true;
}

void VoiceController::cancelCortexAction()
{
    if(m_cortexActions.contains(m_turnId))cancel();
}

void VoiceController::nextSpeech()
{
    m_remainingSpeech = m_remainingSpeech.trimmed();
    if (m_remainingSpeech.isEmpty()) {
        if(m_streaming)return;
        m_speechText.clear();
        if(!priorityBlocked() && m_spoken && m_conversationTimeout>0 && m_handsFree.enabled()){
            m_followUpAttempts=0;m_followUpGuard.start(700);
        }
        transition(Idle, tr("Response complete."));
        emit responseSpeechFinished(true);
        return;
    }
    if(m_ttsPending)return;
    const auto chunk = takeSpeechChunk();
    if(chunk.isEmpty())return;
    transition(Thinking, tr("Preparing speech for ASTRA’s response."));
    m_ttsPending=true;
    m_synthesisText=chunk;
    m_core.synthesize(chunk, m_rate);
}

QString VoiceController::takeSpeechChunk()
{
    m_remainingSpeech = m_remainingSpeech.trimmed();
    if(m_remainingSpeech.isEmpty())return {};
    int count = std::min<int>(950, m_remainingSpeech.size());
    static const QRegularExpression sentence(R"rx([.!?]["’”)]*\s+|[.!?]$)rx");
    const auto boundary=sentence.match(m_remainingSpeech);
    bool complete=boundary.hasMatch() && boundary.capturedEnd()<=count;
    if(complete)count=boundary.capturedEnd();
    if(m_firstSpeechChunk){
        static const QRegularExpression clause(R"rx([,;:](?=\s|$)|\s[—–](?=\s|$))rx");
        auto matches=clause.globalMatch(m_remainingSpeech);
        while(matches.hasNext()){
            const auto part=matches.next();const auto prefix=m_remainingSpeech.left(part.capturedEnd());
            if(prefix.size()>=40 && prefix.split(' ',Qt::SkipEmptyParts).size()>=6 && part.capturedEnd()<=count){
                count=part.capturedEnd();complete=true;break;
            }
        }
    }
    if(!complete && m_streaming)return {};
    if(count<m_remainingSpeech.size() && !complete){
        const auto space=m_remainingSpeech.lastIndexOf(' ',count);
        if(space>100)count=int(space);
        if(m_remainingSpeech.at(count-1).isHighSurrogate())--count;
    }
    const auto chunk=m_remainingSpeech.left(count);
    m_remainingSpeech.remove(0,count);m_firstSpeechChunk=false;
    return chunk;
}

void VoiceController::prefetchSpeech()
{
    if(priorityBlocked() || m_state!=Speaking || m_ttsPending || !m_prefetchedSpeech.isEmpty())return;
    const auto chunk=takeSpeechChunk();
    if(chunk.isEmpty())return;
    m_ttsPending=true;
    m_synthesisText=chunk;
    m_core.synthesize(chunk,m_rate);
}

void VoiceController::retry()
{
    if (m_state == Review) {
        startFollowUp(false);
        return;
    }
    if (!retryAvailable() || m_core.aiBusy()) return;
    if (!m_turnId.isEmpty()) {
        m_streaming=true;m_receivedChunks=false;m_firstSpeechChunk=true;m_prefetchedSpeech.clear();m_liveResponse.clear();m_remainingSpeech.clear();
        sendTurn();
    }
    else if (!m_speechText.isEmpty())
        speakResponse(m_speechText);
    else if (handsFreeInteraction())
        startFollowUp(false);
}

void VoiceController::playback(const QByteArray &wav)
{
    m_ttsPending=false;
    if(m_state==Speaking && m_playback.isOpen()){m_prefetchedSpeech=wav;m_prefetchedText=m_synthesisText;return;}
    if (m_state != Thinking)
        return;
    const auto output = selectedOutput();
    if (output.isNull()) {
        fail(tr("No local audio output is available."));
        return;
    }
    m_playingOutputId = output.id();
    m_audioOutput.setDevice(output);
    m_playback.setData(wav);
    if (!m_playback.open(QIODevice::ReadOnly)) {
        fail(tr("Could not open synthesized audio."));
        return;
    }
    m_playbackDeadline.start(12000);
    m_player.setSourceDevice(&m_playback, QUrl(QStringLiteral("memory.wav")));
    if (m_duckMedia) m_media.setSpeechDucking(true);
    m_media.suspendForVoice();
    if(!m_media.acquireVoiceFocus()){fail(tr("Android audio focus is unavailable."));return;}
    m_handsFree.setPlaybackText(m_synthesisText);
    m_player.play();
}

void VoiceController::stopPlayback()
{
    m_prefetchedSpeech.clear();m_prefetchedText.clear();m_synthesisText.clear();
    m_handsFree.setPlaybackText({});
    m_playbackDeadline.stop();
    m_player.stop();
    m_player.setSource({});
    m_playback.close();
    m_playback.setData(QByteArray{});
}

void VoiceController::cancel()
{
    emit responseSpeechFinished(false);
    m_followUpGuard.stop();
    m_startAfterPermission = false;m_ttsPending=false;
    m_handsFree.cancelCapture();m_wakeCapture=false;m_pendingWakeAudio.clear();m_streaming=false;m_liveResponse.clear();
    m_core.cancelSpeech();
    stopPlayback();
    if (!recording() && !busy() && m_state != Error) {m_turnId.clear();m_remainingSpeech.clear();return;}
    const bool wasRecording = recording();
    m_action.clear(); m_actionDeadline.stop();
    m_turnId.clear();
    m_turnText.clear();
    m_recognizedCommand.clear();
    m_speechText.clear();
    m_remainingSpeech.clear();
    m_meter.stop();
    m_capture.discard();
    m_core.cancelSpeech();
    stopPlayback();
    m_lastError.clear();
    transition(Cancelled, tr("Voice interaction cancelled."));
    transition(Idle, wasRecording ? tr("Recording canceled. Audio discarded.") : tr("Ready for push to talk."));
    resetMeter();
}

void VoiceController::fail(const QString &message)
{
    emit responseSpeechFinished(false);
    m_ttsPending=false;m_handsFree.cancelCapture();m_wakeCapture=false;m_streaming=false;m_pendingWakeAudio.clear();
    m_meter.stop();
    m_capture.discard();
    m_core.cancelSpeech();
    m_action.clear(); m_actionDeadline.stop();
    m_lastError = message;
    qInfo().noquote() << "ASTRA_VOICE recoverable_error session=" << m_wakeEvent << "stage=" << stateLabel();
    stopPlayback();
    transition(Error, message);
    resetMeter();
}

QAudioDevice VoiceController::selectedOutput() const
{
    const int index = outputIndex();
    return index ? m_outputs.at(index - 1) : QMediaDevices::defaultAudioOutput();
}

QStringList VoiceController::outputOptions() const
{
    QStringList options{tr("System default")};
    for (const auto &device : m_outputs)
        options.append(device.description());
    return options;
}

int VoiceController::outputIndex() const
{
    for (qsizetype i = 0; i < m_outputs.size(); ++i)
        if (m_outputs.at(i).id() == m_outputId)
            return int(i + 1);
    return 0;
}

void VoiceController::selectOutput(int index)
{
    if (busy() || recording() || index < 0 || index > m_outputs.size())
        return;
    m_outputId = index ? m_outputs.at(index - 1).id() : QByteArray{};
    QSettings().setValue("voice/outputDevice", m_outputId);
    emit devicesChanged();
}

void VoiceController::setSpeechVolume(int volume)
{
    volume = std::clamp(volume, 0, 100);
    if (m_volume == volume)
        return;
    m_volume = volume;
    m_audioOutput.setVolume(m_volume / 100.0);
    QSettings().setValue("voice/speechVolume", m_volume);
    emit preferencesChanged();
}

void VoiceController::setSpeechRate(qreal rate)
{
    if (!std::isfinite(rate))
        return;
    rate = std::clamp(rate, 0.65, 1.5);
    if (qFuzzyCompare(m_rate, rate))
        return;
    m_rate = rate;
    QSettings().setValue("voice/speechRate", m_rate);
    emit preferencesChanged();
}

void VoiceController::resetMeter()
{
    m_level = 0;
    m_durationUs = 0;
    emit meterChanged();
}

QString VoiceController::elapsed() const
{
    const auto seconds = m_durationUs / 1000000;
    return QStringLiteral("%1:%2").arg(seconds / 60, 2, 10, QLatin1Char('0'))
                                  .arg(seconds % 60, 2, 10, QLatin1Char('0'));
}

QAudioDevice VoiceController::selected() const
{
    const int index = inputIndex();
    return index ? m_inputs.at(index - 1) : QMediaDevices::defaultAudioInput();
}

QString VoiceController::selectedDevice() const
{
    const auto device = selected();
    return device.isNull() ? tr("Unavailable") : device.description();
}

QStringList VoiceController::inputOptions() const
{
    QStringList options{tr("System default")};
    for (const auto &device : m_inputs)
        options.append(device.description());
    return options;
}

int VoiceController::inputIndex() const
{
    for (qsizetype i = 0; i < m_inputs.size(); ++i) {
        if (m_inputs.at(i).id() == m_selectedId)
            return int(i + 1);
    }
    return 0;
}

void VoiceController::selectInput(int index)
{
    if (recording() || m_requesting || index < 0 || index > m_inputs.size())
        return;
    m_selectedId = index ? m_inputs.at(index - 1).id() : QByteArray{};
    emit devicesChanged();
}

QString VoiceController::audioFormat() const
{
    const auto format = MicrophoneCapture::formatFor(selected());
    if (!format.isValid())
        return tr("Unavailable");
    const auto sample = format.sampleFormat() == QAudioFormat::Float
        ? tr("float PCM") : tr("integer PCM");
    return tr("%1 Hz · %2 ch · %3-bit %4")
        .arg(format.sampleRate()).arg(format.channelCount())
        .arg(format.bytesPerSample() * 8).arg(sample);
}

bool VoiceController::cloudPermitted() const
{
    const auto prefs=m_core.ai().value("preferences").toMap();
    return prefs.value("cloud_allowed").toBool() && prefs.value("mode")!="LOCAL_ONLY";
}
void VoiceController::confirmAction(const QString &id,bool accepted)
{
    if(busy() || recording() || m_core.aiBusy())return;
    m_turnId=QUuid::createUuid().toString(QUuid::WithoutBraces);
    m_turnText=accepted?tr("Confirm action"):tr("Cancel action");
    m_pendingConfirmation.clear();
    m_confirmation=id;m_confirmed=accepted;m_allowCloud=false;m_spoken=false;
    sendTurn();
}
QString VoiceController::actionKey() const
{
    return "assistant/actions/"+QString::fromLatin1(QCryptographicHash::hash(m_core.address().toUtf8(),QCryptographicHash::Sha256).toHex())+"/"+m_turnId;
}
void VoiceController::finishAction(const QString &outcome)
{
    if(m_action.isEmpty())return;
    m_actionDeadline.stop();
    QSettings settings;settings.setValue(actionKey(),outcome);settings.sync();
    m_action.clear();
    m_core.acknowledgeAction(m_turnId,outcome);
}
void VoiceController::completeNavigation(const QString &id,bool success)
{
    if(id==m_turnId && m_action.value("action")=="open_observatory")finishAction(success?"opened":"failed");
}
void VoiceController::completeCinemaAction(const QString &id, const QString &outcome)
{
    const auto action = m_action.value("action").toString();
    if (id == m_turnId && (action == "cinema_play" || action == "cinema_details"))
        finishAction(outcome);
}

void VoiceController::processAction()
{
    if(m_action.isEmpty() || m_state!=Thinking)return;
    const auto action=m_action.value("action").toString();
    if(action=="open_observatory" || action=="cinema_play" || action=="cinema_details")return;
    if(!m_actionStarted) {
        if(action=="media_play" && m_core.mediaBusy())return;
        QVariantMap source;
        if(action=="media_play") {
            for(const auto &item:m_core.mediaCatalog().value("sources").toList())
                if(item.toMap().value("id")==m_action.value("arguments").toMap().value("source")){source=item.toMap();break;}
            if(source.isEmpty()){finishAction("failed");return;}
        }
        m_actionStarted=true;
        QSettings settings;settings.setValue(actionKey(),"started");settings.sync();
        if(settings.status()!=QSettings::NoError){finishAction("failed");return;}
        m_media.cancelVoiceResume();
        if(action=="media_play")m_media.play(source);
        else if(action=="media_pause")m_media.pause();
        else if(action=="media_resume")m_media.resume();
        else if(action=="media_stop")m_media.stop();
        else if(action=="media_next")m_media.next();
        else {finishAction("failed");return;}
    }
    if(m_action.isEmpty())return;
    const auto state=m_media.state();
    if(state=="Error")finishAction("failed");
    else if((action=="media_play" || action=="media_resume" || action=="media_next") && state=="Playing")finishAction("playing");
    else if(action=="media_pause" && state=="Paused")finishAction("paused");
    else if(action=="media_stop" && (state=="Stopped" || state=="Idle"))finishAction("stopped");
}

QVariantList VoiceController::history() const
{
    auto result=m_core.ai().value("history").toList();
    if(!m_liveResponse.isEmpty()&&!m_turnId.isEmpty()&&(result.isEmpty()||result.last().toMap().value("id")!=m_turnId))
        result.append(QVariantMap{{"id",m_turnId},{"heard",m_turnText},{"response",m_liveResponse},{"provider",m_liveProvider},{"pending",m_streaming}});
    return result;
}

void VoiceController::setConversationTimeout(int seconds){
    m_conversationTimeout=std::clamp(seconds,0,60);
    QSettings().setValue("voice/conversationTimeout",m_conversationTimeout);
    if(!m_conversationTimeout){m_followUpGuard.stop();if(m_state==FollowUp)cancel();else if(m_state==Idle&&!priorityBlocked()){m_handsFree.setSuspended(false);m_media.resumeAfterVoice();}}
    emit preferencesChanged();
}
void VoiceController::setBargeInEnabled(bool enabled){
    m_bargeInEnabled=enabled;QSettings().setValue("voice/bargeInEnabled",enabled);
    m_handsFree.setBargeIn(enabled&&m_spoken&&(m_state==Speaking||m_state==Thinking));
    emit preferencesChanged();
}

void VoiceController::setMonitoringPriority(bool active){
    if(m_monitoringPriority==active)return;
    m_monitoringPriority=active;
    if(active)cancel();
    m_handsFree.setSuspended(priorityBlocked());
    if(!priorityBlocked())m_media.resumeAfterVoice();
    emit statusChanged();
}

void VoiceController::continueConversation(){
    if(priorityBlocked())return;
    cancel();m_spoken=true;m_followUpAttempts=0;m_followUpGuard.start(700);
}
void VoiceController::pauseForHandoff(){cancel();m_media.cancelVoiceResume();m_media.pause();}
