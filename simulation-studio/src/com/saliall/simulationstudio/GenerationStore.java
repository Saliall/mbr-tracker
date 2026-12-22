package com.saliall.simulationstudio;

import android.content.Context;
import android.util.AtomicFile;
import java.io.*;
import java.util.*;
import java.nio.charset.StandardCharsets;

/** Separate bounded private metadata. Project and legacy batch encoding unchanged. */
final class GenerationStore {
 static final int MAGIC=0x4b474e31,MAX_BYTES=2*1024*1024;
 static final class Meta{
  final int number;final GenerationStudio.Recipe recipe;final String exact,structure,description,parent;final int[] features;final double progress;boolean favorite;
  Meta(int n,GenerationStudio.Candidate c,GenerationStudio.Result r,String parent){this(n,c.recipe,c.exact,c.structure,c.description,parent,c.features,r.progress,false);}
  Meta(int n,GenerationStudio.Recipe r,String exact,String structure,String description,String parent,int[] features,double progress,boolean fav){number=n;recipe=r;this.exact=exact;this.structure=structure;this.description=description;this.parent=parent;this.features=features.clone();this.progress=progress;favorite=fav;}
 }
 static final class Collection{
  final String id;final LinkedHashMap<Integer,Meta> items=new LinkedHashMap<>();Collection(String id){this.id=id;}
 }
 static File dir(Context c){File d=new File(c.getFilesDir(),"kinetory-generation");if(!d.isDirectory()&&!d.mkdirs())throw new IllegalStateException("Нет папки генераций");return d;}
 static File path(Context c,String id){if(!UUID.fromString(id).toString().equals(id))throw new IllegalArgumentException("ID");return new File(dir(c),id+".gen");}
 interface Write {void write(DataOutputStream d)throws IOException;}
 static void atomic(File f,Write writer)throws IOException{AtomicFile a=new AtomicFile(f);FileOutputStream stream=null;try{stream=a.startWrite();DataOutputStream d=new DataOutputStream(stream);writer.write(d);d.flush();a.finishWrite(stream);stream=null;}finally{if(stream!=null)a.failWrite(stream);}}
 static synchronized void save(Context c,Collection b)throws IOException{
  atomic(path(c,b.id),d->{d.writeInt(MAGIC);d.writeUTF(b.id);d.writeInt(b.items.size());for(Meta m:b.items.values()){d.writeInt(m.number);d.writeUTF(m.recipe.key());d.writeUTF(m.exact);d.writeUTF(m.structure);d.writeUTF(m.description);d.writeUTF(m.parent);for(int x:m.features)d.writeInt(x);d.writeDouble(m.progress);d.writeBoolean(m.favorite);}});
  c.getSharedPreferences("kinetory-generation",0).edit().putString("last",b.id).apply();
 }
 static synchronized Collection load(Context c,String id)throws IOException{
  try(FileInputStream f=new AtomicFile(path(c,id)).openRead();DataInputStream d=new DataInputStream(f)){
   if(f.getChannel().size()>MAX_BYTES||d.readInt()!=MAGIC||!id.equals(d.readUTF()))throw new IOException("Коллекция");
   Collection b=new Collection(id);int n=d.readInt();if(n<0||n>100)throw new IOException("Размер");
   for(int i=0;i<n;i++){int no=d.readInt();GenerationStudio.Recipe r=GenerationStudio.Recipe.parse(d.readUTF());String exact=d.readUTF(),structure=d.readUTF(),description=d.readUTF(),parent=d.readUTF();int[] features=new int[32];for(int j=0;j<32;j++)features[j]=d.readInt();double progress=d.readDouble();boolean fav=d.readBoolean();if(no<1||no>100||b.items.containsKey(no))throw new IOException("ID сцены");b.items.put(no,new Meta(no,r,exact,structure,description,parent,features,progress,fav));}
   if(d.read()!=-1)throw new IOException("Лишние данные");return b;
  }catch(RuntimeException e){throw new IOException("Повреждённые метаданные",e);}
 }
 static List<BatchStore.Ref> list(Context c){ArrayList<BatchStore.Ref> list=new ArrayList<>();for(BatchStore.Ref r:BatchStore.list(c))if(path(c,r.id).exists())list.add(r);return list;}
 static String last(Context c){return c.getSharedPreferences("kinetory-generation",0).getString("last","");}
 static synchronized List<GenerationSearch.Seen> history(Context c)throws IOException{
  ArrayList<GenerationSearch.Seen> out=new ArrayList<>();File f=new File(dir(c),"history");if(!f.exists())return out;
  try(FileInputStream in=new AtomicFile(f).openRead();DataInputStream d=new DataInputStream(in)){if(in.getChannel().size()>MAX_BYTES)throw new IOException("История");int n=d.readInt();if(n<0||n>GenerationSearch.MAX_HISTORY)throw new IOException("История");for(int i=0;i<n;i++)out.add(GenerationSearch.Seen.parse(d.readUTF()));}
  catch(RuntimeException e){throw new IOException("Повреждённая история",e);}return out;
 }
 static synchronized void history(Context c,List<GenerationSearch.Seen> rows)throws IOException{GenerationSearch.bound(rows);atomic(new File(dir(c),"history"),d->{d.writeInt(rows.size());for(GenerationSearch.Seen s:rows)d.writeUTF(s.line());});}
 static synchronized void register(Context c,Collection col,BatchBook book)throws IOException{
  List<GenerationSearch.Seen> rows=history(c);HashMap<String,GenerationSearch.Seen> index=new HashMap<>();for(GenerationSearch.Seen s:rows)index.put(s.exact,s);
  boolean change=false;
  for(BatchBook.Entry e:book.entries){Meta m=col.items.get(e.number);if(m==null)continue;GenerationSearch.Seen s=index.get(m.exact);boolean done=e.state==BatchBook.State.DONE;if(s==null){s=new GenerationSearch.Seen(m.exact,m.structure,m.recipe.family,m.features,System.currentTimeMillis(),done);rows.add(s);index.put(m.exact,s);change=true;}else if(done&&!s.exported){s.exported=true;change=true;}
   if(done&&e.revision>1){String actual=GenerationStudio.sha(ScenarioCodec.encode(e.name,e.scene));if(!actual.equals(m.exact)){GenerationSearch.Seen edited=index.get(actual);if(edited==null){edited=new GenerationSearch.Seen(actual,GenerationStudio.structure(m.recipe,e.scene),m.recipe.family,GenerationStudio.features(m.recipe,e.scene),System.currentTimeMillis(),true);rows.add(edited);index.put(actual,edited);change=true;}else if(!edited.exported){edited.exported=true;change=true;}}}
  }
  if(change)history(c,rows);
 }
 static List<String> presets(Context c){String s=c.getSharedPreferences("kinetory-generation",0).getString("presets","");return new ArrayList<>(s.isEmpty()?Collections.emptyList():Arrays.asList(s.split("\\n")));}
 static void addPreset(Context c,GenerationStudio.Recipe r){List<String> p=presets(c);p.remove(r.key());p.add(0,r.key());while(p.size()>24)p.remove(p.size()-1);c.getSharedPreferences("kinetory-generation",0).edit().putString("presets",String.join("\n",p)).apply();}
 static void removePreset(Context c,int i){List<String> p=presets(c);if(i>=0&&i<p.size())p.remove(i);c.getSharedPreferences("kinetory-generation",0).edit().putString("presets",String.join("\n",p)).apply();}
}
