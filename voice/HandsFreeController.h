#pragma once
#include <QObject>
#include <QThread>
#include <QElapsedTimer>
#include <QByteArray>
#include <QtQml/qqmlregistration.h>
#include <atomic>
class WakeWorker;
class HandsFreeController:public QObject{
 Q_OBJECT
 QML_ANONYMOUS
 Q_PROPERTY(bool enabled READ enabled WRITE setEnabled NOTIFY changed)
 Q_PROPERTY(bool active READ active NOTIFY changed)
 Q_PROPERTY(bool capturing READ capturing NOTIFY changed)
 Q_PROPERTY(int sensitivity READ sensitivity WRITE setSensitivity NOTIFY changed)
 Q_PROPERTY(int priority READ priority WRITE setPriority NOTIFY changed)
 Q_PROPERTY(int microphoneMode READ microphoneMode WRITE setMicrophoneMode NOTIFY changed)
 Q_PROPERTY(QString status READ status NOTIFY changed)
 Q_PROPERTY(bool echoCancellation READ echoCancellation NOTIFY changed)
public:
 explicit HandsFreeController(QObject *parent=nullptr);~HandsFreeController();
 bool enabled()const{return m_enabled;}bool active()const{return m_active;}bool capturing()const{return m_capturing;}
 int microphoneMode()const{return m_microphoneMode;}void setMicrophoneMode(int);
 int sensitivity()const{return m_sensitivity;}int priority()const{return m_priority;}QString status()const{return m_status;}bool echoCancellation()const{return m_echo;}
 void setEnabled(bool);void setSensitivity(int);void setPriority(int);void setBusy(bool);void setSuspended(bool);
 bool startFollowUp(int timeoutSeconds=8);
 void setBargeIn(bool enabled);
 void setPlaybackText(const QString &text);
 Q_INVOKABLE void finishCapture();Q_INVOKABLE void cancelCapture();
 void acceptPcm(const QByteArray &,int epoch);void microphoneStatus(int,int epoch);
 signals:void changed();void activated(float levelDb);void activity(float level);void commandReady(const QByteArray &wav);void captureTiming(int speechMs, const QString &reason);void stopRequested();void expired();void fault(const QString &message);
private:
 void reconcile();void stopMicrophone();void initialize();
 QThread m_thread;WakeWorker *m_worker=nullptr;
 bool m_enabled=false,m_active=false,m_capturing=false,m_busy=false,m_suspended=false,m_ready=false,m_initializing=false,m_echo=false,m_starting=false;
 QElapsedTimer m_microphoneClock;
 int m_loadingSensitivity=50,m_microphoneMode=0;
 int m_sensitivity=50,m_priority=0,m_generation=0;QString m_status;
 quint64 m_captureEpoch=0;
 std::atomic<int> m_pending{0};
};
