package com.saliall.simulationstudio;
public final class StudioTest{
 public static void main(String[] args)throws Exception{
  Scene s=new Scene();Scene.Body b=s.add(Scene.Kind.BALL);b.style.trail=2;b.style.gradient=true;b.audio.kind=SoundStyle.Kind.NOTE;Caption c=new Caption();c.text="{balls} / {time}";s.captions.add(c);
  Scene q=ProjectBook.decode(new ProjectBook(s).encode()).current().scene;SceneTest.check(q.objects.get(0).style.gradient&&q.captions.get(0).resolve(2,3,240,1,0).equals("2 / 1.0"),"style and caption round trip");
  SceneWorld w=new SceneWorld(q);for(int i=0;i<240;i++)w.step(null);SceneTest.check(w.trails.get(b.id).size()==30,"fixed step trail");
  AudioMixer mixer=new AudioMixer(s,null);float[] samples=new float[48000];mixer.mix(samples,0,new SceneWorld.Event(SceneWorld.EventType.IMPACT,120,1,2,1,b.audio));SceneTest.check(samples[23999]==0&&Math.abs(samples[24020])>.001,"sample epoch");
  SceneTest.check(ImpactAudio.sample(20)<29500&&ImpactAudio.sample(-20)>-29500&&Math.abs(ImpactAudio.sample(.2f)-6553)<2,"soft peak limiter");
  System.out.println("STUDIO_OK style/caption persistence, deterministic trails, timed music");
 }
}
