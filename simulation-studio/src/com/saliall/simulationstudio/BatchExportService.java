package com.saliall.simulationstudio;

import android.app.*;
import android.content.*;
import android.database.Cursor;
import android.net.Uri;
import android.os.*;
import android.provider.MediaStore;
import java.io.*;
import java.util.concurrent.atomic.*;

/** Foreground data-sync service: one render/publish at a time, no Activity ownership. */
public final class BatchExportService extends Service{
 static final String CHANNEL="kinetory-render",FOLDER=Environment.DIRECTORY_MOVIES+"/KINETORY";
 static final String START="com.saliall.kinetory.START",STOP="com.saliall.kinetory.STOP",CANCEL="com.saliall.kinetory.CANCEL";
 static volatile String activeId="";static volatile int activeNumber,percent,total,finished;
 static final AtomicLong changes=new AtomicLong();static final AtomicBoolean stop=new AtomicBoolean();
 static volatile AtomicBoolean token;static volatile boolean workerStarted;
 static boolean active(){return !activeId.isEmpty();}
 static void cancelCurrent(){AtomicBoolean c=token;if(c!=null)c.set(true);}
 static void stopAll(){stop.set(true);cancelCurrent();}
 static void start(Context c,String id)throws IOException{
  if(!ExportGate.acquire())throw new IOException("Другой экспорт уже выполняется");
  try{
   BatchBook b=BatchStore.load(c,id);recover(c,b);int count=b.enqueue();if(count==0)throw new IOException("Нет выбранных незавершённых сцен");
   BatchStore.save(c,b);activeId=id;total=count;finished=0;activeNumber=percent=0;stop.set(false);workerStarted=false;changes.incrementAndGet();
   c.startForegroundService(new Intent(c,BatchExportService.class).setAction(START).putExtra("batch",id));
  }catch(IOException|RuntimeException e){activeId="";ExportGate.release();throw e;}
 }
 /** Exact name+folder, own MediaStore rows only. Published output wins even after process death. */
 static Uri existing(Context c,String filename,boolean cleanupPending)throws IOException{
  Uri collection=MediaStore.Video.Media.getContentUri(MediaStore.VOLUME_EXTERNAL_PRIMARY);Uri result=null;
  String[] projection={"_id","is_pending"};
  String selection="_display_name=? AND relative_path=? AND owner_package_name=?";String[] args={filename,FOLDER+"/",c.getPackageName()};
  Bundle query=new Bundle();query.putString(ContentResolver.QUERY_ARG_SQL_SELECTION,selection);query.putStringArray(ContentResolver.QUERY_ARG_SQL_SELECTION_ARGS,args);
  if(Build.VERSION.SDK_INT>=30)query.putInt(MediaStore.QUERY_ARG_MATCH_PENDING,MediaStore.MATCH_INCLUDE);
  try(Cursor q=Build.VERSION.SDK_INT>=30?c.getContentResolver().query(collection,projection,query,null):c.getContentResolver().query(MediaStore.setIncludePending(collection),projection,selection,args,null)){
   if(q==null)throw new IOException("Галерея недоступна");
   while(q.moveToNext()){Uri u=ContentUris.withAppendedId(collection,q.getLong(0));if(q.getInt(1)==0)result=u;else if(cleanupPending)c.getContentResolver().delete(u,null,null);}
  }catch(RuntimeException e){throw new IOException("Проверка галереи: "+e.getMessage(),e);}return result;
 }
 static void recover(Context c,BatchBook b)throws IOException{
  boolean dirty=false;
  for(BatchBook.Entry e:b.entries){
   if(e.state==BatchBook.State.RUNNING||e.state==BatchBook.State.QUEUED||e.state==BatchBook.State.INTERRUPTED||e.state==BatchBook.State.FAILED||e.state==BatchBook.State.CANCELLED){
    Uri u=existing(c,b.filename(e),true);if(u!=null){e.state=BatchBook.State.DONE;e.progress=100;e.uri=u.toString();e.error="";dirty=true;}
    else if(e.state==BatchBook.State.RUNNING||e.state==BatchBook.State.QUEUED){e.state=BatchBook.State.INTERRUPTED;e.progress=0;e.error="Экспорт прерван; запустите повторно";dirty=true;}
   }
  }if(dirty)BatchStore.save(c,b);
 }
 static void cleanTemp(Context c){File[] files=c.getCacheDir().listFiles((d,n)->n.matches("scene-(video|audio|result)-.*\\.mp4"));if(files!=null)for(File f:files)if(!f.delete())android.util.Log.w("KINETORY","Не удалось удалить временный файл "+f.getName());}
 static void checkSpace(Context c,Scene s)throws IOException{
  long bitrate=s.fps==60?14_000_000L:9_000_000L;
  long one=(bitrate+128000)*s.seconds/8+8*1024*1024L;
  long cacheNeed=one*3+48*1024*1024L;
  if(c.getCacheDir().getUsableSpace()<cacheNeed)throw new IOException("Недостаточно места для рендеринга (нужно около "+cacheNeed/(1024*1024)+" МБ)");
  if(new StatFs(Environment.getExternalStorageDirectory().getPath()).getAvailableBytes()<one+32*1024*1024L)throw new IOException("Недостаточно места в галерее");
 }
 private NotificationManager nm;private volatile boolean runningHere;
 private Notification note(String line){
  Intent open=new Intent(this,MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP|Intent.FLAG_ACTIVITY_CLEAR_TOP);
  PendingIntent content=PendingIntent.getActivity(this,10,open,PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
  PendingIntent cancel=PendingIntent.getService(this,11,new Intent(this,BatchExportService.class).setAction(CANCEL),PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
  PendingIntent stop=PendingIntent.getService(this,12,new Intent(this,BatchExportService.class).setAction(STOP),PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
  int aggregate=total==0?0:Math.min(100,(finished*100+percent)/total);
  return new Notification.Builder(this,CHANNEL).setSmallIcon(android.R.drawable.ic_media_play).setContentTitle("KINETORY · экспорт "+finished+"/"+total).setContentText(line).setProgress(100,aggregate,false).setOngoing(true).setOnlyAlertOnce(true).setContentIntent(content).addAction(0,"Отменить видео",cancel).addAction(0,"Стоп очереди",stop).build();
 }
 @Override public int onStartCommand(Intent intent,int flags,int startId){
  String action=intent==null?null:intent.getAction();
  if(STOP.equals(action)||CANCEL.equals(action)){if(active()){if(STOP.equals(action))stopAll();else cancelCurrent();}else stopSelf();return START_NOT_STICKY;}
  if(!START.equals(action)||!active()||!activeId.equals(intent.getStringExtra("batch"))){stopSelf();return START_NOT_STICKY;}
  nm=getSystemService(NotificationManager.class);nm.createNotificationChannel(new NotificationChannel(CHANNEL,"Экспорт KINETORY",NotificationManager.IMPORTANCE_LOW));
  startForeground(533,note("Подготовка очереди"));
  if(!workerStarted){workerStarted=true;runningHere=true;String id=activeId;new Thread(()->work(id),"kinetory-batch-export").start();}
  return START_NOT_STICKY;
 }
 private void work(String id){
  PowerManager.WakeLock lock=null;
  try{
   PowerManager manager=getSystemService(PowerManager.class);lock=manager.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK,"KINETORY:batch");lock.acquire(6*60*60*1000L);
   cleanTemp(this);BatchBook b=BatchStore.load(this,id);BatchBook.Entry e;
   while(!stop.get()&&(e=b.next())!=null){
    activeNumber=e.number;percent=0;AtomicBoolean cancel=new AtomicBoolean(false);token=cancel;
    e.state=BatchBook.State.RUNNING;e.progress=0;BatchStore.save(this,b);changes.incrementAndGet();nm.notify(533,note(e.name));
    long started=SystemClock.elapsedRealtime();File file=null;
    try{
     if(stop.get())cancel.set(true);
     Uri uri=existing(this,b.filename(e),true);
     if(uri==null){
      AudioFiles assets=new AudioFiles(this);ScenarioCodec.decode(ScenarioCodec.encode(e.name,e.scene),key->{File af=assets.path(key);return af.isFile()&&af.canRead()&&af.length()>0&&af.length()<=5760000&&af.length()%2==0;});
      checkSpace(this,e.scene);
      final String title=e.name;
      file=VideoExporter.render(this,e.scene,p->{percent=Math.min(99,p);nm.notify(533,note(title+" · "+percent+"%"));},cancel);
      uri=VideoExporter.publish(this,file,b.filename(e),cancel,FOLDER);
     }
     e.state=BatchBook.State.DONE;e.uri=uri.toString();e.progress=100;e.error="";
    }catch(Exception|OutOfMemoryError ex){
     e.state=cancel.get()?BatchBook.State.CANCELLED:BatchBook.State.FAILED;e.progress=percent;e.error=cancel.get()?"Отменено":ex instanceof OutOfMemoryError?"Недостаточно памяти":String.valueOf(ex.getMessage());android.util.Log.e("KINETORY","batch scene "+e.number,ex);
    }finally{if(file!=null)file.delete();token=null;}
    android.util.Log.i("KINETORY","batch scene="+e.number+" state="+e.state+" elapsed_ms="+(SystemClock.elapsedRealtime()-started));
    BatchStore.save(this,b);if(e.state==BatchBook.State.DONE&&GenerationStore.path(this,id).exists())try{GenerationStore.register(this,GenerationStore.load(this,id),b);}catch(IOException historyError){android.util.Log.w("KINETORY","Generation history not updated",historyError);}
    finished++;percent=0;activeNumber=0;changes.incrementAndGet();
   }
   if(stop.get()){b.stopPending();BatchStore.save(this,b);}
  }catch(Exception|OutOfMemoryError ex){android.util.Log.e("KINETORY","queue stopped",ex);try{BatchBook b=BatchStore.load(this,id);recover(this,b);}catch(Exception ignored){}}
  finally{runningHere=false;cleanTemp(this);if(lock!=null&&lock.isHeld())lock.release();token=null;
   // Serialize service teardown and gate release with Activity launch on the main looper.
   new Handler(Looper.getMainLooper()).post(()->{stopForeground(STOP_FOREGROUND_REMOVE);stopSelf();activeNumber=percent=0;workerStarted=false;ExportGate.release();activeId="";changes.incrementAndGet();});
  }
 }
 @Override public IBinder onBind(Intent intent){return null;}
 @Override public void onDestroy(){if(runningHere)stopAll();super.onDestroy();}
}
