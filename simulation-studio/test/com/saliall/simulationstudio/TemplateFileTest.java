package com.saliall.simulationstudio;
import java.io.*;
import java.nio.charset.StandardCharsets;
public final class TemplateFileTest{
 static void check(boolean b,String m){if(!b)throw new AssertionError(m);}
 static void bad(byte[] bytes,String what)throws Exception{try{TemplateFileReader.read(new ByteArrayInputStream(bytes));throw new AssertionError("Accepted "+what);}catch(IOException expected){}}
 public static void main(String[] args)throws Exception{
  String scene="{\"format\":\"simulation-studio\",\"version\":1,\"name\":\"Файл\",\"objects\":[]}";
  String pack="{\"format\":\"simulation-studio\",\"version\":1,\"name\":\"Пакет\",\"scenarios\":["+scene+","+scene.replace("\"objects\":[]","\"invalid\":true")+","+scene+"]}";
  String decoded=TemplateFileReader.read(new ByteArrayInputStream(("\uFEFF"+pack).getBytes(StandardCharsets.UTF_8)));
  BatchCodec.Result r=BatchCodec.decode(decoded,h->false);check(r.batch&&r.entries.size()==3&&r.entries.get(1).error!=null&&r.entries.get(2).template!=null,"same partial import");
  check(!BatchCodec.decode(TemplateFileReader.read(new ByteArrayInputStream(scene.getBytes(StandardCharsets.UTF_8))),h->false).batch,"single file");
  bad(new byte[]{(byte)0xC3,0x28},"malformed UTF8");bad(new byte[BatchCodec.MAX_CHARS*4+1],"byte limit");bad(new byte[BatchCodec.MAX_CHARS+1],"char limit");
  System.out.println("TEMPLATE_FILE_TEST_OK strict UTF-8, bounds, original single and partial batch decoder");
 }
}
