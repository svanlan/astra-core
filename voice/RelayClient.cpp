#include "RelayClient.h"
#include "CoreClient.h"
#include <QJsonDocument>
#include <QJsonObject>
#include <QJsonArray>
#include <QMediaDevices>
#include <QCoreApplication>
#include <QPermissions>
#include <QUuid>
namespace { QAudioFormat pcmFormat(){QAudioFormat f;f.setSampleRate(16000);f.setChannelCount(1);f.setSampleFormat(QAudioFormat::Int16);return f;} }
RelayClient::RelayClient(CoreClient*core,QObject*parent):QObject(parent),m_core(core){
 m_poll.setInterval(800);m_audioPoll.setInterval(120);m_talkLimit.setSingleShot(true);m_talkLimit.setInterval(30000);
 connect(&m_poll,&QTimer::timeout,this,&RelayClient::poll);
 connect(&m_audioPoll,&QTimer::timeout,this,&RelayClient::audioPoll);
 connect(&m_talkLimit,&QTimer::timeout,this,[this]{talk(false);});
 connect(core,&CoreClient::connectionChanged,this,[this]{if(m_core->connected()){m_poll.start();poll();}else{m_poll.stop();stopAudio();m_state.clear();emit changed();}});
}
RelayClient::~RelayClient(){m_stopping=true;disconnect(this,nullptr,nullptr,nullptr);stopAudio();}
void RelayClient::send(const QString&path,const QVariantMap&data,std::function<void(QVariantMap)>callback){
 if(!m_core->connected())return;
 m_core->send(path,QJsonDocument(QJsonObject::fromVariantMap(data)).toJson(QJsonDocument::Compact),"application/json",10000,128*1024,[this,path,callback,guard=QPointer<RelayClient>(this)](const QByteArray&body,const QString&error){
  if(!guard||m_stopping)return;
  if(!error.isEmpty()){m_connectionError=path=="/v1/relay/state"||error.contains("unreachable",Qt::CaseInsensitive);m_message=error;emit changed();if(callback)callback({});return;}
  if(callback)callback(QJsonDocument::fromJson(body).object().toVariantMap());
 });
}
void RelayClient::presence(bool sentinel,bool busy,const QString&activity){
 const bool changedPriority=m_sentinel!=sentinel;m_sentinel=sentinel;m_busy=busy;m_activity=activity;
 if(sentinel&&active()){const QString id=m_call;stopAudio();control(id,"disconnect");}
 if(changedPriority)poll();
}
void RelayClient::poll(){
 if(m_polling||!m_core->connected())return;m_polling=true;
 send("/v1/relay/state",{{"build",ASTRA_BUILD_CODE},{"sentinel",m_sentinel},{"busy",m_busy},{"activity",m_activity}},[this](QVariantMap state){
  m_polling=false;if(state.isEmpty())return;m_state=state;
  if(m_connectionError){m_connectionError=false;m_message.clear();}
  QString call;
  for(const auto&entry:state.value("sessions").toList()){const auto s=entry.toMap();if(s.value("kind")=="intercom"&&s.value("status")=="active")call=s.value("id").toString();}
  if(m_sentinel)call.clear();
  if(call!=m_call){stopAudio();m_call=call;m_sequence=0;if(!call.isEmpty())m_audioPoll.start();}
  emit changed();
 });
}
void RelayClient::request(const QString&kind,const QString&target,const QString&text){
 send("/v1/relay/request",{{"id",QUuid::createUuid().toString(QUuid::WithoutBraces)},{"kind",kind},{"target",target},{"text",text},{"instant",kind=="intercom"}},[this](QVariantMap result){
  if(!result.isEmpty()){
   const QString sid=result.value("id").toString();
   if(result.value("kind").toString()=="intercom"&&result.value("status").toString()=="active"&&!sid.isEmpty()&&!m_sentinel){
    if(sid!=m_call){stopAudio();m_call=sid;m_sequence=0;m_audioPoll.start();}
    m_message.clear();
   }else{
    m_message=tr("Request sent.");
   }
  }
  emit changed();poll();
 });
}
void RelayClient::control(const QString&id,const QString&action){
 if(action=="mute"||action=="disconnect"||action=="decline")stopCapture();
 if(action=="disconnect")stopAudio();
 send("/v1/relay/session/"+id+"/control",{{"action",action}},[this](QVariantMap){poll();});
}
void RelayClient::prepared(const QString&id,const QVariantMap&payload){send("/v1/relay/session/"+id+"/prepared",payload);}
void RelayClient::fetch(const QString&id){
 m_core->send("/v1/relay/session/"+id+"/payload",{},{},10000,128*1024,[this,guard=QPointer<RelayClient>(this)](const QByteArray&body,const QString&error){
  if(!guard||m_stopping)return;
  if(!error.isEmpty()){m_message=error;emit changed();return;}
  const auto data=QJsonDocument::fromJson(body).object().toVariantMap();
  if(data.value("kind")=="conversation")m_core->aiRequest("/v1/ai/state");
  emit delivery(data);
 });
}
void RelayClient::talk(bool held){
 if(held&&m_held&&(m_source||active()))return;
 const auto epoch=++m_talkEpoch;
 m_held=held;
 emit changed();
 if(!held){stopCapture();if(active())control(m_call,"talk_stop");return;}
 if(!active()||m_sentinel){m_held=false;emit changed();return;}
 QMicrophonePermission permission;
 const auto status=qApp->checkPermission(permission);
 if(status==Qt::PermissionStatus::Undetermined){qApp->requestPermission(permission,this,[this,epoch](const QPermission&p){if(p.status()==Qt::PermissionStatus::Granted&&m_held&&epoch==m_talkEpoch){m_held=false;talk(true);}else if(epoch==m_talkEpoch){m_held=false;emit changed();}});return;}
 if(status!=Qt::PermissionStatus::Granted){m_held=false;m_message=tr("Microphone permission is required for push to talk.");emit changed();return;}
 const auto id=m_call;
 send("/v1/relay/session/"+id+"/control",{{"action","talk_start"}},[this,id,epoch](QVariantMap result){
  if(m_call==id&&epoch==m_talkEpoch&&m_held&&!m_sentinel&&result.value("talker").toString()==m_core->terminalId()){capture();}
  else if(!result.isEmpty()&&!m_held&&m_call==id){control(id,"talk_stop");}
  else if(epoch==m_talkEpoch&&m_held){m_held=false;emit changed();}
 });
}
void RelayClient::capture(){
 if(m_source)return;
 const auto device=QMediaDevices::defaultAudioInput();const auto format=pcmFormat();
 if(device.isNull()||!device.isFormatSupported(format)){m_message=tr("This microphone does not support intercom PCM.");talk(false);emit changed();return;}
 if(m_sink){m_sink->stop();m_sink.reset();m_output=nullptr;}
 m_frames.clear();m_source=std::make_unique<QAudioSource>(device,format);m_input=m_source->start();
 if(!m_input||m_source->error()!=QAudio::NoError){m_message=tr("Intercom microphone could not start.");talk(false);emit changed();return;}
 connect(m_input,&QIODevice::readyRead,this,[this]{
  if(!m_input)return;m_frames+=m_input->readAll();if(m_frames.size()>9600)m_frames=m_frames.right(6400);
  if(m_uploading||m_frames.size()<3200)return;
  const QByteArray data=m_frames.left(3200);m_frames.remove(0,3200);m_uploading=true;
  const auto id=m_call;const auto epoch=m_talkEpoch;
  m_core->send("/v1/relay/session/"+id+"/audio",data,"application/octet-stream",3000,4096,[this,id,epoch,guard=QPointer<RelayClient>(this)](const QByteArray&,const QString&error){if(!guard||m_stopping)return;m_uploading=false;if(!error.isEmpty()&&m_call==id&&epoch==m_talkEpoch&&m_held&&m_source){m_message=error;talk(false);emit changed();}});
 });m_talkLimit.start();emit changed();
}
void RelayClient::stopCapture(){m_held=false;++m_talkEpoch;m_talkLimit.stop();if(m_source){m_source->stop();m_source.reset();}m_input=nullptr;m_frames.clear();emit changed();}
void RelayClient::stopAudio(){m_held=false;stopCapture();m_audioPoll.stop();if(m_sink){m_sink->stop();m_sink.reset();}m_output=nullptr;m_call.clear();emit changed();}
void RelayClient::audioPoll(){
 if(!active()||m_receiving||talking()||m_sentinel)return;
 m_receiving=true;const auto id=m_call;
 m_core->send("/v1/relay/session/"+id+"/audio?after="+QString::number(m_sequence),{},{},3000,128*1024,[this,id,guard=QPointer<RelayClient>(this)](const QByteArray&body,const QString&error){
  if(!guard||m_stopping)return;
  m_receiving=false;if(id!=m_call||m_sentinel||talking())return;
  if(!error.isEmpty()){m_connectionError=true;m_message=error;stopAudio();poll();return;}
  const auto data=QJsonDocument::fromJson(body).object();m_sequence=qint64(data.value("sequence").toDouble());
  const auto pcm=QByteArray::fromBase64(data.value("pcm").toString().toLatin1());if(pcm.isEmpty())return;
  if(!m_sink){m_sink=std::make_unique<QAudioSink>(QMediaDevices::defaultAudioOutput(),pcmFormat());m_sink->setBufferSize(16000);m_output=m_sink->start();}
  if(m_output&&m_sink->bytesFree()>=pcm.size())m_output->write(pcm);
 });
}
