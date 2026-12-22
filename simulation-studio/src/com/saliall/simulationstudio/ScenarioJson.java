package com.saliall.simulationstudio;

import java.math.BigDecimal;
import java.util.*;

/** Small strict JSON codec so the same importer can be tested on a JVM and Android.
 * No object construction or executable code is driven by document property names. */
final class ScenarioJson {
 private final String s;private final int nodeLimit,depthLimit;private final Map<Integer,String> duplicates;private int i,nodes;
 private ScenarioJson(String s,int limit,Map<Integer,String> duplicates){this.s=s;this.nodeLimit=limit;this.duplicates=duplicates;this.depthLimit=duplicates==null?16:18;}
 static Object parse(String raw){return parse(raw,ScenarioCodec.MAX_CHARS,100000);}
 static Object parse(String raw,int maxChars,int maxNodes){return parse(raw,maxChars,maxNodes,null);}
 static Object parse(String raw,int maxChars,int maxNodes,Map<Integer,String> duplicates){
  if(raw==null||raw.length()>maxChars)throw error("$","Шаблон превышает лимит "+maxChars+" символов");
  String text=raw.trim();if(text.startsWith("\uFEFF"))text=text.substring(1).trim();
  if(text.startsWith("```")){
   int n=text.indexOf('\n');if(n<0||!text.endsWith("```"))throw error("$","Незакрытый Markdown-блок");
   String tag=text.substring(3,n).trim();if(!tag.isEmpty()&&!tag.equalsIgnoreCase("json"))throw error("$","Ожидается Markdown-блок json");
   text=text.substring(n+1,text.length()-3).trim();
  }
  ScenarioJson parser=new ScenarioJson(text,maxNodes,duplicates);Object result=parser.value("$",0);parser.ws();
  if(parser.i!=text.length())throw parser.fail("$","Лишний текст после JSON");return result;
 }
 static IllegalArgumentException error(String p,String m){return new IllegalArgumentException(p+": "+m);}
 private IllegalArgumentException fail(String p,String msg){return error(p,msg+" (символ "+(i+1)+")");}
 private void ws(){while(i<s.length()){char c=s.charAt(i);if(c==' '||c=='\t'||c=='\r'||c=='\n')i++;else break;}}
 private boolean take(char c){ws();if(i<s.length()&&s.charAt(i)==c){i++;return true;}return false;}
 private Object value(String p,int depth){
  if(depth>depthLimit||++nodes>nodeLimit)throw fail(p,"Слишком сложная структура");
  ws();if(i>=s.length())throw fail(p,"Неожиданный конец");char c=s.charAt(i);
  if(c=='{'){
   i++;Map<String,Object> m=new LinkedHashMap<>();if(take('}'))return m;
   do{ws();if(i>=s.length()||s.charAt(i)!='"')throw fail(p,"Нужно имя поля в кавычках");String key=string(p);String path=p+"."+key;if(m.containsKey(key)){if(duplicates==null||!path.startsWith("$.scenarios["))throw fail(path,"Повторяющееся поле");int end=path.indexOf(']');try{int n=Integer.parseInt(path.substring(12,end));duplicates.putIfAbsent(n+1,path+": Повторяющееся поле");}catch(RuntimeException malformed){throw fail(path,"Повторяющееся поле");}}if(!take(':'))throw fail(path,"Ожидалось :");m.put(key,value(path,depth+1));}while(take(','));
   if(!take('}'))throw fail(p,"Ожидалось }");return m;
  }
  if(c=='['){i++;List<Object> a=new ArrayList<>();if(take(']'))return a;do{a.add(value(p+"["+a.size()+"]",depth+1));}while(take(','));if(!take(']'))throw fail(p,"Ожидалось ]");return a;}
  if(c=='"')return string(p);
  for(String word:new String[]{"true","false","null"})if(s.startsWith(word,i)){i+=word.length();return word.equals("null")?null:Boolean.valueOf(word);}
  if(c=='-'||c>='0'&&c<='9'){
   int start=i;if(c=='-')i++;if(i>=s.length())throw fail(p,"Неверное число");
   if(s.charAt(i)=='0')i++;else{if(!digit())throw fail(p,"Неверное число");while(digit())i++;}
   if(i<s.length()&&s.charAt(i)=='.'){i++;if(!digit())throw fail(p,"Нет дробной части");while(digit())i++;}
   if(i<s.length()&&(s.charAt(i)=='e'||s.charAt(i)=='E')){i++;if(i<s.length()&&(s.charAt(i)=='+'||s.charAt(i)=='-'))i++;if(!digit())throw fail(p,"Нет экспоненты");while(digit())i++;}
   if(i-start>100)throw fail(p,"Слишком длинное число");
   try{BigDecimal d=new BigDecimal(s.substring(start,i));if(Math.abs((long)d.scale())>1000)throw fail(p,"Слишком большая экспонента");return d.signum()==0&&s.charAt(start)=='-'?Double.valueOf(-0.0):d;}catch(NumberFormatException e){throw fail(p,"Неверное число");}
  }
  throw fail(p,"Недопустимый JSON");
 }
 private boolean digit(){return i<s.length()&&s.charAt(i)>='0'&&s.charAt(i)<='9';}
 private String string(String p){
  i++;StringBuilder b=new StringBuilder();while(i<s.length()){
   char c=s.charAt(i++);if(c=='"'){String result=b.toString();for(int j=0;j<result.length();j++){char v=result.charAt(j);if(Character.isHighSurrogate(v)){if(++j>=result.length()||!Character.isLowSurrogate(result.charAt(j)))throw fail(p,"Некорректный Unicode");}else if(Character.isLowSurrogate(v))throw fail(p,"Некорректный Unicode");}return result;}
   if(c<32)throw fail(p,"Управляющий символ в строке");
   if(c=='\\'){if(i>=s.length())throw fail(p,"Неполная escape-последовательность");char e=s.charAt(i++);switch(e){
    case '"':case '\\':case '/':c=e;break;case 'b':c='\b';break;case 'f':c='\f';break;case 'n':c='\n';break;case 'r':c='\r';break;case 't':c='\t';break;case 'u':
     if(i+4>s.length())throw fail(p,"Неполный Unicode");int v=0;for(int k=0;k<4;k++){int h=Character.digit(s.charAt(i++),16);if(h<0)throw fail(p,"Некорректный Unicode");v=v*16+h;}c=(char)v;break;
    default:throw fail(p,"Некорректная escape-последовательность");
   }}b.append(c);if(b.length()>4096)throw fail(p,"Слишком длинная строка");
  }throw fail(p,"Незакрытая строка");
 }
 static String write(Object v){StringBuilder b=new StringBuilder();write(v,b,0);if(b.length()>ScenarioCodec.MAX_CHARS)throw error("$","Шаблон слишком большой для буфера обмена");return b.toString();}
 private static void write(Object v,StringBuilder b,int level){
  if(v instanceof Map){b.append('{');boolean first=true;for(Map.Entry<?,?> e:((Map<?,?>)v).entrySet()){if(!first)b.append(',');first=false;if(level==0)b.append('\n').append("  ");write(e.getKey(),b,level+1);b.append(':');write(e.getValue(),b,level+1);}if(level==0&&!first)b.append('\n');b.append('}');}
  else if(v instanceof List){b.append('[');boolean first=true;for(Object e:(List<?>)v){if(!first)b.append(',');first=false;if(level==1)b.append("\n    ");write(e,b,level+1);}if(level==1&&!first)b.append("\n  ");b.append(']');}
  else if(v instanceof String){b.append('"');String s=(String)v;for(int j=0;j<s.length();j++){char c=s.charAt(j);switch(c){case '"':b.append("\\\"");break;case '\\':b.append("\\\\");break;case '\n':b.append("\\n");break;case '\r':b.append("\\r");break;case '\t':b.append("\\t");break;default:if(c<32)b.append(String.format(Locale.ROOT,"\\u%04x",(int)c));else b.append(c);}}b.append('"');}
  else if(v instanceof Boolean||v instanceof Number)b.append(v);else if(v==null)b.append("null");else throw error("$","Неподдерживаемое значение");
 }
}
