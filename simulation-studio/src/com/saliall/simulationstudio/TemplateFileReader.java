package com.saliall.simulationstudio;

import java.io.*;
import java.nio.*;
import java.nio.charset.*;

/** Bounded, strict UTF-8 read of a user-selected document. Parsing is still BatchCodec. */
final class TemplateFileReader {
 static final int MAX_BYTES=BatchCodec.MAX_CHARS*4;
 static String read(InputStream in)throws IOException{
  if(in==null)throw new IOException("Не удалось открыть файл");
  ByteArrayOutputStream body=new ByteArrayOutputStream();byte[] buf=new byte[32768];int n;
  while((n=in.read(buf))!=-1){
   if(n==0){int one=in.read();if(one==-1)break;if(body.size()>=MAX_BYTES)throw new IOException("Файл слишком большой (максимум 4 МБ)");body.write(one);continue;}
   if(body.size()+(long)n>MAX_BYTES)throw new IOException("Файл слишком большой (максимум 4 МБ)");body.write(buf,0,n);
  }
  String text;try{text=StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT).onUnmappableCharacter(CodingErrorAction.REPORT).decode(ByteBuffer.wrap(body.toByteArray())).toString();}
  catch(CharacterCodingException e){throw new IOException("Файл не является корректным UTF-8 JSON",e);}
  if(text.length()>BatchCodec.MAX_CHARS)throw new IOException("Файл слишком большой (максимум "+BatchCodec.MAX_CHARS+" символов)");
  if(text.trim().isEmpty())throw new IOException("Файл пуст");
  return text;
 }
}
