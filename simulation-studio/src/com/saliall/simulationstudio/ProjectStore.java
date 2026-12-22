package com.saliall.simulationstudio;
import android.content.Context;
import android.content.SharedPreferences;
import android.util.Base64;
import java.io.IOException;

final class ProjectStore{
 static SharedPreferences prefs(Context c){return c.getSharedPreferences("project-library-v1",Context.MODE_PRIVATE);}
 static ProjectBook load(Context c)throws IOException{
  String raw=prefs(c).getString("book",null);
  if(raw==null){ProjectBook b=new ProjectBook(Scene.legacy(Settings.load(c)));b.rename("Кольцо 0.1.0");save(c,b);return b;}
  try{return ProjectBook.decode(Base64.decode(raw,Base64.DEFAULT));}catch(RuntimeException e){throw new IOException("Повреждённая библиотека",e);}
 }
 static void save(Context c,ProjectBook b)throws IOException{
  String raw=Base64.encodeToString(b.encode(),Base64.NO_WRAP);
  if(!prefs(c).edit().putString("book",raw).commit())throw new IOException("Не удалось сохранить проекты");
 }
}
