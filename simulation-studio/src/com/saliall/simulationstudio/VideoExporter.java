package com.saliall.simulationstudio;

import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.media.*;
import android.net.Uri;
import android.os.Environment;
import android.provider.MediaStore;
import android.view.Surface;
import java.io.*;
import java.nio.ByteBuffer;
import java.util.concurrent.atomic.AtomicBoolean;

/** Offline render from t=0. Encodes two temporary tracks, interleaves them into one MP4,
 * and publishes completed output only. No screen recording or microphone. */
public final class VideoExporter {
    public interface Progress {void update(int percent);}
    private static final String AVC="video/avc", AAC="audio/mp4a-latm";
    private static void cancelled(AtomicBoolean c)throws IOException{if(c.get())throw new IOException("Экспорт отменён");}
    public static File render(Context context,Config cfg,Progress progress,AtomicBoolean cancel)throws Exception{
        return render(context,Scene.legacy(cfg),progress,cancel);
    }
    public static File render(Context context,Scene cfg,Progress progress,AtomicBoolean cancel)throws Exception{
        cfg.validate(); Scene c=cfg.copy();
        File dir=context.getCacheDir(),video=null,audio=null,out=null;
        boolean success=false;
        try{
            video=File.createTempFile("scene-video-",".mp4",dir);audio=File.createTempFile("scene-audio-",".mp4",dir);out=File.createTempFile("scene-result-",".mp4",dir);
            float[] samples=new float[c.seconds*ImpactAudio.RATE];
            encodeVideo(context,c,video,samples,progress,cancel);
            cancelled(cancel);int delayFrames=encodeAudio(audio,ImpactAudio.pcm(samples),cancel);
            progress.update(94);cancelled(cancel);combine(video,audio,out,c.seconds,delayFrames,cancel);
            cancelled(cancel);progress.update(100);success=true;return out;
        }finally{if(video!=null)video.delete();if(audio!=null)audio.delete();if(!success&&out!=null)out.delete();}
    }
    private static final class Writer implements AutoCloseable{
        final MediaMuxer mux; boolean started=false,ended=false;int track=-1;
        final MediaCodec.BufferInfo info=new MediaCodec.BufferInfo();
        Writer(File path)throws IOException{mux=new MediaMuxer(path.toString(),MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4);}
        void drain(MediaCodec codec,boolean wait,AtomicBoolean cancel)throws Exception{
            long deadline=System.nanoTime()+30_000_000_000L;
            while(!ended){
                cancelled(cancel);
                int i=codec.dequeueOutputBuffer(info,wait?10000:0);
                if(i==MediaCodec.INFO_TRY_AGAIN_LATER){if(!wait)return;if(System.nanoTime()>deadline)throw new IOException("Encoder output timeout");continue;}
                if(i==MediaCodec.INFO_OUTPUT_FORMAT_CHANGED){if(started)throw new IOException("Encoder format changed twice");track=mux.addTrack(codec.getOutputFormat());mux.start();started=true;}
                else if(i>=0){
                    ByteBuffer b=codec.getOutputBuffer(i);
                    if(info.size>0&&(info.flags&MediaCodec.BUFFER_FLAG_CODEC_CONFIG)==0){if(!started||b==null)throw new IOException("No track format");b.position(info.offset);b.limit(info.offset+info.size);mux.writeSampleData(track,b,info);}
                    ended=(info.flags&MediaCodec.BUFFER_FLAG_END_OF_STREAM)!=0;codec.releaseOutputBuffer(i,false);
                    deadline=System.nanoTime()+30_000_000_000L;
                }
            }
        }
        @Override public void close(){try{if(started)mux.stop();}finally{mux.release();}}
    }
    private static void encodeVideo(Context context,Scene c,File video,float[] samples,Progress progress,AtomicBoolean cancel)throws Exception{
        MediaFormat format=MediaFormat.createVideoFormat(AVC,SceneRenderer.WIDTH,SceneRenderer.HEIGHT);
        format.setInteger(MediaFormat.KEY_COLOR_FORMAT,MediaCodecInfo.CodecCapabilities.COLOR_FormatSurface);
        format.setInteger(MediaFormat.KEY_BIT_RATE,c.fps==60?14_000_000:9_000_000);
        format.setInteger(MediaFormat.KEY_FRAME_RATE,c.fps);format.setInteger(MediaFormat.KEY_I_FRAME_INTERVAL,1);
        format.setInteger(MediaFormat.KEY_MAX_B_FRAMES,0);
        MediaCodec codec=MediaCodec.createEncoderByType(AVC);Surface input=null;Bitmap bitmap=null;boolean running=false;
        try(Writer writer=new Writer(video)){
            codec.configure(format,null,null,MediaCodec.CONFIGURE_FLAG_ENCODE);input=codec.createInputSurface();codec.start();running=true;
            bitmap=Bitmap.createBitmap(SceneRenderer.WIDTH,SceneRenderer.HEIGHT,Bitmap.Config.ARGB_8888);
            Canvas canvas=new Canvas(bitmap);SceneRenderer renderer=new SceneRenderer();SceneWorld world=new SceneWorld(c);
            AudioMixer mixer=new AudioMixer(c,new AudioFiles(context));mixer.background(samples,0);SceneWorld.Events events=e->mixer.mix(samples,0,e);
            int frames=c.seconds*c.fps,step=SceneWorld.HZ/c.fps;
            try(EncoderSurface egl=new EncoderSurface(input)){
                for(int f=0;f<frames;f++){
                    cancelled(cancel);writer.drain(codec,false,cancel);
                    renderer.draw(canvas,world);egl.frame(bitmap,f,c.fps);writer.drain(codec,false,cancel);
                    for(int k=0;k<step;k++)world.step(events);
                    if(f%Math.max(1,c.fps/5)==0)progress.update((f+1)*88/frames);
                }
                codec.signalEndOfInputStream();writer.drain(codec,true,cancel);
            }
        }finally{if(bitmap!=null)bitmap.recycle();if(input!=null)input.release();try{if(running)codec.stop();}finally{codec.release();}}
    }
    private static int encodeAudio(File audio,byte[] pcm,AtomicBoolean cancel)throws Exception{
        MediaFormat format=MediaFormat.createAudioFormat(AAC,ImpactAudio.RATE,1);
        format.setInteger(MediaFormat.KEY_AAC_PROFILE,MediaCodecInfo.CodecProfileLevel.AACObjectLC);format.setInteger(MediaFormat.KEY_BIT_RATE,128000);format.setInteger(MediaFormat.KEY_MAX_INPUT_SIZE,4096);
        // Prefer the platform software AAC-LC implementation to avoid vendor-dependent priming.
        MediaCodec codec;
        try{codec=MediaCodec.createByCodecName("c2.android.aac.encoder");}
        catch(IOException unavailable){try{codec=MediaCodec.createByCodecName("OMX.google.aac.encoder");}catch(IOException legacyMissing){codec=MediaCodec.createEncoderByType(AAC);}}
        String codecName=codec.getName();boolean running=false;
        // Flush the encoder's delayed tail, then trim its complete priming access units.
        pcm=java.util.Arrays.copyOf(pcm,pcm.length+4*1024*2);
        int delayFrames=0;
        try(Writer writer=new Writer(audio)){
            codec.configure(format,null,null,MediaCodec.CONFIGURE_FLAG_ENCODE);codec.start();running=true;
            int offset=0;boolean eos=false;long deadline=System.nanoTime()+30_000_000_000L;
            while(!eos){
                cancelled(cancel);writer.drain(codec,false,cancel);int i=codec.dequeueInputBuffer(10000);
                if(i<0){if(System.nanoTime()>deadline)throw new IOException("AAC input timeout");continue;}
                ByteBuffer b=codec.getInputBuffer(i);if(b==null)throw new IOException("AAC input unavailable");b.clear();
                int n=Math.min(Math.min(b.remaining(),2048),pcm.length-offset)&~1;
                long pts=(offset/2L)*1_000_000L/ImpactAudio.RATE;
                if(n>0){b.put(pcm,offset,n);codec.queueInputBuffer(i,0,n,pts,0);offset+=n;}
                else{codec.queueInputBuffer(i,0,0,pts,MediaCodec.BUFFER_FLAG_END_OF_STREAM);eos=true;}
                deadline=System.nanoTime()+30_000_000_000L;
            }
            writer.drain(codec,true,cancel);
            MediaFormat encoded=codec.getOutputFormat();
            // The AOSP AAC encoder has two LC access units of priming in verified output.
            // For a vendor codec, use only its own declared delay (if provided).
            if(codecName.equals("c2.android.aac.encoder")||codecName.equals("OMX.google.aac.encoder"))delayFrames=2;
            else if(encoded.containsKey(MediaFormat.KEY_ENCODER_DELAY))delayFrames=Math.max(0,encoded.getInteger(MediaFormat.KEY_ENCODER_DELAY)/1024);
            android.util.Log.i("SimulationStudio","AAC encoder="+codecName+" priming units="+delayFrames+" output="+encoded);
        }finally{try{if(running)codec.stop();}finally{codec.release();}}
        return delayFrames;
    }
    private static void combine(File video,File audio,File output,int seconds,int delayFrames,AtomicBoolean cancel)throws Exception{
        MediaExtractor v=new MediaExtractor(),a=new MediaExtractor();MediaMuxer m=null;boolean started=false;
        try{
            v.setDataSource(video.toString());a.setDataSource(audio.toString());
            v.selectTrack(0);a.selectTrack(0);
            for(int j=0;j<delayFrames;j++)if(!a.advance())throw new IOException("AAC priming exceeds track");
            long audioStart=a.getSampleTime();if(audioStart<0)throw new IOException("Empty audio track");
            long duration=seconds*1_000_000L;
            m=new MediaMuxer(output.toString(),MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4);
            int vi=m.addTrack(v.getTrackFormat(0)),ai=m.addTrack(a.getTrackFormat(0));m.start();started=true;
            ByteBuffer data=ByteBuffer.allocateDirect(4*1024*1024);MediaCodec.BufferInfo info=new MediaCodec.BufferInfo();
            while(v.getSampleTime()>=0||(a.getSampleTime()>=0&&a.getSampleTime()-audioStart<duration)){
                cancelled(cancel);
                boolean useVideo=v.getSampleTime()>=0&&(a.getSampleTime()<0||a.getSampleTime()-audioStart>=duration||v.getSampleTime()<=a.getSampleTime()-audioStart);
                MediaExtractor e=useVideo?v:a;long pts=e.getSampleTime()-(useVideo?0:audioStart);data.clear();
                int size=e.readSampleData(data,0);if(size<0)throw new IOException("Missing media sample");
                info.set(0,size,pts,(e.getSampleFlags()&MediaExtractor.SAMPLE_FLAG_SYNC)!=0?MediaCodec.BUFFER_FLAG_KEY_FRAME:0);
                m.writeSampleData(useVideo?vi:ai,data,info);e.advance();
            }
            // Explicit end of video track gives exact requested duration at 30 and 60fps.
            info.set(0,0,duration,MediaCodec.BUFFER_FLAG_END_OF_STREAM);m.writeSampleData(vi,data,info);m.writeSampleData(ai,data,info);
        }finally{v.release();a.release();if(m!=null){try{if(started)m.stop();}finally{m.release();}}}
    }
    public static Uri publish(Context context,File file,String name,AtomicBoolean cancel)throws Exception{
        return publish(context,file,name,cancel,Environment.DIRECTORY_MOVIES+"/Simulation Studio",MediaStore.Video.Media.EXTERNAL_CONTENT_URI);
    }
    static Uri publish(Context context,File file,String name,AtomicBoolean cancel,String folder)throws Exception{
        return publish(context,file,name,cancel,folder,MediaStore.Video.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY));
    }
    private static Uri publish(Context context,File file,String name,AtomicBoolean cancel,String folder,Uri collection)throws Exception{
        ContentResolver resolver=context.getContentResolver();ContentValues values=new ContentValues();
        values.put(MediaStore.Video.Media.DISPLAY_NAME,name);values.put(MediaStore.Video.Media.MIME_TYPE,"video/mp4");
        values.put(MediaStore.Video.Media.RELATIVE_PATH,folder);values.put(MediaStore.Video.Media.IS_PENDING,1);
        Uri uri=resolver.insert(collection,values);if(uri==null)throw new IOException("Cannot create video in Gallery");
        boolean ok=false;
        try{
            try(InputStream in=new FileInputStream(file);OutputStream out=resolver.openOutputStream(uri,"w")){
                if(out==null)throw new IOException("Cannot open Gallery file");byte[] b=new byte[128*1024];int n;
                while((n=in.read(b))!=-1){cancelled(cancel);out.write(b,0,n);}
            }
            cancelled(cancel);values.clear();values.put(MediaStore.Video.Media.IS_PENDING,0);if(resolver.update(uri,values,null,null)!=1)throw new IOException("Cannot publish video");
            ok=true;return uri;
        }finally{if(!ok)resolver.delete(uri,null,null);}
    }
}

