package com.saliall.simulationstudio;
public final class Templates {
 public static final String[] NAMES={"Кольцо 0.1.0","Вложенные кольца","Вращающиеся препятствия","Заполнение ёмкости","Физический лабиринт","Разрушение блоков","Гонка шариков","Музыкальные столкновения","Лазерный лабиринт","Многократное отражение","Разделение лучей","Гравитационная ловушка","Притяжение и отталкивание","Порталы","Цепная реакция"};
 private static Scene.Body ball(Scene s,double x,double y,double vx,double vy,int color){Scene.Body b=s.add(Scene.Kind.BALL);b.name="Шар "+b.id;b.x=x;b.y=y;b.radius=19;b.vx=vx;b.vy=vy;b.color=color;return b;}
 private static Scene.Body line(Scene s,double x,double y,double length,double angle){Scene.Body b=s.add(Scene.Kind.LINE);b.name="Стена "+b.id;b.x=x;b.y=y;b.w=length;b.angle=angle;b.thickness=17;b.color=0xffe6edf7;return b;}
 private static Scene.Body ring(Scene s,double radius,double spin,double gap,int color){Scene.Body r=s.add(Scene.Kind.RING);r.name="Кольцо "+r.id;r.radius=radius;r.thickness=15;r.rotation=spin;r.gap=gap;r.mode=Scene.Mode.KINEMATIC;r.color=color;return r;}
 public static Scene make(int i){
  if(i==0)return Scene.legacy(new Config());
  Scene s=new Scene();s.seconds=10;s.counter=true;
  if(i==1){s.gravity=180;ring(s,435,-38,55,0xffe6edf7);ring(s,300,75,46,0xfffb923c);ring(s,160,-105,80,0xff67e8f9);for(int j=0;j<4;j++)ball(s,505+j*24,930,200+j*45,-180+j*35,0xff2dd4bf);}
  else if(i==2){s.gravity=290;ring(s,430,0,0,0xffe6edf7);for(int j=0;j<3;j++){Scene.Body b=s.add(j==1?Scene.Kind.POLYGON:Scene.Kind.RECT);b.name="Ротор "+(j+1);b.x=540;b.y=790+j*170;b.mode=Scene.Mode.KINEMATIC;b.rotation=j%2==0?90:-110;b.w=280;b.h=22;b.radius=85;b.color=0xfffb923c;}for(int j=0;j<6;j++)ball(s,390+j*60,650,110+j*20,0,0xff2dd4bf);}
  else if(i==3){s.gravity=850;line(s,290,1050,600,90);line(s,790,1050,600,90);line(s,540,1350,500,0);for(int j=0;j<20;j++)ball(s,370+(j%5)*85,330+(j/5)*65,0,0,0xff67e8f9);}
  else if(i==4){s.gravity=390;line(s,165,965,1280,90);line(s,915,965,1280,90);line(s,540,1605,750,0);for(int j=0;j<6;j++)line(s,j%2==0?420:660,570+j*170,470,j%2==0?17:-17);Scene.Body arc=s.add(Scene.Kind.ARC);arc.name="Финишная дуга";arc.x=540;arc.y=1460;arc.radius=105;arc.angle=0;arc.sweep=180;arc.color=0xfffb923c;for(int j=0;j<4;j++)ball(s,320+j*95,390,40,0,0xff2dd4bf);}
  else if(i==5){s.gravity=0;ring(s,435,0,0,0xff94a3b8);for(int j=0;j<20;j++){Scene.Body b=s.add(Scene.Kind.RECT);b.name="Блок "+j;b.x=300+j%5*120;b.y=700+j/5*100;b.w=92;b.h=65;b.color=0xfffb923c;b.health=25;b.mechanics.destructible=true;b.mechanics.damage=45;b.style.impact=true;}Scene.Body b=ball(s,540,1250,180,-1100,0xff2dd4bf);b.style.trail=1;}
  else if(i==6){s.gravity=450;for(int j=0;j<3;j++){line(s,180+j*360,980,1100,90);for(int k=0;k<4;k++)line(s,270+j*270,600+k*230,180,k%2==0?25:-25);}for(int j=0;j<3;j++){Scene.Body b=ball(s,270+j*270,420,0,100+j*15,new int[]{0xff2dd4bf,0xfffb923c,0xffa78bfa}[j]);b.style.trail=.8;}line(s,540,1530,940,0);}
  else if(i==7){s.gravity=0;ring(s,435,30,0,0xffe6edf7);for(int j=0;j<6;j++){Scene.Body b=ball(s,360+j*65,920,300+j*70,-350+j*100,0xff67e8f9);b.audio.kind=SoundStyle.Kind.NOTE;b.style.impact=true;b.style.trail=.7;}Caption c=new Caption();c.text="MUSIC OF COLLISIONS";c.y=280;c.size=55;s.captions.add(c);}
  else if(i>=8&&i<=10){s.counter=false;s.gravity=0;s.backgroundStyle.gradient=true;s.backgroundStyle.second=0xff30204e;
   Scene.Body laser=s.add(Scene.Kind.LASER);laser.name="Источник света";laser.x=100;laser.y=600;laser.angle=i==9?28:35;laser.color=0xff2dd4bf;laser.mechanics.bounces=22;
   for(int j=0;j<4;j++){Scene.Body wall=line(s,j%2==0?230:850,760+j*220,420,j%2==0?-35:35);wall.color=0xff94a3b8;wall.mechanics.optic=i==10&&j==0?Mechanics.Optic.SPLIT:Mechanics.Optic.REFLECT;wall.style.halo=6;}
   Scene.Body arc=s.add(Scene.Kind.ARC);arc.x=540;arc.y=1300;arc.radius=250;arc.angle=180;arc.sweep=180;arc.mechanics.optic=Mechanics.Optic.REFLECT;arc.color=0xffa78bfa;
   if(i==9){for(int j=0;j<4;j++){Scene.Body wall=line(s,j%2==0?150:930,960,1450,90);wall.mechanics.optic=Mechanics.Optic.REFLECT;}Scene.Body top=line(s,540,350,780,0),bottom=line(s,540,1570,780,0);top.mechanics.optic=bottom.mechanics.optic=Mechanics.Optic.REFLECT;}
   if(i==10){Scene.Body split=line(s,430,830,660,-35);split.mechanics.optic=Mechanics.Optic.SPLIT;split.color=0xfffb923c;split.mechanics.splitAngle=35;}
  }
  else if(i==11||i==12){s.gravity=0;ring(s,445,0,0,0xff475569);Scene.Body field=s.add(Scene.Kind.FIELD);field.name="Притяжение";field.x=540;field.y=960;field.radius=420;field.mechanics.strength=580;field.color=0xff64748b;
   if(i==12){Scene.Body rep=s.add(Scene.Kind.FIELD);rep.name="Отталкивание";rep.x=680;rep.y=1050;rep.radius=200;rep.mechanics.strength=-850;rep.color=0xfffb923c;Scene.Body gen=s.add(Scene.Kind.GENERATOR);gen.x=250;gen.y=850;gen.angle=20;gen.mechanics.interval=.1;gen.mechanics.particles=true;gen.mechanics.particleRadius=7;gen.color=0xff67e8f9;gen.style.trail=.5;}
   for(int j=0;j<12;j++){double a=j*2*Math.PI/12;Scene.Body b=ball(s,540+Math.cos(a)*320,960+Math.sin(a)*320,-Math.sin(a)*330,Math.cos(a)*330,0xff2dd4bf);b.style.trail=1.5;b.style.cycle=true;}
  }
  else if(i==13){s.gravity=350;ring(s,435,0,0,0xff475569);Scene.Body a=s.add(Scene.Kind.PORTAL),b=s.add(Scene.Kind.PORTAL);a.name="Вход";b.name="Выход";a.x=540;a.y=1200;a.radius=90;a.color=0xff2dd4bf;b.x=540;b.y=630;b.radius=80;b.angle=90;b.color=0xffa78bfa;a.mechanics.portalTarget=b.id;b.mechanics.portalTarget=a.id;for(int j=0;j<5;j++)ball(s,470+j*35,760+j*60,0,150,0xff67e8f9);Scene.Body zone=s.add(Scene.Kind.ZONE);zone.x=540;zone.y=990;zone.radius=100;zone.mechanics.speedFactor=1.6;zone.color=0xfffb923c;}
  else if(i==14){s.gravity=80;ring(s,440,0,0,0xffe6edf7);for(int j=0;j<10;j++){Scene.Body b=ball(s,330+j%5*100,780+j/5*180,0,0,0xff64748b);b.group="chain";b.mode=Scene.Mode.DYNAMIC;b.radius=24;b.health=30;b.style.impact=true;}Scene.Body b=ball(s,540,1250,0,-800,0xfffb923c);b.style.trail=1;Rule r=new Rule();r.name="Цепная реакция";r.trigger=Rule.Trigger.COLLISION;r.source="@chain";r.action=Rule.Action.MULTIPLY;r.target="event";r.a=1;r.repeat=45;r.chance=.5;s.rules.add(r);Rule color=new Rule();color.name="Вспышка";color.source="@chain";color.action=Rule.Action.COLOR;color.color=0xfffb923c;s.rules.add(color);}
  else throw new IllegalArgumentException("Template");
  return s;
 }
}

