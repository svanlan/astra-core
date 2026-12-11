#pragma once
#include <string>
#include <vector>
#include <memory>
struct SherpaOnnxKeywordSpotter;struct SherpaOnnxOnlineStream;struct SherpaOnnxVoiceActivityDetector;
class WakeWordEngine {
public:
 struct Event { enum Type { Wake, Command, Stop, Timeout } type; std::vector<float> audio; float levelDb=-90; double detectedSeconds=0; int speechMs=0; const char *reason=""; };
 explicit WakeWordEngine(const std::string &directory,float threshold=.35f);
 ~WakeWordEngine();
 bool valid() const{return m_spotter&&m_vad&&m_stream&&(!m_fallback||m_fallback->valid());}
 std::vector<Event> feed(const float *samples,int count);
 void setBusy(bool busy);
 void cancel();
 void finish();
 void startFollowUp(int timeoutSeconds=8);
 void setBargeIn(bool enabled);
 void setPlaybackText(const std::string &text);
 bool capturing()const{return m_capturing||(m_fallback&&m_fallback->capturing());}
 size_t retainedSamples()const{return m_ring.size()+m_audio.size()+(m_fallback?m_fallback->retainedSamples():0);}
private:
 std::vector<Event> feedSingle(const float *samples,int count);
 void resetStream();
 std::unique_ptr<WakeWordEngine> m_fallback;
 int m_owner=0;long long m_globalTotal=0;
 const SherpaOnnxKeywordSpotter *m_spotter=nullptr;
 const SherpaOnnxOnlineStream *m_stream=nullptr;
 const SherpaOnnxVoiceActivityDetector *m_vad=nullptr;
 std::string m_wakeKeywords,m_stopKeywords,m_busyKeywords,m_playbackText;
 std::vector<float> m_ring,m_audio;
 long long m_total=0,m_origin=0,m_activation=0,m_keywordEnd=0,m_lastVoice=0;
 long long m_lastGateVoice=-16000;
 bool m_decoding=false;
 int m_commandVoice=0;
 bool m_busy=false,m_capturing=false,m_finish=false,m_bargeIn=false;
 int m_initialSpeechSamples=16000*8,m_bargeSpeech=0;
};
