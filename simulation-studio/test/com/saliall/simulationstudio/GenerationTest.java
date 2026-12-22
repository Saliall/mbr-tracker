package com.saliall.simulationstudio;
import java.util.*;
public final class GenerationTest {
 static void check(boolean b,String m){if(!b)throw new AssertionError(m);}
 public static void main(String[] args)throws Exception{
  for(GenerationStudio.Family f:GenerationStudio.Family.values()){
   GenerationStudio.Recipe p=GenerationStudio.recipe(f,41,14,30,1);
   GenerationStudio.Candidate a=GenerationStudio.generate(p),b=GenerationStudio.generate(p);
   check(a.json().equals(b.json()),"determinism "+f);
   check(a.title.length()<=36 && a.description.contains("#"),"metadata");
   a.scene.validate();
   GenerationStudio.Result r=GenerationStudio.inspect(a,true,()->false);
   System.out.println(f+" "+r.pass+" "+r.reason+" "+r.progress);
  }
  GenerationStudio.Recipe p=GenerationStudio.recipe(GenerationStudio.Family.ESCAPE,12,14,30,1);
  GenerationStudio.Recipe q=GenerationStudio.similar(p,888,1|2|4|8|16|32|64);
  check(q.family==p.family&&q.geometry==p.geometry&&q.count==p.count&&q.palette==p.palette&&q.behavior==p.behavior&&q.seconds==p.seconds&&q.speed==p.speed&&q.effects==p.effects,"all locks");
  check(GenerationStudio.Recipe.parse(q.key()).key().equals(q.key()),"recipe persistence");
  GenerationStudio.Recipe paint=new GenerationStudio.Recipe(p.family,p.seed,p.geometry,p.count,(p.palette+1)%8,p.behavior,p.seconds,p.speed,p.effects,p.fps);
  check(GenerationStudio.generate(p).structure.equals(GenerationStudio.generate(paint).structure),"palette alone not structural diversity");
  GenerationStudio.Recipe variant=GenerationStudio.similar(p,777,1|4|16);
  check(variant.geometry==p.geometry&&variant.palette==p.palette&&variant.seconds==p.seconds,"partial locks");
  GenerationSearch.Stats result=GenerationSearch.run(null,100,14,30,1,1234567L,null,null,0,true,new ArrayList<>(),()->false,x->{},x->{});
  check(result.items.size()>=80,"100 mixed acceptance "+result.items.size());
  Set<GenerationStudio.Family> families=new HashSet<>();Set<String> exact=new HashSet<>(),structure=new HashSet<>();for(GenerationSearch.Item i:result.items){families.add(i.candidate.recipe.family);exact.add(i.candidate.exact);structure.add(i.candidate.structure);check(i.result.pass,"accepted goal");}
  check(families.size()>=6&&exact.size()==result.items.size()&&structure.size()>=result.items.size()*.8,"mixed diversity");
  System.out.printf("MIXED candidates=%d attempted=%d reject=%d near=%d families=%d uniqueStructures=%d generation=%.3fs physics=%.3fs first=%.3fs total=%.3fs heap=%d%n",result.items.size(),result.attempted,result.rejected,result.duplicate,families.size(),structure.size(),result.generationNanos/1e9,result.physicsNanos/1e9,result.firstNanos/1e9,result.totalNanos/1e9,result.peakHeap);
  BatchBook local=BatchBook.local("Generated 100");for(int i=0;i<100;i++)local.appendLocal("Scene "+i,new Scene());local.entries.get(0).selected=true;local.entries.get(99).selected=true;
  BatchBook round=BatchBook.decode(local.encode());check(round.entries.size()==100&&round.enqueue()==2,"internal collection preserves selection");
  try{local.appendLocal("Too many",new Scene());throw new AssertionError("local limit");}catch(IllegalArgumentException expected){}
  System.out.println("GENERATION_TEST_OK");
 }
}
