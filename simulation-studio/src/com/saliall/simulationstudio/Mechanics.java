package com.saliall.simulationstudio;
import java.io.*;
/** Optional object properties; special bodies are non-colliding scene objects. */
public final class Mechanics{
 public enum Optic{PASS,REFLECT,SPLIT,ABSORB}
 public enum Field{RADIAL,DIRECTIONAL,GRAVITY}
 public Optic optic=Optic.PASS;public Field field=Field.RADIAL;
 public double strength=450,interval=.25,particleRadius=12,splitAngle=25,speedFactor=1.5,damage=0;public long portalTarget=0;
 public int quantity=1,limit=120,bounces=12;
 public boolean particles=false,destructible=false;
 public Mechanics copy(){Mechanics m=new Mechanics();m.optic=optic;m.field=field;m.strength=strength;m.interval=interval;m.particleRadius=particleRadius;m.splitAngle=splitAngle;m.speedFactor=speedFactor;m.damage=damage;m.portalTarget=portalTarget;m.quantity=quantity;m.limit=limit;m.bounces=bounces;m.particles=particles;m.destructible=destructible;return m;}
 void validate(){Scene.finite(strength,-1800,1800);Scene.finite(interval,1.0/240,60);Scene.finite(particleRadius,5,100);Scene.finite(splitAngle,1,80);Scene.finite(speedFactor,.1,4);Scene.finite(damage,0,100);if(quantity<1||quantity>16||limit<1||limit>1000||bounces<0||bounces>32||portalTarget<0)throw new IllegalArgumentException("Invalid mechanics");}
 void write(DataOutputStream d)throws IOException{validate();d.writeUTF(optic.name());d.writeUTF(field.name());for(double v:new double[]{strength,interval,particleRadius,splitAngle,speedFactor,damage})d.writeDouble(v);d.writeLong(portalTarget);d.writeInt(quantity);d.writeInt(limit);d.writeInt(bounces);d.writeBoolean(particles);d.writeBoolean(destructible);}
 static Mechanics read(DataInputStream d)throws IOException{Mechanics m=new Mechanics();m.optic=Optic.valueOf(d.readUTF());m.field=Field.valueOf(d.readUTF());m.strength=d.readDouble();m.interval=d.readDouble();m.particleRadius=d.readDouble();m.splitAngle=d.readDouble();m.speedFactor=d.readDouble();m.damage=d.readDouble();m.portalTarget=d.readLong();m.quantity=d.readInt();m.limit=d.readInt();m.bounces=d.readInt();m.particles=d.readBoolean();m.destructible=d.readBoolean();m.validate();return m;}
}
