package com.saliall.simulationstudio;

import java.util.*;
import java.util.function.Predicate;

/** Envelope only; every member is the unmodified V1 scenario schema. */
public final class BatchCodec {
 public static final int MAX_CHARS=1000000,MAX_SCENES=10;
 public static final class Entry {
  public final int number;public final ScenarioCodec.Template template;public final String error;
  Entry(int no,ScenarioCodec.Template t,String error){number=no;template=t;this.error=error;}
 }
 public static final class Result{
  public final boolean batch;public final String name;public final List<Entry> entries;
  Result(boolean b,String n,List<Entry> e){batch=b;name=n;entries=Collections.unmodifiableList(e);}
 }
 public static Result decode(String raw,Predicate<String> available){
  Map<Integer,String> duplicates=new HashMap<>();Object parsed=ScenarioJson.parse(raw,MAX_CHARS,300000,duplicates);
  if(!(parsed instanceof Map))throw ScenarioJson.error("$","Ожидается объект JSON");
  Map<?,?> m=(Map<?,?>)parsed;
  if(!m.containsKey("scenarios")){ScenarioCodec.Template t=ScenarioCodec.decode(raw,available);return new Result(false,t.name,Collections.singletonList(new Entry(1,t,null)));}
  if(!"simulation-studio".equals(m.get("format")))throw ScenarioJson.error("$.format","Ожидается simulation-studio");
  Object ver=m.get("version");if(!(ver instanceof Number)||new java.math.BigDecimal(ver.toString()).compareTo(java.math.BigDecimal.ONE)!=0)throw ScenarioJson.error("$.version","Ожидается 1");
  for(Object k:m.keySet())if(!Arrays.asList("format","version","name","scenarios").contains(k))throw ScenarioJson.error("$."+k,"Неизвестный параметр пакета");
  Object name=m.get("name");if(!(name instanceof String)||((String)name).trim().isEmpty()||((String)name).length()>120)throw ScenarioJson.error("$.name","Название пакета 1–120 символов");
  Object entries=m.get("scenarios");if(!(entries instanceof List)||((List<?>)entries).size()<1||((List<?>)entries).size()>MAX_SCENES)throw ScenarioJson.error("$.scenarios","От 1 до 10 сцен");
  List<Entry> result=new ArrayList<>();int n=0;
  for(Object s:(List<?>)entries){
   n++;if(duplicates.containsKey(n)){result.add(new Entry(n,null,"Сцена "+n+": "+duplicates.get(n)));continue;}try{ScenarioCodec.Template t=ScenarioCodec.decode(ScenarioJson.write(s),available);result.add(new Entry(n,t,null));}
   catch(RuntimeException e){result.add(new Entry(n,null,"Сцена "+n+": "+e.getMessage()));}
  }
  return new Result(true,(String)name,result);
 }
}
