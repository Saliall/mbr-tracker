package com.saliall.simulationstudio;
import android.content.Context;
import android.content.SharedPreferences;

final class Settings {
    private static SharedPreferences prefs(Context c){return c.getSharedPreferences("scene-v1",Context.MODE_PRIVATE);}
    static Config load(Context ctx){
        Config c=new Config();SharedPreferences p=prefs(ctx);
        c.count=p.getInt("count",c.count);c.ballRadius=p.getInt("ballRadius",c.ballRadius);c.radius=p.getInt("radius",c.radius);
        c.thickness=p.getInt("thickness",c.thickness);c.gap=p.getInt("gap",c.gap);c.spawn=p.getInt("spawn",c.spawn);
        c.ballColor=p.getInt("ballColor",c.ballColor);c.ringColor=p.getInt("ringColor",c.ringColor);c.background=p.getInt("bg",c.background);
        c.speed=p.getFloat("speed",(float)c.speed);c.gravity=p.getFloat("gravity",(float)c.gravity);
        c.restitution=p.getFloat("restitution",(float)c.restitution);c.rotation=p.getFloat("rotation",(float)c.rotation);
        c.fps=p.getInt("fps",c.fps);c.seconds=p.getInt("seconds",c.seconds);c.sound=p.getBoolean("sound",c.sound);c.counter=p.getBoolean("counter",c.counter);
        c.seed=p.getLong("seed",c.seed);try{c.validate();return c;}catch(IllegalArgumentException ex){return new Config();}
    }
    static void save(Context ctx,Config c){
        c.validate();prefs(ctx).edit().putInt("count",c.count).putInt("ballRadius",c.ballRadius).putInt("radius",c.radius)
          .putInt("thickness",c.thickness).putInt("gap",c.gap).putInt("spawn",c.spawn)
          .putInt("ballColor",c.ballColor).putInt("ringColor",c.ringColor).putInt("bg",c.background)
          .putFloat("speed",(float)c.speed).putFloat("gravity",(float)c.gravity).putFloat("restitution",(float)c.restitution)
          .putFloat("rotation",(float)c.rotation).putInt("fps",c.fps).putInt("seconds",c.seconds)
          .putBoolean("sound",c.sound).putBoolean("counter",c.counter).putLong("seed",c.seed).apply();
    }
}
