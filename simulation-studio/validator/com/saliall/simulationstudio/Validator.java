package com.saliall.simulationstudio;

import java.io.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.*;

/** Headless diagnostic entry point. All simulation steps are SceneWorld.step. */
public final class Validator {
 static final int HZ=SceneWorld.HZ, MAX_ROWS=60000, MAX_EVENTS=12000, MAX_IDS=32;
 static Map<String,Object> map(Object... args){
  Map<String,Object> m=new LinkedHashMap<>();for(int i=0;i<args.length;i+=2)m.put((String)args[i],args[i+1]);return m;
 }
 static double seconds(long tick){return tick/(double)HZ;}
 static Object num(double x){return Double.isFinite(x)?x:null;}
 static void json(Object v,Writer w)throws IOException{
  if(v instanceof Map){w.write('{');boolean first=true;for(Map.Entry<?,?> e:((Map<?,?>)v).entrySet()){if(!first)w.write(',');first=false;json(e.getKey(),w);w.write(':');json(e.getValue(),w);}w.write('}');}
  else if(v instanceof Iterable){w.write('[');boolean first=true;for(Object e:(Iterable<?>)v){if(!first)w.write(',');first=false;json(e,w);}w.write(']');}
  else if(v instanceof String){String s=(String)v;w.write('"');for(int i=0;i<s.length();i++){char c=s.charAt(i);switch(c){case '"':w.write("\\\"");break;case '\\':w.write("\\\\");break;case '\n':w.write("\\n");break;case '\r':w.write("\\r");break;case '\t':w.write("\\t");break;default:if(c<32)w.write(String.format(Locale.ROOT,"\\u%04x",(int)c));else w.write(c);}}w.write('"');}
  else if(v==null)w.write("null");else w.write(v.toString());
 }
 static final class Options{
  int duration=-1, interval=HZ/4, frameInterval=HZ*2, budget=60;boolean compact,content;
  Path frames;List<Path> inputs=new ArrayList<>();
  static int ticks(String s,double min,double max){double x=Double.parseDouble(s);if(!Double.isFinite(x)||x<min||x>max)throw new IllegalArgumentException("Invalid seconds: "+s);return Math.max(1,(int)Math.round(x*HZ));}
  static Options parse(String[] args){Options o=new Options();for(int i=0;i<args.length;i++){String a=args[i];switch(a){
   case "--content":o.content=true;break;case "--compact":o.compact=true;break;case "--duration":o.duration=ticks(args[++i],1.0/HZ,60);break;
   case "--interval":o.interval=ticks(args[++i],1.0/HZ,60);break;case "--frame-interval":o.frameInterval=ticks(args[++i],.25,60);break;
   case "--frames":o.frames=Paths.get(args[++i]);break;case "--budget":o.budget=Integer.parseInt(args[++i]);if(o.budget<1||o.budget>600)throw new IllegalArgumentException("Budget 1..600 s");break;
   default:if(a.startsWith("--"))throw new IllegalArgumentException("Unknown option "+a);o.inputs.add(Paths.get(a));
  }}if(o.content&&(o.compact||o.frames==null))throw new IllegalArgumentException("--content requires full report and --frames");if(o.inputs.size()<1||o.inputs.size()>10)throw new IllegalArgumentException("1–10 input scenarios required");return o;}
 }
 static List<Long> ids(Collection<Scene.Body> bodies){ArrayList<Long> a=new ArrayList<>();for(Scene.Body b:bodies){if(a.size()==MAX_IDS)break;a.add(b.id);}return a;}
 static final class Warning{
  String code,detail;long from,to;LinkedHashSet<Long> ids=new LinkedHashSet<>();
  Warning(String c,String d,long a,long b,Collection<Long> refs){code=c;detail=d;from=a;to=b;add(refs);}
  void add(Collection<Long> refs){for(Long id:refs)if(ids.size()<MAX_IDS)ids.add(id);}
  Map<String,Object> asMap(){return map("code",code,"from_s",seconds(from),"to_s",seconds(to),"ids",ids,"detail",detail);}
 }
 static final class Span{
  long start=-1,end,count;final LinkedHashSet<Long> ids=new LinkedHashSet<>();
  void accept(long tick,long a,long b){if(start<0)start=tick;end=tick;count++;if(a>0&&ids.size()<MAX_IDS)ids.add(a);if(b>0&&ids.size()<MAX_IDS)ids.add(b);}
  Object asMap(){return map("count",count,"first_s",seconds(start),"last_s",seconds(end),"ids",ids);}
 }
 static final class Report implements SceneWorld.Diagnostic{
  final SceneWorld w;final Options o;final int end;final long start=System.nanoTime();final List<Object> samples=new ArrayList<>(), log=new ArrayList<>(), frames=new ArrayList<>(), frameMetrics=new ArrayList<>();
  final Map<Long,Long> audioBins=new TreeMap<>(); long audioEvents;
  void audioEvent(SceneWorld.Event e){if(e.type==SceneWorld.EventType.IMPACT&&w.scene.sound){audioEvents++;audioBins.merge(e.tick/HZ,1L,Long::sum);}}
  final Map<String,Long> counts=new TreeMap<>(), limits=new TreeMap<>(), lastCounts=new TreeMap<>();
  final Map<String,Span> eventSpans=new TreeMap<>(),limitSpans=new TreeMap<>();
  final List<Warning> warnings=new ArrayList<>();final Map<String,Warning> lastWarn=new HashMap<>();
  final long[] scheduled,executed,targets,noTarget;final long[] firstRule,lastRule;
  int peak,peakBalls,rows,peakOffscreen,peakVisualCost;long eventsTotal,previousDiag,previousSample,previousCollisions,lastMotion,diagActions;int peakMoving,previousMoving;
  final Set<Long> outside=new HashSet<>();final LinkedHashSet<Long> recentColliders=new LinkedHashSet<>(), lostIds=new LinkedHashSet<>();final Map<Long,double[]> previous=new HashMap<>();
  boolean warningTruncated,budgetExceeded;int sampledTruncated;
  Report(SceneWorld w,Options o,int end){this.w=w;this.o=o;this.end=end;int n=w.scene.rules.size();scheduled=new long[n];executed=new long[n];targets=new long[n];noTarget=new long[n];firstRule=new long[n];Arrays.fill(firstRule,-1);lastRule=new long[n];w.diagnostic=this;}
  public void event(long tick,String type,long a,long b,long related,String detail,double value){
   counts.merge(type,1L,Long::sum);eventsTotal++;eventSpans.computeIfAbsent(type,k->new Span()).accept(tick,a,b);
   if(type.equals("LIMIT")){limits.merge(detail,1L,Long::sum);limitSpans.computeIfAbsent(detail,k->new Span()).accept(tick,a,b);}
   if(type.equals("RULE_EXECUTE")){executed[(int)related]++;if(firstRule[(int)related]<0)firstRule[(int)related]=tick;lastRule[(int)related]=tick;}
   if(type.equals("RULE_SCHEDULE"))scheduled[(int)related]++;
   if(type.equals("RULE_TARGET"))targets[(int)related]++;
   if(type.equals("RULE_NO_TARGET"))noTarget[(int)related]++;
   if(type.equals("COLLISION")){if(recentColliders.size()<MAX_IDS)recentColliders.add(a);if(recentColliders.size()<MAX_IDS)recentColliders.add(b);}
   if(type.equals("DELETE")||type.equals("DESTROY")){if(lostIds.size()<MAX_IDS)lostIds.add(b);}
   if(o.compact?counts.get(type)<=8:log.size()<MAX_EVENTS)log.add(map("tick",tick,"t_s",seconds(tick),"type",type,"source",a,"target",b,"related",related,"detail",detail,"value",num(value)));
  }
  void warn(String code,String detail,long from,long to,Collection<Long> ids){
   String key=code+"|"+detail;Warning prev=lastWarn.get(key);if(prev!=null&&from<=prev.to+HZ/4&&prev.detail.equals(detail)){prev.to=Math.max(prev.to,to);prev.from=Math.min(prev.from,from);prev.add(ids);return;}
   if(warnings.size()>=256){warningTruncated=true;return;}Warning n=new Warning(code,detail,from,to,ids);warnings.add(n);lastWarn.put(key,n);
  }
  static boolean off(Scene.Body b){double r=b.extent();return b.x+r<0||b.x-r>1080||b.y+r<0||b.y-r>1920;}
  void tick(){
   int balls=0,offCount=0;Set<Long> current=new HashSet<>();
   for(Scene.Body b:w.bodies){if(b.kind==Scene.Kind.BALL)balls++;
    if(b.mode==Scene.Mode.STATIC){if(w.tick==0&&off(b))warn("OFFSCREEN_STATIC","Static object initially fully outside conservative bounds",0,0,Collections.singletonList(b.id));continue;}
    if(off(b)){offCount++;current.add(b.id);if(!outside.contains(b.id))event(w.tick,"OFFSCREEN_ENTER",b.id,0,0,"fully_outside_bounding_circle",1);}
    else if(outside.contains(b.id))event(w.tick,"OFFSCREEN_RETURN",b.id,0,0,"",1);
   }
   outside.clear();outside.addAll(current);
   peak=Math.max(peak,w.bodies.size());peakBalls=Math.max(peakBalls,balls);peakOffscreen=Math.max(peakOffscreen,offCount);
  }
  void diagnose(){
   long t=w.tick,from=previousDiag;int moving=0,visible=0,visual=0;boolean motion=false;ArrayList<Scene.Body> mobile=new ArrayList<>(), out=new ArrayList<>(), ballVisible=new ArrayList<>();
   Map<String,List<Scene.Body>> clusters=new TreeMap<>();
   Map<Long,double[]> now=new HashMap<>();
   for(Scene.Body b:w.bodies){
    visual+=1+(b.style.halo>0?4:0)+(b.style.stroke>0?1:0)+(b.style.gradient?1:0)+(b.style.trail>0?Math.min(120,(int)(b.style.trail*30)):0)+(b.style.impact?2:0);
    if(b.kind==Scene.Kind.LASER)visual+=Math.max(1,b.mechanics.bounces)*4;
    if(b.mode==Scene.Mode.STATIC)continue;
    moving++;mobile.add(b);now.put(b.id,new double[]{b.x,b.y,b.angle,b.color,b.radius,b.w,b.h});
    if(off(b)){out.add(b);continue;}visible++;
    double[] prev=previous.get(b.id);
    if(prev==null||Math.hypot(b.x-prev[0],b.y-prev[1])>=2||Math.abs(b.angle-prev[2])>=2||b.color!=prev[3]||b.radius!=prev[4]||b.w!=prev[5]||b.h!=prev[6]||Math.hypot(b.vx,b.vy)>12||Math.abs(b.rotation)>4||b.style.cycle)motion=true;
    if(b.kind==Scene.Kind.BALL){ballVisible.add(b);String cell=(int)Math.floor(b.x/160)+":"+(int)Math.floor(b.y/160);clusters.computeIfAbsent(cell,k->new ArrayList<>()).add(b);}
   }
   peakMoving=Math.max(peakMoving,moving);peakVisualCost=Math.max(peakVisualCost,visual);
   long actions=counts.getOrDefault("RULE_EXECUTE",0L)+counts.getOrDefault("OPTICAL",0L)+counts.getOrDefault("CREATE",0L)+counts.getOrDefault("MULTIPLY",0L)+counts.getOrDefault("DELETE",0L)+counts.getOrDefault("DESTROY",0L)+counts.getOrDefault("PORTAL",0L);
   if(motion||actions!=diagActions||moving!=previousMoving||t==0)lastMotion=t;
   if(t-lastMotion>=HZ*2)warn("IDLE","No sampled visible body motion or tracked events for ≥2 s",lastMotion,t,ids(mobile));
   if(moving>0&&out.size()*2>=moving)warn("OFFSCREEN","At least half of non-static objects fully outside conservative bounds",from,t,ids(out));
   if(peakMoving>0&&moving*2<peakMoving&&t<end-HZ/2)warn("DISAPPEARANCE","More than half of peak non-static bodies removed before end",from,t,lostIds);
   
   for(List<Scene.Body> group:clusters.values())if(group.size()>=8&&group.size()*2>=ballVisible.size()){warn("CLUSTER","At least 8 and half of visible balls in one 160 px grid cell",from,t,ids(group));break;}
   long collisions=counts.getOrDefault("COLLISION",0L);if(t>from&&(collisions-previousCollisions)*HZ>=120*(t-from))warn("COLLISION_RATE","At least 120 physical impacts/s in interval",from,t,recentColliders);
   if(moving>=40&&moving>=Math.max(1,previousMoving)*1.5||peakBalls>=SceneWorld.MAX_SPAWNED||limits.containsKey("body_capacity"))warn("GROWTH","Rapid body growth or runtime capacity reached",from,t,ids(mobile));
   if(visual>=1500||w.bodies.size()>=150)warn("POTENTIAL_LOAD","Heuristic: many objects or costly trails/glow/optics; not Android FPS",from,t,ids(w.bodies));
   previous.clear();previous.putAll(now);previousDiag=t;previousMoving=moving;previousCollisions=collisions;diagActions=actions;recentColliders.clear();
  }
  Map<String,Object> body(Scene.Body b){return map("id",b.id,"kind",b.kind.name(),"mode",b.mode.name(),"x",num(b.x),"y",num(b.y),"vx",num(SceneWorld.vx(b)),"vy",num(SceneWorld.vy(b)),"angle",num(b.angle),"rotation",num(b.mode==Scene.Mode.STATIC?0:b.rotation),"health",num(b.health),"color",String.format(Locale.ROOT,"#%08X",b.color),"radius",num(b.radius),"w",num(b.w),"h",num(b.h),"offscreen",off(b));}
  Map<String,Object> sample(boolean detail,boolean terminal){
   Map<String,Object> m=map("tick",w.tick,"t_s",seconds(w.tick),"objects",w.bodies.size(),"balls",w.ballCount(),"counter",w.counter,"escaped",w.escaped,"gravity",num(w.scene.gravity),"stopped",w.stopped,"offscreen_mobile",outside.size());
   if(detail){List<Object> bodies=new ArrayList<>();List<Optics.Beam> rays=Optics.trace(w.bodies);
    if(terminal||rows+w.bodies.size()+rays.size()<=MAX_ROWS){for(Scene.Body b:w.bodies)bodies.add(body(b));rows+=w.bodies.size()+rays.size();m.put("bodies",bodies);
     if(!rays.isEmpty()){List<Object> beams=new ArrayList<>();for(Optics.Beam beam:rays)beams.add(map("emitter",beam.emitter,"hit",beam.hit,"x",num(beam.x),"y",num(beam.y),"end_x",num(beam.endX),"end_y",num(beam.endY),"energy",num(beam.energy)));m.put("beams",beams);}
    }else{sampledTruncated++;}}
   return m;
  }
  void sample(){Map<String,Object> m=sample(!o.compact,false);Map<String,Long> delta=new TreeMap<>();for(Map.Entry<String,Long> e:counts.entrySet()){long n=e.getValue()-lastCounts.getOrDefault(e.getKey(),0L);if(n>0)delta.put(e.getKey(),n);}m.put("events_since_previous",delta);lastCounts.clear();lastCounts.putAll(counts);samples.add(m);previousSample=w.tick;}
  Map<String,Object> finish(String input,String name){
   if(w.stopped&&w.tick<end)warn("EARLY_STOP","STOP executed before requested end",w.tick,end,Collections.emptyList());
   if(budgetExceeded)warn("TIME_BUDGET","Wall-time safety budget exceeded; report is partial",w.tick,end,Collections.emptyList());
   List<Object> ruleList=new ArrayList<>();for(int i=0;i<executed.length;i++){Rule r=w.scene.rules.get(i);if(executed[i]==0){List<Long> refs=new ArrayList<>();for(Scene.Body b:w.scene.objects)if(Rule.matches(r.source,b)&&refs.size()<MAX_IDS)refs.add(b.id);warn("RULE_NEVER_EXECUTED","Rule "+i+" ("+r.name+"): scheduled "+scheduled[i]+" times",0,w.tick,refs);}ruleList.add(map("index",i,"name",r.name,"trigger",r.trigger.name(),"action",r.action.name(),"scheduled",scheduled[i],"executed",executed[i],"targets",targets[i],"no_target",noTarget[i],"first_s",firstRule[i]<0?null:seconds(firstRule[i]),"last_s",firstRule[i]<0?null:seconds(lastRule[i])));}
   for(int i=0;i<noTarget.length;i++)if(noTarget[i]>0)warn("RULE_NO_TARGET","Rule "+i+" executed without matching recipient "+noTarget[i]+" times",firstRule[i],lastRule[i],Collections.emptyList());
   List<Object> warnList=new ArrayList<>();for(Warning v:warnings)warnList.add(v.asMap());
   Map<String,Object> eventSummary=new TreeMap<>(),limitSummary=new TreeMap<>();eventSpans.forEach((k,v)->eventSummary.put(k,v.asMap()));limitSpans.forEach((k,v)->limitSummary.put(k,v.asMap()));
   Map<String,Object> result=map("input",input,"name",name,"status",budgetExceeded?"partial":"ok","requested_s",seconds(end),"simulated_s",seconds(w.tick),"interval_s",seconds(o.interval),"seed",Long.toString(w.scene.seed),"stop_s",w.stopped?seconds(w.tick):null,"peak_objects",peak,"peak_balls",peakBalls,"peak_offscreen_mobile",peakOffscreen,"peak_visual_cost_heuristic",peakVisualCost,"capacity_reached",w.capacityReached,"events",counts,"event_summary",eventSummary,"limits",limits,"limit_summary",limitSummary,"event_log",log,"event_log_omitted",eventsTotal-log.size(),"rules",ruleList,"warnings",warnList,"warnings_truncated",warningTruncated,"samples",samples,"body_samples_omitted",sampledTruncated,"final",sample(true,true),"fingerprint",Long.toString(w.fingerprint()),"frames",frames,"elapsed_ms",(System.nanoTime()-start)/1e6);
   if(o.content){result.put("frame_metrics",frameMetrics);result.put("audio_metrics",map("candidate_events",audioEvents,"candidate_events_by_second",audioBins.entrySet().stream().map(e->map("second",e.getKey(),"count",e.getValue())).collect(java.util.stream.Collectors.toList())));}
   return result;
  }
 }
 static BatchCodec.Result read(Path p)throws IOException{
  if(Files.size(p)>BatchCodec.MAX_CHARS*4L)throw new IllegalArgumentException("$: input file too large");
  return BatchCodec.decode(new String(Files.readAllBytes(p),StandardCharsets.UTF_8),h->false);
 }
 static Map<String,Object> run(Path p,Options o,int number,ScenarioCodec.Template t)throws IOException{
  SceneWorld w=new SceneWorld(t.scene);int end=o.duration<0?t.scene.seconds*HZ:o.duration;
  Report r=new Report(w,o,end);Path folder=o.frames==null?null:o.frames.resolve(String.format(Locale.ROOT,"%02d",number));
  // Cap frame count to 32 by increasing effective interval, preserving first & last.
  int frameStep=Math.max(o.frameInterval,(int)Math.ceil(end/30.0));List<Path> paths=new ArrayList<>();
  r.tick();r.diagnose();r.sample();
  if(folder!=null)frame(w,r,folder,paths);
  while(w.tick<end&&!w.stopped){
   w.step(o.content?r::audioEvent:null);r.tick();
   if(w.tick%(HZ/4)==0)r.diagnose();
   if(w.tick%o.interval==0)r.sample();
   if(folder!=null&&w.tick%frameStep==0)frame(w,r,folder,paths);
   if(w.tick%16==0&&System.nanoTime()-r.start>o.budget*1_000_000_000L){r.budgetExceeded=true;break;}
  }
  if(r.previousDiag!=w.tick)r.diagnose();if(r.previousSample!=w.tick)r.sample();
  if(folder!=null){if(w.tick%frameStep!=0)frame(w,r,folder,paths);DiagnosticFrames.contact(paths,folder.resolve("contact.png"));r.frames.add(folder.resolve("contact.png").toString());}
  return r.finish(p.toString(),t.name);
 }
 static void frame(SceneWorld w,Report r,Path folder,List<Path> paths)throws IOException{
  Files.createDirectories(folder);Path p=folder.resolve(String.format(Locale.ROOT,"frame-%06d.png",w.tick));DiagnosticFrames.draw(w,p);if(r.o.content)r.frameMetrics.add(DiagnosticFrames.measure(w));paths.add(p);r.frames.add(p.toString());
 }
 public static void main(String[] args)throws Exception{
  System.setProperty("java.awt.headless","true");
  if(Arrays.asList(args).contains("--help")){System.out.println("Usage: java -jar scenario-validator.jar [--compact] [--content] [--duration SEC] [--interval SEC] [--frames DIR] [--frame-interval SEC] [--budget SEC] FILE [FILE ... up to 10 scenes, including packages]");return;}
  Options o;try{o=Options.parse(args);}catch(RuntimeException e){System.err.println(e.getMessage());System.exit(2);return;}
  Writer out=new BufferedWriter(new OutputStreamWriter(System.out,StandardCharsets.UTF_8));
  out.write("{\"report_version\":1,\"engine_hz\":240,\"scenarios\":[");int i=0;boolean failed=false;
  for(Path p:o.inputs){
   BatchCodec.Result batch;
   try{batch=read(p);}catch(IOException|RuntimeException e){if(i++>0)out.write(',');json(map("input",p.toString(),"status","error","error",String.valueOf(e.getMessage())),out);failed=true;continue;}
   if(i+batch.entries.size()>10){if(i++>0)out.write(',');json(map("input",p.toString(),"status","error","error","Total input limit: 10 scenarios"),out);failed=true;continue;}
   for(BatchCodec.Entry member:batch.entries){if(i>0)out.write(',');Map<String,Object> r;
    if(member.template==null)r=map("input",p.toString(),"status","error","error",member.error);
    else try{r=run(p,o,i+1,member.template);}catch(IOException|RuntimeException e){r=map("input",p.toString(),"status","error","error",String.valueOf(e.getMessage()));}
    if(batch.batch){r.put("batch",batch.name);r.put("scene_number",member.number);}
    failed|=!"ok".equals(r.get("status"));json(r,out);out.flush();i++;
   }
  }
  out.write("]}\n");out.flush();if(failed)System.exit(1);
 }
}
