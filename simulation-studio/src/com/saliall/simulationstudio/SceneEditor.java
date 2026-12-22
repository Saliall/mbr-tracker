package com.saliall.simulationstudio;
import java.util.ArrayDeque;
import java.util.Deque;

/** Undo snapshots are project-local; gesture commits one edit, not one per pointer move. */
public final class SceneEditor {
 public Scene scene;
 public long selected=-1;
 private final Deque<Scene> undo=new ArrayDeque<>(),redo=new ArrayDeque<>();
 public SceneEditor(Scene scene){this.scene=scene;}
 public void commit(Scene previous){undo.push(previous);while(undo.size()>60)undo.removeLast();redo.clear();}
 public void change(Runnable edit){Scene before=scene.copy();try{edit.run();scene.validate();commit(before);}catch(RuntimeException e){scene=before;throw e;}}
 public boolean undo(){if(undo.isEmpty())return false;redo.push(scene.copy());scene=undo.pop();repair();return true;}
 public boolean redo(){if(redo.isEmpty())return false;undo.push(scene.copy());scene=redo.pop();repair();return true;}
 private void repair(){if(scene.find(selected)==null)selected=-1;}
 public boolean canUndo(){return !undo.isEmpty();}public boolean canRedo(){return !redo.isEmpty();}
 public Scene.Body selected(){return scene.find(selected);}
 public long hit(double x,double y,double pad){
  for(int i=scene.objects.size()-1;i>=0;i--){Scene.Body b=scene.objects.get(i);if(hitBody(b,x,y,pad))return b.id;}return -1;
 }
 static boolean hitBody(Scene.Body b,double x,double y,double pad){
  double dx=x-b.x,dy=y-b.y,a=Math.toRadians(b.angle),u=dx*Math.cos(a)+dy*Math.sin(a),v=-dx*Math.sin(a)+dy*Math.cos(a);
  switch(b.kind){
   case LASER:case GENERATOR:case FIELD:case PORTAL:case ZONE:case BALL:return Math.hypot(u,v)<=b.radius+pad;
   case RECT:return Math.abs(u)<=b.w/2+pad&&Math.abs(v)<=b.h/2+pad;
   case LINE:return Math.hypot(u-Math.max(-b.w/2,Math.min(b.w/2,u)),v)<=b.thickness/2+pad;
   case POLYGON: double[] poly=SceneWorld.vertices(b);boolean positive=false,negative=false;double min=Double.POSITIVE_INFINITY;for(int i=0;i<poly.length;i+=2){int j=(i+2)%poly.length;double ex=poly[j]-poly[i],ey=poly[j+1]-poly[i+1],px=x-poly[i],py=y-poly[i+1],cross=ex*py-ey*px;positive|=cross>0;negative|=cross<0;double t=Math.max(0,Math.min(1,(px*ex+py*ey)/(ex*ex+ey*ey)));min=Math.min(min,Math.hypot(px-ex*t,py-ey*t));}return !(positive&&negative)||min<=pad;
   case RING:case ARC:
    Scene.Body probe=new Scene.Body(Long.MAX_VALUE,Scene.Kind.BALL);probe.x=x;probe.y=y;probe.radius=pad;return SceneWorld.curveBall(b,probe)!=null;
   default:return false;
  }
 }
 public static void scale(Scene.Body b,Scene.Body origin,double factor){
  factor=Math.max(.1,Math.min(10,factor));
  b.radius=clamp(origin.radius*factor,5,1000);b.w=clamp(origin.w*factor,8,2000);b.h=clamp(origin.h*factor,8,2000);b.thickness=clamp(origin.thickness*factor,4,150);
 }
 public static double clamp(double v,double lo,double hi){return Math.max(lo,Math.min(hi,v));}
}

