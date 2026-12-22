package com.saliall.simulationstudio;
import java.util.*;
/** Same deterministic per-tick sound selection and bounded mixing for preview and export. */
public final class AudioMixer {
 public interface Assets{float[] load(String id);}
 private static final double[] NOTES={261.626,329.628,391.995,523.251,440,349.228,293.665,392};
 final Scene scene;final Assets assets;final float[] background;long note;final Map<String,float[]> loaded=new HashMap<>();
 int voices;long lastTick=-1;
 public AudioMixer(Scene s,Assets a){scene=s;assets=a;background=load(s.backgroundAudio);}
 float[] load(String id){if(id.isEmpty()||assets==null)return null;if(!loaded.containsKey(id))loaded.put(id,assets.load(id));return loaded.get(id);}
 public void background(float[] output,long offset){if(background!=null&&background.length>0)for(int i=0;i<output.length;i++)output[i]+=background[(int)((i+offset)%background.length)]*scene.backgroundVolume;}
 public void mix(float[] target,long offset,SceneWorld.Event event){
  if(!scene.sound||event.type!=SceneWorld.EventType.IMPACT)return;if(lastTick!=event.tick){lastTick=event.tick;voices=0;}if(voices++>=8)return;
  SoundStyle style=event.audio!=null?event.audio:scene.audio; if(style.kind==SoundStyle.Kind.SILENT)return;
  long at=event.tick*ImpactAudio.RATE/SceneWorld.HZ-offset;double level=style.volume*event.strength;
  if(style.kind==SoundStyle.Kind.DEFAULT&&style.pitch==1){ImpactAudio.mixAt(target,at,level);return;}
  float[] clip=style.kind==SoundStyle.Kind.CUSTOM?load(style.asset):null;
  double hz=style.kind==SoundStyle.Kind.NOTE?NOTES[(int)(note++%NOTES.length)]:style.kind==SoundStyle.Kind.BELL?1318.51:style.kind==SoundStyle.Kind.WOOD?230:880;
  int length=clip!=null?(int)Math.min(96000,Math.ceil(clip.length/style.pitch)):style.kind==SoundStyle.Kind.NOTE||style.kind==SoundStyle.Kind.BELL?12000:1920;
  for(int i=0;i<length;i++){long pos=at+i;if(pos<0||pos>=target.length)continue;double t=i/(double)ImpactAudio.RATE;double sample=clip!=null?clip[Math.min(clip.length-1,(int)(i*style.pitch))]:Math.sin(t*2*Math.PI*hz*style.pitch)*Math.min(1,i/32.0)*Math.exp(-t*(length==1920?135:12))*.65;target[(int)pos]+=sample*level;}
 }
}
