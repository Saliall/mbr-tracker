package com.saliall.simulationstudio;

import android.content.Context;
import android.util.AtomicFile;
import java.io.*;
import java.util.*;

/** One atomic file per package. No migration of the existing ProjectStore. */
final class BatchStore {
 static final int MAX_BYTES=16*1024*1024;
 static File dir(Context c){File d=new File(c.getFilesDir(),"kinetory-batches");if(!d.isDirectory()&&!d.mkdirs())throw new IllegalStateException("Нет папки пакетов");return d;}
 static File path(Context c,String id){if(!UUID.fromString(id).toString().equals(id))throw new IllegalArgumentException("ID пакета");return new File(dir(c),id+".batch");}
 static synchronized void save(Context c,BatchBook b)throws IOException{
  byte[] data=b.encode();if(data.length>MAX_BYTES)throw new IOException("Пакет слишком большой");
  AtomicFile a=new AtomicFile(path(c,b.id));FileOutputStream stream=null;
  try{stream=a.startWrite();stream.write(data);a.finishWrite(stream);stream=null;}finally{if(stream!=null)a.failWrite(stream);}
 }
 static synchronized BatchBook load(Context c,String id)throws IOException{
  AtomicFile a=new AtomicFile(path(c,id));try(FileInputStream in=a.openRead()){
   if(in.getChannel().size()>MAX_BYTES)throw new IOException("Пакет слишком большой");
   ByteArrayOutputStream o=new ByteArrayOutputStream();byte[] buf=new byte[32768];int n;while((n=in.read(buf))!=-1){if(o.size()+n>MAX_BYTES)throw new IOException("Пакет слишком большой");o.write(buf,0,n);}return BatchBook.decode(o.toByteArray());
  }
 }
 static final class Ref{final String id,name;Ref(String id,String name){this.id=id;this.name=name;}}
 static synchronized List<Ref> list(Context c){
  ArrayList<Ref> result=new ArrayList<>();File[] fs=dir(c).listFiles((f,n)->n.endsWith(".batch")||n.endsWith(".batch.bak"));if(fs==null)return result;
  Arrays.sort(fs,(a,b)->Long.compare(b.lastModified(),a.lastModified()));Set<String> seen=new HashSet<>();
  for(File f:fs){String id=f.getName().split("\\.batch")[0];if(!seen.add(id))continue;
   try(DataInputStream d=new DataInputStream(new AtomicFile(path(c,id)).openRead())){if(d.readInt()!=BatchBook.MAGIC||d.readInt()!=BatchBook.VERSION)continue;if(!id.equals(d.readUTF()))continue;result.add(new Ref(id,d.readUTF()));}
   catch(IOException|RuntimeException ignored){}
  }return result;
 }
 static synchronized void create(Context c,BatchBook b)throws IOException{if(list(c).size()>=100)throw new IOException("Лимит 100 пакетов");save(c,b);select(c,b.id);}
 static void select(Context c,String id){c.getSharedPreferences("kinetory-batch-v1",0).edit().putString("selected",id).apply();}
 static String selected(Context c){return c.getSharedPreferences("kinetory-batch-v1",0).getString("selected","");}
 static synchronized void delete(Context c,String id){new AtomicFile(path(c,id)).delete();if(selected(c).equals(id))select(c,"");}
}
