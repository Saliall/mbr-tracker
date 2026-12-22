package com.saliall.simulationstudio;

import android.content.*;
import android.net.Uri;
import android.os.*;
import android.provider.MediaStore;
import android.view.accessibility.AccessibilityNodeInfo;
import java.io.*;
import java.nio.charset.StandardCharsets;

final class FileImportSmoke {
 static void check(boolean yes,String m){Smoke.check(yes,m);}
 static Uri file(Context c,String name,String text)throws Exception{
  ContentValues v=new ContentValues();v.put(MediaStore.Downloads.DISPLAY_NAME,name);v.put(MediaStore.Downloads.MIME_TYPE,"application/json");v.put(MediaStore.Downloads.RELATIVE_PATH,Environment.DIRECTORY_DOWNLOADS+"/");v.put(MediaStore.Downloads.IS_PENDING,1);
  Uri u=c.getContentResolver().insert(MediaStore.Downloads.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY),v);check(u!=null,"Downloads insert");
  try(OutputStream out=c.getContentResolver().openOutputStream(u,"w")){check(out!=null,"Downloads stream");out.write(text.getBytes(StandardCharsets.UTF_8));}
  v.clear();v.put(MediaStore.Downloads.IS_PENDING,0);check(c.getContentResolver().update(u,v,null,null)==1,"Downloads publish");return u;
 }
 static AccessibilityNodeInfo find(AccessibilityNodeInfo n,String target,boolean contains){
  if(n==null)return null;CharSequence t=n.getText(),d=n.getContentDescription();
  if((t!=null&&(contains?t.toString().contains(target):t.toString().equals(target)))||(d!=null&&(contains?d.toString().contains(target):d.toString().equals(target))))return n;
  for(int i=0;i<n.getChildCount();i++){AccessibilityNodeInfo x=find(n.getChild(i),target,contains);if(x!=null)return x;}return null;
 }
 static boolean clickNode(AccessibilityNodeInfo n){while(n!=null&&!n.isClickable())n=n.getParent();return n!=null&&n.performAction(AccessibilityNodeInfo.ACTION_CLICK);}
 static boolean picker(Smoke s,MainActivity a,String name)throws Exception{
  s.click(a,"Импорт шаблона");s.click(a,"Из файла");long end=SystemClock.elapsedRealtime()+9000;boolean opened=false,nav=false;
  while(SystemClock.elapsedRealtime()<end){
   AccessibilityNodeInfo root=s.getUiAutomation().getRootInActiveWindow();
   if(root!=null){String pkg=String.valueOf(root.getPackageName());if(pkg.contains("documentsui"))opened=true;
    AccessibilityNodeInfo item=find(root,name,true);if(item!=null&&clickNode(item)){android.util.Log.i("KINETORY","SAF_PICKER_SELECTED "+name);return true;}
    if(opened&&!nav&&end-SystemClock.elapsedRealtime()<6500){
     AccessibilityNodeInfo dl=find(root,"Downloads",false);if(dl!=null&&clickNode(dl))nav=true;
     else{AccessibilityNodeInfo roots=find(root,"Show roots",true);if(roots!=null)clickNode(roots);}
    }
   }Thread.sleep(150);
  }
  check(opened,"SAF system chooser did not open");
  s.getUiAutomation().performGlobalAction(android.accessibilityservice.AccessibilityService.GLOBAL_ACTION_BACK);
  Thread.sleep(500);android.util.Log.w("KINETORY","SAF_PICKER_OPENED_ONLY: Downloads item not accessible through emulator accessibility "+name);return false;
 }
 static void view(Smoke s,MainActivity a,Uri uri){
  s.runOnMainSync(()->a.startActivity(new Intent(Intent.ACTION_VIEW).setClass(a,MainActivity.class).setDataAndType(uri,"application/json").addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP|Intent.FLAG_GRANT_READ_URI_PERMISSION)));
 }
 static boolean onUi(Smoke s,java.util.function.BooleanSupplier check){
  final boolean[] result={false};s.runOnMainSync(()->result[0]=check.getAsBoolean());return result[0];
 }
 static void waitFor(java.util.function.BooleanSupplier condition,String message)throws Exception{
  long end=SystemClock.elapsedRealtime()+15000;while(!condition.getAsBoolean()&&SystemClock.elapsedRealtime()<end)Thread.sleep(100);
  check(condition.getAsBoolean(),message);
 }
 static void run(Smoke s,MainActivity a,Context c)throws Exception{
  int before=a.book.projects.size();String single="{\"format\":\"simulation-studio\",\"version\":1,\"name\":\"File import sample\",\"objects\":[{\"id\":1,\"kind\":\"BALL\",\"radius\":55}]}";
  Uri one=file(c,"kinetory-fixture-single.json",single);boolean actualPicker=picker(s,a,"kinetory-fixture-single.json");if(!actualPicker)view(s,a,one);
  waitFor(()->onUi(s,()->a.book.projects.size()==before+1&&a.book.current().name.equals("File import sample")&&a.previewing),"single JSON file imported");
  check(onUi(s,()->a.editor.scene==a.book.current().scene&&a.editor.scene.objects.size()==1&&a.editor.scene.objects.get(0).radius==55),"file geometry");
  Uri pack=file(c,"kinetory-fixture-package.json",BatchSmoke.packageJson(3,true,1));boolean packagePicker=picker(s,a,"kinetory-fixture-package.json");if(!packagePicker)view(s,a,pack);
  long until=SystemClock.elapsedRealtime()+15000;BatchBook b=null;
  while(SystemClock.elapsedRealtime()<until){String id=BatchStore.selected(c);if(!id.isEmpty()){b=BatchStore.load(c,id);if(b.entries.size()==2&&b.errors.size()==1)break;}Thread.sleep(150);}
  check(b!=null&&b.entries.size()==2&&b.errors.size()==1&&b.errors.get(0).contains("Сцена 2"),"partial batch file import");
  check(onUi(s,()->a.book.projects.size()==before+1),"batch did not overwrite files/projects");s.screenshot(c,"file-import.png");
  Uri invalid=file(c,"kinetory-fixture-invalid.json","{\"broken\":");view(s,a,invalid);
  waitFor(()->{AccessibilityNodeInfo n=find(s.getUiAutomation().getRootInActiveWindow(),"Ошибка импорта",false);return n!=null&&n.getText()!=null&&n.getText().length()>0&&!n.getText().toString().contains("Чтение");},"invalid file error visible");
  check(onUi(s,()->a.book.projects.size()==before+1),"damaged file no mutation");
  s.click(a,"Студия");
  String evidence="FILE_IMPORT_OK single="+actualPicker+" batch="+packagePicker+" (true=actual system picker selection; false=picker opened, ACTION_VIEW fallback), malformed rejected, projects preserved";
  try(FileOutputStream f=new FileOutputStream(new File(c.getFilesDir(),"file-import-result.txt"))){f.write((evidence+"\n").getBytes(StandardCharsets.UTF_8));}
  android.util.Log.i("KINETORY",evidence);
  c.getContentResolver().delete(one,null,null);c.getContentResolver().delete(pack,null,null);c.getContentResolver().delete(invalid,null,null);
 }
}
