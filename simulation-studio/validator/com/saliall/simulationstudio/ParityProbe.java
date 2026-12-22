package com.saliall.simulationstudio;

import java.io.*;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.lang.reflect.*;
import java.util.*;

/** Independent cross-build probe: same fixture, original 0.5.1 vs instrumented engine.
 * Samples every tick, including exact (not rounded) body state and audio-event stream. */
public final class ParityProbe {
 public static void main(String[] args)throws Exception{
  boolean observe=args.length>0&&args[0].equals("--observe");
  for(int n=observe?1:0;n<args.length;n++){
   String path=args[n];SceneWorld w=new SceneWorld(ScenarioCodec.decode(new String(Files.readAllBytes(Paths.get(path)),StandardCharsets.UTF_8),x->false).scene);
   if(observe){Field f=SceneWorld.class.getDeclaredField("diagnostic");f.setAccessible(true);Object proxy=Proxy.newProxyInstance(ParityProbe.class.getClassLoader(),new Class<?>[]{f.getType()},(p,m,a)->null);f.set(w,proxy);}
   MessageDigest state=MessageDigest.getInstance("SHA-256");try(DataOutputStream d=new DataOutputStream(new DigestOutputStream(new OutputStream(){public void write(int b){}public void write(byte[] b,int off,int len){}},state))){
    SceneWorld.Events ev=e->{try{d.writeLong(e.tick);d.writeInt(e.type.ordinal());d.writeLong(e.source);d.writeLong(e.target);d.writeDouble(e.strength);if(e.audio!=null)e.audio.write(d);}catch(IOException ex){throw new UncheckedIOException(ex);}};
    for(int i=0;i<w.scene.seconds*SceneWorld.HZ;i++){
     w.step(ev);d.writeLong(w.tick);d.writeLong(w.escaped);d.writeLong(w.counter);d.writeBoolean(w.stopped);d.writeBoolean(w.capacityReached);d.writeDouble(w.scene.gravity);d.writeInt(w.bodies.size());
     for(Scene.Body b:w.bodies){b.write(d);d.writeDouble(b.health);d.writeUTF(b.group);b.style.write(d);b.audio.write(d);b.mechanics.write(d);}
     if(w.stopped)break;
    }
   }
   StringBuilder h=new StringBuilder();for(byte b:state.digest())h.append(String.format(Locale.ROOT,"%02x",b&255));
   System.out.println(Paths.get(path).getFileName()+" "+h+" "+w.fingerprint());
  }
 }
}
