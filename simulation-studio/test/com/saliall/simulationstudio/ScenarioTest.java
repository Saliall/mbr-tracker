package com.saliall.simulationstudio;
import java.io.*;
import java.nio.file.*;
import java.util.*;

public final class ScenarioTest {
 static void check(boolean yes,String message){if(!yes)throw new AssertionError(message);}
 static byte[] binary(Scene s)throws Exception{ByteArrayOutputStream b=new ByteArrayOutputStream();try(DataOutputStream d=new DataOutputStream(b)){s.write(d);}return b.toByteArray();}
 static void expect(String json,String path){try{ScenarioCodec.decode(json,h->false);throw new AssertionError("Accepted invalid "+json);}catch(IllegalArgumentException ex){check(ex.getMessage().contains(path),"Expected "+path+" got "+ex.getMessage());}}
 static void hashEvent(long[] state,SceneWorld.Event e){state[0]=state[0]*31+e.tick;state[0]=state[0]*31+e.type.ordinal();state[0]=state[0]*31+e.source;state[0]=state[0]*31+e.target;state[0]=state[0]*31+Double.doubleToLongBits(e.strength);state[1]++;}
 static void TemplateCheck(Scene rich,String hash)throws Exception{String json=ScenarioCodec.encode("Full",rich);Scene copy=ScenarioCodec.decode(json,h->h.equals(hash)).scene;check(Arrays.equals(binary(rich),binary(copy)),"full-field binary equality");expect(json,"$.audio.asset");}
 public static void main(String[] args)throws Exception{
  String basic="{\"format\":\"simulation-studio\",\"version\":1,\"name\":\"Test\",\"objects\":[{\"kind\":\"BALL\",\"id\":1}]}";
  ScenarioCodec.Template b=ScenarioCodec.decode("```json\n"+basic+"\n```",h->false);
  check(b.scene.objects.get(0).radius==60&&b.scene.fps==60&&b.scene.nextId==2,"defaults");
  check(Arrays.equals(binary(b.scene),binary(ScenarioCodec.decode(ScenarioCodec.encode(b.name,b.scene),h->false).scene)),"minimal roundtrip");
  expect(basic.replace("\"version\":1","\"version\":2"),"$.version");
  expect(basic.replace("\"id\":1","\"id\":1,\"radius\":1001"),"$.objects[0].radius");
  expect(basic.replace("\"id\":1","\"id\":1,\"x\":\"5\""),"$.objects[0].x");
  expect(basic.replace("\"id\":1","\"id\":1,\"radius\":12,\"radius\":14"),"$.objects[0].radius");
  expect(basic.replace("\"id\":1","\"id\":1,\"surprise\":0"),"$.objects[0].surprise");
  expect(basic.replace("\"id\":1","\"id\":1,\"color\":\"red\""),"$.objects[0].color");
  expect(basic.replace("\"kind\":\"BALL\"","\"kind\":\"PORTAL\",\"mechanics\":{\"portalTarget\":2}"),"$.objects[0].mechanics.portalTarget");
  expect(basic.replace("\"id\":1","\"id\":1,\"audio\":{\"kind\":\"CUSTOM\",\"asset\":\"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\"}"),"$.objects[0].audio.asset");
  expect(basic.replace("\"id\":1","\"id\":1,\"mode\":\"DYNAMIC\"").replace("\"BALL\"","\"RING\""),"$.objects[0].mode");
  expect(basic.replace("\"id\":1","\"id\":1,\"x\":1e999"),"$.objects[0].x");
  expect(basic+" trailing","$");
  expect(basic.replace("\"id\":1","\"id\":1,\"id\":1"),"$.objects[0].id");
  expect(basic.replace("\"id\":1","\"id\":1},{\"kind\":\"BALL\",\"id\":1"),"$.objects[1].id");
  expect(basic.replace("\"id\":1","\"id\":1").replace("]}","],\"rules\":[{\"source\":\"#9\"}]}"),"$.rules[0].source");
  expect(new String(new char[ScenarioCodec.MAX_CHARS+1]).replace('\0',' '),"$");
  expect("{\"format\":\"simulation-studio\",\"version\":1,\"objects\":["+String.join("",Collections.nCopies(25,"["))+"0"+String.join("",Collections.nCopies(25,"]"))+"]}","$");
  int count=0;try(java.util.stream.Stream<Path> paths=Files.list(Paths.get("scenarios"))){for(Path f:(Iterable<Path>)paths.filter(p->p.toString().endsWith(".json")).sorted()::iterator){
   String json=new String(Files.readAllBytes(f),java.nio.charset.StandardCharsets.UTF_8);ScenarioCodec.Template t=ScenarioCodec.decode(json,h->false);
   String encoded=ScenarioCodec.encode(t.name,t.scene);ScenarioCodec.Template back=ScenarioCodec.decode(encoded,h->false);
   check(Arrays.equals(binary(t.scene),binary(back.scene)),"binary roundtrip "+f);
   check(encoded.equals(ScenarioCodec.encode(back.name,back.scene)),"canonical roundtrip "+f);
   SceneWorld a=new SceneWorld(t.scene),c=new SceneWorld(back.scene);final long[] eventA={0,0},eventB={0,0};
   for(int i=0;i<t.scene.seconds*SceneWorld.HZ;i++){a.step(e->hashEvent(eventA,e));c.step(e->hashEvent(eventB,e));
    if(f.getFileName().toString().startsWith("05-")&&i+1==4*SceneWorld.HZ)check(a.scene.gravity==-660,"timed gravity reversal");
   }
   check(a.fingerprint()==c.fingerprint()&&a.counter==c.counter&&a.stopped==c.stopped&&a.scene.gravity==c.scene.gravity&&Arrays.equals(eventA,eventB),"deterministic "+f);
   check(a.bodies.size()==c.bodies.size(),"runtime count");for(int i=0;i<a.bodies.size();i++){Scene.Body x=a.bodies.get(i),y=c.bodies.get(i);check(x.color==y.color&&x.radius==y.radius&&x.health==y.health&&x.vx==y.vx&&x.vy==y.vy,"runtime state "+f);}
   if(f.getFileName().toString().startsWith("01-"))check(a.counter>0&&eventA[1]>0,"authored impacts and counter");
   if(f.getFileName().toString().startsWith("10-"))check(a.stopped&&a.tick==14L*SceneWorld.HZ,"authored timed stop");
   for(Scene.Body obj:a.bodies)check(Double.isFinite(obj.x+obj.y+obj.vx+obj.vy),"finite "+f);
   System.out.println("SCENARIO_OK "+f.getFileName()+" objects="+t.scene.objects.size()+" runtime="+a.bodies.size()+" ticks="+a.tick+" events="+eventA[1]);count++;
  }}
  check(count>=10,"ten independent scenarios");
  // Existing data model and all built-in type-dependent defaults must be preserved, too.
  for(int i=0;i<Templates.NAMES.length;i++){Scene s=Templates.make(i);Scene q=ScenarioCodec.decode(ScenarioCodec.encode("Built-in",s),h->false).scene;check(Arrays.equals(binary(s),binary(q)),"builtin "+i);}
  // Every persisted field, including normally dormant fields and raw alpha/negative zero.
  Scene rich=new Scene();rich.nextId=88;rich.seed=Long.MIN_VALUE;rich.gravity=-725;rich.background=0x90223344;rich.counterColor=0xff112233;rich.counter=false;rich.sound=false;rich.fps=30;rich.seconds=17;rich.backgroundVolume=.25;rich.backgroundStyle.gradient=true;rich.backgroundStyle.second=0xffabcdee;
  String hash="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";rich.backgroundAudio=hash;rich.audio.kind=SoundStyle.Kind.CUSTOM;rich.audio.asset=hash;rich.audio.pitch=.8;rich.audio.volume=.6;
  Scene.Body x=rich.add(Scene.Kind.LINE);x.mode=Scene.Mode.DYNAMIC;x.name="Кавычки \" и \n";x.group="g";x.health=11;x.x=-10;x.y=40;x.radius=25;x.w=220;x.h=60;x.thickness=9;x.angle=33;x.rotation=-32;x.vx=-0.0;x.vy=22;x.restitution=.5;x.gravityScale=-1;x.mass=8;x.gap=12;x.sweep=250;x.spawnSpeed=240;x.sides=7;x.color=0x12345678;x.spawn=3;x.replaceOnExit=true;x.collision=false;x.sound=false;
  x.style.gradient=true;x.style.cycle=true;x.style.impact=true;x.style.opacity=.3;x.style.stroke=2;x.style.halo=10;x.style.trail=2.7;x.style.fade=3;x.style.second=0xff888888;x.style.outline=0xff123456;x.style.glow=0xff654321;
  x.audio.kind=SoundStyle.Kind.BELL;x.audio.volume=.3;x.audio.pitch=1.5;x.audio.asset=hash;
  x.mechanics.optic=Mechanics.Optic.SPLIT;x.mechanics.field=Mechanics.Field.GRAVITY;x.mechanics.strength=-800;x.mechanics.interval=.3;x.mechanics.particleRadius=15;x.mechanics.splitAngle=33;x.mechanics.speedFactor=2;x.mechanics.damage=12;x.mechanics.quantity=3;x.mechanics.limit=30;x.mechanics.bounces=21;x.mechanics.particles=true;x.mechanics.destructible=true;
  Scene.Body portal=rich.add(Scene.Kind.PORTAL),other=rich.add(Scene.Kind.PORTAL);portal.mechanics.portalTarget=other.id;
  Rule rule=new Rule();rule.name="All fields";rule.trigger=Rule.Trigger.ENTER;rule.action=Rule.Action.MULTIPLY;rule.source="#"+x.id;rule.other="LINE";rule.target="@g";rule.first=Rule.Condition.COUNT_ABOVE;rule.second=Rule.Condition.TIME_ABOVE;rule.any=true;rule.a=2;rule.b=3;rule.x=50;rule.y=70;rule.radius=99;rule.period=.5;rule.delay=.2;rule.chance=.7;rule.threshold1=2;rule.threshold2=1;rule.countThreshold=9;rule.repeat=7;rule.color=0xaa123456;rule.kind=Scene.Kind.ZONE;rule.audio.kind=SoundStyle.Kind.NOTE;rule.audio.volume=.4;rich.rules.add(rule);
  Caption caption=new Caption();caption.text="LABEL {gravity}";caption.align=2;caption.color=0xff112233;caption.x=500;caption.y=70;caption.size=40;rich.captions.add(caption);
  rich.nextId+=50;
  TemplateCheck(rich,hash);
  ProjectBook original=new ProjectBook(b.scene);byte[] old=original.encode();ProjectBook candidate=original.withCreated("Imported",rich);check(original.projects.size()==1&&Arrays.equals(old,original.encode())&&candidate.projects.size()==2,"transaction candidate nonmutating");
  check(ProjectBook.decode(candidate.encode()).current().scene.nextId==rich.nextId,"v4 storage");
  System.out.println("SCENARIO_TEST_OK "+count+" authored templates, 15 existing templates, exact binary roundtrip, deterministic physics and invalid input");
 }
}
