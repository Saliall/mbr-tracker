package com.saliall.simulationstudio;
import java.util.*;
public class SceneTest {
 static void check(boolean b,String m){if(!b)throw new AssertionError(m);}
 static void near(double a,double b,double e,String m){check(Math.abs(a-b)<=e,m+" "+a+" != "+b);}
 public static void main(String[] args)throws Exception{
  Config c=new Config();c.count=1;c.radius=240;c.gap=0;c.speed=1000;c.gravity=0;c.seed=7;
  Scene legacy=Scene.legacy(c);SceneWorld a=new SceneWorld(legacy),b=new SceneWorld(legacy);
  ArrayList<Long> ticks=new ArrayList<>();
  for(int i=0;i<480;i++){a.step(e->{if(e.type==SceneWorld.EventType.IMPACT)ticks.add(e.tick);});b.step(null);}
  check(a.fingerprint()==b.fingerprint(),"deterministic scene");
  check(ticks.equals(Arrays.asList(75L,160L,246L,333L,421L)),"legacy collision ticks "+ticks);
  for(int i=0;i<5;i++){Scene s=Templates.make(i);check(!s.objects.isEmpty(),"template "+i);SceneWorld w=new SceneWorld(s);for(int k=0;k<720;k++)w.step(null);for(Scene.Body body:w.bodies)check(Double.isFinite(body.x+body.y+body.vx+body.vy),"finite "+i);}
  for(Scene.Kind kind:Scene.Kind.values()){if(kind.ordinal()>=6)continue;
   Scene s=new Scene();s.gravity=0;
   Scene.Body wall=s.add(kind);wall.mode=Scene.Mode.STATIC;wall.x=540;wall.y=960;wall.angle=0;wall.w=200;wall.h=40;wall.radius=100;wall.thickness=20;wall.gap=0;wall.sweep=180;
   Scene.Body ball=s.add(Scene.Kind.BALL);ball.x=540;ball.y=760;ball.radius=12;ball.vy=650;ball.vx=0;ball.restitution=1;wall.restitution=1;
   if(kind==Scene.Kind.ARC){wall.angle=180;ball.x=540;} 
   SceneWorld w=new SceneWorld(s);int[] hits={0};for(int i=0;i<100;i++)w.step(e->{if(e.type==SceneWorld.EventType.IMPACT)hits[0]++;});
   check(hits[0]>0,"collision with "+kind);
  }
  Scene s=new Scene();s.gravity=500;Scene.Body p=s.add(Scene.Kind.POLYGON);p.mode=Scene.Mode.DYNAMIC;p.x=540;p.y=500;p.radius=40;Scene.Body rect=s.add(Scene.Kind.RECT);rect.mode=Scene.Mode.STATIC;rect.x=540;rect.y=800;rect.w=500;rect.h=20;
  SceneWorld w=new SceneWorld(s);int[] hits={0};for(int j=0;j<800;j++)w.step(e->{if(e.type==SceneWorld.EventType.IMPACT)hits[0]++;});check(hits[0]>0&&w.bodies.get(0).y<800,"convex dynamic polygon stays above floor");
  Scene edits=new Scene();Scene.Body o=edits.add(Scene.Kind.RING);o.x=123;o.gap=55;long id=o.id;Scene.Body copy=edits.duplicate(id);check(copy.id!=id&&copy.gap==55,"object clone");
  ProjectBook book=new ProjectBook(edits);book.rename("Мой проект");book.duplicate();book.current().scene.objects.get(0).x=999;book.select(book.projects.get(0).id);near(book.current().scene.objects.get(0).x,123,0,"project deep copy");
  ProjectBook restored=ProjectBook.decode(book.encode());check(restored.projects.size()==2&&restored.current().name.equals("Мой проект"),"project serialization");near(restored.current().scene.objects.get(0).x,123,0,"coordinates persisted");
  SceneEditor editor=new SceneEditor(new Scene());editor.change(()->editor.selected=editor.scene.add(Scene.Kind.RECT).id);long eid=editor.selected;editor.change(()->editor.scene.find(eid).x=600);check(editor.undo()&&editor.scene.find(eid).x==540,"undo property");check(editor.redo()&&editor.scene.find(eid).x==600,"redo property");editor.change(()->editor.scene.remove(eid));check(editor.undo()&&editor.scene.find(eid)!=null,"restore deletion");
  Scene z=new Scene();z.gravity=0;Scene.Body ball=z.add(Scene.Kind.BALL);ball.x=400;ball.y=900;ball.vx=500;Scene.Body wall=z.add(Scene.Kind.RECT);wall.x=700;wall.y=900;SceneWorld z1=new SceneWorld(z);z.reorder(ball.id,1);SceneWorld z2=new SceneWorld(z);for(int i=0;i<480;i++){z1.step(null);z2.step(null);}check(z1.fingerprint()==z2.fingerprint(),"z order does not alter physics");
  System.out.println("SCENE_OK all six shapes, 5 templates, deterministic legacy events, dynamic convex, project round-trip");
 }
}

