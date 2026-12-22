package com.saliall.simulationstudio;
import java.util.Arrays;

public final class PhysicsTest {
    static void check(boolean yes, String message) { if (!yes) throw new AssertionError(message); }
    static void near(double a,double b,double e,String msg){check(Math.abs(a-b)<e,msg+" "+a+" != "+b);}
    public static void main(String[] args) {
        Config c=new Config(); c.count=5; c.gravity=350; c.speed=500; c.rotation=67; c.gap=45;
        World a=new World(c), b=new World(c);
        float[] audio=new float[48000*3];
        for(int i=0;i<720;i++){a.step((tick,impact)->ImpactAudio.mix(audio,tick,impact));b.step(null);}
        check(a.fingerprint()==b.fingerprint(),"deterministic including event consumer");
        check(a.tick==720,"fixed 240 Hz");
        check(a.balls.size()<=World.MAX_BALLS,"population cap");
        for(World.Ball p:a.balls) check(Double.isFinite(p.x+p.y+p.vx+p.vy),"finite simulation");
        Config closed=new Config();closed.count=1;closed.gravity=0;closed.gap=0;closed.rotation=0;closed.restitution=1;closed.speed=700;
        World w=new World(closed);
        for(int i=0;i<4800;i++){w.step(null); World.Ball p=w.balls.get(0);check(Math.hypot(p.x,p.y)<closed.radius+1,"closed ring containment");}
        World.Ball p=w.balls.get(0); near(Math.hypot(p.vx,p.vy),700,0.01,"elastic speed");
        Config open=new Config();open.count=1;open.gravity=0;open.gap=120;open.rotation=0;open.speed=400;open.spawn=2;
        World e=new World(open);World.Ball q=e.balls.get(0);q.x=open.radius-open.ballRadius-2;q.y=0;q.vx=400;q.vy=0;
        for(int i=0;i<80;i++)e.step(null);
        check(e.escaped>=1 && e.balls.size()>=2,"gap escapes and spawns");
        float[] pcm=new float[48000];ImpactAudio.mix(pcm,120,1); 
        check(pcm[23999]==0 && Math.abs(pcm[24010])>0,"audio begins at simulation tick");
        check(Arrays.equals(ImpactAudio.pcm(pcm),ImpactAudio.pcm(pcm)),"reproducible audio bytes");
        System.out.println("PHYSICS OK: deterministic 240Hz, containment, elastic reflection, exit reproduction, audio timestamp");
    }
}
