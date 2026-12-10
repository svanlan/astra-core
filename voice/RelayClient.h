#pragma once
#include <QObject>
#include <QTimer>
#include <QVariantMap>
#include <QAudioSource>
#include <QAudioSink>
#include <QPointer>
#include <memory>
#include <functional>
#include <QtQml/qqmlregistration.h>
class CoreClient;
class RelayClient final: public QObject {
 Q_OBJECT
 QML_ANONYMOUS
 Q_PROPERTY(QVariantMap state READ state NOTIFY changed)
 Q_PROPERTY(QString message READ message NOTIFY changed)
 Q_PROPERTY(bool active READ active NOTIFY changed)
 Q_PROPERTY(bool talking READ talking NOTIFY changed)
 Q_PROPERTY(bool requestingTalk READ requestingTalk NOTIFY changed)
public:
 explicit RelayClient(CoreClient*,QObject*parent=nullptr);
 ~RelayClient();
 QVariantMap state()const{return m_state;}
 QString message()const{return m_message;}
 bool active()const{return !m_call.isEmpty();}
 bool talking()const{return bool(m_source);}
 bool requestingTalk()const{return m_held&&!m_source;}
 Q_INVOKABLE void presence(bool sentinel,bool busy,const QString&activity);
 Q_INVOKABLE void request(const QString&kind,const QString&target,const QString&text={});
 Q_INVOKABLE void control(const QString&id,const QString&action);
 Q_INVOKABLE void talk(bool held);
 Q_INVOKABLE void prepared(const QString&id,const QVariantMap&payload);
 Q_INVOKABLE void fetch(const QString&id);
 signals:
 void changed();
 void delivery(const QVariantMap&data);
private:
 void poll();void audioPoll();void capture();void stopCapture();void stopAudio();
 void send(const QString&,const QVariantMap&,std::function<void(QVariantMap)> callback={});
 CoreClient*m_core;
 QVariantMap m_state;
 QString m_message,m_call;
 bool m_sentinel=true,m_busy=true,m_polling=false,m_receiving=false,m_uploading=false,m_held=false,m_connectionError=false;
 QString m_activity;
 qint64 m_sequence=0;
 quint64 m_talkEpoch=0;
 bool m_stopping=false;
 QTimer m_poll,m_audioPoll,m_talkLimit;
 std::unique_ptr<QAudioSource>m_source;
 std::unique_ptr<QAudioSink>m_sink;
 QPointer<QIODevice>m_input,m_output;
 QByteArray m_frames;
};
