package com.saliall.simulationstudio;
import java.io.*;
public final class SoundStyle {
 public enum Kind {DEFAULT,CLICK,WOOD,BELL,NOTE,CUSTOM,SILENT}
 public Kind kind=Kind.DEFAULT;public String asset="";public double volume=1,pitch=1;
 public SoundStyle copy(){SoundStyle s=new SoundStyle();s.kind=kind;s.asset=asset;s.volume=volume;s.pitch=pitch;return s;}
 void validate(){Scene.finite(volume,0,1);Scene.finite(pitch,.25,4);if(asset==null||!asset.matches("([0-9a-f]{64})?"))throw new IllegalArgumentException("Invalid audio asset");}
 void write(DataOutputStream d)throws IOException{validate();d.writeUTF(kind.name());d.writeUTF(asset);d.writeDouble(volume);d.writeDouble(pitch);}
 static SoundStyle read(DataInputStream d)throws IOException{SoundStyle a=new SoundStyle();a.kind=Kind.valueOf(d.readUTF());a.asset=d.readUTF();a.volume=d.readDouble();a.pitch=d.readDouble();a.validate();return a;}
}
