package com.saliall.simulationstudio;

import java.util.*;
import java.util.function.BooleanSupplier;
import java.security.MessageDigest;
import java.nio.charset.StandardCharsets;

/** Offline recipe library. Each recipe is a complete, stable input to the existing SceneWorld. */
public final class GenerationStudio {
 public static final int VERSION=1;
 public enum Family {ESCAPE,DESTRUCTION,FILL,VERSUS,RACE,CHAIN,OPTICS,LOOP}
 public static final String[] LOCK_NAMES={"Геометрия","Количество","Палитра","Правила","Длительность","Скорость","Эффекты"};
 public static final class Recipe {
  public final Family family;public final long seed;public final int geometry,count,palette,behavior,seconds,speed,effects,fps;
  public Recipe(Family f,long seed,int g,int n,int p,int b,int sec,int sp,int fx,int fps){family=Objects.requireNonNull(f);this.seed=seed;geometry=g;count=n;palette=p;behavior=b;seconds=sec;speed=sp;effects=fx;this.fps=fps;
   if(g<0||g>15||n<0||n>11||p<0||p>7||b<0||b>15||sec<8||sec>30||sp<0||sp>11||fx<0||fx>2||(fps!=30&&fps!=60))throw new IllegalArgumentException("Invalid generation recipe");}
  public String key(){return VERSION+":"+family+":"+seed+":"+geometry+":"+count+":"+palette+":"+behavior+":"+seconds+":"+speed+":"+effects+":"+fps;}
  public static Recipe parse(String s){String[] p=s.split(":");if(p.length!=11||Integer.parseInt(p[0])!=VERSION)throw new IllegalArgumentException("Recipe version");return new Recipe(Family.valueOf(p[1]),Long.parseLong(p[2]),Integer.parseInt(p[3]),Integer.parseInt(p[4]),Integer.parseInt(p[5]),Integer.parseInt(p[6]),Integer.parseInt(p[7]),Integer.parseInt(p[8]),Integer.parseInt(p[9]),Integer.parseInt(p[10]));}
 }
 public static Recipe recipe(Family f,long seed,int seconds,int fps,int effects){Random r=new Random(seed);return new Recipe(f,seed,r.nextInt(16),r.nextInt(12),r.nextInt(8),r.nextInt(16),seconds,r.nextInt(12),effects,fps);}
 public static Recipe similar(Recipe p,long seed,int locks){Recipe r=recipe(p.family,seed,p.seconds,p.fps,p.effects);return new Recipe(p.family,seed,(locks&1)!=0?p.geometry:r.geometry,(locks&2)!=0?p.count:r.count,(locks&4)!=0?p.palette:r.palette,(locks&8)!=0?p.behavior:r.behavior,(locks&16)!=0?p.seconds:Math.max(8,Math.min(30,p.seconds+(int)Math.floorMod(seed,3)-1)),(locks&32)!=0?p.speed:r.speed,(locks&64)!=0?p.effects:(int)Math.floorMod(seed,3),p.fps);}
 public static final class Candidate{
  public final Recipe recipe;public final Scene scene;public final String title,description;public final long[] goals,racers;
  public final int target;public final double finishY;public final String exact,structure;public final int[] features;
  Candidate(Recipe r,Scene s,String title,String desc,long[] goals,long[] racers,int target,double finishY){
   recipe=r;scene=s;this.title=title;description=desc;this.goals=goals;this.racers=racers;this.target=target;this.finishY=finishY;
   exact=sha(json()); features=features(r,s);structure=structure(r,s);
  }
  public String json(){return ScenarioCodec.encode(title,scene);}
 }
 static final int[][] PALETTES={
 {0xff111722,0xff52f5ca,0xffffca65,0xfff783b8,0xff84bfff,0xffc7d7e9},
 {0xff161024,0xffbb95ff,0xffff8c64,0xff76e8d2,0xffffdc82,0xffdad4ff},
 {0xff102229,0xff00e0dd,0xffff7e67,0xfff5dd75,0xff9aa9ff,0xffcdf6f0},
 {0xff19191e,0xffffb85f,0xff76d9ff,0xffe6f4a1,0xffed91b3,0xfff2eae0},
 {0xff14231c,0xffa4ef80,0xffffc976,0xff74bfef,0xfff2a4d9,0xffd9f1d8},
 {0xff201a18,0xffffb78a,0xff69e4d2,0xffd0a6ff,0xfff5df79,0xfff9eee2},
 {0xff121a2f,0xff6faaff,0xffffdd75,0xffff80af,0xff5ceac4,0xffe1eaff},
 {0xff201224,0xffff86b7,0xff90e6ef,0xffd2f17e,0xffffb36a,0xfff0dff2}};
 static final class Builder{
  final Recipe p;final Scene s=new Scene();final int[] c;final ArrayList<Long> goal=new ArrayList<>(),runners=new ArrayList<>();int target;double finishY;String title,desc;
  Builder(Recipe p){this.p=p;c=PALETTES[p.palette];s.seed=p.seed;s.seconds=p.seconds;s.fps=p.fps;s.gravity=0;s.counter=false;s.background=c[0];s.audio.kind=SoundStyle.Kind.CLICK;s.audio.volume=.30;}
  Scene.Body body(Scene.Kind k,double x,double y,int color){Scene.Body b=s.add(k);b.x=x;b.y=y;b.color=color;b.sound=true;b.style.impact=p.effects>0;b.style.halo=p.effects==2&&k==Scene.Kind.BALL?7:0;return b;}
  Scene.Body ball(double x,double y,double rad,double vx,double vy,int col,String group){Scene.Body b=body(Scene.Kind.BALL,x,y,col);b.radius=rad;b.vx=vx;b.vy=vy;b.restitution=.99;b.group=group;b.style.trail=p.effects==2?.18:0;b.audio.kind=SoundStyle.Kind.NOTE;b.audio.volume=.25;return b;}
  Scene.Body line(double x,double y,double w,double angle,double thick,int col){Scene.Body b=body(Scene.Kind.LINE,x,y,col);b.w=w;b.angle=angle;b.thickness=thick;b.sound=false;return b;}
  void frame(double top,double bottom){line(540,top,960,0,18,c[5]);line(540,bottom,960,0,18,c[5]);line(60,(top+bottom)/2,bottom-top,90,18,c[5]);line(1020,(top+bottom)/2,bottom-top,90,18,c[5]);}
  void caption(String text,int y,int size,int col){Caption a=new Caption();a.text=text;a.x=540;a.y=y;a.size=size;a.color=col;s.captions.add(a);}
  Rule rule(Rule.Trigger t,Rule.Action a,String source,String other,String target){Rule r=new Rule();r.trigger=t;r.action=a;r.source=source;r.other=other;r.target=target;s.rules.add(r);return r;}
  Rule region(Rule.Trigger t,Rule.Action a,Scene.Body b,String target,double x,double y,double rad){Rule r=rule(t,a,"#"+b.id,"*",target);r.x=x;r.y=y;r.radius=rad;r.repeat=1;return r;}
  void stop(Scene.Body b,double x,double y,double radius){region(Rule.Trigger.ENTER,Rule.Action.SPEED,b,"event",x,y,radius).a=0;}
  long[] array(List<Long> v){return v.stream().mapToLong(Long::longValue).toArray();}
  Candidate done(){s.validate();return new Candidate(p,s,title,desc, array(goal),array(runners),target,finishY);}
  void text(String[] titles,String description,String tags){
   int v=(p.geometry*7+p.behavior*5+p.speed*3+p.count)%12;
   if(v<4)title=titles[v];else{String[] extra;
    switch(p.family){
     case ESCAPE:extra=new String[]{"Through "+target+" Spinning Rings","Escape "+target+" Rotating Rings","A Ball vs "+target+" Rings","The "+target+"-Ring Escape","Finding Gaps in "+target+" Rings","Can It Pass "+target+" Rings?","The Nested Ring Escape","Rotating Gaps Challenge"};break;
     case DESTRUCTION:extra=new String[]{"Can They Break "+goal.size()+" Blocks?","Ricochet vs "+goal.size()+" Blocks","Shattering a "+goal.size()+"-Block Grid","A Wall of "+goal.size()+" Color Blocks","Bouncing Balls Break Blocks","The Stepped Block Challenge","A Maze of Breakable Blocks","The Color Block Cascade"};break;
     case FILL:extra=new String[]{"Can "+(3+p.geometry%3)+" Emitters Fill the Arena?",""+(3+p.geometry%3)+" Streams of Color","The Growing Ball Arena","Filling an Obstacle Course","Neon Balls on the Rise","A Field of Growing Color","The Ball Fountain Challenge","Where Will the Balls Spread?"};break;
     case VERSUS:extra=new String[]{(2+p.geometry%2)+" Colors Take the Grid","Who Claims "+goal.size()+" Tiles?","The "+goal.size()+"-Tile Color Battle","Capture the Color Grid","Bouncing Teams Face Off","A Grid with No Fixed Winner","The Arena Color Contest","Which Team Claims the Tiles?"};break;
     case RACE:extra=new String[]{runners.size()+" Racers, One Finish Line","Race Through "+(2+p.geometry%2)+" Speed Gates","The "+runners.size()+"-Color Race","A Race with Speed Traps","Who Reaches the Finish?","Speed Boosts and Slowdowns","The Obstacle Sprint","A Race of Colored Balls"};break;
     case CHAIN:extra=new String[]{"The "+goal.size()+"-Ball Chain","One Push vs "+goal.size()+" Balls","Passing Momentum Along","The "+lanesFor(p)+"-Lane Chain","The Color Domino Effect","Momentum in Motion","A Chain from a Single Hit","Can the Chain Keep Going?"};break;
     case OPTICS:extra=new String[]{target+" Lasers, Rotating Mirrors","Tracing "+target+" Beams","Mirrors in Motion","Reflections in Motion","A Changing Laser Pattern","Follow the Colored Light","A Puzzle of Moving Mirrors","Rotating Reflections"};break;
     default:extra=new String[]{"The "+goal.size()+"-Ring Loop",""+goal.size()+" Rings in Motion","A Spinning Symmetry Pattern","The Nested Color Cycle","Perfectly Repeating Rings","Geometry on Repeat","Opposing Rings in Sync","Rhythms of Rotating Rings"};break;}
    title=extra[v-4];
   }desc=description+" "+tags;
  }
  int lanesFor(Recipe p){return 2+(p.geometry/4)%2;}

 }
 public static Candidate generate(Recipe p){Builder b=new Builder(p);switch(p.family){
 case ESCAPE:escape(b);break;case DESTRUCTION:destruction(b);break;case FILL:fill(b);break;case VERSUS:versus(b);break;case RACE:race(b);break;case CHAIN:chain(b);break;case OPTICS:optics(b);break;case LOOP:loop(b);break;default:throw new AssertionError();}
 return b.done();}
 static void escape(Builder b){
  Recipe p=b.p;int n=3+p.count%5;double radBall=22+(p.geometry%3)*3, gapSpacing=(448-102.0)/(n-1),thick=Math.min(16,gapSpacing*.23);double angle=(p.geometry%2==0?90:270)+(p.geometry%4-1.5)*7;
  double ux=Math.cos(Math.toRadians(angle)),uy=Math.sin(Math.toRadians(angle)),speed=460/(p.seconds*.73)+(p.speed-5)*1.3;
  // Analytic intersection of the straight initial trajectory with each circular wall.
  Scene.Body ball=b.ball(540,960,radBall,ux*speed,uy*speed,b.c[1],"runner");
  for(int i=0;i<n;i++){double r=102+i*gapSpacing,offset=(p.geometry%3==0?12*(i%2):0),cx=540+uy*offset,cy=960-ux*offset;
   Scene.Body wall=b.body(Scene.Kind.RING,cx,cy,b.c[1+i%4]);wall.radius=r;wall.thickness=thick;wall.mode=Scene.Mode.KINEMATIC;wall.rotation=(p.behavior%2==0?1:i%2==0?1:-1)*(10+(p.behavior%5)*5);wall.gap=Math.min(150,Math.max(45,Math.toDegrees(2*Math.asin(Math.min(.85,(radBall+thick+10)/r)))+2*Math.abs(wall.rotation)*(radBall+thick/2)/speed+18));double cross=Math.sqrt(r*r-offset*offset);
   double hitAngle=Math.toDegrees(Math.atan2(uy*cross+960-cy,ux*cross+540-cx));wall.angle=hitAngle-wall.rotation*cross/speed;
   b.goal.add(wall.id);double limit=r+thick/2+radBall+5;
   b.region(Rule.Trigger.EXIT,Rule.Action.DELETE,ball,"#"+wall.id,cx,cy,limit);b.region(Rule.Trigger.EXIT,Rule.Action.COUNTER,ball,"event",cx,cy,limit).a=1;Rule sound=b.region(Rule.Trigger.EXIT,Rule.Action.SOUND,ball,"event",cx,cy,limit);sound.a=.5;sound.audio.kind=SoundStyle.Kind.BELL;sound.audio.pitch=.8+i*.1;sound.audio.volume=.3;
  }
  b.stop(ball,540+ux*650,960+uy*650,65);b.target=n;
  b.caption("ESCAPE",160,82,b.c[5]);b.caption("{counter} / "+n,1780,82,b.c[1]);
  b.text(new String[]{"Escape the Spinning Rings","A Way Through Every Ring","The Rotating Ring Challenge","Can the Ball Break Free?"},"A ball searches for the gaps in rotating obstacles.","#Shorts #BallEscape #PhysicsSimulation #KINETORY");
 }
 static void destruction(Builder b){
  Recipe p=b.p;int lanes=3+p.geometry%3,rows=4+p.count%3;double width=920.0/lanes,dy=850.0/(rows-1);double base=(2*120+rows*1100)/(p.seconds*.78*rows)*rows/2;
  base=Math.max(360,Math.min(850,base)); b.line(540,1680,990,0,22,b.c[5]);b.line(540,300,990,0,22,b.c[5]);b.line(70,990,1380,90,16,b.c[5]);b.line(1010,990,1380,90,16,b.c[5]);
  for(int i=0;i<lanes;i++){
   double x=80+width*(i+.5);double sp=base*(.87+.09*i)+(p.speed-5)*12;
   Scene.Body runner=b.ball(x,1510,Math.min(39,width*.18),0,-sp,b.c[1+i%4],"breaker");
   int style=(p.geometry/3)%4,laneRows=rows+(style==1?i%2:style==2?Math.abs(i-lanes/2)%2:style==3?(i==lanes/2?1:0):0);double laneDy=850.0/(laneRows-1);for(int j=0;j<laneRows;j++){double y=1370-j*laneDy-(style==3?15*(i%2):0);Scene.Kind k=p.geometry%3==0||p.geometry%3==2&&j%2==0?Scene.Kind.POLYGON:Scene.Kind.RECT;
    Scene.Body block=b.body(k,x,y,b.c[1+(i+j*(p.behavior%2))%4]);block.w=width*(p.geometry%2==0?.64:.80)*(style==2&&j%2==0?.76:1);block.h=Math.min(82,laneDy*.38);block.radius=Math.min(width*.30,laneDy*.34);block.sides=4+(p.geometry/2)%4;
    if(k==Scene.Kind.POLYGON)block.angle=(j%2)*30;
    block.health=5+p.behavior%4*3;block.mechanics.destructible=true;block.mechanics.damage=100;block.style.stroke=2;block.style.outline=b.c[5];block.sound=true;b.goal.add(block.id);
   }
   if(i>0)b.line(80+width*i,990,1330,90,8,b.c[5]);
  }
  b.target=(int)Math.ceil(b.goal.size()*.65);b.caption("BREAK THE GRID",165,74,b.c[5]);b.caption(b.goal.size()+" BLOCKS",1800,60,b.c[1]);
  b.text(new String[]{"Break the Grid","The Ricochet Block Challenge","Can the Balls Clear the Wall?","Color Blocks vs Bouncing Balls"},"Colorful balls ricochet through a structure of breakable blocks.","#Shorts #Destruction #SatisfyingPhysics #KINETORY");
 }
 static void fill(Builder b){
  Recipe p=b.p;int emit=3+p.geometry%3,limit=6+p.count%4;double top=330,bottom=1660,rad=29+p.count%4*3;
  b.frame(top,bottom);for(int i=0;i<emit;i++){double x=130+(820.0/(emit-1))*i,y=(p.geometry%2==0?500+(i%2)*290:660+i*200.0/emit);
   Scene.Body g=b.body(Scene.Kind.GENERATOR,x,y,b.c[1+i%4]);g.angle=p.geometry%2==0?60+30*(i%3):i%2==0?20:160;g.spawnSpeed=160+p.speed*9;g.mechanics.interval=p.seconds*.75/limit;g.mechanics.limit=limit;g.mechanics.quantity=1;g.mechanics.particleRadius=rad;
   b.ball(x, y+120,rad, (i%2==0?1:-1)*145,180,b.c[1+i%4],"fill");
  }
  int ramps=2+p.geometry%4;for(int j=0;j<ramps;j++)b.line(260+560*(j%2),820+150*j,180+30*(p.geometry%3),(j%2==0?1:-1)*(18+7*(p.geometry%4)),15,b.c[5]);
  b.target=emit*(limit+1);
  if(p.behavior%4==0){Rule burst=b.rule(Rule.Trigger.ENTER,Rule.Action.MULTIPLY,"BALL","*","event");burst.x=540;burst.y=1120;burst.radius=200;burst.a=1;burst.repeat=4;burst.first=Rule.Condition.COUNT_BELOW;burst.threshold1=b.target;}
  else if(p.behavior%4==1){Scene.Body burst=b.ball(540,900,rad,190,70,b.c[4],"burst");Rule r=b.rule(Rule.Trigger.TIMER,Rule.Action.MULTIPLY,"*","*","@burst");r.period=p.seconds*.23;r.a=1;r.repeat=3;r.first=Rule.Condition.COUNT_BELOW;r.threshold1=b.target+10;}
  b.caption("FILL THE ARENA",160,75,b.c[5]);b.caption(p.behavior%4<2?"{balls} BALLS":"{balls} / "+b.target,1800,72,b.c[1]);
  b.text(new String[]{"How Full Can the Arena Get?","The Colorball Fill Challenge","Filling the Neon Arena","A Growing Field of Color"},"Watch the arena fill as new balls bounce around obstacles.","#Shorts #BallMultiplication #SatisfyingPhysics #KINETORY");
 }
 static void versus(Builder b){
  Recipe p=b.p;int teams=2+p.geometry%2,cols=4+p.geometry%2,rows=5+p.count%3;double dx=850.0/(cols-1),dy=920.0/(rows-1);b.frame(310,1690);
  for(int x=0;x<cols;x++)for(int y=0;y<rows;y++){Scene.Body tile=b.body(p.geometry%3==0?Scene.Kind.POLYGON:Scene.Kind.RECT,115+dx*x+(y%2==1&&p.geometry%4==0?15:0),530+y*dy,0xff536477);tile.w=Math.min(dx*.64,134);tile.h=Math.min(dy*.50,90);tile.radius=Math.min(dx*.28,dy*.29);tile.sides=4+p.geometry%3;tile.group="tile";tile.sound=true;b.goal.add(tile.id);}
  for(int i=0;i<teams;i++){String name="team"+i;int n=2+(p.behavior%3==0&&i==p.geometry%teams?1:0);for(int j=0;j<n;j++){double x=180+(720.0/(teams-1))*i+(j%2==0?-55:55);Scene.Body runner=b.ball(x,j==2?1550:420,28+p.count%3*3,(i==0?1:-1)*(125+j*55),(j==2?-1:1)*(230+p.speed*13+j*40),b.c[i+1],name);runner.name="Team "+(i+1);b.runners.add(runner.id);}
   Rule r=b.rule(Rule.Trigger.COLLISION,Rule.Action.COLOR,"@"+name,"@tile","other");r.color=b.c[i+1];
  }
  b.target=(int)Math.ceil(b.goal.size()*.35);b.caption("COLOR TAKEOVER",175,76,b.c[5]);b.caption("{contest}",1810,50,b.c[1]);
  b.text(new String[]{"Which Color Takes the Grid?","A Battle for the Color Grid","Color Takeover","Who Controls the Arena?"},"Competing teams claim tiles whenever they collide with them.","#Shorts #ColorBattle #PhysicsSimulation #KINETORY");
 }
 static void race(Builder b){
  Recipe p=b.p;int n=3+p.count%2;double lane=920.0/n;double finish=1530;b.finishY=finish;
  for(int i=0;i<=n;i++)b.line(80+lane*i,987,1375,90,12,b.c[5]);
  for(int i=0;i<n;i++){double x=80+lane*(i+.5),v=1140/(p.seconds*.78)*(0.94+i*.09)+(p.speed-5)*2;Scene.Body ball=b.ball(x,395,Math.min(43,lane*.17),0,v,b.c[i+1],"racer");ball.name="Racer "+(i+1);b.runners.add(ball.id);
   for(int g=0;g<2+p.geometry%2;g++){Scene.Body zone=b.body(Scene.Kind.ZONE,x,650+g*310+(i%2)*70,b.c[1+(i+g)%4]);zone.radius=75+p.count%3*8;zone.mechanics.speedFactor=((i+g+p.behavior)%3==0?.76:1.28+(p.geometry%3)*.10);zone.style.opacity=.6;
    if(g!=0&&p.geometry%2==1){Scene.Body pin=b.body(Scene.Kind.POLYGON,x+(i%2==0?-1:1)*(lane*.30),zone.y+100,b.c[5]);pin.radius=22;pin.sides=5;pin.mode=Scene.Mode.KINEMATIC;pin.rotation=65*(i%2==0?1:-1);}
   }
   if(p.geometry%4==2&&(i+p.behavior)%2==0){
    Scene.Body in=b.body(Scene.Kind.PORTAL,x,860+(i%2)*100,b.c[i+1]),out=b.body(Scene.Kind.PORTAL,x,1110+(i%2)*90,b.c[i+1]);
    in.radius=47;out.radius=38;in.angle=out.angle=90;in.mechanics.portalTarget=out.id;out.mechanics.portalTarget=in.id;
   }
   for(int j=0;j<4;j++){Scene.Body marker=b.body(Scene.Kind.RECT,80+lane*i+lane*(j+.5)/4,finish,((i+j)%2==0?b.c[5]:b.c[0]));marker.w=lane/4;marker.h=26;marker.collision=false;}
   b.stop(ball,x,1600,70);b.region(Rule.Trigger.ENTER,Rule.Action.COUNTER,ball,"event",x,1600,70).a=1;
  }
  b.target=n;b.caption("SPEED GATE RACE",170,75,b.c[5]);b.caption("{race} · {counter} / "+n,1800,60,b.c[1]);
  b.text(new String[]{"Which Color Wins the Race?","The Speed Gate Race","Race Through the Speed Gates","Pick Your Racer"},"Different speed gates change the race. Pick a racer and watch the finish.","#Shorts #BallRace #PhysicsSimulation #KINETORY");
 }
 static void chain(Builder b){
  Recipe p=b.p;int type=p.geometry%4,lanes=2+(p.geometry/4)%2,baseN=6+p.count%4;double lane=860.0/lanes;
  b.frame(310,1670);long first=0;int target=0;
  for(int l=0;l<lanes;l++){int n=type==2?baseN+(l%2):baseN;double dir=l%2==0?1:-1,ux=type==1?dir:type==3?.18*dir:0,uy=type==1?0:Math.sqrt(1-ux*ux)*dir;
   double length=type==1?780: type==2?1050+80*(l%2):1150,spacing=length/(n-1),radius=Math.min(41,spacing*.29),speed=(spacing-2*radius)*(n-1)/(p.seconds*.72)+(p.speed-5)*2;
   double cx=type==1?540:110+lane*(l+.5),cy=type==1?540+l*(900.0/Math.max(1,lanes-1)):980;
   Scene.Body prev=null;double heading=Math.toDegrees(Math.atan2(uy,ux));
   for(int j=0;j<n;j++){double distance=-length/2+j*spacing,x=cx+ux*distance,y=cy+uy*distance;
    Scene.Body ball=b.ball(x,y,radius,j==0&&l==0?speed*ux:0,j==0&&l==0?speed*uy:0,j==0?b.c[l+1]:0xff536477,"chain");ball.restitution=.999;b.goal.add(ball.id);
    if(j==0){if(l==0)first=ball.id;else{Rule r=b.rule(Rule.Trigger.COLLISION,Rule.Action.SPEED,"#"+first,"*","#"+ball.id);r.a=speed*(.9+.08*l);r.repeat=1;Rule d=b.rule(Rule.Trigger.COLLISION,Rule.Action.DIRECTION,"#"+first,"*","#"+ball.id);d.a=heading;d.repeat=1;}}
    if(prev!=null){Rule r=b.rule(Rule.Trigger.COLLISION,Rule.Action.COLOR,"#"+prev.id,"#"+ball.id,"other");r.color=b.c[l+1];r.repeat=1;Rule k=b.rule(Rule.Trigger.COLLISION,Rule.Action.COUNTER,"#"+prev.id,"#"+ball.id,"event");k.a=1;k.repeat=1;}
    prev=ball;
   }
   if(l>0&&type!=1)b.line(110+lane*l,990,1330,90,13,b.c[5]);
   if(l>0&&type==1)b.line(540,(cy+(540+(l-1)*(900.0/Math.max(1,lanes-1))))/2,940,0,13,b.c[5]);
   target+=n-1;
  }b.target=target;b.caption("CHAIN REACTION",170,78,b.c[5]);b.caption("{counter} / "+b.target,1800,75,b.c[1]);
  b.text(new String[]{"One Hit Starts a Chain","The Color Chain Reaction","A Tiny Push, a Long Chain","Pass the Color Along"},"One moving ball passes momentum and color through a chain of waiting balls.","#Shorts #ChainReaction #PhysicsSimulation #KINETORY");
 }
 static void optics(Builder b){
  Recipe p=b.p;int emit=2+p.count%3;for(int i=0;i<emit;i++){double x=180+620.0*i/Math.max(1,emit-1);Scene.Body laser=b.body(Scene.Kind.LASER,x,430,b.c[1+i%4]);laser.angle=90;laser.mechanics.bounces=8;
   Scene.Body mirror=b.line(x,780+(i%2)*220,165+p.geometry%3*25,35+p.geometry%4*7,20,b.c[5]);mirror.mode=Scene.Mode.KINEMATIC;mirror.rotation=(i%2==0?1:-1)*(12+p.speed*2);mirror.mechanics.optic=p.behavior%3==0?Mechanics.Optic.SPLIT:Mechanics.Optic.REFLECT;b.goal.add(mirror.id);Rule sound=b.rule(Rule.Trigger.COLLISION,Rule.Action.SOUND,"#"+laser.id,"#"+mirror.id,"event");sound.a=.35;sound.audio.kind=SoundStyle.Kind.BELL;sound.audio.volume=.2;}
  Scene.Body boundary=b.line(540,1550,930,0,20,b.c[5]);boundary.mechanics.optic=Mechanics.Optic.REFLECT;
  b.target=emit;b.caption("LASER MIRRORS",170,80,b.c[5]);b.caption("LIGHT IN MOTION",1800,52,b.c[1]);
  b.text(new String[]{"Light Through Spinning Mirrors","The Laser Mirror Puzzle","Bending Beams of Color","A Dance of Laser Beams"},"Rotating mirrors redirect colored beams into changing patterns.","#Shorts #LaserPhysics #Optics #KINETORY");
 }
 static void loop(Builder b){
  Recipe p=b.p;int n=5+p.count%5;double r=290+p.geometry%4*38;double rotation=360.0*(1+p.behavior%2)/p.seconds;for(int i=0;i<n;i++){Scene.Body ring=b.body(Scene.Kind.RING,540,960,b.c[1+i%4]);ring.radius=95+i*(r-95)/(n-1);ring.thickness=Math.min(14,(r-95)/(n-1)*.52);ring.gap=42+p.geometry%4*18;ring.angle=i*360.0/n*(p.behavior%2==0?1:2);ring.mode=Scene.Mode.KINEMATIC;ring.rotation=(i%2==0?1:-1)*rotation;ring.collision=false;ring.sound=false;b.goal.add(ring.id);}
  b.target=n;Rule sound=b.rule(Rule.Trigger.TIMER,Rule.Action.SOUND,"*","*","event");sound.period=p.seconds/(2.0*n);sound.a=.2;sound.audio.kind=SoundStyle.Kind.NOTE;sound.audio.volume=.25;b.caption("GEOMETRY IN MOTION",165,66,b.c[5]);b.text(new String[]{"Spinning Geometry in Sync","The Infinite Ring Pattern","Symmetry in Motion","A Seamless Color Cycle"},"Counter-rotating rings create a repeating geometric pattern.","#Shorts #SatisfyingLoop #Geometry #KINETORY");
 }
 static String sha(String data){try{byte[] hash=MessageDigest.getInstance("SHA-256").digest(data.getBytes(StandardCharsets.UTF_8));StringBuilder out=new StringBuilder();for(byte x:hash)out.append(String.format(Locale.ROOT,"%02x",x&255));return out.toString();}catch(Exception e){throw new AssertionError(e);}}
 static String structure(Recipe p,Scene s){
  StringBuilder out=new StringBuilder(p.family.name());
  for(Scene.Body b:s.objects)out.append('|').append(b.kind).append(':').append(b.mode).append(':').append(Math.round(b.x/45)).append(',').append(Math.round(b.y/45)).append(',').append(Math.round(b.radius/12)).append(',').append(Math.round(b.w/25)).append(',').append(Math.round(b.h/25)).append(',').append(Math.round(b.gap/10)).append(',').append(Math.round(b.angle/25)).append(',').append(Math.signum(b.rotation)).append(',').append(b.sides).append(',').append(b.group).append(',').append(b.mechanics.optic).append(',').append(b.mechanics.destructible).append(',').append(b.mechanics.limit).append(',').append(Math.round(b.mechanics.speedFactor*4));
  for(Rule r:s.rules)out.append('|').append(r.trigger).append(':').append(r.action).append(':').append(r.source).append(':').append(r.other).append(':').append(r.target).append(':').append(r.repeat);
  return sha(out.toString());
 }
 static int[] features(Recipe p,Scene s){
  // Palette, title, raw seed and small speed perturbations are excluded.
  int[] f=new int[32];for(Scene.Body b:s.objects){f[b.kind.ordinal()]++;if(b.mode==Scene.Mode.DYNAMIC)f[11]++;if(b.mode==Scene.Mode.KINEMATIC)f[12]++;if(b.mechanics.destructible)f[13]++;if(b.kind==Scene.Kind.BALL)f[14]+=(int)Math.round(b.radius/12);if(b.kind==Scene.Kind.RING)f[15]+=(int)Math.round(b.radius/45);if(b.kind==Scene.Kind.GENERATOR)f[16]+=b.mechanics.limit;if(b.kind==Scene.Kind.ZONE)f[17]+=(int)Math.round(b.mechanics.speedFactor*2);if(b.x<540)f[18]++;if(b.y<960)f[19]++;if(b.rotation>0)f[20]++;if(b.rotation<0)f[21]++;}
  for(Rule r:s.rules){f[22+r.action.ordinal()%7]++;}
  f[29]=p.geometry%4;f[30]=p.behavior%4;f[31]=s.seconds/4;return f;
 }
 public static boolean near(Candidate a,Candidate b){return a.recipe.family==b.recipe.family&&near(a.features,b.features);}
 public static boolean near(int[] x,int[] y){double sum=0;int different=0;for(int i=0;i<x.length;i++){int d=Math.abs(x[i]-y[i]);if(d!=0)different++;sum+=d/(double)Math.max(1,Math.max(x[i],y[i]));}return different<=1||sum<1.15;}
 public static final class Result{
  public final boolean pass;public final String reason;public final double progress,firstAction,idle,offscreen;public final int peak,events,collisions;public final long fingerprint;public final int dynamics;
  Result(boolean ok,String r,double g,double first,double idle,double off,int peak,int events,int contacts,long hash,int dyn){pass=ok;reason=r;progress=g;firstAction=first;this.idle=idle;offscreen=off;this.peak=peak;this.events=events;collisions=contacts;fingerprint=hash;dynamics=dyn;}
 }
 public static Result inspect(Candidate c,boolean optional,BooleanSupplier stop){
  SceneWorld w=new SceneWorld(c.scene);int ticks=c.scene.seconds*SceneWorld.HZ;HashSet<Long> goals=new HashSet<>();for(long id:c.goals)goals.add(id);
  HashSet<Long> achieved=new HashSet<>(),finish=new HashSet<>();HashSet<Integer> bins=new HashSet<>();int[] ev={0,0,0};long[] last={0};w.diagnostic=(tick,type,a,b,related,detail,value)->{
   if(type.equals("COLLISION"))ev[1]++;
   if(type.equals("DESTROY")||type.equals("RING_EXIT")||type.equals("OPTICAL")){long id=type.equals("RING_EXIT")?a:b;if(goals.contains(id)){achieved.add(id);bins.add((int)(tick/SceneWorld.HZ));ev[0]++;last[0]=tick;}}
   if(type.equals("CREATE")||type.equals("MULTIPLY")||type.equals("RULE_EXECUTE")){ev[0]++;last[0]=tick;}
   if(type.equals("LIMIT")&&(detail.equals("body_capacity")||detail.contains("budget")||detail.contains("queue")))ev[2]++;
  };
  int peak=w.bodies.size(),highestBalls=w.ballCount(),occupancy=0,finalOccupancy=0,painted=0,winner=0;double first=-1,idle=0,longest=0,offtime=0,maxoff=0;double progress=0;int dynamics=0,leader=-1,leadChanges=0;
  Map<Long,double[]> previous=new HashMap<>();for(Scene.Body b:w.bodies)previous.put(b.id,new double[]{b.x,b.y,b.angle,b.color});
  for(int i=0;i<ticks&&!w.stopped;i++){if((i&31)==0&&stop.getAsBoolean())return new Result(false,"cancel",0,0,0,0,peak,ev[0],ev[1],0,0);
   w.step(null);peak=Math.max(peak,w.bodies.size());highestBalls=Math.max(highestBalls,w.ballCount());if(i%30!=29&&i!=ticks-1)continue;
   boolean moved=false;int mobile=0,off=0;HashSet<Integer> cells=new HashSet<>();Map<Integer,Integer> scores=new HashMap<>();painted=0;double best=-1e9;int current=-1;
   Map<Long,double[]> next=new HashMap<>();for(Scene.Body o:w.bodies){
    if(o.mode!=Scene.Mode.STATIC){mobile++;if(o.x< -o.extent()||o.x>1080+o.extent()||o.y< -o.extent()||o.y>1920+o.extent())off++;double[] old=previous.get(o.id);if(old==null||Math.hypot(o.x-old[0],o.y-old[1])>=2||Math.abs(o.angle-old[2])>=2)moved=true;}
    if(o.kind==Scene.Kind.BALL&&o.x>=60&&o.x<=1020&&o.y>=330&&o.y<=1660)cells.add(Math.min(3,(int)((o.x-60)/240))+4*Math.min(5,(int)((o.y-330)/222)));
    if(o.group.equals("tile")&&o.color!=0xff536477){painted++;scores.merge(o.color,1,Integer::sum);}
    if(c.recipe.family==Family.RACE&&o.group.equals("racer")){if(o.y>=c.finishY)finish.add(o.id);if(o.y>best){best=o.y;current=(int)o.id;}}
    double[] old=previous.get(o.id);if(old!=null&&old[3]!=o.color)moved=true;next.put(o.id,new double[]{o.x,o.y,o.angle,o.color});
   }
   if(next.size()!=previous.size()||last[0]>i-30)moved=true;previous=next;occupancy=Math.max(occupancy,cells.size());finalOccupancy=cells.size();
   int max=0,second=0;for(int points:scores.values())if(points>max){second=max;max=points;}else second=Math.max(second,points);winner=max>second?max:0;
   if(current!=-1&&leader!=-1&&current!=leader)leadChanges++;if(current!=-1)leader=current;
   if(moved){if(first<0)first=(i-29)/(double)SceneWorld.HZ;idle=0;dynamics++;}else{idle+=.125;longest=Math.max(longest,idle);}
   if(mobile>0&&off>mobile*.35){offtime+=.125;maxoff=Math.max(maxoff,offtime);}else offtime=0;
  }
  boolean goal=false;switch(c.recipe.family){
   case ESCAPE:progress=achieved.size()/(double)c.target;goal=achieved.size()>=c.target;break;
   case DESTRUCTION:progress=achieved.size()/(double)Math.max(1,c.goals.length);goal=achieved.size()>=c.target;break;
   case FILL:progress=Math.min(1,highestBalls/(double)c.target)*Math.min(1,occupancy/13.0);goal=highestBalls>=c.target&&finalOccupancy>=12&&occupancy>=13;break;
   case VERSUS:progress=painted/(double)c.goals.length;goal=painted>=c.target&&winner>0;break;
   case RACE:progress=finish.size()/(double)c.target;goal=finish.size()>=c.target&&leadChanges>0;break;
   case CHAIN:progress=w.counter/(double)c.target;goal=w.counter>=Math.ceil(c.target*.75);break;
   case OPTICS:progress=achieved.size()/(double)c.target;goal=achieved.size()>=c.target&&ev[0]>c.target;break;
   case LOOP:progress=1;goal=true;for(Scene.Body b:c.scene.objects){Scene.Body z=w.body(b.id);if(z==null||Math.abs(Math.IEEEremainder(z.angle-b.angle,360))>1||Math.hypot(z.x-b.x,z.y-b.y)>1){goal=false;progress=0;break;}}break;
  }
  String reason="OK";if(w.capacityReached||ev[2]>0||peak>220||ev[1]>9000)reason="capacity";else if(w.stopped&&w.tick<ticks)reason="early stop";else if(maxoff>=1.5)reason="offscreen";else if(!goal)reason="goal";else if(optional&&(first<0||first>3||longest>4))reason="idle";
  return new Result(reason.equals("OK"),reason,progress,first,longest,maxoff,peak,ev[0],ev[1],w.fingerprint(),dynamics);
 }
}
