package com.saliall.simulationstudio;

import java.io.*;
import java.util.ArrayList;

/** Editable scene data only; pixels in the portrait canvas, degrees, seconds. */
public final class Scene {
 public enum Kind {BALL,RING,RECT,POLYGON,LINE,ARC,LASER,GENERATOR,FIELD,PORTAL,ZONE}
 public enum Mode {STATIC,DYNAMIC,KINEMATIC}
 public static final class Body {
  public long id;
  public Kind kind;
  public Mode mode;
  public Mechanics mechanics=new Mechanics();public Appearance style=new Appearance();public SoundStyle audio=new SoundStyle();
  public String name,group="";public double health=100;
  public double x=540,y=960,radius=60,w=230,h=80,thickness=18,angle=0,rotation=0,vx=0,vy=0,restitution=.95,gravityScale=1,mass=1,gap=42,sweep=180,spawnSpeed=520;
  public int sides=5,color=0xff2dd4bf,spawn=2;
  public boolean replaceOnExit=false,collision=true,sound=true;
  Body(long id,Kind kind){this.id=id;this.kind=kind;this.name=kind.name();mode=kind==Kind.BALL?Mode.DYNAMIC:Mode.STATIC;if(kind==Kind.RING){radius=400;color=0xffeef3ff;}if(kind==Kind.LINE)h=thickness;if(special()){mode=Mode.STATIC;collision=false;radius=100;}}
  public boolean special(){return kind.ordinal()>=Kind.LASER.ordinal();}
  public boolean curved(){return kind==Kind.RING||kind==Kind.ARC;}
  public boolean supportsDynamic(){return !curved()&&!special();}
  public Body copy(){Body b=new Body(id,kind);b.mode=mode;b.name=name;b.group=group;b.health=health;b.mechanics=mechanics.copy();b.style=style.copy();b.audio=audio.copy();b.x=x;b.y=y;b.radius=radius;b.w=w;b.h=h;b.thickness=thickness;b.angle=angle;b.rotation=rotation;b.vx=vx;b.vy=vy;b.restitution=restitution;b.gravityScale=gravityScale;b.mass=mass;b.gap=gap;b.sweep=sweep;b.spawnSpeed=spawnSpeed;b.sides=sides;b.color=color;b.spawn=spawn;b.replaceOnExit=replaceOnExit;b.collision=collision;b.sound=sound;return b;}
  public double extent(){if(special())return radius;switch(kind){case BALL:case POLYGON:return radius;case RING:case ARC:return radius+thickness*.5;case RECT:return Math.hypot(w,h)*.5;default:return w*.5+thickness*.5;}}
  void validate(){
   if(id<=0||name==null||name.length()>120||kind==null||mode==null||(!supportsDynamic()&&mode==Mode.DYNAMIC))throw new IllegalArgumentException("Invalid body");
   mechanics.validate();style.validate();audio.validate();if(group==null||group.length()>120)throw new IllegalArgumentException("Group");finite(health,0,10000);finite(x,-10000,10000);finite(y,-10000,10000);finite(radius,5,1000);finite(w,8,2000);finite(h,8,2000);finite(thickness,4,150);finite(angle,-1e6,1e6);finite(rotation,-360,360);finite(vx,-1500,1500);finite(vy,-1500,1500);finite(restitution,0,1);finite(gravityScale,-3,3);finite(mass,.1,100);finite(gap,0,350);finite(sweep,1,360);finite(spawnSpeed,0,1500);
   if(sides<3||sides>12||spawn<0||spawn>4)throw new IllegalArgumentException("Invalid shape settings");
  }
  void write(DataOutputStream d)throws IOException{
   d.writeLong(id);d.writeUTF(kind.name());d.writeUTF(mode.name());d.writeUTF(name);
   for(double v:new double[]{x,y,radius,w,h,thickness,angle,rotation,vx,vy,restitution,gravityScale,mass,gap,sweep,spawnSpeed})d.writeDouble(v);
   d.writeInt(sides);d.writeInt(color);d.writeInt(spawn);d.writeBoolean(replaceOnExit);d.writeBoolean(collision);d.writeBoolean(sound);
  }
  static Body read(DataInputStream d)throws IOException{
   Body b=new Body(d.readLong(),Kind.valueOf(d.readUTF()));b.mode=Mode.valueOf(d.readUTF());b.name=d.readUTF();
   b.x=d.readDouble();b.y=d.readDouble();b.radius=d.readDouble();b.w=d.readDouble();b.h=d.readDouble();b.thickness=d.readDouble();b.angle=d.readDouble();b.rotation=d.readDouble();b.vx=d.readDouble();b.vy=d.readDouble();b.restitution=d.readDouble();b.gravityScale=d.readDouble();b.mass=d.readDouble();b.gap=d.readDouble();b.sweep=d.readDouble();b.spawnSpeed=d.readDouble();
   b.sides=d.readInt();b.color=d.readInt();b.spawn=d.readInt();b.replaceOnExit=d.readBoolean();b.collision=d.readBoolean();b.sound=d.readBoolean();b.validate();return b;
  }
 }
 public final ArrayList<Caption> captions=new ArrayList<>();public Appearance backgroundStyle=new Appearance();public SoundStyle audio=new SoundStyle();public String backgroundAudio="";public double backgroundVolume=.4;
 public final ArrayList<Rule> rules=new ArrayList<>();
 public final ArrayList<Body> objects=new ArrayList<>();
 public long nextId=1, seed=2026;
 public double gravity=420;
 public int background=0xff101523,counterColor=0xffeef3ff,fps=60,seconds=10;
 public boolean sound=true,counter=true;
 public Body add(Kind k){Body b=new Body(nextId++,k);objects.add(b);return b;}
 public Body find(long id){for(Body b:objects)if(b.id==id)return b;return null;}
 public Body duplicate(long id){Body b=find(id);if(b==null)return null;Body q=b.copy();q.id=nextId++;q.x+=35;q.y+=35;q.name=b.name.length()>112?b.name.substring(0,112)+" copy":b.name+" copy";objects.add(objects.indexOf(b)+1,q);return q;}
 public void remove(long id){Body b=find(id);if(b!=null)objects.remove(b);}
 public void reorder(long id,int delta){Body b=find(id);int i=objects.indexOf(b);if(i<0)return;int n=Math.max(0,Math.min(objects.size()-1,i+delta));objects.remove(i);objects.add(n,b);}
 public Scene copy(){Scene s=new Scene();s.nextId=nextId;s.seed=seed;s.gravity=gravity;s.background=background;s.counterColor=counterColor;s.fps=fps;s.seconds=seconds;s.sound=sound;s.counter=counter;s.backgroundStyle=backgroundStyle.copy();s.audio=audio.copy();s.backgroundAudio=backgroundAudio;s.backgroundVolume=backgroundVolume;for(Caption c:captions)s.captions.add(c.copy());for(Body b:objects)s.objects.add(b.copy());for(Rule r:rules)s.rules.add(r.copy());return s;}
 static void finite(double v,double lo,double hi){if(!Double.isFinite(v)||v<lo||v>hi)throw new IllegalArgumentException("Invalid numeric value: "+v);}
 public void validate(){finite(gravity,-1800,1800);if((fps!=30&&fps!=60)||seconds<1||seconds>60||nextId<1||objects.size()>1000)throw new IllegalArgumentException("Invalid scene");backgroundStyle.validate();audio.validate();if(!backgroundAudio.matches("([0-9a-f]{64})?"))throw new IllegalArgumentException("Audio");finite(backgroundVolume,0,1);if(captions.size()>64)throw new IllegalArgumentException("Text limit");for(Caption c:captions)c.validate();if(rules.size()>RuleEngine.MAX_RULES)throw new IllegalArgumentException("Лимит правил");for(Rule r:rules)r.validate();java.util.HashSet<Long> ids=new java.util.HashSet<>();for(Body b:objects){b.validate();if(!ids.add(b.id)||b.id>=nextId)throw new IllegalArgumentException("Duplicate ID");}}
 public static Scene legacy(Config c){
  c.validate();Scene s=new Scene();s.seed=c.seed;s.gravity=c.gravity;s.fps=c.fps;s.seconds=c.seconds;s.sound=c.sound;s.counter=c.counter;s.background=c.background;s.counterColor=c.ringColor;
  Body ring=s.add(Kind.RING);ring.name="Кольцо";ring.mode=Mode.KINEMATIC;ring.radius=c.radius;ring.thickness=c.thickness;ring.gap=c.gap;ring.rotation=c.rotation;ring.color=c.ringColor;ring.restitution=c.restitution;ring.replaceOnExit=true;ring.spawn=c.spawn;ring.spawnSpeed=c.speed;
  World old=new World(c);for(World.Ball p:old.balls){Body b=s.add(Kind.BALL);b.name="Шар "+b.id;b.radius=c.ballRadius;b.color=c.ballColor;b.x=540+p.x;b.y=960+p.y;b.vx=p.vx;b.vy=p.vy;b.restitution=c.restitution;}
  return s;
 }
 void write(DataOutputStream d)throws IOException{validate();d.writeLong(nextId);d.writeLong(seed);d.writeDouble(gravity);d.writeInt(background);d.writeInt(counterColor);d.writeInt(fps);d.writeInt(seconds);d.writeBoolean(sound);d.writeBoolean(counter);d.writeInt(objects.size());for(Body b:objects)b.write(d);for(Body b:objects){d.writeUTF(b.group);d.writeDouble(b.health);}d.writeInt(rules.size());for(Rule r:rules)r.write(d);backgroundStyle.write(d);audio.write(d);d.writeUTF(backgroundAudio);d.writeDouble(backgroundVolume);for(Body b:objects){b.style.write(d);b.audio.write(d);}for(Rule r:rules){r.audio.write(d);d.writeInt(r.countThreshold);}d.writeInt(captions.size());for(Caption c:captions)c.write(d);for(Body b:objects)b.mechanics.write(d);}
 static Scene read(DataInputStream d,int version)throws IOException{Scene s=new Scene();s.nextId=d.readLong();s.seed=d.readLong();s.gravity=d.readDouble();s.background=d.readInt();s.counterColor=d.readInt();s.fps=d.readInt();s.seconds=d.readInt();s.sound=d.readBoolean();s.counter=d.readBoolean();int n=d.readInt();if(n<0||n>1000)throw new IOException("Invalid count");for(int i=0;i<n;i++)s.objects.add(Body.read(d));if(version>=2){for(Body b:s.objects){b.group=d.readUTF();b.health=d.readDouble();}int nr=d.readInt();if(nr<0||nr>RuleEngine.MAX_RULES)throw new IOException("Rule count");for(int i=0;i<nr;i++)s.rules.add(Rule.read(d));}if(version>=3){s.backgroundStyle=Appearance.read(d);s.audio=SoundStyle.read(d);s.backgroundAudio=d.readUTF();s.backgroundVolume=d.readDouble();for(Body b:s.objects){b.style=Appearance.read(d);b.audio=SoundStyle.read(d);}for(Rule r:s.rules){r.audio=SoundStyle.read(d);r.countThreshold=d.readInt();}int nc=d.readInt();if(nc<0||nc>64)throw new IOException("Text count");for(int i=0;i<nc;i++)s.captions.add(Caption.read(d));}if(version>=4)for(Body b:s.objects)b.mechanics=Mechanics.read(d);s.validate();return s;}
}

