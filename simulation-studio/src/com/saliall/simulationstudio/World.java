package com.saliall.simulationstudio;

import java.util.ArrayList;
import java.util.Random;

/** Fixed-step, deterministic circular arena. Positions are relative to ring center. */
public final class World {
    public static final int HZ=240, MAX_BALLS=180;
    private static final double DT=1.0/HZ, TAU=2*Math.PI;
    public interface Events { void impact(long tick,double strength); }
    public static final class Ball {
        public double x,y,vx,vy;
        Ball(double x,double y,double vx,double vy){this.x=x;this.y=y;this.vx=vx;this.vy=vy;}
    }
    public final Config config;
    public final ArrayList<Ball> balls=new ArrayList<>();
    private final Random rng;
    public long tick=0, escaped=0;
    public boolean capacityReached=false;
    public World(Config c){
        c.validate(); config=c.copy();rng=new Random(c.seed);
        for(int i=0;i<c.count;i++) if(!spawn()) {capacityReached=true;break;}
    }
    public double angle(){return Math.toRadians(config.rotation)*tick/HZ;}
    private boolean spawn(){
        if(balls.size()>=MAX_BALLS)return false;
        double max=config.radius-config.thickness*.5-config.ballRadius-2;
        for(int i=0;i<600;i++){
            double a=rng.nextDouble()*TAU,r=Math.sqrt(rng.nextDouble())*max;
            double x=Math.cos(a)*r,y=Math.sin(a)*r; boolean free=true;
            for(Ball b:balls)if(Math.hypot(x-b.x,y-b.y)<config.ballRadius*2+1){free=false;break;}
            if(free){double d=rng.nextDouble()*TAU;balls.add(new Ball(x,y,Math.cos(d)*config.speed,Math.sin(d)*config.speed));return true;}
        }
        return false;
    }
    static double wrap(double a){return Math.atan2(Math.sin(a),Math.cos(a));}
    public void step(Events ev){
        tick++;double gap=Math.toRadians(config.gap)*.5, center=angle(), omega=Math.toRadians(config.rotation);
        for(Ball b:balls){
            b.vy+=config.gravity*DT;
            limit(b);b.x+=b.vx*DT;b.y+=b.vy*DT;
        }
        // Equal-mass hard disks: impulse only when approaching; positional correction removes overlap.
        for(int i=0;i<balls.size();i++)for(int j=i+1;j<balls.size();j++){
            Ball a=balls.get(i),b=balls.get(j);double dx=b.x-a.x,dy=b.y-a.y,d=Math.hypot(dx,dy),target=config.ballRadius*2;
            if(d>=target)continue;
            double nx=d>1e-8?dx/d:1,ny=d>1e-8?dy/d:0;
            double correction=(target-d)*.5; a.x-=nx*correction;a.y-=ny*correction;b.x+=nx*correction;b.y+=ny*correction;
            double rel=(b.vx-a.vx)*nx+(b.vy-a.vy)*ny;
            if(rel<0){double imp=-(1+config.restitution)*rel*.5;a.vx-=imp*nx;a.vy-=imp*ny;b.vx+=imp*nx;b.vy+=imp*ny;emit(ev,-rel);}
        }
        // Nearest point on the rotating stroked arc (round endpoints included).
        // Wall velocity is evaluated at that point, so moving endpoints transfer momentum.
        double contact=config.ballRadius+config.thickness*.5;
        int spawnCount=0;
        for(int i=balls.size()-1;i>=0;i--){
            Ball b=balls.get(i);
            double theta=Math.atan2(b.y,b.x),delta=wrap(theta-center);
            double t=Math.abs(delta)>=gap?theta:center+(delta>=0?gap:-gap);
            double wx=config.radius*Math.cos(t),wy=config.radius*Math.sin(t);
            double dx=b.x-wx,dy=b.y-wy,d=Math.hypot(dx,dy);
            if(d<contact){
                double nx=d>1e-8?dx/d:-Math.cos(t),ny=d>1e-8?dy/d:-Math.sin(t);
                b.x=wx+nx*(contact+.001);b.y=wy+ny*(contact+.001);
                double vx=-omega*wy,vy=omega*wx;
                double approach=(b.vx-vx)*nx+(b.vy-vy)*ny;
                if(approach<0){b.vx-=(1+config.restitution)*approach*nx;b.vy-=(1+config.restitution)*approach*ny;emit(ev,-approach);}
            }
            limit(b);
            if(Math.hypot(b.x,b.y)>config.radius+contact+2){
                balls.remove(i);escaped++;spawnCount+=config.spawn;
            }
        }
        // Exited balls are replaced by the selected number of new balls inside.
        for(int i=0;i<spawnCount;i++)if(!spawn()){capacityReached=true;break;}
    }
    private void emit(Events e,double speed){if(e!=null&&speed>30)e.impact(tick,Math.min(1,speed/850));}
    private void limit(Ball b){double s=Math.hypot(b.vx,b.vy);if(s>1500){b.vx*=1500/s;b.vy*=1500/s;}}
    public long fingerprint(){
        long h=tick*31+escaped;
        for(Ball b:balls){h=h*31+Double.doubleToLongBits(b.x);h=h*31+Double.doubleToLongBits(b.y);
            h=h*31+Double.doubleToLongBits(b.vx);h=h*31+Double.doubleToLongBits(b.vy);}
        return h;
    }
}
