#include "WakeWordEngine.h"
#include "c-api.h"
#include <algorithm>
#include <cmath>
#include <cstring>
#include <fstream>
#include <sstream>
#include <cctype>
namespace {
constexpr int sampleRate = 16000;
constexpr int preRollSamples = sampleRate * 3;
constexpr int initialSpeechSamples = sampleRate * 8;
constexpr int endSilenceSamples = sampleRate * 2;
constexpr int maxCommandSamples = sampleRate * 60;
constexpr int minSpeechSamples = 1920;
const char *wake="AE1 S T R AH0 @ASTRA\nAA1 S T R AH0 @ASTRA\n";
const char *stop="AE1 S T R AH0 S T AA1 P T AO1 K IH0 NG @STOP\nAE1 S T R AH0 S T AA1 P S P IY1 K IH0 NG @STOP\n";
}
WakeWordEngine::WakeWordEngine(const std::string &dir,float threshold){
 auto e=dir+"/encoder.onnx",d=dir+"/decoder.onnx",j=dir+"/joiner.onnx",t=dir+"/tokens.txt",v=dir+"/silero_vad.onnx";
 auto read=[&](const char*name,const char*fallback){std::ifstream file(dir+"/"+name);if(!file)return std::string(fallback);std::ostringstream value;value<<file.rdbuf();return value.str();};
 m_wakeKeywords=read("keywords-wake.txt",wake);m_stopKeywords=read("keywords-stop.txt",stop);m_busyKeywords=m_stopKeywords;
 SherpaOnnxKeywordSpotterConfig c{};c.feat_config.sample_rate=16000;c.feat_config.feature_dim=80;
 c.model_config.transducer.encoder=e.c_str();c.model_config.transducer.decoder=d.c_str();c.model_config.transducer.joiner=j.c_str();c.model_config.tokens=t.c_str();c.model_config.provider="cpu";c.model_config.num_threads=1;
 const bool ensemble=bool(std::ifstream(dir+"/english/encoder.onnx"));
 c.max_active_paths=4;c.num_trailing_blanks=1;c.keywords_score=1.5;c.keywords_threshold=std::clamp(ensemble?std::max(.5f,threshold):threshold,.08f,.8f);c.keywords_buf=m_wakeKeywords.c_str();c.keywords_buf_size=m_wakeKeywords.size();
 m_spotter=SherpaOnnxCreateKeywordSpotter(&c);
 SherpaOnnxVadModelConfig a{};a.sample_rate=16000;a.num_threads=1;a.provider="cpu";a.silero_vad.model=v.c_str();a.silero_vad.threshold=.5;a.silero_vad.min_silence_duration=.45;a.silero_vad.min_speech_duration=.12;a.silero_vad.max_speech_duration=60;a.silero_vad.window_size=512;
 m_vad=SherpaOnnxCreateVoiceActivityDetector(&a,62);resetStream();
 if(ensemble)m_fallback=std::make_unique<WakeWordEngine>(dir+"/english",threshold*.4f);
}
WakeWordEngine::~WakeWordEngine(){if(m_stream)SherpaOnnxDestroyOnlineStream(m_stream);if(m_spotter)SherpaOnnxDestroyKeywordSpotter(m_spotter);if(m_vad)SherpaOnnxDestroyVoiceActivityDetector(m_vad);}
void WakeWordEngine::setBargeIn(bool enabled){
 if(m_fallback)m_fallback->setBargeIn(enabled);
 if(m_bargeIn==enabled)return;
 m_bargeIn=enabled;m_busyKeywords=m_stopKeywords+(enabled?m_wakeKeywords:"");
 if(m_busy)resetStream();
}
void WakeWordEngine::setPlaybackText(const std::string &text){
 m_playbackText=" ";
 for(unsigned char c:text)m_playbackText+=std::isalnum(c)?char(std::tolower(c)):' ';
 m_playbackText+=' ';
 if(m_fallback)m_fallback->setPlaybackText(text);
}
void WakeWordEngine::resetStream(){if(m_stream)SherpaOnnxDestroyOnlineStream(m_stream);m_stream=m_spotter?SherpaOnnxCreateKeywordStreamWithKeywords(m_spotter,m_busy?m_busyKeywords.c_str():m_wakeKeywords.c_str()):nullptr;m_origin=m_total;}
void WakeWordEngine::setBusy(bool busy){if(m_fallback)m_fallback->setBusy(busy);if(m_busy==busy)return;m_busy=busy;cancel();}
void WakeWordEngine::cancel(){if(m_fallback)m_fallback->cancel();m_owner=0;m_decoding=false;m_lastGateVoice=m_total-16000;m_capturing=false;m_finish=false;m_audio.clear();m_ring.clear();m_commandVoice=0;m_bargeSpeech=0;m_initialSpeechSamples=initialSpeechSamples;if(m_vad)SherpaOnnxVoiceActivityDetectorReset(m_vad);resetStream();}
void WakeWordEngine::startFollowUp(int timeoutSeconds)
{
 setBusy(false);
 cancel();
 m_initialSpeechSamples=std::clamp(timeoutSeconds,1,60)*sampleRate;
 m_activation = m_keywordEnd = m_lastVoice = m_total;
 m_capturing = true;
 if (m_fallback) m_owner = 1;
}
void WakeWordEngine::finish(){if(m_fallback&&m_owner==2)m_fallback->finish();if(m_capturing)m_finish=true;}
std::vector<WakeWordEngine::Event> WakeWordEngine::feedSingle(const float *samples,int count){
 std::vector<Event> events;if(!valid()||count<=0||count>4096)return events;
 m_total+=count;float energy=0;for(int i=0;i<count;++i)energy+=samples[i]*samples[i];float rms=std::sqrt(energy/count),db=20*std::log10(std::max(rms,.00001f));
 m_ring.insert(m_ring.end(),samples,samples+count);if(m_ring.size()>preRollSamples)m_ring.erase(m_ring.begin(),m_ring.end()-preRollSamples);
 if(m_capturing){
  const auto accepted = std::min<int>(count, maxCommandSamples - m_audio.size());
  m_audio.insert(m_audio.end(), samples, samples + accepted);
  SherpaOnnxVoiceActivityDetectorAcceptWaveform(m_vad, samples, count);
  const bool voiced = SherpaOnnxVoiceActivityDetectorDetected(m_vad);
  if (voiced && m_total > m_keywordEnd + 640) {
   m_commandVoice += count;
   m_lastVoice = m_total;
  }
  while (!SherpaOnnxVoiceActivityDetectorEmpty(m_vad)) SherpaOnnxVoiceActivityDetectorPop(m_vad);
  const bool maxLength = m_audio.size() >= maxCommandSamples;
  const bool endOfSpeech = !voiced && m_total - m_lastVoice >= endSilenceSamples;
  if (m_commandVoice >= minSpeechSamples && (endOfSpeech || m_finish || maxLength)) {
   Event event{Event::Command};
   event.audio = std::move(m_audio);
   event.levelDb = db;
   event.speechMs = m_commandVoice / 16;
   event.reason = m_finish ? "manual" : maxLength ? "limit" : "silence";
   events.push_back(std::move(event));
   cancel();
  } else if ((m_total - m_activation >= m_initialSpeechSamples && m_commandVoice < minSpeechSamples) ||
             m_finish || maxLength) {
   Event event{Event::Timeout};
   event.reason = m_finish ? "manual_no_speech" : "initial_silence";
   events.push_back(event);
   cancel();
  }
  return events;
 }
 // Run the expensive keyword encoders only around locally detected speech.
 // Replay a bounded pre-roll when opening the gate so onset frames are preserved.
 SherpaOnnxVoiceActivityDetectorAcceptWaveform(m_vad,samples,count);
 if(SherpaOnnxVoiceActivityDetectorDetected(m_vad))m_lastGateVoice=m_total;
 while(!SherpaOnnxVoiceActivityDetectorEmpty(m_vad))SherpaOnnxVoiceActivityDetectorPop(m_vad);
 if(m_total-m_lastGateVoice>=16000){
  if(m_decoding){resetStream();m_decoding=false;}
  return events;
 }
 if(!m_decoding){
  resetStream();int replay=std::min<int>(32000,std::max<int>(0,m_ring.size()-count));m_origin=m_total-count-replay;
  if(replay)SherpaOnnxOnlineStreamAcceptWaveform(m_stream,16000,m_ring.data()+m_ring.size()-count-replay,replay);
  m_decoding=true;
 }
 if(m_total-m_origin>=16000*30){
  resetStream();int replay=std::min<int>(16000,std::max<int>(0,m_ring.size()-count));m_origin=m_total-count-replay;
  if(replay)SherpaOnnxOnlineStreamAcceptWaveform(m_stream,16000,m_ring.data()+m_ring.size()-count-replay,replay);
 }
 SherpaOnnxOnlineStreamAcceptWaveform(m_stream,16000,samples,count);
 while(SherpaOnnxIsKeywordStreamReady(m_spotter,m_stream)){
  SherpaOnnxDecodeKeywordStream(m_spotter,m_stream);auto r=SherpaOnnxGetKeywordResult(m_spotter,m_stream);
  if(r&&r->keyword&&r->keyword[0]){
   if(m_busy){
    // A known word/phrase from current playback is acoustic echo, not a user
    // command. No VAD-only barge-in and no recognition/endpoint threshold edits.
    const std::string tag=r->keyword;
    const char *phrase=tag=="ASTRA"?"astra":tag=="STOP_CANCEL"?"cancel":tag=="STOP_QUIET"?"be quiet":tag=="STOP_ENOUGH"?"enough":tag=="STOP_SHUT"?"shut up":tag=="STOP_PROFANE"?"shut the fuck up":tag=="STOP_FUCKING"?"stop fucking talking":tag=="STOP_SPEAKING"?"stop speaking":tag=="STOP_TALKING"?"stop talking":"stop";
    const bool echo=m_playbackText.find(std::string(" ")+phrase+" ")!=std::string::npos;
    SherpaOnnxDestroyKeywordResult(r);
    if(echo){resetStream();break;}
    events.push_back({Event::Stop});cancel();break;
   }
   long long begin=m_total-16000;m_keywordEnd=m_total;
   if(r->count>0){begin=m_origin+static_cast<long long>((r->start_time+r->timestamps[0]-.32)*16000);m_keywordEnd=m_origin+static_cast<long long>((r->start_time+r->timestamps[r->count-1]+.12)*16000);}
   auto keep=std::clamp<long long>(m_total-begin,0,m_ring.size());m_audio.assign(m_ring.end()-keep,m_ring.end());m_activation=m_total;m_lastVoice=m_total;m_commandVoice=0;m_capturing=true;m_finish=false;
   // A real acoustic keyword decision can arrive after a short command ended.
   // Re-evaluate retained frames after the keyword, rather than waiting only
   // for future speech and incorrectly timing out on an already captured command.
   m_keywordEnd=std::min(m_keywordEnd,m_total);
   SherpaOnnxVoiceActivityDetectorReset(m_vad);
   const auto audioBegin=m_total-static_cast<long long>(m_audio.size());
   for(size_t i=0;i<m_audio.size();i+=512){
    int n=std::min<size_t>(512,m_audio.size()-i);
    SherpaOnnxVoiceActivityDetectorAcceptWaveform(m_vad,m_audio.data()+i,n);
    const auto end=audioBegin+i+n;
    if(end>m_keywordEnd+640&&SherpaOnnxVoiceActivityDetectorDetected(m_vad)){m_commandVoice+=n;m_lastVoice=end;}
    while(!SherpaOnnxVoiceActivityDetectorEmpty(m_vad))SherpaOnnxVoiceActivityDetectorPop(m_vad);
   }
   Event e{Event::Wake};e.levelDb=db;e.detectedSeconds=m_total/16000.0;events.push_back(e);SherpaOnnxDestroyKeywordResult(r);break;
  }
  if(r)SherpaOnnxDestroyKeywordResult(r);
 }
 return events;
}

std::vector<WakeWordEngine::Event> WakeWordEngine::feed(const float *samples,int count){
 m_globalTotal+=count;
 if(!m_fallback)return feedSingle(samples,count);
 std::vector<Event> events;
 if(m_owner==1)events=feedSingle(samples,count);
 else if(m_owner==2)events=m_fallback->feedSingle(samples,count);
 else{
  auto a=feedSingle(samples,count);auto b=m_fallback->feedSingle(samples,count);
  if(!a.empty()){events=std::move(a);m_fallback->cancel();m_owner=1;}
  else if(!b.empty()){events=std::move(b);m_capturing=false;m_audio.clear();m_ring.clear();SherpaOnnxVoiceActivityDetectorReset(m_vad);resetStream();m_owner=2;}
 }
 for(auto &event:events){event.detectedSeconds=m_globalTotal/16000.0;if(event.type==Event::Command||event.type==Event::Timeout||event.type==Event::Stop){m_owner=0;}}
 return events;
}
