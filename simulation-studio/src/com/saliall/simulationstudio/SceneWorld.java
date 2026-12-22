package com.saliall.simulationstudio;

import java.util.*;

/** Runtime snapshot, deterministic fixed-step rigid-body contacts. Model never mutated. */
public final class SceneWorld {
 public static final int HZ=World.HZ, MAX_SPAWNED=180;
 static final double DT=1.0/HZ, EPS=1e-8;
 public enum EventType {IMPACT,EXIT,SPAWN,COLLISION}
 public static final class Event{
  public final EventType type;public final long tick,source,target;public final double strength;public final SoundStyle audio;
  Event(EventType t,long tick,long a,long b,double s){this(t,tick,a,b,s,null);}
  Event(EventType t,long tick,long a,long b,double s,SoundStyle audio){type=t;this.tick=tick;source=a;target=b;strength=s;this.audio=audio;}
 }
 public interface Events{void event(Event e);}
 /** Optional read-only diagnostic observer; independent from audible Event stream. */
 interface Diagnostic {void event(long tick,String type,long source,long target,long related,String detail,double value);}
 Diagnostic diagnostic;
 void trace(String type,long source,long target,long related,String detail,double value){
  if(diagnostic!=null)diagnostic.event(tick,type,source,target,related,detail,value);
  if(raceWinner==0&&type.equals("RULE_EXECUTE")&&detail.equals("SPEED")&&related>=0&&related<scene.rules.size()){
   Rule r=scene.rules.get((int)related);Scene.Body runner=body(source);if(runner!=null&&runner.group.equals("racer")&&r.trigger==Rule.Trigger.ENTER&&r.a==0&&r.target.equals("event"))raceWinner=source;
  }
  if(type.equals("DESTROY")||type.equals("DELETE")||type.equals("CREATE")||type.equals("MULTIPLY")){
   Scene.Body b=body(target);if(b!=null&&b.style.impact&&visualEvents.size()<64)visualEvents.add(new VisualEvent(tick,b,type.equals("CREATE")||type.equals("MULTIPLY")));
  }
 }
 /** Render-only event snapshot. No random calls, no bodies inserted, no changes to simulation. */
 public static final class VisualEvent{
  public final long tick,id;public final Scene.Kind kind;public final double x,y,radius,angle,vx,vy,gap;public final int color;public final boolean birth;
  VisualEvent(long tick,Scene.Body b,boolean born){this.tick=tick;id=b.id;kind=b.kind;x=b.x;y=b.y;radius=b.extent();angle=b.angle;vx=b.vx;vy=b.vy;gap=b.gap;color=b.color;birth=born;}
 }
 public final ArrayList<VisualEvent> visualEvents=new ArrayList<>();
 public final Scene scene;
 public final ArrayList<Scene.Body> bodies=new ArrayList<>();
 public long tick,escaped,counter;public long raceWinner;public boolean stopped;private final RuleEngine rules;private final MechanicsEngine mechanics;
 public boolean capacityReached;
 private final Random rng;
 private long next;
 public final Map<Long,ArrayDeque<double[]>> trails=new HashMap<>();public final ArrayList<double[]> flashes=new ArrayList<>();
 private final Map<Long,Set<Long>> inside=new HashMap<>();
 public SceneWorld(Scene source){source.validate();scene=source.copy();next=scene.nextId;rng=new Random(scene.seed);for(Scene.Body b:scene.objects)bodies.add(b.copy());bodies.sort(java.util.Comparator.comparingLong(b->b.id));for(Scene.Body ring:bodies)if(ring.kind==Scene.Kind.RING){Set<Long> ids=new HashSet<>();for(Scene.Body b:bodies)if(isInside(ring,b))ids.add(b.id);inside.put(ring.id,ids);}rules=new RuleEngine(this);mechanics=new MechanicsEngine(this);}
 private static boolean isInside(Scene.Body ring,Scene.Body b){return b.kind==Scene.Kind.BALL&&Math.hypot(b.x-ring.x,b.y-ring.y)<ring.radius-ring.thickness*.5-b.radius;}
 public int ballCount(){int n=0;for(Scene.Body b:bodies)if(b.kind==Scene.Kind.BALL)n++;return n;}
 public static double wrap(double a){return World.wrap(a);}
 static double rad(double a){return Math.toRadians(a);}
 static double omega(Scene.Body b){return b.mode==Scene.Mode.STATIC?0:rad(b.rotation);}
 static double inv(Scene.Body b){return b.mode==Scene.Mode.DYNAMIC?1/b.mass:0;}
 static double inertia(Scene.Body b){if(inv(b)==0||b.kind==Scene.Kind.BALL)return 0;double ii=b.kind==Scene.Kind.POLYGON?b.mass*b.radius*b.radius*.5:b.mass*(b.w*b.w+b.h*b.h)/12;return 1/Math.max(1,ii);}
 static double vx(Scene.Body b){return b.mode==Scene.Mode.STATIC?0:b.vx;}
 static double vy(Scene.Body b){return b.mode==Scene.Mode.STATIC?0:b.vy;}
 public Scene.Body body(long id){for(Scene.Body b:bodies)if(b.id==id)return b;return null;}
 public void addRuntime(Scene.Body b){addRuntime(b,0,"CREATE",0);}
 void addRuntime(Scene.Body b,long source,String cause,long related){if(bodies.size()>=1000||b.kind==Scene.Kind.BALL&&ballCount()>=MAX_SPAWNED){capacityReached=true;trace("LIMIT",source,0,related,"body_capacity",1);return;}b.id=next++;bodies.add(b);trace(cause,source,b.id,related,b.kind.name(),1);}
 public void step(Events ev){
  if(stopped)return;tick++;mechanics.pre(ev);
  for(Scene.Body b:bodies)if(b.mode!=Scene.Mode.STATIC){if(b.mode==Scene.Mode.DYNAMIC)b.vy+=scene.gravity*b.gravityScale*DT;limitRuntime(b);b.x+=b.vx*DT;b.y+=b.vy*DT;b.angle+=b.rotation*DT;}
  // Two dynamic/nonmoving participants: SAT/circle, broadphase rejects unrelated shapes.
  // Pairs are kept in stable scene order; rings and arcs are handled after solid contacts.
  for(int i=0;i<bodies.size();i++)for(int j=i+1;j<bodies.size();j++){
   Scene.Body a=bodies.get(i),b=bodies.get(j);
   if(a.curved()||b.curved()||!eligible(a,b))continue;
   Contact c=solid(a,b);if(c!=null)resolve(a,b,c,ev);
  }
  for(Scene.Body ring:bodies)if(ring.curved()&&ring.collision)for(int j=bodies.size()-1;j>=0;j--){
   Scene.Body b=bodies.get(j);if(b.curved()||!eligible(ring,b))continue;
   Contact c=b.kind==Scene.Kind.BALL?curveBall(ring,b):curveSolid(ring,b);
   if(c!=null)resolve(ring,b,c,ev);
  }
  for(Scene.Body b:bodies)if(b.mode!=Scene.Mode.STATIC)limitRuntime(b);
  ArrayList<Spawn> pending=new ArrayList<>();HashSet<Long> removed=new HashSet<>();
  for(Scene.Body ring:bodies)if(ring.kind==Scene.Kind.RING&&ring.collision){
   Set<Long> known=inside.computeIfAbsent(ring.id,k->new HashSet<>());
   for(int j=bodies.size()-1;j>=0;j--){Scene.Body b=bodies.get(j);if(b.kind!=Scene.Kind.BALL||removed.contains(b.id))continue;
    if(isInside(ring,b))known.add(b.id);
    else if(known.contains(b.id)&&Math.hypot(b.x-ring.x,b.y-ring.y)>ring.radius+ring.thickness*.5+b.radius+2){
     known.remove(b.id);escaped++;trace("RING_EXIT",ring.id,b.id,0,"",1);if(ev!=null)ev.event(new Event(EventType.EXIT,tick,ring.id,b.id,1));
     if(ring.replaceOnExit&&b.mode==Scene.Mode.DYNAMIC){removed.add(b.id);trace("DELETE",ring.id,b.id,0,"ring_replace",1);pending.add(new Spawn(ring,b));}
    }
   }
  }
  if(!removed.isEmpty()){bodies.removeIf(b->removed.contains(b.id));for(Set<Long> ids:inside.values())ids.removeAll(removed);}
  for(Spawn p:pending)for(int k=0;k<p.ring.spawn;k++)if(!spawn(p.ring,p.ball,ev)){capacityReached=true;trace("LIMIT",p.ring.id,p.ball.id,0,ballCount()>=MAX_SPAWNED||bodies.size()>=1000?"body_capacity":"ring_spawn_failed",1);break;}
  mechanics.post(ev,rules);rules.step(ev);
  if(tick%8==0){Set<Long> present=new HashSet<>();for(Scene.Body b:bodies){if(b.style.trail<=0)continue;present.add(b.id);ArrayDeque<double[]> path=trails.computeIfAbsent(b.id,k->new ArrayDeque<>());path.addLast(new double[]{b.x,b.y});while(path.size()>Math.min(120,(int)(b.style.trail*30)))path.removeFirst();}trails.keySet().retainAll(present);}
  flashes.removeIf(f->tick-f[2]>HZ/4);visualEvents.removeIf(f->tick-f.tick>HZ/2);
 }
 private static final class Spawn{final Scene.Body ring,ball;Spawn(Scene.Body r,Scene.Body b){ring=r;ball=b;}}
 private boolean spawn(Scene.Body ring,Scene.Body model,Events ev){
  if(ballCount()>=MAX_SPAWNED||bodies.size()>=1000)return false;
  double max=ring.radius-ring.thickness*.5-model.radius-2;if(max<=0)return false;
  for(int i=0;i<600;i++){
   double a=rng.nextDouble()*2*Math.PI,r=Math.sqrt(rng.nextDouble())*max;
   Scene.Body b=model.copy();b.id=next;b.x=ring.x+Math.cos(a)*r;b.y=ring.y+Math.sin(a)*r;
   boolean free=true;for(Scene.Body q:bodies)if(!q.special()&&q.collision&&q.id!=ring.id&&Math.hypot(q.x-b.x,q.y-b.y)<q.extent()+b.extent()){
     Contact c=q.curved()?curveBall(q,b):solid(q,b);if(c!=null){free=false;break;}
   }
   if(free){double d=rng.nextDouble()*2*Math.PI, speed=ring.spawnSpeed;b.vx=Math.cos(d)*speed;b.vy=Math.sin(d)*speed;b.id=next++;bodies.add(b);inside.get(ring.id).add(b.id);trace("MULTIPLY",ring.id,b.id,model.id,"ring",1);if(ev!=null)ev.event(new Event(EventType.SPAWN,tick,ring.id,b.id,1));return true;}
  }return false;
 }
 void limitRuntime(Scene.Body b){if(diagnostic!=null){double speed=Math.hypot(b.vx,b.vy);if(speed>1500)trace("LIMIT",b.id,0,0,"speed_clamp",speed);if(b.rotation>360||b.rotation< -360)trace("LIMIT",b.id,0,0,"rotation_clamp",b.rotation);}limit(b);}
 static void limit(Scene.Body b){double s=Math.hypot(b.vx,b.vy);if(s>1500){b.vx*=1500/s;b.vy*=1500/s;}b.rotation=Math.max(-360,Math.min(360,b.rotation));}
 static boolean eligible(Scene.Body a,Scene.Body b){if(a.special()||b.special()||!a.collision||!b.collision||inv(a)+inv(b)==0)return false;double r=a.extent()+b.extent();return (a.x-b.x)*(a.x-b.x)+(a.y-b.y)*(a.y-b.y)<r*r;}
 static final class Contact{
  final double nx,ny,depth,x,y;
  Contact(double nx,double ny,double depth,double x,double y){this.nx=nx;this.ny=ny;this.depth=depth;this.x=x;this.y=y;}
  Contact flip(){return new Contact(-nx,-ny,depth,x,y);}
 }
 static Contact circle(double ax,double ay,double ar,double bx,double by,double br){double dx=bx-ax,dy=by-ay,d=Math.hypot(dx,dy),depth=ar+br-d;if(depth<=0)return null;double nx=d>EPS?dx/d:1,ny=d>EPS?dy/d:0;return new Contact(nx,ny,depth,ax+nx*(ar-depth*.5),ay+ny*(ar-depth*.5));}
 static Contact curveBall(Scene.Body wall,Scene.Body ball){
  double dx=ball.x-wall.x,dy=ball.y-wall.y,theta=Math.atan2(dy,dx),start=rad(wall.angle),t;
  if(wall.kind==Scene.Kind.RING){double half=rad(wall.gap)*.5,delta=wrap(theta-start);t=Math.abs(delta)>=half?theta:start+(delta>=0?half:-half);}
  else{double sweep=rad(wall.sweep),delta=(theta-start)%(2*Math.PI);if(delta<0)delta+=2*Math.PI;if(delta<=sweep)t=theta;else t=Math.abs(wrap(theta-start))<=Math.abs(wrap(theta-start-sweep))?start:start+sweep;}
  double x=wall.x+wall.radius*Math.cos(t),y=wall.y+wall.radius*Math.sin(t);
  double qx=ball.x-x,qy=ball.y-y,d=Math.hypot(qx,qy),depth=wall.thickness*.5+ball.radius-d;
  if(depth<=0)return null;
  double nx=d>EPS?qx/d:-Math.cos(t),ny=d>EPS?qy/d:-Math.sin(t);
  return new Contact(nx,ny,depth,x,y);
 }
 static double[] vertices(Scene.Body b){
  if(b.kind==Scene.Kind.RECT){double[] v={-b.w/2,-b.h/2,b.w/2,-b.h/2,b.w/2,b.h/2,-b.w/2,b.h/2};transform(v,b.x,b.y,rad(b.angle));return v;}
  if(b.kind==Scene.Kind.POLYGON){double[] v=new double[2*b.sides];for(int i=0;i<b.sides;i++){double a=rad(b.angle)-Math.PI/2+i*2*Math.PI/b.sides;v[2*i]=b.x+b.radius*Math.cos(a);v[2*i+1]=b.y+b.radius*Math.sin(a);}return v;}
  if(b.kind==Scene.Kind.LINE){double[] v=capsule(-b.w*.5,0,b.w*.5,0,b.thickness*.5);transform(v,b.x,b.y,rad(b.angle));return v;}
  throw new IllegalArgumentException("Not a solid");
 }
 static void transform(double[] v,double x,double y,double angle){double c=Math.cos(angle),s=Math.sin(angle);for(int i=0;i<v.length;i+=2){double a=v[i],b=v[i+1];v[i]=x+a*c-b*s;v[i+1]=y+a*s+b*c;}}
 static double[] capsule(double x1,double y1,double x2,double y2,double r){
  double angle=Math.atan2(y2-y1,x2-x1);double[] v=new double[20];
  for(int i=0;i<5;i++){double a=angle-Math.PI/2+i*Math.PI/4;v[2*i]=x2+r*Math.cos(a);v[2*i+1]=y2+r*Math.sin(a);}
  for(int i=0;i<5;i++){double a=angle+Math.PI/2+i*Math.PI/4;v[10+2*i]=x1+r*Math.cos(a);v[11+2*i]=y1+r*Math.sin(a);}return v;
 }
 static Contact lineBall(Scene.Body line,Scene.Body ball){
  double a=rad(line.angle),ux=Math.cos(a),uy=Math.sin(a);
  double t=Math.max(-line.w*.5,Math.min(line.w*.5,(ball.x-line.x)*ux+(ball.y-line.y)*uy));
  return circle(line.x+t*ux,line.y+t*uy,line.thickness*.5,ball.x,ball.y,ball.radius);
 }
 static Contact solid(Scene.Body a,Scene.Body b){
  if(a.kind==Scene.Kind.BALL&&b.kind==Scene.Kind.BALL)return circle(a.x,a.y,a.radius,b.x,b.y,b.radius);
  if(a.kind==Scene.Kind.LINE&&b.kind==Scene.Kind.BALL)return lineBall(a,b);
  if(b.kind==Scene.Kind.LINE&&a.kind==Scene.Kind.BALL){Contact c=lineBall(b,a);return c==null?null:c.flip();}
  double[] av=a.kind==Scene.Kind.BALL?null:vertices(a),bv=b.kind==Scene.Kind.BALL?null:vertices(b);
  return sat(av,a.x,a.y,a.radius,bv,b.x,b.y,b.radius);
 }
 static Contact curveSolid(Scene.Body curve,Scene.Body solid){
  double start=rad(curve.angle+(curve.kind==Scene.Kind.RING?curve.gap/2:0)),sweep=rad(curve.kind==Scene.Kind.RING?360-curve.gap:curve.sweep);
  int n=Math.max(1,(int)Math.ceil(sweep/rad(6)));double[] v=vertices(solid);Contact best=null;
  for(int i=0;i<n;i++){double a=start+sweep*i/n,b=start+sweep*(i+1)/n;
   double x1=curve.x+curve.radius*Math.cos(a),y1=curve.y+curve.radius*Math.sin(a),x2=curve.x+curve.radius*Math.cos(b),y2=curve.y+curve.radius*Math.sin(b);
   double cx=(x1+x2)/2,cy=(y1+y2)/2;
   if(Math.hypot(cx-solid.x,cy-solid.y)>solid.extent()+curve.thickness*.5+Math.hypot(x2-x1,y2-y1)*.5)continue;
   Contact c=sat(capsule(x1,y1,x2,y2,curve.thickness*.5),cx,cy,0,v,solid.x,solid.y,solid.radius);
   if(c!=null&&(best==null||c.depth>best.depth))best=c;
  }return best;
 }
 private static Contact sat(double[] av,double ax,double ay,double ar,double[] bv,double bx,double by,double br){
  ArrayList<double[]> axes=new ArrayList<>();if(av!=null)axes(av,axes);if(bv!=null)axes(bv,axes);
  if(av==null)addClosestAxis(bv,ax,ay,axes);if(bv==null)addClosestAxis(av,bx,by,axes);
  double best=Double.POSITIVE_INFINITY,nx=0,ny=0;
  for(double[] axis:axes){double dx=axis[0],dy=axis[1];double d=Math.hypot(dx,dy);if(d<EPS)continue;dx/=d;dy/=d;
   double[] a=projection(av,ax,ay,ar,dx,dy),b=projection(bv,bx,by,br,dx,dy);
   if(a[1]<=b[0]||b[1]<=a[0])return null;
   double pos=a[1]-b[0],neg=b[1]-a[0],p=Math.min(pos,neg);if(p<best){best=p;nx=pos<=neg?dx:-dx;ny=pos<=neg?dy:-dy;}
  }
  if(!Double.isFinite(best))return null;
  double[] p=support(av,ax,ay,ar,nx,ny),q=support(bv,bx,by,br,-nx,-ny);
  // Contact on the smaller support face, rather than averaging a long floor's center.
  if(av==null)return new Contact(nx,ny,best,p[0],p[1]);if(bv==null)return new Contact(nx,ny,best,q[0],q[1]);
  double ad=0,bd=0;for(int i=0;i<av.length;i+=2)ad=Math.max(ad,Math.hypot(av[i]-ax,av[i+1]-ay));for(int i=0;i<bv.length;i+=2)bd=Math.max(bd,Math.hypot(bv[i]-bx,bv[i+1]-by));
  return new Contact(nx,ny,best,ad<=bd?p[0]:q[0],ad<=bd?p[1]:q[1]);
 }
 private static void axes(double[] v,ArrayList<double[]> out){for(int i=0;i<v.length;i+=2){int j=(i+2)%v.length;out.add(new double[]{-(v[j+1]-v[i+1]),v[j]-v[i]});}}
 private static void addClosestAxis(double[] v,double x,double y,ArrayList<double[]> out){double best=Double.POSITIVE_INFINITY,dx=0,dy=0;for(int i=0;i<v.length;i+=2){double a=v[i]-x,b=v[i+1]-y,d=a*a+b*b;if(d<best){best=d;dx=a;dy=b;}}out.add(new double[]{dx,dy});}
 private static double[] projection(double[] v,double x,double y,double r,double nx,double ny){if(v==null){double p=x*nx+y*ny;return new double[]{p-r,p+r};}double lo=Double.POSITIVE_INFINITY,hi=-lo;for(int i=0;i<v.length;i+=2){double p=v[i]*nx+v[i+1]*ny;lo=Math.min(lo,p);hi=Math.max(hi,p);}return new double[]{lo,hi};}
 private static double[] support(double[] v,double x,double y,double r,double nx,double ny){if(v==null)return new double[]{x+nx*r,y+ny*r};double m=-Double.MAX_VALUE,px=0,py=0;int n=0;for(int i=0;i<v.length;i+=2){double d=v[i]*nx+v[i+1]*ny;if(d>m+1e-5){m=d;px=v[i];py=v[i+1];n=1;}else if(Math.abs(d-m)<1e-5){px+=v[i];py+=v[i+1];n++;}}return new double[]{px/n,py/n};}
 private void resolve(Scene.Body a,Scene.Body b,Contact c,Events ev){
  double ia=inv(a),ib=inv(b),sum=ia+ib;if(sum<=0)return;
  // Preserve old circle/arc restitution and constant angular wall velocity, generalized to moving bodies.
  double nx=c.nx,ny=c.ny,rax=c.x-a.x,ray=c.y-a.y,rbx=c.x-b.x,rby=c.y-b.y;
  double avx=vx(a)-omega(a)*ray,avy=vy(a)+omega(a)*rax,bvx=vx(b)-omega(b)*rby,bvy=vy(b)+omega(b)*rbx;
  double rel=(bvx-avx)*nx+(bvy-avy)*ny;
  if(rel<0){
   double ja=rax*ny-ray*nx,jb=rbx*ny-rby*nx,invA=inertia(a),invB=inertia(b);
   double impulse=-(1+Math.min(a.restitution,b.restitution))*rel/(sum+ja*ja*invA+jb*jb*invB);
   if(ia>0){a.vx-=impulse*nx*ia;a.vy-=impulse*ny*ia;a.rotation-=Math.toDegrees(impulse*ja*invA);}
   if(ib>0){b.vx+=impulse*nx*ib;b.vy+=impulse*ny*ib;b.rotation+=Math.toDegrees(impulse*jb*invB);}
   if(-rel>0){trace("COLLISION",a.id,b.id,0,"",Math.min(1,-rel/850));mechanics.impact(a,b,Math.min(1,-rel/850));}
   if(-rel>0&&!scene.rules.isEmpty())rules.event(new Event(EventType.COLLISION,tick,a.id,b.id,Math.min(1,-rel/850)));
   if(-rel>30&&(a.style.impact||b.style.impact)&&flashes.size()<128)flashes.add(new double[]{c.x,c.y,tick,(a.style.impact?a:b).color});
   if(ev!=null&&-rel>30&&a.sound&&b.sound)ev.event(new Event(EventType.IMPACT,tick,a.id,b.id,Math.min(1,-rel/850),a.audio.kind!=SoundStyle.Kind.DEFAULT||a.audio.pitch!=1||a.audio.volume!=1?a.audio:b.audio.kind!=SoundStyle.Kind.DEFAULT||b.audio.pitch!=1||b.audio.volume!=1?b.audio:null));
  }
  double correction=(c.depth+.001)/sum;
  if(ia>0){a.x-=nx*correction*ia;a.y-=ny*correction*ia;}if(ib>0){b.x+=nx*correction*ib;b.y+=ny*correction*ib;}
 }
 public long fingerprint(){long h=tick*31+escaped;for(Scene.Body b:bodies){h=h*31+b.id;for(double v:new double[]{b.x,b.y,b.vx,b.vy,b.angle,b.rotation})h=h*31+Double.doubleToLongBits(v);}return h;}
}

