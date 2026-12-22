package com.saliall.simulationstudio;
import java.io.*;
public final class Appearance {
 public int second=0xff67e8f9,outline=0xffeef3ff,glow=0xff67e8f9;
 public boolean gradient=false,cycle=false,impact=false;
 public double opacity=1,stroke=0,halo=0,trail=0,fade=1;
 public Appearance copy(){Appearance s=new Appearance();s.second=second;s.outline=outline;s.glow=glow;s.gradient=gradient;s.cycle=cycle;s.impact=impact;s.opacity=opacity;s.stroke=stroke;s.halo=halo;s.trail=trail;s.fade=fade;return s;}
 void validate(){Scene.finite(opacity,0,1);Scene.finite(stroke,0,40);Scene.finite(halo,0,50);Scene.finite(trail,0,4);Scene.finite(fade,.1,4);}
 void write(DataOutputStream d)throws IOException{validate();d.writeInt(second);d.writeInt(outline);d.writeInt(glow);d.writeBoolean(gradient);d.writeBoolean(cycle);d.writeBoolean(impact);for(double v:new double[]{opacity,stroke,halo,trail,fade})d.writeDouble(v);}
 static Appearance read(DataInputStream d)throws IOException{Appearance a=new Appearance();a.second=d.readInt();a.outline=d.readInt();a.glow=d.readInt();a.gradient=d.readBoolean();a.cycle=d.readBoolean();a.impact=d.readBoolean();a.opacity=d.readDouble();a.stroke=d.readDouble();a.halo=d.readDouble();a.trail=d.readDouble();a.fade=d.readDouble();a.validate();return a;}
}
