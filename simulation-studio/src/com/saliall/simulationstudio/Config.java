package com.saliall.simulationstudio;

/** Scene settings, in 1080x1920 logical pixels, seconds and degrees. */
public final class Config {
    public int count=3, ballRadius=18, radius=400, thickness=14, gap=42, spawn=2,
        ballColor=0xff2dd4bf, ringColor=0xfff0f3ff, background=0xff101523, fps=60, seconds=10;
    public double speed=520, gravity=420, restitution=.98, rotation=62;
    public boolean sound=true, counter=true;
    public long seed=2026;
    public Config copy(){
        Config c=new Config();c.count=count;c.ballRadius=ballRadius;c.radius=radius;c.thickness=thickness;
        c.gap=gap;c.spawn=spawn;c.ballColor=ballColor;c.ringColor=ringColor;c.background=background;
        c.fps=fps;c.seconds=seconds;c.speed=speed;c.gravity=gravity;c.restitution=restitution;c.rotation=rotation;
        c.sound=sound;c.counter=counter;c.seed=seed;return c;
    }
    public void validate(){
        if(count<1||count>100||ballRadius<8||ballRadius>30||radius<240||radius>465||thickness<6||thickness>40
            ||gap<0||gap>160||spawn<0||spawn>4||!range(speed,50,1200)||!range(gravity,0,1800)
            ||!range(restitution,.2,1)||!range(rotation,-180,180)||(fps!=30&&fps!=60)||seconds<1||seconds>60)
            throw new IllegalArgumentException("Invalid scene bounds");
    }
    private static boolean range(double value,double min,double max){return Double.isFinite(value)&&value>=min&&value<=max;}
}
