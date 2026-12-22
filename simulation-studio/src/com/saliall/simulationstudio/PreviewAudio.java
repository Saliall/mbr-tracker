package com.saliall.simulationstudio;
import android.media.*;
final class PreviewAudio {
 final AudioMixer mixer;final float[] samples;AudioTrack track;int sent;
 PreviewAudio(Scene scene,AudioMixer.Assets files){mixer=new AudioMixer(scene,files);samples=new float[48000*60];mixer.background(samples,0);try{int n=AudioTrack.getMinBufferSize(48000,AudioFormat.CHANNEL_OUT_MONO,AudioFormat.ENCODING_PCM_16BIT);track=new AudioTrack.Builder().setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_GAME).build()).setAudioFormat(new AudioFormat.Builder().setSampleRate(48000).setChannelMask(AudioFormat.CHANNEL_OUT_MONO).setEncoding(AudioFormat.ENCODING_PCM_16BIT).build()).setBufferSizeInBytes(Math.max(n,8192)).setTransferMode(AudioTrack.MODE_STREAM).build();track.play();}catch(RuntimeException e){close();}}
 void event(SceneWorld.Event e){mixer.mix(samples,0,e);}
 void send(long tick){if(track==null)return;int end=(int)Math.min(samples.length,tick*48000/SceneWorld.HZ),n=Math.min(4096,Math.max(0,end-sent));if(n==0)return;short[] pcm=new short[n];for(int i=0;i<n;i++)pcm[i]=ImpactAudio.sample(samples[sent+i]);int wrote=track.write(pcm,0,n,AudioTrack.WRITE_NON_BLOCKING);if(wrote>0)sent+=wrote;}
 void pause(){if(track!=null)track.pause();}
 void resume(){if(track!=null)track.play();}
 void close(){if(track!=null){track.release();track=null;}}
}
