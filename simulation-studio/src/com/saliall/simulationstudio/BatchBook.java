package com.saliall.simulationstudio;

import java.io.*;
import java.util.*;

/** A bounded, independent package. State is persisted before taking a job and after publishing it. */
public final class BatchBook {
 static final int MAGIC=0x4b425431,VERSION=1;
 public static final int MAX_LOCAL_SCENES=100;
 public enum State{READY,QUEUED,RUNNING,DONE,FAILED,CANCELLED,INTERRUPTED}
 public static final class Entry{
  public final int number;public final String name;public Scene scene;public boolean selected=true;
  public State state=State.READY;public int progress,revision=1;public String uri="",error="";
  Entry(int n,String name,Scene s){number=n;this.name=name;scene=s;}
 }
 public final String id,name;public final ArrayList<Entry> entries=new ArrayList<>();public final ArrayList<String> errors=new ArrayList<>();
 private BatchBook(String id,String name){this.id=id;this.name=name;}
 public static BatchBook from(BatchCodec.Result r){
  BatchBook b=new BatchBook(UUID.randomUUID().toString(),r.name);
  for(BatchCodec.Entry e:r.entries)if(e.template==null)b.errors.add(e.error);else b.entries.add(new Entry(e.number,e.template.name,e.template.scene.copy()));
  if(b.entries.isEmpty())throw new IllegalArgumentException("Нет корректных сцен: "+String.join("\n",b.errors));
  return b;
 }
 /** Internal generation collection; public JSON imports still use BatchCodec.MAX_SCENES=10. */
 public static BatchBook local(String name){if(name==null||name.trim().isEmpty()||name.length()>120)throw new IllegalArgumentException("Invalid collection");return new BatchBook(UUID.randomUUID().toString(),name);}
 public Entry appendLocal(String name,Scene scene){if(entries.size()>=MAX_LOCAL_SCENES)throw new IllegalArgumentException("Collection limit");if(name==null||name.trim().isEmpty()||name.length()>120)throw new IllegalArgumentException("Scene name");scene.validate();int n=1;for(Entry e:entries)n=Math.max(n,e.number+1);if(n>MAX_LOCAL_SCENES)throw new IllegalArgumentException("Collection IDs exhausted");Entry e=new Entry(n,name,scene.copy());e.selected=false;entries.add(e);return e;}
 public Entry entry(int number){for(Entry e:entries)if(e.number==number)return e;throw new IllegalArgumentException("Нет сцены "+number);}
 public int enqueue(){int n=0;for(Entry e:entries)if(e.selected&&e.state!=State.DONE&&e.state!=State.RUNNING){e.state=State.QUEUED;e.progress=0;e.error="";n++;}return n;}
 public Entry next(){for(Entry e:entries)if(e.state==State.QUEUED)return e;return null;}
 public void recover(){for(Entry e:entries)if(e.state==State.RUNNING||e.state==State.QUEUED){e.state=State.INTERRUPTED;e.progress=0;e.error="Экспорт прерван; запустите повторно";}}
 public void stopPending(){for(Entry e:entries)if(e.state==State.QUEUED){e.state=State.INTERRUPTED;e.progress=0;e.error="Очередь остановлена";}}
 public void edit(int number,Scene scene){
  scene.validate();Entry e=entry(number);if(e.state==State.RUNNING||e.state==State.QUEUED)throw new IllegalStateException("Сцена в очереди");
  if(ScenarioCodec.encode(e.name,e.scene).equals(ScenarioCodec.encode(e.name,scene)))return;
  e.scene=scene.copy();e.revision++;e.state=State.READY;e.progress=0;e.error="";e.uri="";
 }
 public String filename(Entry e){String safe=e.name.replaceAll("[^\\p{L}\\p{N} _-]","_").trim();if(safe.codePointCount(0,safe.length())>36)safe=safe.substring(0,safe.offsetByCodePoints(0,36));if(safe.isEmpty())safe="Scene";
  return String.format(Locale.ROOT,"KINETORY_%s_%02d_r%d_%s.mp4",id.replace("-",""),e.number,e.revision,safe);
 }
 public byte[] encode()throws IOException{
  ByteArrayOutputStream o=new ByteArrayOutputStream();try(DataOutputStream d=new DataOutputStream(o)){
   d.writeInt(MAGIC);d.writeInt(VERSION);d.writeUTF(id);d.writeUTF(name);d.writeInt(errors.size());for(String s:errors)d.writeUTF(shorten(s));
   d.writeInt(entries.size());for(Entry e:entries){d.writeInt(e.number);d.writeUTF(e.name);d.writeBoolean(e.selected);d.writeUTF(e.state.name());d.writeInt(e.progress);d.writeInt(e.revision);d.writeUTF(shorten(e.uri));d.writeUTF(shorten(e.error));e.scene.write(d);}
  }return o.toByteArray();
 }
 static String shorten(String s){return s.length()>4000?s.substring(0,4000):s;}
 public static BatchBook decode(byte[] bytes)throws IOException{
  try(DataInputStream d=new DataInputStream(new ByteArrayInputStream(bytes))){
   if(d.readInt()!=MAGIC||d.readInt()!=VERSION)throw new IOException("Версия пакета");String id=d.readUTF(),name=d.readUTF();
   if(!UUID.fromString(id).toString().equals(id)||name.trim().isEmpty()||name.length()>120)throw new IOException("Пакет");
   BatchBook b=new BatchBook(id,name);int err=d.readInt();if(err<0||err>10)throw new IOException("Ошибки пакета");for(int i=0;i<err;i++)b.errors.add(d.readUTF());
   int n=d.readInt();if(n<0||n>MAX_LOCAL_SCENES)throw new IOException("Размер пакета");Set<Integer> numbers=new HashSet<>();
   for(int i=0;i<n;i++){int no=d.readInt();String en=d.readUTF();boolean select=d.readBoolean();State state=State.valueOf(d.readUTF());int progress=d.readInt(),rev=d.readInt();String uri=d.readUTF(),error=d.readUTF();
    if(no<1||no>MAX_LOCAL_SCENES||!numbers.add(no)||en.trim().isEmpty()||en.length()>120||progress<0||progress>100||rev<1)throw new IOException("Сцена пакета");
    Entry e=new Entry(no,en,Scene.read(d,4));e.selected=select;e.state=state;e.progress=progress;e.revision=rev;e.uri=uri;e.error=error;b.entries.add(e);
   }if(d.read()!=-1)throw new IOException("Лишние данные");return b;
  }catch(RuntimeException e){throw new IOException("Повреждённый пакет",e);}
 }
}
