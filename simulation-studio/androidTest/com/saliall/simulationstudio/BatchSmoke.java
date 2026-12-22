package com.saliall.simulationstudio;

import android.content.*;
import android.net.Uri;
import android.os.*;
import java.util.*;
import java.io.*;

/** Tests actual native controls, service, MediaStore, and persisted packages on CI emulator. */
final class BatchSmoke {
 static void check(boolean b,String m){Smoke.check(b,m);}
 static String packageJson(int count,boolean bad,int seconds){
  ArrayList<String> scenes=new ArrayList<>();
  for(int n=0;n<count;n++){
   Config cfg=new Config();cfg.count=1;cfg.radius=240+n*6;cfg.gap=0;cfg.speed=1000;cfg.gravity=0;cfg.seconds=seconds;cfg.fps=n%2==0?30:60;cfg.seed=7+n;
   Scene scene=Scene.legacy(cfg);scene.background=0xff101319+n*0x00010201;scene.objects.get(1).color=0xff52f5ca-n*0x00070101;
   Scene.Kind kind=new Scene.Kind[]{Scene.Kind.RECT,Scene.Kind.POLYGON,Scene.Kind.LINE,Scene.Kind.ARC,Scene.Kind.LASER,Scene.Kind.FIELD,Scene.Kind.ZONE,Scene.Kind.RING,Scene.Kind.GENERATOR,Scene.Kind.BALL}[n%10];
   Scene.Body extra=scene.add(kind);extra.x=150+n*15;extra.y=250;extra.mode=Scene.Mode.STATIC;extra.collision=false;extra.radius=45;extra.w=120;extra.h=40;extra.color=0xff52f5ca;
   if(kind==Scene.Kind.GENERATOR){extra.mechanics.limit=2;extra.mechanics.interval=0.25;}
   Caption cap=new Caption();cap.text="KINETORY "+(n+1);cap.y=1650;scene.captions.add(cap);
   String member=ScenarioCodec.encode("Batch test "+(n+1),scene);
   if(bad&&n==1)member=member.substring(0,member.lastIndexOf('}'))+",\"not_a_parameter\":true}";
   scenes.add(member);
  }
  return "{\"format\":\"simulation-studio\",\"version\":1,\"name\":\"CI "+count+"\",\"scenarios\":["+String.join(",",scenes)+"]}";
 }
 static void metric(Context c,String m)throws IOException{
  try(FileOutputStream f=new FileOutputStream(new File(c.getFilesDir(),"batch-metrics.txt"),true)){f.write((m+"\n").getBytes(java.nio.charset.StandardCharsets.UTF_8));}
  android.util.Log.i("KINETORY",m);
 }
 static BatchBook importBatch(Smoke s,MainActivity a,Context c,int count,boolean bad,int seconds)throws Exception{
  String raw=packageJson(count,bad,seconds);int projects=a.book.projects.size();
  String fence=new String(new char[]{96,96,96});
  s.click(a,"Импорт шаблона");s.runOnMainSync(()->((android.content.ClipboardManager)a.getSystemService(Context.CLIPBOARD_SERVICE)).setPrimaryClip(ClipData.newPlainText("batch",fence+"json\n"+raw+"\n"+fence)));
  s.click(a,"Вставить из буфера");long start=SystemClock.elapsedRealtime();s.click(a,"Создать сцену");
  check(a.book.projects.size()==projects,"batch did not mutate projects");
  String id=BatchStore.selected(c);check(!id.isEmpty(),"batch stored");BatchBook b=BatchStore.load(c,id);
  check(b.entries.size()==count-(bad?1:0)&&b.errors.size()==(bad?1:0),"partial import "+count);
  if(bad)check(b.errors.get(0).contains("Сцена 2")&&b.entries.get(1).number==3,"indexed partial");
  long end=SystemClock.elapsedRealtime()+30000;int[] thumbs={0},dynamic={0};
  while(SystemClock.elapsedRealtime()<end){s.runOnMainSync(()->{thumbs[0]=0;for(BatchPanel.Card x:a.batchPanel.cards.values())if(x.still!=null)thumbs[0]++;});if(thumbs[0]==b.entries.size())break;Thread.sleep(100);}
  check(thumbs[0]==b.entries.size(),"all thumbnails "+thumbs[0]);long thumbMs=SystemClock.elapsedRealtime()-start;
  s.click(a,"▶ Сетка");Thread.sleep(1400);s.runOnMainSync(()->{dynamic[0]=0;for(BatchPanel.Card x:a.batchPanel.cards.values())if(x.dynamic)dynamic[0]++;});
  check(dynamic[0]>=1&&dynamic[0]<=3,"limited dynamic previews "+dynamic[0]);
  metric(c,"BATCH_PREVIEW count="+b.entries.size()+" thumbnails_ms="+thumbMs+" active="+dynamic[0]+" pss_kb="+android.os.Debug.getPss()+" heap_bytes="+(Runtime.getRuntime().totalMemory()-Runtime.getRuntime().freeMemory()));
  if(count==10&&!bad)s.screenshot(c,"batch-grid.png");s.click(a,"■ Стоп");return b;
 }
 static BatchBook awaitBatch(Context c,String id,long timeout)throws Exception{
  long end=SystemClock.elapsedRealtime()+timeout;
  while(BatchExportService.active()&&SystemClock.elapsedRealtime()<end)Thread.sleep(250);
  check(!BatchExportService.active(),"queue timeout");return BatchStore.load(c,id);
 }
 static void copyGallery(Context c,BatchBook.Entry e,String file)throws Exception{
  check(e.state==BatchBook.State.DONE&&e.progress==100&&!e.uri.isEmpty(),"completed "+e.number+" "+e.error);
  File f=new File(c.getFilesDir(),file);try(InputStream in=c.getContentResolver().openInputStream(Uri.parse(e.uri));OutputStream out=new FileOutputStream(f)){check(in!=null,"gallery uri");byte[] buf=new byte[65536];int n;while((n=in.read(buf))!=-1)out.write(buf,0,n);}Smoke.verify(f,e.scene.fps,e.scene.seconds);
 }
 static void run(Smoke s,MainActivity a,Context c)throws Exception{
  int originalCount=ProjectStore.load(c).projects.size();
  importBatch(s,a,c,1,false,1);importBatch(s,a,c,3,false,1);importBatch(s,a,c,6,false,1);importBatch(s,a,c,5,false,1);
  BatchBook partial=importBatch(s,a,c,5,true,1);
  s.runOnMainSync(()->a.batchPanel.cards.get(1).thumb.performClick());check(a.previewing&&a.world!=null,"fullscreen preview");
  s.click(a,"Редактор");s.runOnMainSync(()->{a.editor.scene.gravity=17;});s.click(a,"Сохранить в пакет");
  check(BatchStore.load(c,partial.id).entry(1).scene.gravity==17,"edit persisted");
  s.click(a,"К пакету");s.click(a,"Снять");s.runOnMainSync(()->a.batchPanel.cards.get(1).check.performClick());
  s.click(a,"Экспорт выбранных");BatchBook selected=awaitBatch(c,partial.id,180000);
  check(selected.entry(1).state==BatchBook.State.DONE,"selected export");for(BatchBook.Entry e:selected.entries)if(e.number!=1)check(e.state==BatchBook.State.READY,"unselected untouched");
  s.click(a,"Пакеты");BatchBook failed=BatchStore.load(c,partial.id);
  failed.entry(3).scene.backgroundAudio="aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa";failed.entry(3).selected=true;failed.entry(4).selected=true;
  BatchStore.save(c,failed);s.click(a,"Пакеты");s.click(a,"Экспорт выбранных");failed=awaitBatch(c,partial.id,180000);
  check(failed.entry(3).state==BatchBook.State.FAILED&&failed.entry(4).state==BatchBook.State.DONE,"failure continuation");
  check(selected.entry(1).uri.equals(failed.entry(1).uri),"no re-export completed");
  // Persisted interrupted job, no real force-stop inside the instrumentation process.
  BatchBook interrupted=BatchStore.load(c,partial.id);BatchBook.Entry lost=interrupted.entry(5);lost.state=BatchBook.State.RUNNING;lost.progress=51;lost.selected=true;BatchStore.save(c,interrupted);
  s.click(a,"Пакеты");check(BatchStore.load(c,partial.id).entry(5).state==BatchBook.State.INTERRUPTED,"restore interrupted from disk");
  s.click(a,"Снять");s.runOnMainSync(()->a.batchPanel.cards.get(5).check.performClick());s.click(a,"Экспорт выбранных");interrupted=awaitBatch(c,partial.id,180000);check(interrupted.entry(5).state==BatchBook.State.DONE,"retry from start");
  // Simulate process death at the publish/checkpoint boundary: no duplicate gallery item.
  BatchBook.Entry published=interrupted.entry(5);String beforeUri=published.uri;published.state=BatchBook.State.RUNNING;published.uri="";published.progress=97;BatchStore.save(c,interrupted);
  s.click(a,"Пакеты");BatchBook recovered=BatchStore.load(c,partial.id);check(recovered.entry(5).state==BatchBook.State.DONE,"published object recovered state="+recovered.entry(5).state+" uri="+recovered.entry(5).uri+" old="+beforeUri);
  // MediaStore may return external and external_primary aliases to the same _id.
  check(ContentUris.parseId(Uri.parse(recovered.entry(5).uri))==ContentUris.parseId(Uri.parse(beforeUri)),"recovered same gallery row: "+recovered.entry(5).uri+" / "+beforeUri);
  try(InputStream in=c.getContentResolver().openInputStream(Uri.parse(recovered.entry(5).uri))){check(in!=null&&in.read()>=0,"recovered MP4 accessible");}
  BatchBook stopped=importBatch(s,a,c,3,false,3);
  s.click(a,"Экспорт выбранных");long cancelDeadline=SystemClock.elapsedRealtime()+12000;
  while((BatchExportService.activeNumber!=1||BatchExportService.token==null)&&SystemClock.elapsedRealtime()<cancelDeadline)Thread.sleep(25);
  check(BatchExportService.activeNumber==1,"first task active");s.click(a,"Отменить видео");
  long stopDeadline=SystemClock.elapsedRealtime()+30000;
  while((BatchExportService.activeNumber!=2||BatchExportService.token==null)&&SystemClock.elapsedRealtime()<stopDeadline)Thread.sleep(25);
  check(BatchExportService.activeNumber==2,"cancel continued to second");s.click(a,"Стоп очереди");
  BatchBook stopResult=awaitBatch(c,stopped.id,90000);
  check(stopResult.entry(1).state==BatchBook.State.CANCELLED&&stopResult.entry(2).state==BatchBook.State.CANCELLED&&stopResult.entry(3).state==BatchBook.State.INTERRUPTED,"cancel current then stop pending");
  // Complete ten-scene queue; leave foreground after actual service starts.
  BatchBook full=importBatch(s,a,c,10,false,1);long start=SystemClock.elapsedRealtime();s.click(a,"Экспорт выбранных");
  long deadline=SystemClock.elapsedRealtime()+10000;while(BatchExportService.activeNumber==0&&SystemClock.elapsedRealtime()<deadline)Thread.sleep(50);
  check(BatchExportService.active(),"foreground service started");s.screenshot(c,"batch-queue.png");
  s.getUiAutomation().performGlobalAction(android.accessibilityservice.AccessibilityService.GLOBAL_ACTION_HOME);
  Thread.sleep(500);BatchBook completed=awaitBatch(c,full.id,360000);
  long elapsed=SystemClock.elapsedRealtime()-start;
  for(BatchBook.Entry e:completed.entries)copyGallery(c,e,String.format(Locale.ROOT,"batch%02d.mp4",e.number));
  check(completed.entries.size()==10,"10 outputs");
  File[] temps=c.getCacheDir().listFiles((dir,n)->n.matches("scene-(video|audio|result)-.*\\.mp4"));check(temps!=null&&temps.length==0,"no temporary MP4");
  check(ProjectStore.load(c).projects.size()==originalCount,"batch preserved projects");
  metric(c,"BATCH_EXPORT count=10 wall_ms="+elapsed+" pss_kb="+android.os.Debug.getPss()+" temp_files="+temps.length);
  android.util.Log.i("KINETORY","BATCH_SMOKE_OK");
 }
}
