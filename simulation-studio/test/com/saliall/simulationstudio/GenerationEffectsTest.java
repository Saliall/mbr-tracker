package com.saliall.simulationstudio;
public final class GenerationEffectsTest{
 public static void main(String[] args){
  Scene s=new Scene();s.gravity=0;Scene.Body a=s.add(Scene.Kind.BALL);a.x=200;a.y=500;a.radius=35;a.vx=480;a.style.impact=true;
  Scene.Body b=s.add(Scene.Kind.RECT);b.x=400;b.y=500;b.w=100;b.h=100;b.health=1;b.mechanics.destructible=true;b.mechanics.damage=100;b.style.impact=true;
  Scene silent=s.copy();for(Scene.Body x:silent.objects)x.style.impact=false;
  SceneWorld w=new SceneWorld(s),v=new SceneWorld(silent),again=new SceneWorld(s);int count=0;
  for(int i=0;i<480;i++){w.step(null);v.step(null);again.step(null);if(w.fingerprint()!=v.fingerprint()||w.fingerprint()!=again.fingerprint())throw new AssertionError("visual effects changed physics");if(w.visualEvents.size()!=again.visualEvents.size())throw new AssertionError("visual determinism");count=Math.max(count,w.visualEvents.size());}
  if(count==0||!w.visualEvents.isEmpty()||!v.visualEvents.isEmpty())throw new AssertionError("effect lifetime");
  System.out.println("GENERATION_EFFECTS_OK");
 }
}
