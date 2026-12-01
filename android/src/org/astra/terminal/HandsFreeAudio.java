package org.astra.terminal;
import android.Manifest;
import android.content.Context;
import android.content.pm.PackageManager;
import android.media.AudioFormat;
import android.media.AudioManager;
import android.media.AudioDeviceInfo;
import android.media.AudioRecord;
import android.media.MediaRecorder;
import android.media.audiofx.AcousticEchoCanceler;
import android.media.audiofx.NoiseSuppressor;
/** Foreground-only microphone transport. PCM is passed in memory to the local detector. */
public final class HandsFreeAudio {
 private static volatile boolean running;
 private static volatile int generation;
 private static Thread thread;
 private static AudioRecord recorder;
 private static native void pcm(long handle,short[] data,int count,int epoch);
 private static native void status(long handle,int state,int epoch);
 public static void start(Context context,long handle,int epoch,int mode){
  stop();
  if(context.checkSelfPermission(Manifest.permission.RECORD_AUDIO)!=PackageManager.PERMISSION_GRANTED){status(handle,-1,epoch);return;}
  running=true; final int token=++generation;
  thread=new Thread(()->{
   AcousticEchoCanceler echo=null;NoiseSuppressor noise=null;AudioRecord input=null;
   try{
    int size=Math.max(4096,AudioRecord.getMinBufferSize(16000,AudioFormat.CHANNEL_IN_MONO,AudioFormat.ENCODING_PCM_16BIT));
    input=new AudioRecord(mode==1?MediaRecorder.AudioSource.VOICE_COMMUNICATION:MediaRecorder.AudioSource.VOICE_RECOGNITION,16000,AudioFormat.CHANNEL_IN_MONO,AudioFormat.ENCODING_PCM_16BIT,size);
    if(input.getState()!=AudioRecord.STATE_INITIALIZED)throw new IllegalStateException();
    if(mode==2){
     AudioManager manager=(AudioManager)context.getSystemService(Context.AUDIO_SERVICE);
     boolean selected=false;
     if(manager!=null)for(AudioDeviceInfo device:manager.getDevices(AudioManager.GET_DEVICES_INPUTS))
      if("back".equals(device.getAddress())){selected=input.setPreferredDevice(device);break;}
     if(!selected){status(handle,-3,epoch);return;}
    }
    synchronized(HandsFreeAudio.class){if(!running||token!=generation)return;recorder=input;}
    if(mode==1&&AcousticEchoCanceler.isAvailable()){echo=AcousticEchoCanceler.create(input.getAudioSessionId());if(echo!=null)echo.setEnabled(true);}
    if(mode==1&&NoiseSuppressor.isAvailable()){noise=NoiseSuppressor.create(input.getAudioSessionId());if(noise!=null)noise.setEnabled(true);}
    input.startRecording();status(handle,echo!=null&&echo.getEnabled()?2:1,epoch);
    short[] buffer=new short[512];
    while(running&&token==generation){int count=input.read(buffer,0,buffer.length);if(count<0){if(running&&token==generation)status(handle,-2,epoch);break;}if(count>0)pcm(handle,buffer,count,epoch);}
   }catch(SecurityException error){status(handle,-1,epoch);}catch(RuntimeException error){status(handle,-2,epoch);}
   finally{if(echo!=null)echo.release();if(noise!=null)noise.release();if(input!=null){try{input.stop();}catch(RuntimeException ignored){}input.release();}synchronized(HandsFreeAudio.class){if(recorder==input)recorder=null;}}
  },"ASTRA microphone");thread.start();
 }
 public static void stop(){
  Thread old;AudioRecord input;
  synchronized(HandsFreeAudio.class){running=false;++generation;old=thread;thread=null;input=recorder;}
  if(input!=null){try{input.stop();}catch(RuntimeException ignored){}}
  if(old!=null&&old!=Thread.currentThread()){try{old.join(1000);}catch(InterruptedException error){Thread.currentThread().interrupt();}}
 }
}
