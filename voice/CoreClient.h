#pragma once

#include "MicrophoneCapture.h"
#include "SentinelHealth.h"
#include <QElapsedTimer>
#include <QJsonObject>
#include <QCache>
#include <QSet>
#include <QThreadPool>
#include <QNetworkAccessManager>
#include <QNetworkReply>
#include <QPointer>
#include <QSettings>
#include <QStringList>
#include <QVariantMap>
#include <QTimer>
#include <QtQml/qqmlregistration.h>

#include <functional>

class CoreClient : public QObject
{
    Q_OBJECT
    QML_ANONYMOUS
    Q_PROPERTY(QVariantMap cortexState READ cortexState NOTIFY cortexChanged)
    Q_PROPERTY(bool cortexBusy READ cortexBusy NOTIFY cortexChanged)
    Q_PROPERTY(QVariantMap clockState READ clockState NOTIFY clockChanged)
    Q_PROPERTY(bool clockBusy READ clockBusy NOTIFY clockChanged)
    Q_PROPERTY(QString clockStatus READ clockStatus NOTIFY clockChanged)
    Q_PROPERTY(bool kidsMode READ kidsMode NOTIFY juniorChanged)
    Q_PROPERTY(QVariantMap juniorState READ juniorState NOTIFY juniorChanged)
    Q_PROPERTY(QVariantMap juniorChallenges READ juniorChallenges NOTIFY juniorChallengesChanged)
    Q_PROPERTY(bool juniorBusy READ juniorBusy NOTIFY juniorChanged)
    Q_PROPERTY(bool parentVoiceRecording READ parentVoiceRecording NOTIFY parentVoiceRecordingChanged)

    Q_PROPERTY(bool adultBrowserEnabled READ adultBrowserEnabled NOTIFY adultBrowserChanged)
    Q_PROPERTY(QVariantList adultSites READ adultSites NOTIFY adultBrowserChanged)
    Q_PROPERTY(QVariantMap mediaCatalog READ mediaCatalog NOTIFY mediaChanged)
    Q_PROPERTY(QString mediaStatus READ mediaStatus NOTIFY mediaChanged)
    Q_PROPERTY(bool mediaBusy READ mediaBusy NOTIFY mediaChanged)
    Q_PROPERTY(QVariantMap continueWatching READ continueWatching NOTIFY continueWatchingChanged)
    Q_PROPERTY(QString monitoredCamera READ monitoredCamera WRITE setMonitoredCamera NOTIFY cameraMonitoringChanged)
    Q_PROPERTY(QString cameraMonitoringStatus READ cameraMonitoringStatus NOTIFY cameraMonitoringStatusChanged)
    Q_PROPERTY(bool cameraMonitoringWarning READ cameraMonitoringWarning NOTIFY cameraMonitoringStatusChanged)
    Q_PROPERTY(bool cameraWarningMuted MEMBER m_cameraWarningMuted)
    Q_PROPERTY(bool cameraMonitoring READ cameraMonitoring WRITE setCameraMonitoring NOTIFY cameraMonitoringChanged)
    Q_PROPERTY(QString featuredMode READ featuredMode WRITE setFeaturedMode NOTIFY camerasChanged)
    Q_PROPERTY(QVariantMap cameras READ cameras NOTIFY camerasChanged)
    Q_PROPERTY(QString homeCamera READ homeCamera WRITE setHomeCamera NOTIFY camerasChanged)
    Q_PROPERTY(QVariantMap observatory READ observatory NOTIFY observatoryChanged)
    Q_PROPERTY(QString observatoryStatus READ observatoryStatus NOTIFY observatoryChanged)
    Q_PROPERTY(bool observatoryBusy READ observatoryBusy NOTIFY observatoryChanged)
    Q_PROPERTY(QVariantList observationFavorites READ observationFavorites NOTIFY observatoryChanged)
    Q_PROPERTY(QVariantMap home READ home NOTIFY homeChanged)
    Q_PROPERTY(QString homeFeedback READ homeFeedback NOTIFY homeChanged)
    Q_PROPERTY(bool homeBusy READ homeBusy NOTIFY homeChanged)
    Q_PROPERTY(QVariantMap ai READ ai NOTIFY aiChanged)
    Q_PROPERTY(QVariantMap memory READ memory NOTIFY memoryChanged)
    Q_PROPERTY(QVariantList timers READ timers NOTIFY timersChanged)
    Q_PROPERTY(QString aiStatus READ aiStatus NOTIFY aiChanged)
    Q_PROPERTY(bool aiBusy READ aiBusy NOTIFY aiChanged)
    Q_PROPERTY(bool savedAuthentication READ savedAuthentication NOTIFY configurationChanged)
    Q_PROPERTY(QString authenticationStatus READ authenticationStatus NOTIFY configurationChanged)
    Q_PROPERTY(QString address READ address NOTIFY configurationChanged)
    Q_PROPERTY(QString terminalId READ terminalId CONSTANT)
    Q_PROPERTY(QString terminalName READ terminalName NOTIFY configurationChanged)
    Q_PROPERTY(QString profile READ profile NOTIFY configurationChanged)
    Q_PROPERTY(QString connectionStatus READ connectionStatus NOTIFY connectionChanged)
    Q_PROPERTY(bool connected READ connected NOTIFY connectionChanged)
    Q_PROPERTY(bool fastEnglish READ fastEnglish WRITE setFastEnglish NOTIFY voicesChanged)
    Q_PROPERTY(QString visualContext MEMBER m_visualContext)
    Q_PROPERTY(QStringList voices READ voices NOTIFY voicesChanged)
    Q_PROPERTY(QString selectedVoice READ selectedVoice NOTIFY voicesChanged)

public:
    bool adultBrowserEnabled() const { return m_adultEnabled; }
    QVariantList adultSites() const { return m_adultSites; }
    Q_INVOKABLE void openAdultSite(const QString &id, bool external = false);
    Q_INVOKABLE void openYouTube(const QString &target = QString(), bool external = false);
    QString monitoredCamera() const;
    void setMonitoredCamera(const QString &entity);
    bool cameraMonitoring() const;
    QString cameraMonitoringStatus() const;
    bool cameraMonitoringWarning() const;
    void setCameraMonitoring(bool enabled);
    explicit CoreClient(QObject *parent = nullptr);
    bool fastEnglish() const { return QSettings().value("voice/fastEnglish",true).toBool(); }
    void setFastEnglish(bool value) { QSettings().setValue("voice/fastEnglish",value);emit voicesChanged(); }

    QVariantMap mediaCatalog() const { return m_mediaCatalog; }
    QString mediaStatus() const { return m_mediaStatus; }
    bool mediaBusy() const { return !m_mediaRequest.isNull(); }
    Q_INVOKABLE void refreshMedia();
    void prepareMediaAudio(const QString &source, bool force = false);
    QVariantMap continueWatching() const { return m_continue; }
    QString featuredMode() const;
    void setFeaturedMode(const QString &mode);
    Q_INVOKABLE void refreshContinueWatching();
    Q_INVOKABLE void reportCinemaProgress(const QUrl &source, int position, int duration, const QString &state);
    QVariantMap cameras() const { return m_cameras; }
    QString homeCamera() const;
    void setHomeCamera(const QString &entity);
    Q_INVOKABLE void refreshCameras();
    Q_INVOKABLE void fetchCameraSnapshot(const QString &entity);
    Q_INVOKABLE quint64 prepareCamera(const QString &entity);
    Q_INVOKABLE void fetchDownloads();
    Q_INVOKABLE void controlTorrent(const QString &hash, const QString &action);
    Q_INVOKABLE void fetchDownloadOptions(const QString &service);
    Q_INVOKABLE void lookupDownloadMedia(const QString &service, const QString &query);
    Q_INVOKABLE void addDownloadMedia(const QString &service, const QVariantMap &payload);
    Q_INVOKABLE QString clearLocalCaches();
    Q_INVOKABLE void fetchMusicStatus();
    Q_INVOKABLE void syncMusic();
    Q_INVOKABLE void searchMusic(const QString &query);
    Q_INVOKABLE void fetchMusicPlaylist(const QString &uri, const QString &mediaType = QStringLiteral("playlist"));
    Q_INVOKABLE void playMusic(const QString &uri, const QString &title, const QString &artist, const QString &playerId = QStringLiteral("tablet"), bool shuffle = false, int startIndex = 0);
    Q_INVOKABLE void prepareMusicStream(const QString &uri, const QString &title = QString(), const QString &artist = QString());
    Q_INVOKABLE void controlMusicPlayer(const QString &playerId, const QString &command, int volumeLevel = -1);
    Q_INVOKABLE void fetchLovelineStatus();
    Q_INVOKABLE void playLoveline(double offsetSeconds = 0.0);
    Q_INVOKABLE QString musicArtwork(const QString &key, bool force = false);
    Q_INVOKABLE void fetchYouTubeFeed(const QString &kind = QStringLiteral("trending"));
    Q_INVOKABLE void searchYouTube(const QString &query);
    Q_INVOKABLE void playYouTube(const QString &videoId, const QString &title = QString(), const QString &channel = QString());
    Q_INVOKABLE QString youtubeArtwork(const QString &key);
    Q_INVOKABLE void fetchCinema(const QString &path);
    Q_INVOKABLE void searchCinema(const QString &title, int offset, const QString &requestKey);
    Q_INVOKABLE void prepareCinemaPlayback(const QString &identifier);
    Q_INVOKABLE void fetchCinemaArtwork(const QString &path);
    QVariantMap observatory() const { return m_observatory; }
    QString observatoryStatus() const { return m_observatoryStatus; }
    bool observatoryBusy() const { return !m_observatoryRequest.isNull(); }
    QVariantList observationFavorites() const { return m_observationFavorites; }
    Q_INVOKABLE void watchObservatory(bool active);
    Q_INVOKABLE void refreshObservatory();
    Q_INVOKABLE QString observationImage(const QString &key, bool force = false);
    Q_INVOKABLE void favoriteObservation(const QVariantMap &item);
    QVariantMap home() const { return m_home; }
    QString homeFeedback() const { return m_homeFeedback; }
    bool homeBusy() const { return !m_homeAction.isNull(); }
    QVariantMap ai() const { return m_ai; }
    QVariantMap memory() const { return m_memory; }
    QVariantList timers() const { return m_timers; }
    Q_INVOKABLE void searchMemory(const QString &query = {});
    Q_INVOKABLE void manageMemory(const QString &action, const QString &id, const QString &name = {});
    Q_INVOKABLE void refreshTimers(const QString &acknowledge = {});
    QVariantMap clockState() const { return m_clockState; }
    bool clockBusy() const { return m_clockBusy; }
    QString clockStatus() const { return m_clockStatus; }
    Q_INVOKABLE void refreshClock();
    Q_INVOKABLE void clockCommand(const QString &action, const QVariantMap &fields = {});
    Q_INVOKABLE void syncClockAlerts(bool priority, bool enabled);
    Q_INVOKABLE QString clockBackgroundStatus() const;
    Q_INVOKABLE void requestClockPermission();
    Q_INVOKABLE qint64 monotonicMilliseconds() const;
    void acknowledgeAction(const QString &id, const QString &outcome);
    QString aiStatus() const { return m_aiStatus; }
    bool aiBusy() const { return !m_aiRequest.isNull(); }
    bool savedAuthentication() const { return m_savedAuthentication; }
    QString authenticationStatus() const { return m_authenticationStatus; }
    QString address() const { return m_base.toString(); }
    QString terminalId() const { return m_id; }
    QString terminalName() const { return m_name; }
    QString profile() const { return m_profile; }
    QString connectionStatus() const { return m_status; }
    bool connected() const { return m_connected; }
    QStringList voices() const { return m_voices; }
    QString selectedVoice() const { return m_voice; }

    Q_INVOKABLE QString configure(const QString &address, const QString &name, const QString &profile,
                                  const QString &token);
    Q_INVOKABLE QString forgetCredentials();
    Q_INVOKABLE void chooseVoice(const QString &voice);
    Q_INVOKABLE void setAudioEndpointRoom(const QString &room, bool available = false, bool aec = false);
    Q_INVOKABLE void reconnect();
    Q_INVOKABLE void watchHome(bool active);
    Q_INVOKABLE void refreshHome();
    Q_INVOKABLE void changeLights(const QVariantMap &target, const QVariantMap &change);
    Q_INVOKABLE void saveAiPreferences(const QVariantMap &settings);
    Q_INVOKABLE void aiOperation(const QString &action);
    void converse(const QString &id, const QString &text, const QString &language, bool allowCloud, const QString &confirmation = {}, bool confirmed = false, const QString &interruptedResponse = {});
    void claimWake(const QString &event, float levelDb, int priority);
    void releaseWake();
    void setWakeClaim(const QString &claim) { m_wakeClaim = claim; }
    void transcribe(const QByteArray &wav);
    void synthesize(const QString &text, qreal rate);
    void cancelSpeech();
    Q_INVOKABLE void pollRemoteCommands();
    QVariantMap cortexState() const { return m_cortexState; }
    bool cortexBusy() const { return m_cortexBusy; }
    Q_INVOKABLE void cortexRequest(const QString &action, const QString &id = {}, const QString &text = {});
    Q_INVOKABLE void fetchRemoteSettings();
    Q_INVOKABLE void ackRemoteCommand(const QString &commandId, const QString &status, const QString &message, const QVariantMap &appliedState = {});
    Q_INVOKABLE void reportTerminalState(const QVariantMap &state, int appliedRevision = 0);
    Q_INVOKABLE int currentAudioVolume() const;
    Q_INVOKABLE int setAudioVolume(int percent);
    Q_INVOKABLE bool setAudioMuted(bool muted);
    Q_INVOKABLE QVariantMap deviceDiagnostics() const;
    Q_INVOKABLE bool restartApplication();
    bool kidsMode() const;
    QVariantMap juniorState() const { return m_juniorState; }
    QVariantMap juniorChallenges() const { return m_juniorChallenges; }
    bool juniorBusy() const { return m_juniorBusy; }
    Q_INVOKABLE void reportForge(const QVariantMap &fields);
    Q_INVOKABLE void refreshJuniorState(bool force = false);
    Q_INVOKABLE void refreshJuniorChallenges(bool markDadAnnounced = false);
    Q_INVOKABLE void juniorChallengeAction(const QString &action, const QVariantMap &fields = {});
    Q_INVOKABLE void applyJuniorPayload(const QVariantMap &payload);
    Q_INVOKABLE void toggleJuniorRoutine(const QString &rid);
    Q_INVOKABLE void toggleJuniorFavorite(const QString &id, const QString &title, const QString &kind, const QString &coverUrl = QString());
    Q_INVOKABLE void saveJuniorArtwork(const QString &title, const QString &pngBase64);
    Q_INVOKABLE void saveJuniorArtworkFile(const QString &title, const QString &pngFilePath);
    Q_INVOKABLE QString kidsTempArtPath(const QString &prefix) const;
    Q_INVOKABLE QString kidsFloodFillFile(const QString &pngFilePath, double normX, double normY, const QString &hexColor) const;
    Q_INVOKABLE void transformJuniorArtwork(const QString &title, const QString &style, const QString &pngBase64);
    Q_INVOKABLE void deleteJuniorArtwork(const QString &artId);
    Q_INVOKABLE void verifyJuniorPin(const QString &pin);
    Q_INVOKABLE void exploreKids(const QVariantMap &patch);
    Q_INVOKABLE void checkJuniorVoiceCommand(const QString &text);
    Q_INVOKABLE QString juniorFullUrl(const QString &path) const;
    Q_INVOKABLE void speakKids(const QString &text);
    Q_INVOKABLE void stopKidsSpeech();
    Q_INVOKABLE void loadKidsPlexEpisodes(const QString &showId);
    Q_INVOKABLE void startKidsPlexPlay(const QString &mediaId, const QString &title);
    bool parentVoiceRecording() const { return m_parentVoiceRecording; }
    Q_INVOKABLE QString startParentVoiceRecord();
    Q_INVOKABLE void stopAndSendParentVoiceReply(const QString &text = QString());
    Q_INVOKABLE void cancelParentVoiceRecord();
    Q_INVOKABLE void sendParentTextReply(const QString &text);
    Q_INVOKABLE void ackKidsMessages();
    Q_INVOKABLE void ackKidsDadMessages(const QString &msgId = QString());
    Q_INVOKABLE void checkKidsPendingDadMessages();
    Q_INVOKABLE void playJuniorAudioUrl(const QString &path);
    Q_INVOKABLE void sendKidsMessageToDad(const QString &text);

signals:
    void clockChanged();
    void cortexChanged();
    void remoteCommandReceived(const QString &id, const QString &command, const QVariantMap &args);
    void remoteSettingsReceived(const QVariantMap &settings, int revision);
    void mediaChanged();
    void mediaAudioReady(const QString &source, const QString &localUrl, const QString &error);
    void camerasChanged();
    void adultBrowserChanged();
    void adultBrowserError(const QString &message);
    void cameraMonitoringChanged();
    void cameraMonitoringStatusChanged();
    void cameraSoundDetected(const QString &entity);
    void continueWatchingChanged();
    void cinemaResumeRequested(const QVariantMap &item);
    void cameraRequested(const QString &entity, const QString &name);
    void cameraReady(quint64 requestId, const QString &entity, const QUrl &url);
    void cameraSnapshotReady(const QString &entity, const QString &url);
    void downloadsReady(const QVariantMap &data);
    void downloadOptionsReady(const QString &service, const QVariantMap &options);
    void downloadLookupReady(const QString &service, const QVariantMap &data);
    void downloadActionReady(bool ok, const QString &message);
    void musicStatusReady(const QVariantMap &data);
    void musicSyncReady(bool ok, const QString &message);
    void musicSearchReady(const QVariantMap &data);
    void musicPlaylistReady(const QVariantMap &data);
    void musicPlayReady(const QVariantMap &data);
    void musicStreamReady(const QString &uri, const QString &streamUrl, const QString &error);
    void musicControlReady(bool ok, const QString &message);
    void lovelineStatusReady(const QVariantMap &data);
    void lovelinePlayReady(const QVariantMap &data);
    void musicArtworkReady(const QString &key, const QString &localUrl);
    void youtubeFeedReady(const QVariantMap &data);
    void youtubeSearchReady(const QVariantMap &data);
    void youtubePlayReady(const QVariantMap &data);
    void youtubeArtworkReady(const QString &key, const QString &localUrl);
    void cinemaPlaybackReady(const QString &identifier, const QUrl &url);
    void cinemaPageReady(const QString &path, const QVariantMap &data);
    void cinemaArtworkReady(const QString &path, const QString &url);
    void observatoryChanged();
    void observationImageReady(const QString &key, const QString &localUrl, const QString &error);
    void homeChanged();
    void aiChanged();
    void memoryChanged();
    void timersChanged();
    void conversationReady(const QVariantMap &turn);
    void conversationChunk(const QString &id,const QString &text,const QString &provider);
    void wakeDecision(const QString &event,bool accepted,const QString &claim,const QString &message);
    void configurationChanged();
    void connectionChanged();
    void voicesChanged();
    void transcriptionReady(const QString &text, const QString &language);
    void speechReady(const QByteArray &wav);
    void speechFailed(const QString &message);
    void juniorChanged();
    void juniorChallengesChanged();
    void juniorChallengeResult(const QVariantMap &result);
    void exploreReady(const QVariantMap &data);
    void exploreRequested(const QString &id);
    void juniorChallengeVoiceOpen(const QString &tab, const QString &challengeId);
    void juniorPinResult(bool ok);
    void juniorStoryPlayRequested(const QVariantMap &story);
    void juniorVoiceHandled(const QString &message);
    void juniorArtworkSaved(bool ok, const QString &message);
    void juniorMagicArtReady(bool ok, const QString &magicUrl, const QString &originalUrl, const QString &message);
    void kidsPlexEpisodesLoaded(const QString &showId, const QVariantList &episodes, const QString &error);
    void kidsPlexPlayReady(const QString &streamUrl, const QString &title, const QString &error);
    void parentVoiceRecordingChanged();
    void kidsReplySent(bool ok, const QString &message);
    void kidsPendingDadMessage(const QVariantMap &message);

private:
    QVariantMap m_clockState;
    bool m_clockBusy = false;
    QList<QJsonObject> m_clockQueue;
    QString m_clockStatus;
    qreal m_clockOffset = 0;
    void clockRequest(const QJsonObject &data);
    QVariantMap m_cortexState;
    bool m_cortexBusy = false;
    quint64 m_cortexEpoch = 0;
    QPointer<QNetworkReply> m_cortexRequest;
    friend class RelayClient;
    void refreshAdultBrowser();
    void resetAdultBrowser();
    bool m_adultEnabled = false;
    QVariantList m_adultSites;
    QPointer<QNetworkReply> m_adultRefresh, m_adultLaunch;
    quint64 m_cameraPlaybackRequest = 0;
    void updateCameraMonitoringHealth();
    void captureCameraHealth();
    void resetCameraDelivery();
    QElapsedTimer m_cameraHealthClock;
    QTimer m_cameraHealthTimer;
    SentinelHealth m_cameraHealth;
    SentinelHealth::State m_cameraHealthState = SentinelHealth::State::Disarmed;
    SentinelHealth::Source m_cameraSound = SentinelHealth::Source::Unknown;
    qint64 m_cameraSoundAt = -1;
    bool m_cameraVideoFailed = false;
    qint64 m_cameraHealthRequestedAt = -1, m_cameraListenerAt = -1;
    bool m_cameraWarningMuted = false;
    void restartCameraListener();
    void listenForCameraSound();
    QTimer m_cameraListenerRetry;
    QPointer<QNetworkReply> m_cameraListener;
    int m_cameraListenerDelay = 1000;
    bool m_cameraListenerReady = false;
    QString m_cameraArm, m_cameraCoreSession;
    qint64 m_cameraCursor = 0;
    using Completion = std::function<void(const QByteArray &, const QString &)>;
    QNetworkReply *send(const QString &path, const QByteArray &payload, const QByteArray &type,
                        int timeoutMs, qsizetype limit, Completion completion);
    QString observatoryCache() const;
    void loadObservatoryCache();
    void stopObservatory();
    void restoreCredentials(const QUrl &address);
    void refreshVoices();
    void aiRequest(const QString &path, const QJsonObject &data = {});
    void connection(bool connected, const QString &text);
    void connectionFailed(const QString &message);
    void invalidateInterruptedRequests();
    void stop(QPointer<QNetworkReply> &reply);

    QVariantMap m_mediaCatalog;
    QString m_mediaStatus;
    QPointer<QNetworkReply> m_mediaRequest;
    QPointer<QNetworkReply> m_mediaAudio;
    QVariantMap m_cameras, m_continue;
    QPointer<QNetworkReply> m_continueRequest;
    QPointer<QNetworkReply> m_cameraInventory;
    QCache<QString, QString> m_cinemaArtworkPaths{192};
    QSet<QString> m_cinemaArtworkPending;
    QThreadPool m_cinemaArtworkWorker;
    void fetchPrivateImage(const QString &path, std::function<void(const QString &)> ready);
    QVariantMap m_observatory;
    QString m_observatoryStatus;
    QVariantList m_observationFavorites;
    QPointer<QNetworkReply> m_observatoryRequest;
    QHash<QString, QPointer<QNetworkReply>> m_observationImages;
    QHash<QString, QPointer<QNetworkReply>> m_musicArtRequests;
    QStringList m_musicArtQueue;
    void startNextMusicArt();
    QTimer m_observatoryPoll;
    bool m_observatoryVisible = false;
    QSettings m_settings;
    QNetworkAccessManager m_network;
    QTimer m_retry;
    int m_retryDelay = 1000;
    quint64 m_connectionEpoch = 0;
    QTimer m_homePoll;
    QVariantMap m_home;
    QString m_homeFeedback;
    QString m_pendingHomeConfirmation;
    bool m_homeVisible = false;
    QPointer<QNetworkReply> m_homeRead;
    QPointer<QNetworkReply> m_homeAction;
    QUrl m_base;
    QString m_id;
    QString m_name;
    QString m_audioEndpointRoom;
    QJsonObject m_roomMicrophone;
    QString m_profile;
    QByteArray m_token;
    bool m_savedAuthentication = false;
    bool m_credentialsBlocked = false;
    QString m_authenticationStatus;
    QByteArray m_proof;
    QVariantMap m_ai;
    QString m_aiStatus;
    bool m_connected = false;
    QString m_status;
    QStringList m_voices;
    QString m_voice;
    QPointer<QNetworkReply> m_registration;
    QPointer<QNetworkReply> m_voiceRequest;
    QString m_visualContext;
    quint64 m_speechGeneration = 0;
    QPointer<QNetworkReply> m_speech, m_turnStream, m_wakeRequest;
    QString m_wakeClaim;
    QPointer<QNetworkReply> m_aiRequest;
    QPointer<QNetworkReply> m_memoryRequest, m_timerRequest;
    QVariantMap m_memory;
    QVariantList m_timers;
    QStringList m_timerAckQueue;
    void startRemoteCommandPolling();
    void stopRemoteCommandPolling();
    QTimer m_remoteCommandPoll;
    QPointer<QNetworkReply> m_remoteCommandRequest;
    QPointer<QNetworkReply> m_remoteSettingsRequest;
    QSet<QString> m_executedCommandIds;
    QStringList m_executedCommandOrder;
    int m_lastAppliedSettingsRev = 0;
    QVariantMap m_juniorState;
    QVariantMap m_juniorChallenges;
    bool m_juniorBusy = false;
    quint64 m_kidsSpeechSeq = 0;
    QPointer<QNetworkReply> m_kidsTtsReply;
    bool m_parentVoiceRecording = false;
    MicrophoneCapture m_parentMic;
};
