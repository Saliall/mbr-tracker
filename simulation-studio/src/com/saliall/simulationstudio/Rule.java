package com.saliall.simulationstudio;
import java.io.*;
/** Declarative event rule. Source and recipient selectors: "*" all, "#id", "@group", or shape name. */
public final class Rule {
 public enum Trigger {START,COLLISION,ENTER,EXIT,TIME,COUNT,TIMER}
 public enum Action {CREATE,MULTIPLY,DELETE,COLOR,SIZE,SPEED,DIRECTION,GRAVITY,ROTATION,DAMAGE,SOUND,COUNTER,STOP}
 public enum Condition {ALWAYS,SPEED_ABOVE,COUNT_ABOVE,COUNT_BELOW,TIME_ABOVE,STRENGTH_ABOVE}
 public SoundStyle audio=new SoundStyle();
 public String name="Правило",source="*",other="*",target="event";
 public Trigger trigger=Trigger.COLLISION;public Action action=Action.COLOR;
 public Condition first=Condition.ALWAYS,second=Condition.ALWAYS;public boolean any=false;
 public double a=1,b=1,x=540,y=960,radius=200,period=1,delay=0,chance=1,threshold1=0,threshold2=0;
 public int countThreshold=-1;public int repeat=0,color=0xfffb923c;public Scene.Kind kind=Scene.Kind.BALL;
 public Rule copy(){Rule r=new Rule();r.audio=audio.copy();r.name=name;r.source=source;r.other=other;r.target=target;r.trigger=trigger;r.action=action;r.first=first;r.second=second;r.any=any;r.a=a;r.b=b;r.x=x;r.y=y;r.radius=radius;r.period=period;r.delay=delay;r.chance=chance;r.threshold1=threshold1;r.threshold2=threshold2;r.repeat=repeat;r.countThreshold=countThreshold;r.color=color;r.kind=kind;return r;}
 static boolean matches(String s,Scene.Body b){if(b==null)return false;if(s.equals("*"))return true;if(s.startsWith("#"))return s.equals("#"+b.id);if(s.startsWith("@"))return s.substring(1).equals(b.group);return s.equalsIgnoreCase(b.kind.name());}
 void validate(){audio.validate();for(String s:new String[]{name,source,other,target})if(s==null||s.length()>120)throw new IllegalArgumentException("Invalid rule selector");for(double v:new double[]{a,b,x,y,threshold1,threshold2})Scene.finite(v,-10000,10000);Scene.finite(radius,1,2000);Scene.finite(period,1.0/240,3600);Scene.finite(delay,0,3600);Scene.finite(chance,0,1);if(countThreshold < -1 || countThreshold>1000)throw new IllegalArgumentException("Count threshold");if(repeat<0||repeat>100000)throw new IllegalArgumentException("Invalid repeat count");}
 void write(DataOutputStream d)throws IOException{validate();for(String s:new String[]{name,source,other,target,trigger.name(),action.name(),first.name(),second.name(),kind.name()})d.writeUTF(s);d.writeBoolean(any);for(double v:new double[]{a,b,x,y,radius,period,delay,chance,threshold1,threshold2})d.writeDouble(v);d.writeInt(repeat);d.writeInt(color);}
 static Rule read(DataInputStream d)throws IOException{Rule r=new Rule();r.name=d.readUTF();r.source=d.readUTF();r.other=d.readUTF();r.target=d.readUTF();r.trigger=Trigger.valueOf(d.readUTF());r.action=Action.valueOf(d.readUTF());r.first=Condition.valueOf(d.readUTF());r.second=Condition.valueOf(d.readUTF());r.kind=Scene.Kind.valueOf(d.readUTF());r.any=d.readBoolean();r.a=d.readDouble();r.b=d.readDouble();r.x=d.readDouble();r.y=d.readDouble();r.radius=d.readDouble();r.period=d.readDouble();r.delay=d.readDouble();r.chance=d.readDouble();r.threshold1=d.readDouble();r.threshold2=d.readDouble();r.repeat=d.readInt();r.color=d.readInt();r.validate();return r;}
}
