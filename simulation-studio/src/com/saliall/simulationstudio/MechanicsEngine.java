package com.saliall.simulationstudio;
import java.util.*;
final class MechanicsEngine{
 final SceneWorld w;final Random random;final Map<Long,Integer> spawnCount=new HashMap<>();final Map<Long,Long> cooldown=new HashMap<>();final Map<Long,Set<Long>> zones=new HashMap<>();final Set<String> opticalContacts=new HashSet<>();final Set<Long> destroyed=new HashSet<>();
 boolean active;
 MechanicsEngine(SceneWorld w){this.w=w;random=new Random(w.scene.seed^0x5ca1L);}
 void pre(SceneWorld.Events out){ArrayList<Scene.Body> extras=new ArrayList<>();for(Scene.Body b:w.bodies)if(b.special())extras.add(b);active=!extras.isEmpty();if(!active)return;
  for(Scene.Body source:extras){Mechanics m=source.mechanics;
   if(source.kind==Scene.Kind.GENERATOR){if(w.tick%Math.max(1,Math.round(m.interval*SceneWorld.HZ))!=0)continue;int n=spawnCount.getOrDefault(source.id,0);for(int i=0;i<m.quantity&&n<m.limit;i++,n++){Scene.Body b=new Scene.Body(1,Scene.Kind.BALL);b.radius=m.particleRadius;b.x=source.x;b.y=source.y;b.color=source.color;b.style=source.style.copy();b.audio=source.audio.copy();b.group=source.group;b.collision=!m.particles;double dir=Math.toRadians(source.angle)+(random.nextDouble()-.5)*.6;b.vx=Math.cos(dir)*source.spawnSpeed;b.vy=Math.sin(dir)*source.spawnSpeed;w.addRuntime(b,source.id,"CREATE",0);}spawnCount.put(source.id,n);continue;}
   if(source.kind!=Scene.Kind.FIELD&&source.kind!=Scene.Kind.ZONE&&source.kind!=Scene.Kind.PORTAL)continue;
   Set<Long> inside=zones.computeIfAbsent(source.id,k->new HashSet<>());HashSet<Long> now=new HashSet<>();for(Scene.Body b:w.bodies){if(b.special()||b.mode!=Scene.Mode.DYNAMIC)continue;double dx=source.x-b.x,dy=source.y-b.y,d=Math.hypot(dx,dy);if(d>source.radius)continue;now.add(b.id);
    if(source.kind==Scene.Kind.FIELD){double a=Math.toRadians(source.angle);if(m.field==Mechanics.Field.RADIAL&&d>1){b.vx+=dx/d*m.strength*SceneWorld.DT;b.vy+=dy/d*m.strength*SceneWorld.DT;}else if(m.field!=Mechanics.Field.RADIAL){b.vx+=Math.cos(a)*m.strength*SceneWorld.DT;b.vy+=Math.sin(a)*m.strength*SceneWorld.DT;if(m.field==Mechanics.Field.GRAVITY)b.vy-=w.scene.gravity*b.gravityScale*SceneWorld.DT;}}
    else if(source.kind==Scene.Kind.ZONE&&!inside.contains(b.id)){b.vx*=m.speedFactor;b.vy*=m.speedFactor;w.limitRuntime(b);}
    else if(source.kind==Scene.Kind.PORTAL&&w.tick>=cooldown.getOrDefault(b.id,0L)&&!inside.contains(b.id)){Scene.Body dest=w.body(m.portalTarget);if(dest==null||dest.kind!=Scene.Kind.PORTAL||dest.id==source.id)continue;double a=Math.toRadians(dest.angle-source.angle),cs=Math.cos(a),sn=Math.sin(a),vx=b.vx,vy=b.vy;b.vx=vx*cs-vy*sn;b.vy=vx*sn+vy*cs;double exit=Math.toRadians(dest.angle);b.x=dest.x+Math.cos(exit)*(dest.radius+b.extent()+5);b.y=dest.y+Math.sin(exit)*(dest.radius+b.extent()+5);cooldown.put(b.id,w.tick+SceneWorld.HZ/4);w.trace("PORTAL",source.id,b.id,dest.id,"",1);}
   }zones.put(source.id,now);
  }
  if(w.tick%240==0){cooldown.keySet().removeIf(id->w.body(id)==null);zones.keySet().removeIf(id->w.body(id)==null);spawnCount.keySet().removeIf(id->w.body(id)==null);}
 }
 void impact(Scene.Body a,Scene.Body b,double strength){if(a.mechanics.destructible){a.health-=strength*a.mechanics.damage;if(a.health<=0&&destroyed.add(a.id))w.trace("DESTROY",b.id,a.id,0,"impact",strength);}if(b.mechanics.destructible){b.health-=strength*b.mechanics.damage;if(b.health<=0&&destroyed.add(b.id))w.trace("DESTROY",a.id,b.id,0,"impact",strength);}}
 void post(SceneWorld.Events out,RuleEngine rules){if(!destroyed.isEmpty()){w.bodies.removeIf(b->destroyed.contains(b.id));destroyed.clear();}
  if(active&&w.tick%8==0){HashSet<String> now=new HashSet<>();for(Optics.Beam beam:Optics.trace(w.bodies,w.diagnostic==null?null:w)){if(beam.hit==0)continue;String key=beam.emitter+":"+beam.hit;now.add(key);if(!opticalContacts.contains(key)){Scene.Body hit=w.body(beam.hit);w.trace("OPTICAL",beam.emitter,beam.hit,0,hit==null?"UNKNOWN":hit.mechanics.optic.name(),beam.energy);SceneWorld.Event e=new SceneWorld.Event(SceneWorld.EventType.COLLISION,w.tick,beam.emitter,beam.hit,beam.energy);rules.event(e);Scene.Body b=w.body(beam.hit);if(b!=null&&b.style.impact&&w.flashes.size()<128)w.flashes.add(new double[]{beam.endX,beam.endY,w.tick,b.color});}}opticalContacts.clear();opticalContacts.addAll(now);}
 }
}
