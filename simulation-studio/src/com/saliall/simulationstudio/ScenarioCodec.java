package com.saliall.simulationstudio;

import java.lang.reflect.Field;
import java.math.BigDecimal;
import java.util.*;
import java.util.function.Predicate;

/** Version 1 text exchange. Only a fixed whitelist of the existing model's fields is
 * accepted; default values come from the actual constructors. No parallel scene model. */
public final class ScenarioCodec {
 public static final int VERSION=1,MAX_CHARS=350000;
 public static final long MAX_ID=9007199254740991L;
 public static final class Template{
  public final String name;public final Scene scene;
  Template(String n,Scene s){name=n;scene=s;}
 }
 private static IllegalArgumentException bad(String path,String message){return ScenarioJson.error(path,message);}
 @SuppressWarnings("unchecked") private static Map<String,Object> obj(Object o,String p){if(!(o instanceof Map))throw bad(p,"Ожидается объект JSON");return (Map<String,Object>)o;}
 private static List<?> array(Object o,String p,int max){if(!(o instanceof List))throw bad(p,"Ожидается массив");List<?> a=(List<?>)o;if(a.size()>max)throw bad(p,"Максимум "+max+" элементов");return a;}
 private static Object req(Map<String,Object> m,String k,String p){if(!m.containsKey(k))throw bad(p+"."+k,"Обязательное поле");return m.get(k);}
 private static String str(Object o,String p,int max){if(!(o instanceof String))throw bad(p,"Ожидается строка");String s=(String)o;if(s.length()>max)throw bad(p,"Максимум "+max+" символов");return s;}
 private static boolean bool(Object o,String p){if(!(o instanceof Boolean))throw bad(p,"Ожидается true или false");return (Boolean)o;}
 private static BigDecimal decimal(Object o,String p){
  if(o instanceof BigDecimal)return (BigDecimal)o;
  if(o instanceof Double&&((Double)o)==0)return BigDecimal.ZERO;
  throw bad(p,"Ожидается число JSON");
 }
 private static long integer(Object o,String p,long min,long max){
  try{long n=decimal(o,p).longValueExact();if(n<min||n>max)throw bad(p,"Целое от "+min+" до "+max);return n;}catch(ArithmeticException e){throw bad(p,"Ожидается целое число в диапазоне "+min+"…"+max);}
 }
 private static double number(Object o,String p,double min,double max){
  BigDecimal d=decimal(o,p);double n=o instanceof Double?(Double)o:d.doubleValue();
  if(!Double.isFinite(n)||(n==0&&d.signum()!=0)||n<min||n>max)throw bad(p,"Число от "+min+" до "+max);return n;
 }
 private static long seed(Object o,String p){
  if(o instanceof String){String s=str(o,p,20);if(!s.matches("-?[0-9]+"))throw bad(p,"Seed — целое 64-битное число");try{return Long.parseLong(s);}catch(NumberFormatException e){throw bad(p,"Seed вне диапазона long");}}
  return integer(o,p,Long.MIN_VALUE,Long.MAX_VALUE);
 }
 private static int color(Object o,String p){
  String s=str(o,p,9);if(!s.matches("#([0-9a-fA-F]{6}|[0-9a-fA-F]{8})"))throw bad(p,"Цвет в формате #RRGGBB или #AARRGGBB");
  long c=Long.parseLong(s.substring(1),16);return (int)(s.length()==7?c|0xff000000L:c);
 }
 private static String colorString(int c){return String.format(Locale.ROOT,(c>>>24)==255?"#%06X":"#%08X",(c>>>24)==255?c&0xffffff:c);}
 private static <E extends Enum<E>> E enumeration(Class<E> type,Object v,String p){String s=str(v,p,80);try{return Enum.valueOf(type,s);}catch(IllegalArgumentException ex){throw bad(p,"Допустимые значения: "+Arrays.toString(type.getEnumConstants()));}}
 private static void known(Map<String,Object> m,Set<String> fields,String path){for(String k:m.keySet())if(!fields.contains(k))throw bad(path+"."+k,"Неизвестный параметр");}
 /** Explicit field descriptor; metadata is code-owned, never provided by imported JSON. */
 private enum K{NUM,INT,LONG,BOOL,STR,COLOR,ENUM,NESTED,SEED}
 private static final class Prop{
  final Field field;final K kind;final double lo,hi;final Schema nested;
  Prop(Class<?> type,String n,K k,double lo,double hi,Schema nested){try{field=type.getField(n);}catch(ReflectiveOperationException e){throw new AssertionError(e);}kind=k;this.lo=lo;this.hi=hi;this.nested=nested;}
  String key(){return field.getName();}
  Object get(Object target){try{return field.get(target);}catch(IllegalAccessException e){throw new AssertionError(e);}}
  void set(Object target,Object value){try{field.set(target,value);}catch(IllegalAccessException e){throw new AssertionError(e);}}
  @SuppressWarnings({"unchecked","rawtypes"}) void read(Object target,Object value,String p){
   switch(kind){
    case NUM:set(target,number(value,p,lo,hi));break;
    case INT:set(target,(int)integer(value,p,(long)lo,(long)hi));break;
    case LONG:set(target,integer(value,p,(long)lo,(long)hi));break;
    case BOOL:set(target,bool(value,p));break;case STR:set(target,str(value,p,(int)hi));break;
    case COLOR:set(target,color(value,p));break;case ENUM:set(target,enumeration((Class)field.getType(),value,p));break;
    case NESTED:nested.read(get(target),obj(value,p),p,Collections.emptySet());break;case SEED:set(target,seed(value,p));break;
   }
  }
  Object write(Object target,Object def){
   Object v=get(target),d=get(def);
   if(kind==K.NESTED){Map<String,Object> m=nested.write(v,d);return m.isEmpty()?null:m;}
   if(Objects.equals(v,d))return null;
   if(kind==K.COLOR)return colorString((Integer)v);
   if(kind==K.ENUM)return ((Enum<?>)v).name();
   if(kind==K.SEED)return v.toString();
   return v;
  }
 }
 private static final class Schema{
  final Class<?> type;final LinkedHashMap<String,Prop> props=new LinkedHashMap<>();
  Schema(Class<?> t){type=t;}
  Schema add(String names,K k,double lo,double hi,Schema nested){for(String n:names.split(" ")){Prop p=new Prop(type,n,k,lo,hi,nested);props.put(n,p);}return this;}
  Schema n(String names,double min,double max){return add(names,K.NUM,min,max,null);}
  Schema i(String names,int min,int max){return add(names,K.INT,min,max,null);}
  Schema l(String names,long min,long max){return add(names,K.LONG,min,max,null);}
  Schema b(String names){return add(names,K.BOOL,0,0,null);}
  Schema s(String names,int max){return add(names,K.STR,0,max,null);}
  Schema c(String names){return add(names,K.COLOR,0,0,null);}
  Schema e(String names){return add(names,K.ENUM,0,0,null);}
  Schema nested(String name,Schema nested){return add(name,K.NESTED,0,0,nested);}
  void read(Object target,Map<String,Object> m,String p,Set<String> extra){
   Set<String> keys=new HashSet<>(props.keySet());keys.addAll(extra);known(m,keys,p);
   for(Prop f:props.values())if(m.containsKey(f.key()))f.read(target,m.get(f.key()),p+"."+f.key());
  }
  Map<String,Object> write(Object target,Object def){Map<String,Object> m=new LinkedHashMap<>();for(Prop f:props.values()){Object v=f.write(target,def);if(v!=null)m.put(f.key(),v);}return m;}
 }
 private static final Schema STYLE=new Schema(Appearance.class).c("second outline glow").b("gradient cycle impact").n("opacity",0,1).n("stroke",0,40).n("halo",0,50).n("trail",0,4).n("fade",.1,4);
 private static final Schema AUDIO=new Schema(SoundStyle.class).e("kind").s("asset",64).n("volume",0,1).n("pitch",.25,4);
 private static final Schema MECH=new Schema(Mechanics.class).e("optic field").n("strength",-1800,1800).n("interval",1.0/240,60).n("particleRadius",5,100).n("splitAngle",1,80).n("speedFactor",.1,4).n("damage",0,100).l("portalTarget",0,MAX_ID-1).i("quantity",1,16).i("limit",1,1000).i("bounces",0,32).b("particles destructible");
 private static final Schema BODY=new Schema(Scene.Body.class).e("mode").s("name group",120).n("health",0,10000).n("x y",-10000,10000).n("radius",5,1000).n("w h",8,2000).n("thickness",4,150).n("angle",-1e6,1e6).n("rotation",-360,360).n("vx vy",-1500,1500).n("restitution",0,1).n("gravityScale",-3,3).n("mass",.1,100).n("gap",0,350).n("sweep",1,360).n("spawnSpeed",0,1500).i("sides",3,12).c("color").i("spawn",0,4).b("replaceOnExit collision sound").nested("mechanics",MECH).nested("style",STYLE).nested("audio",AUDIO);
 private static final Schema RULE=new Schema(Rule.class).s("name source other target",120).e("trigger action first second kind").b("any").n("a b x y threshold1 threshold2",-10000,10000).n("radius",1,2000).n("period",1.0/240,3600).n("delay",0,3600).n("chance",0,1).i("countThreshold",-1,1000).i("repeat",0,100000).c("color").nested("audio",AUDIO);
 private static final Schema CAPTION=new Schema(Caption.class).s("text",300).c("color").i("align",0,2).n("x y",-10000,10000).n("size",8,300);
 private static final Schema ROOT=new Schema(Scene.class).add("seed",K.SEED,0,0,null).n("gravity",-1800,1800).c("background counterColor").i("fps",30,60).i("seconds",1,60).b("sound counter").nested("backgroundStyle",STYLE).nested("audio",AUDIO).s("backgroundAudio",64).n("backgroundVolume",0,1);
 private static final Set<String> ROOT_EXTRA=new HashSet<>(Arrays.asList("format","version","name","objects","rules","captions","nextId"));
 private static final Set<String> BODY_EXTRA=new HashSet<>(Arrays.asList("id","kind"));
 private static final Set<String> EMPTY=Collections.emptySet();
 private static void asset(String id,String p,boolean required,Predicate<String> available){
  if(!id.matches("([0-9a-f]{64})?"))throw bad(p,"Ожидается SHA-256 аудиофайла: 64 строчных hex-символа");
  if(required&&(id.isEmpty()||!available.test(id)))throw bad(p,"Аудиоресурс недоступен. Импортируйте исходный WAV на этом устройстве или выберите встроенный звук.");
 }
 private static void audio(SoundStyle a,String p,Predicate<String> available){asset(a.asset,p+".asset",a.kind==SoundStyle.Kind.CUSTOM,available);}
 private static void selector(String s,String p,Scene scene,boolean target){
  if(s.equals("*")||(target&&(s.equals("event")||s.equals("other"))))return;
  if(s.startsWith("#")){try{long n=Long.parseLong(s.substring(1));if(!s.equals("#"+n)||scene.find(n)==null)throw bad(p,"Неизвестный ID объекта "+s);return;}catch(NumberFormatException e){throw bad(p,"Неверная ссылка #id");}}
  if(s.startsWith("@")){if(s.length()==1)throw bad(p,"Пустое имя группы");return;}
  for(Scene.Kind k:Scene.Kind.values())if(k.name().equalsIgnoreCase(s))return;throw bad(p,"Ожидается *, #id, @group, тип объекта"+(target?", event или other":""));
 }
 private static void links(Scene s,Predicate<String> available){
  audio(s.audio,"$.audio",available);asset(s.backgroundAudio,"$.backgroundAudio",!s.backgroundAudio.isEmpty(),available);
  for(int i=0;i<s.objects.size();i++){Scene.Body b=s.objects.get(i);String p="$.objects["+i+"]";if(b.mode==Scene.Mode.DYNAMIC&&!b.supportsDynamic())throw bad(p+".mode","Этот тип не поддерживает DYNAMIC");
   audio(b.audio,p+".audio",available);if(b.mechanics.portalTarget!=0){Scene.Body q=s.find(b.mechanics.portalTarget);if(b.kind!=Scene.Kind.PORTAL||q==null||q.id==b.id||q.kind!=Scene.Kind.PORTAL)throw bad(p+".mechanics.portalTarget","Требуется ID другого существующего портала");}}
  for(int i=0;i<s.rules.size();i++){Rule r=s.rules.get(i);String p="$.rules["+i+"]";selector(r.source,p+".source",s,false);selector(r.other,p+".other",s,false);selector(r.target,p+".target",s,true);audio(r.audio,p+".audio",available);}
 }
 private static void nameCheck(String name){if(name.trim().isEmpty())throw bad("$.name","Название не может быть пустым");}
 private static List<?> optionalArray(Map<String,Object> root,String key,int max){return root.containsKey(key)?array(root.get(key),"$."+key,max):Collections.emptyList();}
 public static Template decode(String raw,Predicate<String> available){
  if(available==null)available=h->false;
  Map<String,Object> root=obj(ScenarioJson.parse(raw),"$");
  if(!"simulation-studio".equals(str(req(root,"format","$"),"$.format",80)))throw bad("$.format","Ожидается simulation-studio");
  integer(req(root,"version","$"),"$.version",VERSION,VERSION);
  String name=root.containsKey("name")?str(root.get("name"),"$.name",120):"Импортированная сцена";nameCheck(name);
  Scene s=new Scene();ROOT.read(s,root,"$",ROOT_EXTRA);if(s.fps!=30&&s.fps!=60)throw bad("$.fps","Допустимо 30 или 60");
  List<?> bodies=array(req(root,"objects","$"),"$.objects",1000);HashSet<Long> ids=new HashSet<>();long max=0;
  for(int i=0;i<bodies.size();i++){
   String p="$.objects["+i+"]";Map<String,Object> m=obj(bodies.get(i),p);
   long id=integer(req(m,"id",p),p+".id",1,MAX_ID-1);if(!ids.add(id))throw bad(p+".id","Повторяющийся ID "+id);
   Scene.Kind kind=enumeration(Scene.Kind.class,req(m,"kind",p),p+".kind");Scene.Body b=new Scene.Body(id,kind);
   BODY.read(b,m,p,BODY_EXTRA);s.objects.add(b);max=Math.max(max,id);
  }
  s.nextId=root.containsKey("nextId")?integer(root.get("nextId"),"$.nextId",max+1,MAX_ID):max+1;
  List<?> rules=optionalArray(root,"rules",RuleEngine.MAX_RULES);for(int i=0;i<rules.size();i++){Rule r=new Rule();String p="$.rules["+i+"]";RULE.read(r,obj(rules.get(i),p),p,EMPTY);s.rules.add(r);}
  List<?> captions=optionalArray(root,"captions",64);for(int i=0;i<captions.size();i++){Caption c=new Caption();String p="$.captions["+i+"]";CAPTION.read(c,obj(captions.get(i),p),p,EMPTY);s.captions.add(c);}
  links(s,available);try{s.validate();}catch(IllegalArgumentException e){throw bad("$","Недопустимая сцена: "+e.getMessage());}return new Template(name,s);
 }
 public static String encode(String name,Scene s){
  if(name==null||name.length()>120)throw bad("$.name","Название от 1 до 120 символов");nameCheck(name);
  s.validate();links(s,h->true);
  Map<String,Object> root=new LinkedHashMap<>();root.put("format","simulation-studio");root.put("version",VERSION);root.put("name",name);
  root.putAll(ROOT.write(s,new Scene()));long max=0;List<Object> bodies=new ArrayList<>();
  for(Scene.Body b:s.objects){if(b.id<1||b.id>=MAX_ID)throw bad("$.objects.id","ID вне диапазона");max=Math.max(max,b.id);Map<String,Object> m=new LinkedHashMap<>();m.put("id",b.id);m.put("kind",b.kind.name());m.putAll(BODY.write(b,new Scene.Body(b.id,b.kind)));bodies.add(m);}
  if(s.nextId>MAX_ID)throw bad("$.nextId","ID вне диапазона");if(s.nextId!=max+1)root.put("nextId",s.nextId);root.put("objects",bodies);
  if(!s.rules.isEmpty()){List<Object> a=new ArrayList<>();for(Rule r:s.rules)a.add(RULE.write(r,new Rule()));root.put("rules",a);}
  if(!s.captions.isEmpty()){List<Object> a=new ArrayList<>();for(Caption c:s.captions)a.add(CAPTION.write(c,new Caption()));root.put("captions",a);}
  return ScenarioJson.write(root);
 }
}
