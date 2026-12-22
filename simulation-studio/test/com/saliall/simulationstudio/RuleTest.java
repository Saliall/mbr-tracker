package com.saliall.simulationstudio;
public class RuleTest{
 public static void main(String[] args)throws Exception{
  Scene s=new Scene();s.gravity=0;Scene.Body b=s.add(Scene.Kind.BALL);b.group="blue";b.vx=100;
  Rule r=new Rule();r.trigger=Rule.Trigger.START;r.action=Rule.Action.COLOR;r.target="@blue";r.color=0xff123456;r.delay=.1;s.rules.add(r);
  Rule timer=new Rule();timer.trigger=Rule.Trigger.TIMER;timer.action=Rule.Action.COUNTER;timer.period=.1;timer.a=2;timer.repeat=2;s.rules.add(timer);
  Rule count=new Rule();count.trigger=Rule.Trigger.COUNT;count.action=Rule.Action.GRAVITY;count.source="BALL";count.a=1;s.rules.add(count);
  SceneWorld w=new SceneWorld(s);for(int i=0;i<24;i++)w.step(null);SceneTest.check(w.body(b.id).color!=r.color,"delay");w.step(null);SceneTest.check(w.body(b.id).color==r.color,"group rule fires");for(int i=0;i<100;i++)w.step(null);SceneTest.check(w.counter==4,"timer repeat");SceneTest.check(w.scene.gravity==1,"count threshold");
  Scene copy=ProjectBook.decode(new ProjectBook(s).encode()).current().scene;SceneTest.check(copy.rules.size()==3&&copy.objects.get(0).group.equals("blue"),"rule persistence");
  Scene stop=new Scene();Rule q=new Rule();q.trigger=Rule.Trigger.START;q.action=Rule.Action.STOP;stop.rules.add(q);SceneWorld t=new SceneWorld(stop);t.step(null);t.step(null);SceneTest.check(t.stopped&&t.tick==1,"stop");
  System.out.println("RULE_OK delayed group action, count threshold, timer repeat, persistence, stop");
 }
}
