package com.saliall.simulationstudio;
import java.io.*;
public final class Caption {
 public String text="BALLS: {balls}";public int color=0xffeef3ff,align=1;public double x=540,y=200,size=72;
 public Caption copy(){Caption c=new Caption();c.text=text;c.color=color;c.align=align;c.x=x;c.y=y;c.size=size;return c;}
 void validate(){if(text==null||text.length()>300||align<0||align>2)throw new IllegalArgumentException("Caption");Scene.finite(x,-10000,10000);Scene.finite(y,-10000,10000);Scene.finite(size,8,300);}
 String resolve(int balls,int objects,long tick,long counter,double gravity){return text.replace("{balls}",Integer.toString(balls)).replace("{objects}",Integer.toString(objects)).replace("{time}",String.format(java.util.Locale.ROOT,"%.1f",tick/(double)SceneWorld.HZ)).replace("{counter}",Long.toString(counter)).replace("{gravity}",String.format(java.util.Locale.ROOT,"%.0f",gravity));}
 /** Optional informational display placeholders for generated scenes. Never affect rules. */
 String resolve(SceneWorld w,int balls,int objects,long tick,long counter,double gravity){
  String t=resolve(balls,objects,tick,counter,gravity);
  if(t.contains("{race}")){Scene.Body winner=w==null?null:w.body(w.raceWinner);t=t.replace("{race}",winner==null?"RACING":"WINNER: "+winner.name.toUpperCase(java.util.Locale.ROOT));}
  if(t.contains("{contest}")){
   if(w==null)return t.replace("{contest}","COLOR TAKEOVER");
   java.util.LinkedHashMap<Integer,String> labels=new java.util.LinkedHashMap<>();java.util.Map<Integer,Integer> scores=new java.util.HashMap<>();
   for(Scene.Body b:w.scene.objects)if(b.group.startsWith("team"))labels.put(b.color,b.name);
   for(Scene.Body b:w.bodies)if(b.group.equals("tile"))scores.merge(b.color,1,Integer::sum);
   StringBuilder text=new StringBuilder();int high=-1;String winner="";boolean tie=false;
   for(java.util.Map.Entry<Integer,String> e:labels.entrySet()){int score=scores.getOrDefault(e.getKey(),0);if(text.length()>0)text.append("  ·  ");text.append(e.getValue()).append(": ").append(score);if(score>high){high=score;winner=e.getValue();tie=false;}else if(score==high)tie=true;}
   if(w.tick>=w.scene.seconds*SceneWorld.HZ-SceneWorld.HZ/2&&high>0)text=new StringBuilder(tie?"TIE":"WINNER: "+winner.toUpperCase(java.util.Locale.ROOT));
   t=t.replace("{contest}",text.toString());
  }return t;
 }
 void write(DataOutputStream d)throws IOException{validate();d.writeUTF(text);d.writeInt(color);d.writeInt(align);d.writeDouble(x);d.writeDouble(y);d.writeDouble(size);}
 static Caption read(DataInputStream d)throws IOException{Caption c=new Caption();c.text=d.readUTF();c.color=d.readInt();c.align=d.readInt();c.x=d.readDouble();c.y=d.readDouble();c.size=d.readDouble();c.validate();return c;}
}
