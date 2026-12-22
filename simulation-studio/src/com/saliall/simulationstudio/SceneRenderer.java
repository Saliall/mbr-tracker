package com.saliall.simulationstudio;

import android.graphics.*;
import java.util.*;

/** One scene renderer, shared by edit view, preview and off-screen MP4. */
public final class SceneRenderer {
 public static final int WIDTH=1080,HEIGHT=1920;
 private final Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);private final Path path=new Path();private final boolean light;
 public SceneRenderer(){this(false);}
 SceneRenderer(boolean light){this.light=light;}
 public void draw(Canvas canvas,Scene scene){draw(canvas,scene,scene.objects,null);}
 public void draw(Canvas canvas,SceneWorld world){
  // Runtime physics order is independent of z order; draw original scene order, followed by newly spawned bodies.
  Map<Long,Scene.Body> map=new HashMap<>();for(Scene.Body b:world.bodies)map.put(b.id,b);
  ArrayList<Scene.Body> z=new ArrayList<>();for(Scene.Body ref:world.scene.objects){Scene.Body b=map.remove(ref.id);if(b!=null)z.add(b);}
  for(Scene.Body b:world.bodies)if(map.containsKey(b.id))z.add(b);
  draw(canvas,world.scene,z,world);
 }
 private void draw(Canvas c,Scene scene,java.util.List<Scene.Body> bodies,SceneWorld world){
  p.setStyle(Paint.Style.FILL);p.setAlpha(255);c.drawColor(scene.background);if(scene.backgroundStyle.gradient){p.setShader(new LinearGradient(0,0,1080,1920,scene.background,scene.backgroundStyle.second,Shader.TileMode.CLAMP));c.drawRect(0,0,1080,1920,p);p.setShader(null);}
  long tick=world==null?0:world.tick;
  if(!light&&world!=null)for(Scene.Body b:bodies){ArrayDeque<double[]> tail=world.trails.get(b.id);if(tail==null||tail.size()<2)continue;double[] prev=null;int i=0;for(double[] point:tail){if(prev!=null){p.setColor(b.color);p.setAlpha((int)(210*b.style.opacity*Math.pow((double)i/tail.size(),b.style.fade)));p.setStrokeWidth((float)Math.max(3,Math.min(60,b.radius*.6)));c.drawLine((float)prev[0],(float)prev[1],(float)point[0],(float)point[1],p);}prev=point;i++;}}int balls=0;double top=Double.POSITIVE_INFINITY;
  for(Scene.Body b:bodies){object(c,b,tick);if(b.kind==Scene.Kind.BALL)balls++;if(b.kind==Scene.Kind.RING)top=Math.min(top,b.y-b.radius);}
  for(Optics.Beam beam:Optics.trace(bodies)){p.setColor(beam.color);p.setAlpha((int)(255*beam.energy));p.setStrokeWidth(5);c.drawLine((float)beam.x,(float)beam.y,(float)beam.endX,(float)beam.endY,p);}
  if(!light&&world!=null)for(double[] flash:world.flashes){double t=(tick-flash[2])/(SceneWorld.HZ/4.0);p.setStyle(Paint.Style.STROKE);p.setStrokeWidth(5);p.setColor((int)flash[3]);p.setAlpha((int)(255*Math.max(0,1-t)));c.drawCircle((float)flash[0],(float)flash[1],(float)(12+t*70),p);p.setStyle(Paint.Style.FILL);}
  if(world!=null)for(SceneWorld.VisualEvent e:world.visualEvents)effect(c,e,tick);
  if(scene.counter){
   float y=(float)(Double.isFinite(top)?Math.max(120,top-130):155);
   p.setColor(scene.counterColor);p.setStyle(Paint.Style.FILL);p.setTextAlign(Paint.Align.CENTER);p.setTypeface(Typeface.create("sans-serif-condensed",Typeface.BOLD));p.setTextSize(84);c.drawText(Integer.toString(balls),540,y,p);
   p.setTypeface(Typeface.create("sans-serif",Typeface.NORMAL));p.setTextSize(30);c.drawText("BALLS",540,y+48,p);
  }
  for(Caption caption:scene.captions){p.setColor(caption.color);p.setTypeface(Typeface.create("sans-serif-condensed",Typeface.BOLD));p.setTextAlign(Paint.Align.values()[caption.align]);p.setTextSize((float)caption.size);p.setStyle(Paint.Style.FILL);c.drawText(caption.resolve(world,balls,bodies.size(),tick,world==null?0:world.counter,scene.gravity),(float)caption.x,(float)caption.y,p);}
 }
 private void effect(Canvas c,SceneWorld.VisualEvent e,long tick){
  double age=(tick-e.tick)/(SceneWorld.HZ*.5),fade=Math.max(0,1-age);if(fade<=0)return;
  p.setStyle(Paint.Style.STROKE);p.setColor(e.color);p.setAlpha((int)(210*fade));p.setStrokeWidth(5);
  float x=(float)e.x,y=(float)e.y,r=(float)Math.min(460,e.radius),spread=(float)(age*(e.birth?42:70));
  if(e.kind==Scene.Kind.RING&&!e.birth){
   int fragments=light?6:14;for(int i=0;i<fragments;i++){double a=e.angle+e.gap/2+(360-e.gap)*(i+.5)/fragments,theta=Math.toRadians(a);float dx=(float)Math.cos(theta)*spread,dy=(float)Math.sin(theta)*spread;
    RectF rect=new RectF(x+dx-r,y+dy-r,x+dx+r,y+dy+r);p.setAlpha((int)(220*fade));c.drawArc(rect,(float)(a-(360-e.gap)/fragments*.36+age*(i%2==0?13:-13)),(float)((360-e.gap)/fragments*.72*fade),false,p);}
  } else {
   c.drawCircle(x,y,Math.max(12,r*.45f)+spread,p);
   p.setStyle(Paint.Style.FILL);int n=light?4:12;for(int i=0;i<n;i++){double a=Math.PI*2*i/n+((e.id*31+e.tick)%101)*.03,travel=(r*.55+spread)*(1+(i%3)*.14);
    p.setAlpha((int)(215*fade));c.drawCircle(x+(float)(Math.cos(a)*travel),y+(float)(Math.sin(a)*travel),Math.max(1,(float)(4.8*fade)),p);}
  }p.setAlpha(255);p.setStyle(Paint.Style.FILL);
 }
 public void object(Canvas c,Scene.Body b){object(c,b,0);}
 private void object(Canvas c,Scene.Body b,long tick){
  Appearance a=b.style;int color=b.color;if(a.cycle){float[] hsv=new float[3];Color.colorToHSV(color,hsv);hsv[0]=(hsv[0]+tick*360f/(SceneWorld.HZ*4))%360; color=Color.HSVToColor(hsv);}
  c.save();c.translate((float)b.x,(float)b.y);c.rotate((float)b.angle);p.setStrokeCap(Paint.Cap.ROUND);
  if(!light&&a.halo>0){for(int i=4;i>=1;i--){p.setColor(a.glow);p.setAlpha((int)(24*a.opacity));geometry(c,b,(float)(a.halo*i/4),true);}}
  if(a.stroke>0){p.setColor(a.outline);p.setAlpha((int)(255*a.opacity));geometry(c,b,(float)a.stroke,true);}
  p.setColor(color);if(a.gradient){float r=(float)Math.max(5,b.extent());p.setShader(new LinearGradient(-r,-r,r,r,color,a.second,Shader.TileMode.CLAMP));}p.setAlpha((int)(255*a.opacity));geometry(c,b,0,false);p.setShader(null);c.restore();p.setStyle(Paint.Style.FILL);
 }
 private void geometry(Canvas c,Scene.Body b,float extra,boolean rim){
  p.setStyle(rim?Paint.Style.STROKE:Paint.Style.FILL);p.setStrokeWidth(extra*2);
  switch(b.kind){
   case LASER:c.drawCircle(0,0,18,p);c.drawLine(0,0,42,0,p);break;
   case GENERATOR:c.drawCircle(0,0,24,p);c.drawLine(0,0,42,0,p);break;
   case PORTAL:case FIELD:case ZONE:p.setStyle(Paint.Style.STROKE);p.setStrokeWidth(Math.max(4,extra*2));c.drawCircle(0,0,(float)b.radius,p);break;
   case BALL:c.drawCircle(0,0,(float)b.radius,p);break;
   case RECT:c.drawRect((float)-b.w/2,(float)-b.h/2,(float)b.w/2,(float)b.h/2,p);break;
   case POLYGON:path.reset();for(int i=0;i<b.sides;i++){double a=-Math.PI/2+2*Math.PI*i/b.sides;float x=(float)(b.radius*Math.cos(a)),y=(float)(b.radius*Math.sin(a));if(i==0)path.moveTo(x,y);else path.lineTo(x,y);}path.close();c.drawPath(path,p);break;
   case LINE:p.setStyle(Paint.Style.STROKE);p.setStrokeWidth((float)b.thickness+extra*2);c.drawLine((float)-b.w/2,0,(float)b.w/2,0,p);break;
   case ARC:case RING:
    p.setStyle(Paint.Style.STROKE);p.setStrokeWidth((float)b.thickness+extra*2);float r=(float)b.radius;
    if(b.kind==Scene.Kind.RING&&b.gap==0)c.drawCircle(0,0,r,p);
    else c.drawArc(-r,-r,r,r,(float)(b.kind==Scene.Kind.RING?b.gap/2:0),(float)(b.kind==Scene.Kind.RING?360-b.gap:b.sweep),false,p);
    break;
  }
 }
 public void selection(Canvas c,Scene.Body b,float px){
  float r=(float)b.extent();p.setColor(0xff2dd4bf);p.setStyle(Paint.Style.STROKE);p.setStrokeWidth(Math.max(2,px*2));p.setPathEffect(new DashPathEffect(new float[]{px*8,px*5},0));c.drawRect((float)b.x-r,(float)b.y-r,(float)b.x+r,(float)b.y+r,p);p.setPathEffect(null);p.setStyle(Paint.Style.FILL);c.drawCircle((float)b.x,(float)b.y,px*4,p);
 }
}

