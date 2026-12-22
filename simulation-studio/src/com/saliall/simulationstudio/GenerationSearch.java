package com.saliall.simulationstudio;

import java.util.*;
import java.util.function.BooleanSupplier;
import java.util.function.Consumer;

/** Sequential bounded candidate search; no Android, network or scene approximations. */
public final class GenerationSearch {
 public static final int MAX_HISTORY=1800,MAX_CANDIDATES=100;
 public static final class Seen{
  public final String exact,structure;public final GenerationStudio.Family family;public final int[] features;public final long time;public boolean exported;
  public Seen(String e,String s,GenerationStudio.Family f,int[] fs,long t,boolean exported){exact=e;structure=s;family=f;features=fs.clone();time=t;this.exported=exported;}
  public static Seen of(GenerationStudio.Candidate c){return new Seen(c.exact,c.structure,c.recipe.family,c.features,System.currentTimeMillis(),false);}
  public String line(){StringBuilder b=new StringBuilder();for(int n:features){if(b.length()>0)b.append(",");b.append(n);}return exact+"\t"+structure+"\t"+family+"\t"+time+"\t"+(exported?1:0)+"\t"+b;}
  public static Seen parse(String line){String[] s=line.split("\\t");if(s.length!=6||!s[0].matches("[0-9a-f]{64}")||!s[1].matches("[0-9a-f]{64}"))throw new IllegalArgumentException("Invalid history");String[] f=s[5].split(",");if(f.length!=32)throw new IllegalArgumentException("Feature count");int[] n=new int[f.length];for(int i=0;i<n.length;i++)n[i]=Integer.parseInt(f[i]);return new Seen(s[0],s[1],GenerationStudio.Family.valueOf(s[2]),n,Long.parseLong(s[3]),s[4].equals("1"));}
 }
 public static final class Item{
  public final GenerationStudio.Candidate candidate;public final GenerationStudio.Result result;public final String parent;
  Item(GenerationStudio.Candidate c,GenerationStudio.Result r,String parent){candidate=c;result=r;this.parent=parent;}
 }
 public static final class Stats{
  public int attempted,rejected,duplicate;public long generationNanos,physicsNanos,totalNanos,firstNanos,peakHeap;
  public boolean cancelled;public final Map<String,Integer> reasons=new TreeMap<>();public final ArrayList<Item> items=new ArrayList<>();
  void reject(String reason){rejected++;reasons.merge(reason,1,Integer::sum);}
 }
 public static Stats run(GenerationStudio.Family family,int wanted,int seconds,int fps,int effects,long rootSeed,
    GenerationStudio.Recipe parent,String parentId,int locks,boolean optional,List<Seen> history,BooleanSupplier cancelled,Consumer<Item> accepted,Consumer<Stats> progress){
  if(wanted<1||wanted>MAX_CANDIDATES)throw new IllegalArgumentException("candidate count");
  Stats out=new Stats();long start=System.nanoTime();Random seeds=new Random(rootSeed);String parentStructure=parent==null?"":GenerationStudio.generate(parent).structure;Set<String> exact=new HashSet<>();ArrayList<Seen> current=new ArrayList<>();
  for(Seen s:history)exact.add(s.exact);
  GenerationStudio.Family[] families=GenerationStudio.Family.values();int offset=(int)Math.floorMod(rootSeed,families.length);
  for(int i=0;i<wanted*5&&out.items.size()<wanted;i++){
   if(cancelled.getAsBoolean()){out.cancelled=true;break;}out.attempted++;long before=System.nanoTime();
   GenerationStudio.Recipe r=parent==null?GenerationStudio.recipe(family==null?families[(i+offset)%families.length]:family,seeds.nextLong(),seconds,fps,effects):GenerationStudio.similar(parent,seeds.nextLong(),locks);
   GenerationStudio.Candidate c;
   try{c=GenerationStudio.generate(r);}catch(IllegalArgumentException ex){out.reject("invalid");progress.accept(out);continue;}
   out.generationNanos+=System.nanoTime()-before;boolean dup=exact.contains(c.exact)||c.structure.equals(parentStructure);int near=0;
   for(Seen s:current)if(s.family==r.family&&(s.structure.equals(c.structure)||GenerationStudio.near(s.features,c.features)))near++;
   if(near>=2)dup=true;
   // Exported items are stricter: exact or same normalized structure; a new palette is not novelty.
   if(!dup)for(Seen s:history)if(s.exported&&s.family==r.family&&(s.structure.equals(c.structure)||GenerationStudio.near(s.features,c.features))){dup=true;break;}
   if(dup){out.duplicate++;progress.accept(out);continue;}
   before=System.nanoTime();GenerationStudio.Result result;
   try{result=GenerationStudio.inspect(c,optional,cancelled);}catch(RuntimeException ex){out.reject("physics");progress.accept(out);continue;}
   out.physicsNanos+=System.nanoTime()-before;if(result.reason.equals("cancel")){out.cancelled=true;break;}
   if(!result.pass){out.reject(result.reason);progress.accept(out);continue;}
   Item item=new Item(c,result,parentId==null?"":parentId);out.items.add(item);exact.add(c.exact);current.add(Seen.of(c));
   if(out.firstNanos==0)out.firstNanos=System.nanoTime()-start;out.peakHeap=Math.max(out.peakHeap,Runtime.getRuntime().totalMemory()-Runtime.getRuntime().freeMemory());
   accepted.accept(item);progress.accept(out);
  }out.totalNanos=System.nanoTime()-start;return out;
 }
 public static void bound(List<Seen> history){while(history.size()>MAX_HISTORY)history.remove(0);}
}
