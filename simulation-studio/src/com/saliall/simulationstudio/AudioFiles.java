package com.saliall.simulationstudio;
import android.content.Context;
import android.net.Uri;
import java.io.*;
import java.nio.*;
import java.security.*;
final class AudioFiles implements AudioMixer.Assets {
 final Context context;AudioFiles(Context c){context=c;}
 File path(String id){return new File(new File(context.getFilesDir(),"audio"),id+".pcm");}
 public float[] load(String id){if(!id.matches("[0-9a-f]{64}"))return null;File f=path(id);if(!f.isFile()||f.length()>5760000)return null;try(DataInputStream d=new DataInputStream(new FileInputStream(f))){float[] p=new float[(int)f.length()/2];for(int i=0;i<p.length;i++)p[i]=Short.reverseBytes(d.readShort())/32768f;return p;}catch(IOException e){return null;}}
 String importWav(Uri uri)throws Exception{
  byte[] bytes;try(InputStream in=context.getContentResolver().openInputStream(uri);ByteArrayOutputStream b=new ByteArrayOutputStream()){if(in==null)throw new IOException("Файл недоступен");byte[] buf=new byte[16384];int n;while((n=in.read(buf))!=-1){if(b.size()+n>24000000)throw new IOException("Максимум 24 МБ");b.write(buf,0,n);}bytes=b.toByteArray();}
  ByteBuffer q=ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN);if(q.remaining()<12||q.getInt()!=0x46464952){throw new IOException("Нужен PCM WAV");}q.getInt();if(q.getInt()!=0x45564157)throw new IOException("WAV");
  int rate=0,channels=0,bits=0,format=0,start=-1,len=0;while(q.remaining()>=8){int tag=q.getInt(),n=q.getInt();if(n<0||n>q.remaining())throw new IOException("Повреждён WAV");int end=q.position()+n;if(tag==0x20746d66&&n>=16){format=q.getShort()&65535;channels=q.getShort()&65535;rate=q.getInt();q.getInt();q.getShort();bits=q.getShort()&65535;}if(tag==0x61746164){start=q.position();len=n;}q.position(Math.min(q.limit(),end+(n&1)));}
  if(format!=1||bits!=16||channels<1||channels>2||rate<8000||rate>192000||start<0||len<channels*2)throw new IOException("Поддерживается WAV PCM 16-bit mono/stereo");
  int frames=len/(channels*2),count=(int)Math.min(48000L*60,frames*48000L/rate);if(count<1)throw new IOException("Пустой WAV");byte[] pcm=new byte[count*2];ByteBuffer dst=ByteBuffer.wrap(pcm).order(ByteOrder.LITTLE_ENDIAN);
  for(int i=0;i<count;i++){double pos=i*rate/48000.0;int a=Math.min(frames-1,(int)pos),b=Math.min(frames-1,a+1);double sum=0;for(int ch=0;ch<channels;ch++){int v=q.getShort(start+(a*channels+ch)*2),w=q.getShort(start+(b*channels+ch)*2);sum+=v+(w-v)*(pos-a);}dst.putShort((short)Math.round(sum/channels));}
  StringBuilder hash=new StringBuilder();for(byte v:MessageDigest.getInstance("SHA-256").digest(pcm))hash.append(String.format(java.util.Locale.ROOT,"%02x",v&255));File f=path(hash.toString());f.getParentFile().mkdirs();if(!f.exists()){File tmp=File.createTempFile("audio-",".tmp",f.getParentFile());try(FileOutputStream out=new FileOutputStream(tmp)){out.write(pcm);out.getFD().sync();}if(!tmp.renameTo(f)&&!f.exists())throw new IOException("Не удалось сохранить звук");tmp.delete();}return hash.toString();
 }
}
