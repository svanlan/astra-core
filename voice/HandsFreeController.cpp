#include "HandsFreeController.h"
#include "WakeWordEngine.h"
#include "PcmWav.h"
#include <QGuiApplication>
#include <QFile>
#include <QFileInfo>
#include <QDir>
#include <QStandardPaths>
#include <QSettings>
#include <QPermissions>
#include <QPointer>
#include <QElapsedTimer>
#include <QTimer>
#include <QDebug>
#include <algorithm>
#include <memory>
#include <cmath>
#ifdef Q_OS_ANDROID
#include <QJniEnvironment>
#include <QJniObject>
#include <QCoreApplication>
#endif
class WakeWorker:public QObject{
 Q_OBJECT
public:
 std::unique_ptr<WakeWordEngine> engine;int generation=0;quint64 captureEpoch=0;int measured=0,interval=0;double energy=0;
 void init(int gen,int sensitivity,quint64 epoch){
  generation=gen;captureEpoch=epoch;measured=interval=0;energy=0;QElapsedTimer clock;clock.start();
  const auto path=QStandardPaths::writableLocation(QStandardPaths::AppLocalDataLocation)+"/wake-v1";
  QDir().mkpath(path);
  for(const auto &name:{"encoder.onnx","decoder.onnx","joiner.onnx","tokens.txt","silero_vad.onnx","keywords-wake.txt","keywords-stop.txt","english/encoder.onnx","english/decoder.onnx","english/joiner.onnx","english/tokens.txt","english/silero_vad.onnx","english/keywords-wake.txt","english/keywords-stop.txt"}){
   QString output=path+"/"+name;QDir().mkpath(QFileInfo(output).absolutePath());QFile source(QString(":/wake/")+name);QFile target(output);
   if(!source.open(QIODevice::ReadOnly)){emit ready(gen,false);return;}
   if(!target.exists()||target.size()!=source.size()){
    if(!target.open(QIODevice::WriteOnly|QIODevice::Truncate)){emit ready(gen,false);return;}
    if(target.write(source.readAll())!=source.size()){emit ready(gen,false);return;}
   }
  }
  engine=std::make_unique<WakeWordEngine>(path.toStdString(),.8f-.006f*sensitivity);
  qInfo().noquote()<<"ASTRA_PERF wake_model_initialization_ms="<<clock.elapsed();emit ready(gen,engine->valid());
 }
 void feed(int gen,const QByteArray &bytes){
  if(gen!=generation||!engine)return;std::vector<float> samples(bytes.size()/2);auto pcm=reinterpret_cast<const qint16*>(bytes.constData());
  for(size_t i=0;i<samples.size();++i){samples[i]=pcm[i]/32768.f;if(measured<320000)energy+=samples[i]*samples[i];}
  if(engine->capturing()) {
   double power=0;
   for(float sample:samples) power+=sample*sample;
   if(!samples.empty()) emit activity(gen,captureEpoch,float(std::min(1.0, std::sqrt(power/samples.size())*8)));
  }
  if(measured<320000){measured+=samples.size();if(measured/32000>interval){++interval;qInfo().noquote()<<"ASTRA_PERF input_rms_dbfs="<<20*std::log10(std::max(std::sqrt(energy/measured),.00001))<<"audio_samples_seen="<<measured;}}
  QElapsedTimer clock;clock.start();auto events=engine->feed(samples.data(),samples.size());
  for(auto &event:events){
   QByteArray audio;
   if(event.type==WakeWordEngine::Event::Command){QByteArray raw(event.audio.size()*2,Qt::Uninitialized);auto out=reinterpret_cast<qint16*>(raw.data());for(size_t i=0;i<event.audio.size();++i)out[i]=qint16(std::clamp(event.audio[i],-1.f,1.f)*32767);QAudioFormat format;format.setSampleRate(16000);format.setChannelCount(1);format.setSampleFormat(QAudioFormat::Int16);audio=encodePcmWav(QAudioBuffer(raw,format));}
   emit detected(gen,captureEpoch,int(event.type),audio,event.levelDb,event.speechMs,QString::fromLatin1(event.reason));
  }
  if(!events.empty())qInfo().noquote()<<"ASTRA_PERF wake_decode_ms="<<clock.elapsed();
 }
 signals:void ready(int generation,bool success);void detected(int generation,quint64 epoch,int type,const QByteArray &audio,float level,int speechMs,const QString &reason);void activity(int generation,quint64 epoch,float level);
};
#ifdef Q_OS_ANDROID
static void nativePcm(JNIEnv *env,jclass,jlong pointer,jshortArray data,jint count,jint epoch){
 if(count<=0||count>4096||count>env->GetArrayLength(data))return;QByteArray bytes(count*2,Qt::Uninitialized);env->GetShortArrayRegion(data,0,count,reinterpret_cast<jshort*>(bytes.data()));
 auto object=reinterpret_cast<HandsFreeController*>(pointer);QMetaObject::invokeMethod(object,[object,bytes,epoch]{object->acceptPcm(bytes,epoch);},Qt::QueuedConnection);
}
static void nativeStatus(JNIEnv*,jclass,jlong pointer,jint status,jint epoch){auto object=reinterpret_cast<HandsFreeController*>(pointer);QMetaObject::invokeMethod(object,[object,status,epoch]{object->microphoneStatus(status,epoch);},Qt::QueuedConnection);}
#endif
HandsFreeController::HandsFreeController(QObject *parent):QObject(parent){
 QSettings settings;m_microphoneMode=std::clamp(settings.value("voice/microphoneMode",0).toInt(),0,2);m_enabled=settings.value("voice/handsFreeEnabled",false).toBool();m_sensitivity=settings.value("voice/wakeSensitivity",50).toInt();m_priority=settings.value("voice/wakePriority",0).toInt();
 m_worker=new WakeWorker;m_worker->moveToThread(&m_thread);connect(&m_thread,&QThread::finished,m_worker,&QObject::deleteLater);m_thread.start();
 connect(m_worker,&WakeWorker::ready,this,[this](int gen,bool success){if(gen!=m_generation)return;m_initializing=false;m_ready=success&&m_loadingSensitivity==m_sensitivity;if(m_ready){const bool busy=m_busy;QMetaObject::invokeMethod(m_worker,[this,busy]{if(m_worker->engine)m_worker->engine->setBusy(busy);},Qt::QueuedConnection);}if(!success)m_status=tr("Wake model unavailable");reconcile();});
 connect(m_worker,&WakeWorker::activity,this,[this](int gen,quint64 epoch,float level){
  if(gen==m_generation&&epoch==m_captureEpoch&&m_capturing)emit activity(level);
 });
 connect(m_worker,&WakeWorker::detected,this,[this](int gen,quint64 epoch,int type,const QByteArray &audio,float level,int speechMs,const QString &reason){
  if(gen!=m_generation||epoch!=m_captureEpoch||!m_enabled||!m_active)return;
  if(type==0){m_capturing=true;m_status=tr("Capturing command");emit activated(level);}
  else if(type==1){m_capturing=false;emit captureTiming(speechMs,reason);emit commandReady(audio);}
  else if(type==2){qInfo()<<"ASTRA_VOICE stop_detected";emit stopRequested();}
  else {m_capturing=false;emit captureTiming(speechMs,reason);emit expired();}emit changed();
 });
#ifdef Q_OS_ANDROID
 QJniEnvironment env;JNINativeMethod methods[]={{const_cast<char*>("pcm"),const_cast<char*>("(J[SII)V"),reinterpret_cast<void*>(nativePcm)},{const_cast<char*>("status"),const_cast<char*>("(JII)V"),reinterpret_cast<void*>(nativeStatus)}};env.registerNativeMethods("org/astra/terminal/HandsFreeAudio",methods,2);
#endif
 connect(qGuiApp,&QGuiApplication::applicationStateChanged,this,[this]{reconcile();});
 QMetaObject::invokeMethod(this,[this]{reconcile();},Qt::QueuedConnection);
}
HandsFreeController::~HandsFreeController(){stopMicrophone();m_thread.quit();m_thread.wait();}
void HandsFreeController::initialize(){if(m_initializing)return;m_initializing=true;const int gen=++m_generation,s=m_sensitivity;m_loadingSensitivity=s;const auto epoch=m_captureEpoch;QMetaObject::invokeMethod(m_worker,[this,gen,s,epoch]{m_worker->init(gen,s,epoch);},Qt::QueuedConnection);}
void HandsFreeController::stopMicrophone(){
 if(m_active)qInfo()<<"ASTRA_VOICE passive_microphone_stopped";
#ifdef Q_OS_ANDROID
 QJniObject::callStaticMethod<void>("org/astra/terminal/HandsFreeAudio","stop","()V");
#endif
 if(m_active||m_starting){const int gen=++m_generation;QMetaObject::invokeMethod(m_worker,[this,gen]{m_worker->generation=gen;if(m_worker->engine)m_worker->engine->cancel();},Qt::QueuedConnection);}
 m_active=false;m_starting=false;m_capturing=false;
}
void HandsFreeController::reconcile(){
 const bool foreground=qGuiApp->applicationState()==Qt::ApplicationActive;
 if(!m_enabled||!foreground||m_suspended){stopMicrophone();m_status=!m_enabled?tr("Hands-free off"):tr("Listening paused");emit changed();return;}
 if(qApp->checkPermission(QMicrophonePermission{})!=Qt::PermissionStatus::Granted){stopMicrophone();m_status=tr("Microphone permission required");emit changed();return;}
 if(!m_ready){if(!m_initializing)initialize();m_status=tr("Loading wake model");emit changed();return;}
#ifdef Q_OS_ANDROID
 if(!m_active&&!m_starting){m_microphoneClock.start();m_starting=true;m_status=tr("Opening microphone");const auto context=QNativeInterface::QAndroidApplication::context();QJniObject::callStaticMethod<void>("org/astra/terminal/HandsFreeAudio","start","(Landroid/content/Context;JII)V",context.object(),jlong(this),jint(m_generation),jint(m_microphoneMode));}
#else
 m_status=tr("Hands-free capture requires Android");
#endif
 if(m_active)m_status=m_busy?tr("Listening for ASTRA, stop talking"):tr("Listening for ASTRA");emit changed();
}
void HandsFreeController::microphoneStatus(int state,int epoch){if(epoch!=m_generation)return;m_starting=false;if(state<0){stopMicrophone();m_status=state==-1?tr("Microphone permission required"):state==-3?tr("Rear microphone unavailable"):tr("Microphone unavailable");emit fault(m_status);QTimer::singleShot(2000,this,[this]{reconcile();});}else if(m_enabled&&qGuiApp->applicationState()==Qt::ApplicationActive&&!m_suspended){m_active=true;m_echo=state==2;qInfo().noquote()<<"ASTRA_PERF microphone_initialization_ms="<<m_microphoneClock.elapsed();qInfo()<<"ASTRA_VOICE microphone_started echo_control="<<m_echo;reconcile();}else stopMicrophone();emit changed();}
void HandsFreeController::acceptPcm(const QByteArray &pcm,int epoch){if(epoch!=m_generation||!m_active)return;if(m_pending.fetch_add(1)>=24){--m_pending;stopMicrophone();m_status=tr("Microphone processing fell behind. Try again.");emit fault(m_status);emit changed();QTimer::singleShot(2000,this,[this]{reconcile();});return;}int gen=m_generation;QMetaObject::invokeMethod(m_worker,[this,gen,pcm]{m_worker->feed(gen,pcm);--m_pending;},Qt::QueuedConnection);}
void HandsFreeController::setEnabled(bool value){if(m_enabled==value)return;m_enabled=value;QSettings().setValue("voice/handsFreeEnabled",value);
 if(value&&qApp->checkPermission(QMicrophonePermission{})==Qt::PermissionStatus::Undetermined){qApp->requestPermission(QMicrophonePermission{},this,[this](const QPermission&){reconcile();});}reconcile();}
void HandsFreeController::setSensitivity(int value){value=std::clamp(value,0,100);if(value==m_sensitivity)return;m_sensitivity=value;QSettings().setValue("voice/wakeSensitivity",value);stopMicrophone();m_ready=false;reconcile();}
void HandsFreeController::setMicrophoneMode(int value){value=std::clamp(value,0,2);if(value==m_microphoneMode)return;stopMicrophone();m_microphoneMode=value;QSettings().setValue("voice/microphoneMode",value);reconcile();}
void HandsFreeController::setPriority(int value){m_priority=std::clamp(value,0,10);QSettings().setValue("voice/wakePriority",m_priority);emit changed();}
void HandsFreeController::setBusy(bool value){m_busy=value;QMetaObject::invokeMethod(m_worker,[this,value]{if(m_worker->engine)m_worker->engine->setBusy(value);},Qt::QueuedConnection);reconcile();}
void HandsFreeController::setSuspended(bool value){m_suspended=value;reconcile();}
void HandsFreeController::finishCapture(){QMetaObject::invokeMethod(m_worker,[this]{if(m_worker->engine)m_worker->engine->finish();},Qt::QueuedConnection);}
void HandsFreeController::cancelCapture(){
 m_capturing=false;
 const auto epoch=++m_captureEpoch;
 QMetaObject::invokeMethod(m_worker,[this,epoch]{
  m_worker->captureEpoch=epoch;
  if(m_worker->engine)m_worker->engine->cancel();
 },Qt::QueuedConnection);
 reconcile();
}
void HandsFreeController::setBargeIn(bool enabled){
 const bool allowed=enabled; // Keyword-only interruption; never activate on generic speech.
 QMetaObject::invokeMethod(m_worker,[this,allowed]{if(m_worker->engine)m_worker->engine->setBargeIn(allowed);},Qt::QueuedConnection);
}
bool HandsFreeController::startFollowUp(int timeoutSeconds){
 if(!m_enabled || !m_active || m_suspended)return false;
 m_capturing=true;
 const auto epoch=++m_captureEpoch;
 QMetaObject::invokeMethod(m_worker,[this,epoch,timeoutSeconds]{
  m_worker->captureEpoch=epoch;
  if(m_worker->engine)m_worker->engine->startFollowUp(timeoutSeconds);
 },Qt::QueuedConnection);
 emit changed();
 return true;
}
#include "HandsFreeController.moc"

void HandsFreeController::setPlaybackText(const QString &text){
 const auto spoken=text.toStdString();
 QMetaObject::invokeMethod(m_worker,[this,spoken]{if(m_worker->engine)m_worker->engine->setPlaybackText(spoken);},Qt::QueuedConnection);
}
