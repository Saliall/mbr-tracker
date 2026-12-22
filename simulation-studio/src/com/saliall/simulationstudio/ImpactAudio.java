package com.saliall.simulationstudio;
/** The same procedural short click is used in preview and frame-timed export. */
public final class ImpactAudio {
    public static final int RATE=48000, LENGTH=1920;
    private static final float[] WAVE=new float[LENGTH];
    static{
        for(int i=0;i<LENGTH;i++){
            double t=(double)i/RATE, env=Math.min(1,i/32.0)*Math.exp(-t*135);
            WAVE[i]=(float)(env*(Math.sin(t*2*Math.PI*880)*.72+Math.sin(t*2*Math.PI*1760)*.28)*.65);
        }
    }
    public static void mix(float[] target,long tick,double strength){
        mixAt(target,tick*RATE/World.HZ,strength);
    }
    static void mixAt(float[] target,long start,double strength){
        for(int i=0;i<LENGTH&&start+i<target.length;i++)if(start+i>=0)target[(int)start+i]+=WAVE[i]*strength;
    }
    static short sample(float value){double a=Math.abs(value);double limited=a<=.72?a:.72+.18*(1-Math.exp(-(a-.72)/.18));return (short)Math.round(Math.copySign(limited,value)*32767);}
    public static byte[] pcm(float[] samples){
        byte[] result=new byte[samples.length*2];
        for(int i=0;i<samples.length;i++){int v=sample(samples[i]);
            result[i*2]=(byte)v;result[i*2+1]=(byte)(v>>8);}
        return result;
    }
    public static byte[] click(){return pcm(WAVE);}
}

