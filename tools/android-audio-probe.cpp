// Synthetic WAV speaker playback for physical microphone acceptance; no recording.
#include <SLES/OpenSLES.h>
#include <SLES/OpenSLES_Android.h>
#include <fstream>
#include <vector>
#include <thread>
#include <chrono>
#include <atomic>
#include <cstdio>
#include <unistd.h>
static std::atomic<bool> finished{false};
static void complete(SLAndroidSimpleBufferQueueItf,void*){finished=true;}
int main(int argc,char**argv){
 if(argc==2&&std::string(argv[1])=="--clock-ticks"){printf("%ld\n",sysconf(_SC_CLK_TCK));return 0;}
 if(argc!=2)return 2;std::ifstream input(argv[1],std::ios::binary);std::vector<char> wav((std::istreambuf_iterator<char>(input)),{});
 if(wav.size()<44||std::string(wav.data(),4)!="RIFF"||std::string(wav.data()+36,4)!="data")return 3;
 SLObjectItf engine=nullptr,mix=nullptr,player=nullptr;SLEngineItf api;SLPlayItf play;SLAndroidSimpleBufferQueueItf queue;
 auto ok=[](SLresult r){if(r!=SL_RESULT_SUCCESS){fprintf(stderr,"Audio probe failed: %u\n",r);return false;}return true;};
 if(!ok(slCreateEngine(&engine,0,nullptr,0,nullptr,nullptr))||!ok((*engine)->Realize(engine,SL_BOOLEAN_FALSE))||!ok((*engine)->GetInterface(engine,SL_IID_ENGINE,&api)))return 4;
 if(!ok((*api)->CreateOutputMix(api,&mix,0,nullptr,nullptr))||!ok((*mix)->Realize(mix,SL_BOOLEAN_FALSE)))return 5;
 SLDataLocator_AndroidSimpleBufferQueue locator{SL_DATALOCATOR_ANDROIDSIMPLEBUFFERQUEUE,2};
 SLDataFormat_PCM pcm{SL_DATAFORMAT_PCM,1,SL_SAMPLINGRATE_16,SL_PCMSAMPLEFORMAT_FIXED_16,SL_PCMSAMPLEFORMAT_FIXED_16,SL_SPEAKER_FRONT_CENTER,SL_BYTEORDER_LITTLEENDIAN};
 SLDataSource source{&locator,&pcm};SLDataLocator_OutputMix output{SL_DATALOCATOR_OUTPUTMIX,mix};SLDataSink sink{&output,nullptr};
 SLInterfaceID interfaces[]={SL_IID_ANDROIDSIMPLEBUFFERQUEUE};SLboolean required[]={SL_BOOLEAN_TRUE};
 if(!ok((*api)->CreateAudioPlayer(api,&player,&source,&sink,1,interfaces,required))||!ok((*player)->Realize(player,SL_BOOLEAN_FALSE))||!ok((*player)->GetInterface(player,SL_IID_PLAY,&play))||!ok((*player)->GetInterface(player,SL_IID_ANDROIDSIMPLEBUFFERQUEUE,&queue)))return 6;
 if(!ok((*queue)->RegisterCallback(queue,complete,nullptr))||!ok((*queue)->Enqueue(queue,wav.data()+44,wav.size()-44))||!ok((*play)->SetPlayState(play,SL_PLAYSTATE_PLAYING)))return 7;
 for(int i=0;i<2000&&!finished;++i)std::this_thread::sleep_for(std::chrono::milliseconds(10));
 (*player)->Destroy(player);(*mix)->Destroy(mix);(*engine)->Destroy(engine);puts(finished?"Synthetic speaker playback completed.":"Synthetic playback timed out.");return finished?0:8;
}
