package com.saliall.simulationstudio;
import java.util.*;
import java.nio.file.*;
public class BatchTest {
 static void check(boolean b,String m){if(!b)throw new AssertionError(m);}
 static final String ONE="{\"format\":\"simulation-studio\",\"version\":1,\"name\":\"A\",\"objects\":[],\"seconds\":1}";
 static String pack(int n,boolean bad){ArrayList<String> a=new ArrayList<>();for(int i=0;i<n;i++)a.add(bad&&i==1?ONE.replace("\"seconds\":1","\"seconds\":1000"):ONE);
 return "{\"format\":\"simulation-studio\",\"version\":1,\"name\":\"Batch\",\"scenarios\":["+String.join(",",a)+"]}";}
 public static void main(String[] args)throws Exception{
  check(!BatchCodec.decode(ONE,h->false).batch,"single");
  for(int n:new int[]{1,5,10})check(BatchCodec.decode(pack(n,false),h->false).entries.size()==n,"pack "+n);
  BatchCodec.Result r=BatchCodec.decode("```json\n"+pack(5,true)+"\n```",h->false);
  check(r.batch&&r.entries.size()==5&&r.entries.get(1).error.contains("$.seconds")&&r.entries.get(2).template!=null,"partial");
  check(BatchCodec.decode(pack(5,false).replaceFirst("\"seconds\":1","\"seconds\":1,\"seconds\":2"),h->false).entries.get(0).error.contains("Повторяющееся поле"),"duplicate member");
  try{BatchCodec.decode(pack(11,false),h->false);throw new AssertionError("limit");}catch(IllegalArgumentException expected){}
  BatchBook b=BatchBook.from(r);check(b.entries.size()==4&&b.entries.get(1).number==3,"number");
  b.entries.get(0).selected=false;check(b.enqueue()==3,"selected");
  BatchBook.Entry e=b.next();check(e.number==3,"order");
  e.state=BatchBook.State.RUNNING; b=BatchBook.decode(b.encode());b.recover();check(b.entries.get(1).state==BatchBook.State.INTERRUPTED,"interrupted");
  b.entries.get(1).state=BatchBook.State.DONE;b.entries.get(1).uri="content://video/3";b.entries.get(1).progress=100;
  check(b.enqueue()==2,"no duplicate done");
  BatchBook.Entry done=b.entries.get(1);String old=b.filename(done);Scene edited=done.scene.copy();edited.gravity=500;b.edit(done.number,edited);
  check(done.state==BatchBook.State.READY&&!old.equals(b.filename(done)),"new revision");
  SceneWorld a=new SceneWorld(edited), c=new SceneWorld(edited);
  for(int i=0;i<120;i++)a.step(null);for(int i=0;i<6;i++)for(int j=0;j<20;j++)c.step(null);
  check(a.fingerprint()==c.fingerprint(),"fixed step");
  System.out.println("BATCH_TEST_OK old/single/batch1/5/10/partial/order/recovery/skip done/edit revision/preview parity");
 }
}
