package com.saliall.simulationstudio;
import java.util.*;
/** Events are collected during physics and applied only after contacts; no recursive dispatch. */
final class RuleEngine {
 static final int MAX_RULES=64,MAX_EVENTS=512,MAX_JOBS=512,MAX_ACTIONS=256;
 final SceneWorld w;final Random random;final int[] repeats;final boolean[] countState;final List<Set<Long>> regions=new ArrayList<>();final ArrayList<SceneWorld.Event> contacts=new ArrayList<>();
 final PriorityQueue<Job> jobs=new PriorityQueue<>(Comparator.<Job>comparingLong(j->j.due).thenComparingLong(j->j.order));long sequence;int work;
 static final class Job{long due,order,id,other;int index;Job(long d,long o,int i,long id,long other){due=d;order=o;index=i;this.id=id;this.other=other;}}
 RuleEngine(SceneWorld w){this.w=w;random=new Random(w.scene.seed^0x519da7L);int n=w.scene.rules.size();repeats=new int[n];countState=new boolean[n];for(Rule r:w.scene.rules){Set<Long> s=new HashSet<>();for(Scene.Body b:w.bodies)if(in(r,b))s.add(b.id);regions.add(s);}}
 static boolean in(Rule r,Scene.Body b){return Rule.matches(r.source,b)&&Math.hypot(b.x-r.x,b.y-r.y)<=r.radius;}
 void event(SceneWorld.Event e){if(e.type==SceneWorld.EventType.COLLISION){if(contacts.size()<MAX_EVENTS)contacts.add(e);else w.trace("LIMIT",e.source,e.target,0,"rule_event_queue",1);}}
 boolean test(Rule.Condition c,double n,Scene.Body b,double strength){switch(c){case SPEED_ABOVE:return b!=null&&Math.hypot(b.vx,b.vy)>=n;case COUNT_ABOVE:return w.ballCount()>=n;case COUNT_BELOW:return w.ballCount()<=n;case TIME_ABOVE:return w.tick>=n*SceneWorld.HZ;case STRENGTH_ABOVE:return strength>=n;default:return true;}}
 void offer(int i,Scene.Body a,Scene.Body b,double strength){Rule r=w.scene.rules.get(i);if(r.repeat>0&&repeats[i]>=r.repeat)return;boolean one=test(r.first,r.threshold1,a,strength),two=test(r.second,r.threshold2,a,strength);if(!(r.any?(one||two):(one&&two))||random.nextDouble()>=r.chance)return;if(jobs.size()>=MAX_JOBS){w.trace("LIMIT",a==null?0:a.id,b==null?0:b.id,i,"rule_job_queue",1);return;}repeats[i]++;w.trace("RULE_SCHEDULE",a==null?0:a.id,b==null?0:b.id,i,r.action.name(),1);jobs.add(new Job(w.tick+Math.round(r.delay*SceneWorld.HZ),sequence++,i,a==null?-1:a.id,b==null?-1:b.id));}
 void step(SceneWorld.Events out){work=0;for(int i=0;i<w.scene.rules.size();i++){Rule r=w.scene.rules.get(i);switch(r.trigger){
 case START:if(w.tick==1)offer(i,null,null,1);break;
 case TIME:if(w.tick==Math.max(1,Math.round(r.period*SceneWorld.HZ)))offer(i,null,null,1);break;
 case TIMER:if(w.tick%Math.max(1,Math.round(r.period*SceneWorld.HZ))==0)offer(i,null,null,1);break;
 case COUNT:int n=0;for(Scene.Body b:w.bodies)if(Rule.matches(r.source,b))n++;boolean hit=n>=(r.countThreshold<0?r.a:r.countThreshold);if(hit&&!countState[i])offer(i,null,null,1);countState[i]=hit;break;
 case COLLISION:for(SceneWorld.Event e:contacts){Scene.Body a=w.body(e.source),b=w.body(e.target);if(Rule.matches(r.source,a)&&Rule.matches(r.other,b))offer(i,a,b,e.strength);else if(Rule.matches(r.source,b)&&Rule.matches(r.other,a))offer(i,b,a,e.strength);}break;
 case ENTER:case EXIT:Set<Long> old=regions.get(i),now=new HashSet<>();for(Scene.Body b:w.bodies){if(!Rule.matches(r.source,b))continue;boolean inside=in(r,b),was=old.contains(b.id);if(inside)now.add(b.id);if(r.trigger==Rule.Trigger.ENTER?inside&&!was:!inside&&was)offer(i,b,null,1);}regions.set(i,now);break;
 }}contacts.clear();while(!jobs.isEmpty()&&jobs.peek().due<=w.tick&&work<MAX_ACTIONS){Job j=jobs.poll();apply(j,out);}if(work>=MAX_ACTIONS){w.capacityReached=true;w.trace("LIMIT",0,0,0,"rule_action_budget",1);}}
 void apply(Job j,SceneWorld.Events out){Rule r=w.scene.rules.get(j.index);Scene.Body origin=w.body(j.id);w.trace("RULE_EXECUTE",j.id,j.other,j.index,r.action.name(),1);switch(r.action){
 case GRAVITY:w.scene.gravity=SceneEditor.clamp(r.a,-1800,1800);work++;return;
 case COUNTER:w.counter+=Math.round(r.a);work++;return;
 case STOP:w.stopped=true;work++;return;
 case SOUND:if(out!=null)out.event(new SceneWorld.Event(SceneWorld.EventType.IMPACT,w.tick,j.id,j.other,SceneEditor.clamp(r.a,0,1),r.audio));work++;return;
 case CREATE:for(int i=0;i<Math.max(1,Math.min(16,(int)r.a))&&work<MAX_ACTIONS;i++){Scene.Body b=new Scene.Body(1,r.kind);b.x=r.x+i*12;b.y=r.y;b.color=r.color;b.vx=r.b;w.addRuntime(b,j.id,"CREATE",j.index);work++;}return;
 default:break;}
 ArrayList<Scene.Body> selected=new ArrayList<>();for(Scene.Body b:w.bodies)if(r.target.equals("event")?b.id==j.id:r.target.equals("other")?b.id==j.other:Rule.matches(r.target,b))selected.add(b);
 if(selected.isEmpty())w.trace("RULE_NO_TARGET",j.id,j.other,j.index,r.target,1);
 for(Scene.Body b:selected){if(work++>=MAX_ACTIONS)break;w.trace("RULE_TARGET",j.id,b.id,j.index,r.action.name(),1);switch(r.action){
 case MULTIPLY:for(int k=0;k<Math.min(16,Math.max(1,(int)r.a))&&work<MAX_ACTIONS;k++,work++){Scene.Body copy=b.copy();copy.x+=Math.cos(k*2.4)*b.extent()*2;copy.y+=Math.sin(k*2.4)*b.extent()*2;w.addRuntime(copy,b.id,"MULTIPLY",j.index);}break;
 case DELETE:w.trace("DELETE",j.id,b.id,j.index,"rule",1);w.bodies.remove(b);break;case COLOR:b.color=r.color;break;case SIZE:SceneEditor.scale(b,b.copy(),Math.max(.1,r.a));break;
 case SPEED:double angle=Math.atan2(b.vy,b.vx);b.vx=Math.cos(angle)*r.a;b.vy=Math.sin(angle)*r.a;w.limitRuntime(b);break;
 case DIRECTION:double speed=Math.hypot(b.vx,b.vy);b.vx=speed*Math.cos(Math.toRadians(r.a));b.vy=speed*Math.sin(Math.toRadians(r.a));break;
 case ROTATION:b.rotation=SceneEditor.clamp(r.a,-360,360);break;case DAMAGE:b.health-=Math.max(0,r.a);if(b.health<=0){w.trace("DESTROY",j.id,b.id,j.index,"rule",1);w.bodies.remove(b);}break;default:break;
 }}}
}
