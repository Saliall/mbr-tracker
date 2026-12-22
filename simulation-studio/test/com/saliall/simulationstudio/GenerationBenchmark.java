package com.saliall.simulationstudio;
import java.util.*;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.io.*;
/** Fixed independent seed corpus, no PASS filtering of measured aggregate. */
public final class GenerationBenchmark {
 static void check(boolean b,String m){if(!b)throw new AssertionError(m);}
 static Map<String,Object> map(Object... args){Map<String,Object> m=new LinkedHashMap<>();for(int i=0;i<args.length;i+=2)m.put((String)args[i],args[i+1]);return m;}
 static List<Long> ids(long[] values){List<Long> out=new ArrayList<>();for(long v:values)out.add(v);return out;}
 static void write(Path path,Object data)throws IOException{Files.write(path,ScenarioJson.write(data).getBytes(StandardCharsets.UTF_8));}
 public static void main(String[] args)throws Exception{
  Path out=Paths.get(args[0]);Files.createDirectories(out);List<Object> families=new ArrayList<>(),samples=new ArrayList<>(),meta=new ArrayList<>(),batches=new ArrayList<>(),all=new ArrayList<>();
  Random seeds=new Random(6182460001L);int index=0;
  for(GenerationStudio.Family f:GenerationStudio.Family.values()){
   int ok=0,peak=0;Set<String> structural=new HashSet<>();Map<String,Integer> fail=new TreeMap<>();long start=System.nanoTime();double goal=0;GenerationStudio.Candidate example=null;GenerationStudio.Result sampleResult=null;
   for(int i=0;i<24;i++){long seed=seeds.nextLong();int seconds=new int[]{12,14,15,20}[i%4];
    GenerationStudio.Recipe p=GenerationStudio.recipe(f,seed,seconds,i%5==0?60:30,i%3);
    GenerationStudio.Candidate c=GenerationStudio.generate(p);GenerationStudio.Result r=GenerationStudio.inspect(c,true,()->false);if(r.pass){ok++;if(example==null){example=c;sampleResult=r;}}else fail.merge(r.reason,1,Integer::sum);
    goal+=r.progress;peak=Math.max(peak,r.peak);structural.add(c.structure);all.add(map("family",f.name(),"recipe",p.key(),"status",r.pass?"PASS":"FAIL","reason",r.reason,"progress",r.progress,"peak",r.peak,"structure",c.structure,"fingerprint",Long.toString(r.fingerprint)));
    if(i==0){check(c.json().equals(GenerationStudio.generate(GenerationStudio.Recipe.parse(p.key())).json()),"recipe deterministic");GenerationStudio.Result again=GenerationStudio.inspect(c,true,()->false);check(again.fingerprint==r.fingerprint&&again.pass==r.pass,"simulation parity");}
   }
   check(ok>=10,"insufficient viable candidates for "+f+" "+ok);check(structural.size()>=17,"diversity "+f);
   families.add(map("family",f.name(),"attempts",24,"accepted",ok,"rejected",24-ok,"failures",fail,"unique_structures",structural.size(),"mean_goal",goal/24,"peak_objects",peak,"elapsed_s",(System.nanoTime()-start)/1e9));
   samples.add(ScenarioJson.parse(example.json(),1000000,300000,new HashMap<>()));Map<String,Object> objective;String profile=f.name().toLowerCase(Locale.ROOT);
   switch(f){
    case ESCAPE:objective=map("type","escape","ids",ids(new long[]{1}),"min_fraction",1);break;
    case DESTRUCTION:objective=map("type","destroy","ids",ids(example.goals),"min_fraction",example.target/(double)example.goals.length);break;
    case FILL:profile="multiplication";objective=map("type","multiply","min_balls",example.target);break;
    case VERSUS:objective=map("type","color_territory","ids",ids(example.goals),"min_tiles",example.target);break;
    case RACE:objective=map("type","finish_line","ids",ids(example.racers),"axis","y","direction","gte","value",example.finishY,"min_finishers",example.target);break;
    case CHAIN:objective=map("type","event_count","event","RULE_EXECUTE","min_count",example.target);break;
    case OPTICS:objective=map("type","event_count","event","OPTICAL","min_count",example.target);break;
    default:objective=map("type","loop","ids",ids(example.goals));break;
   }
   meta.add(map("index",++index,"id","generated-"+f.name().toLowerCase(Locale.ROOT),"profile",profile,"goal",objective,"expected_fingerprint",Long.toString(sampleResult.fingerprint),"recipe",example.recipe.key())); 
  }
  for(int n:new int[]{10,20,50,100}){
   GenerationSearch.Stats stats=GenerationSearch.run(null,n,14,30,1,410000L+n,null,null,0,true,new ArrayList<>(),()->false,x->{},x->{});
   Set<String> structures=new HashSet<>(),exact=new HashSet<>(),titles=new HashSet<>();Set<GenerationStudio.Family> fs=new HashSet<>();
   for(GenerationSearch.Item it:stats.items){structures.add(it.candidate.structure);exact.add(it.candidate.exact);fs.add(it.candidate.recipe.family);titles.add(it.candidate.title);}
   check(exact.size()==stats.items.size()&&stats.items.size()>=n*.8&&fs.size()>=Math.min(n,6),"mixed batch "+n);batches.add(map("requested",n,"accepted",stats.items.size(),"attempts",stats.attempted,"rejected",stats.rejected,"duplicates",stats.duplicate,"families",fs.size(),"unique_structure",structures.size(),"unique_titles",titles.size(),"generation_s",stats.generationNanos/1e9,"physics_s",stats.physicsNanos/1e9,"first_candidate_s",stats.firstNanos/1e9,"total_s",stats.totalNanos/1e9,"sampled_heap_bytes",stats.peakHeap));
  }
  GenerationStudio.Recipe parent=GenerationStudio.recipe(GenerationStudio.Family.DESTRUCTION,98127911L,14,30,1);GenerationStudio.Candidate pc=GenerationStudio.generate(parent);
  GenerationSearch.Stats similar=GenerationSearch.run(parent.family,10,14,30,1,161911,parent,pc.exact,1|4|16,true,new ArrayList<>(),()->false,x->{},x->{});
  check(similar.items.size()>=3,"similar diversity");for(GenerationSearch.Item it:similar.items){GenerationStudio.Recipe r=it.candidate.recipe;check(r.geometry==parent.geometry&&r.palette==parent.palette&&r.seconds==parent.seconds&&it.parent.equals(pc.exact)&&!it.candidate.structure.equals(pc.structure),"locks and lineage");}
  write(out.resolve("generated-sample.json"),map("format","simulation-studio","version",1,"name","Generation holdout sample","scenarios",samples));write(out.resolve("generated-sample.meta.json"),map("version",1,"scenarios",meta));write(out.resolve("generation-benchmark.json"),map("version",GenerationStudio.VERSION,"families",families,"all_holdout",all,"batches",batches,"similar",map("attempts",similar.attempted,"accepted",similar.items.size(),"locks","geometry/palette/duration","parent",parent.key(),"rejected",similar.rejected,"duplicates",similar.duplicate)));
  for(Object f:families)System.out.println(ScenarioJson.write(f));for(Object b:batches)System.out.println("GENERATION_BENCH "+ScenarioJson.write(b));System.out.println("GENERATION_BENCH_OK");
 }
}
