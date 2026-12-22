package com.saliall.simulationstudio;

import android.app.*;
import android.graphics.*;
import android.os.*;
import android.view.*;
import android.widget.*;
import java.io.IOException;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;

/** Native 9:16 cards. A single background worker; at most 3 simulated worlds.
 * UI thread never steps a SceneWorld or renders bitmap thumbnails. */
final class BatchPanel extends LinearLayout {
 final MainActivity owner;final Handler ui=new Handler(Looper.getMainLooper());
 final ExecutorService worker=Executors.newSingleThreadExecutor(r->new Thread(r,"kinetory-grid-preview"));
 final AtomicBoolean busy=new AtomicBoolean();final LinkedHashMap<Integer,Card> cards=new LinkedHashMap<>();
 final Map<Integer,SceneWorld> worlds=new HashMap<>(); // worker only
 final ScrollView scroll;final LinearLayout rows;final TextView title,summary,errors;final Button choose,all,none,play,halt,export,cancel,stop;
 BatchBook book;volatile boolean running,shown,closed;volatile long generation;long statusGeneration=-1,lastUiUpdate;int cycle;volatile int adaptiveMax=3;long worldGeneration=-1;
 BatchPanel(MainActivity a){
  super(a);owner=a;setOrientation(VERTICAL);setPadding(dp(2),dp(3),dp(2),dp(2));
  LinearLayout header=row();title=label("Пакеты · Batch Studio",15,MainActivity.TEXT);header.addView(title,new LayoutParams(0,-2,1));choose=button("Список",this::choose);header.addView(choose,new LayoutParams(dp(82),dp(44)));addView(header);
  errors=label("",12,0xffff8591);errors.setMaxLines(3);errors.setOnClickListener(v->{if(book!=null&&!book.errors.isEmpty())new AlertDialog.Builder(owner).setTitle("Ошибки импорта").setMessage(String.join("\n",book.errors)).setPositiveButton("OK",null).show();});addView(errors);
  LinearLayout controls=row();all=button("Все",()->selection(true));none=button("Снять",()->selection(false));play=button("▶ Сетка",()->{running=true;adaptiveMax=3;cycle=0;updateControls();});halt=button("■ Стоп",this::stopPreview);
  for(Button b:new Button[]{all,none,play,halt})weight(controls,b);addView(controls);
  scroll=new ScrollView(a);scroll.setFillViewport(false);rows=new LinearLayout(a);rows.setOrientation(VERTICAL);scroll.addView(rows);addView(scroll,new LayoutParams(-1,0,1));
  summary=label("",12,MainActivity.MUTED);summary.setPadding(dp(2),dp(3),dp(2),dp(3));addView(summary);
  LinearLayout footer=row();export=button("Экспорт выбранных",this::startExport);export.setBackgroundTintList(android.content.res.ColorStateList.valueOf(0xff136b61));weight(footer,export);addView(footer);
  LinearLayout actions=row();cancel=button("Отменить видео",()->{BatchExportService.cancelCurrent();});stop=button("Стоп очереди",()->BatchExportService.stopAll());weight(actions,cancel);weight(actions,stop);addView(actions);
 }
 int dp(float x){return Math.round(x*getResources().getDisplayMetrics().density);}
 LinearLayout row(){LinearLayout r=new LinearLayout(owner);r.setGravity(Gravity.TOP);return r;}
 void weight(LinearLayout r,View v){LayoutParams lp=new LayoutParams(0,dp(44),1);lp.setMargins(dp(2),dp(2),dp(2),dp(2));r.addView(v,lp);}
 TextView label(String t,int size,int color){TextView v=new TextView(owner);v.setText(t);v.setTextSize(size);v.setTextColor(color);return v;}
 Button button(String text,Runnable run){Button b=new Button(owner);b.setText(text);b.setAllCaps(false);b.setTextColor(MainActivity.TEXT);b.setTextSize(12);b.setPadding(dp(3),dp(2),dp(3),dp(2));b.setMinWidth(0);b.setMinimumWidth(0);b.setMinHeight(dp(38));b.setOnClickListener(v->run.run());return b;}
 void show(String id){
  shown=true;running=false;generation++;if(id==null||id.isEmpty())id=BatchStore.selected(owner);
  List<BatchStore.Ref> list=BatchStore.list(owner);
  if(id.isEmpty()&&!list.isEmpty())id=list.get(0).id;
  try{book=id.isEmpty()?null:BatchStore.load(owner,id);if(book!=null&&!ExportGate.busy()){BatchExportService.cleanTemp(owner);BatchExportService.recover(owner,book);}if(book!=null)BatchStore.select(owner,book.id);}
  catch(Exception e){book=null;message("Не удалось открыть пакет: "+e.getMessage());}
  rebuild();ui.removeCallbacks(tick);ui.post(tick);
 }
 void resume(){if(book==null){show(null);return;}shown=true;statusGeneration=-1;ui.removeCallbacks(tick);ui.post(tick);}
 void hide(){shown=false;ui.removeCallbacks(tick);stopPreview();generation++;}
 void close(){closed=true;shown=false;running=false;generation++;ui.removeCallbacks(tick);worker.shutdownNow();}
 void stopPreview(){running=false;generation++;if(!closed)worker.execute(worlds::clear);for(Card c:cards.values()){c.thumb.setImageBitmap(c.still);c.dynamic=false;}updateControls();}
 void message(String s){Toast.makeText(owner,s,Toast.LENGTH_LONG).show();}
 void choose(){
  if(BatchExportService.active()){message("Дождитесь очереди");return;}
  List<BatchStore.Ref> list=BatchStore.list(owner);if(list.isEmpty()){message("Вставьте JSON-пакет через импорт");return;}
  String[] names=new String[list.size()];for(int i=0;i<names.length;i++)names[i]=list.get(i).name;
  AlertDialog.Builder b=new AlertDialog.Builder(owner).setTitle("Сохранённые пакеты").setItems(names,(d,i)->show(list.get(i).id)).setNegativeButton("Закрыть",null);
  if(book!=null)b.setNeutralButton("Удалить пакет",(d,i)->new AlertDialog.Builder(owner).setTitle("Удалить пакет?").setMessage("Готовые MP4 останутся в галерее.").setPositiveButton("Удалить",(x,y)->{BatchStore.delete(owner,book.id);show("");}).setNegativeButton("Отмена",null).show());
  b.show();
 }
 void persist(){try{BatchStore.save(owner,book);}catch(IOException e){message("Ошибка сохранения: "+e.getMessage());show(book.id);}}
 void selection(boolean checked){if(book==null||BatchExportService.active())return;for(BatchBook.Entry e:book.entries)e.selected=checked;persist();renderStates();}
 void rebuild(){
  rows.removeAllViews();cards.clear();statusGeneration=-1;
  if(book==null){title.setText("Пакеты · Batch Studio");errors.setText("");rows.addView(label("Вставьте JSON-пакет (до 10 сцен) через «Импорт шаблона».",15,MainActivity.MUTED));updateControls();return;}
  title.setText(book.name+" · "+book.entries.size());errors.setText(book.errors.isEmpty()?"":"Ошибки: "+book.errors.size()+" · нажмите для подробностей\n"+book.errors.get(0));
  int columns=getResources().getConfiguration().screenWidthDp>=320?3:2;LinearLayout line=null;int i=0;
  for(BatchBook.Entry e:book.entries){
   if(i%columns==0){line=row();rows.addView(line,new LayoutParams(-1,-2));}
   Card c=new Card(e);cards.put(e.number,c);LayoutParams lp=new LayoutParams(0,-2,1);lp.setMargins(dp(2),dp(4),dp(2),dp(4));line.addView(c.box,lp);i++;
  }
  if(line!=null)while(i++%columns!=0)line.addView(new View(owner),new LayoutParams(0,1,1));
  if(book.entries.isEmpty())rows.addView(label("Пакет пуст",15,MainActivity.MUTED));
  renderStates();
 }
 final class Thumb extends ImageView{
  Thumb(){super(BatchPanel.this.owner);setScaleType(ScaleType.FIT_CENTER);setBackgroundColor(MainActivity.PANEL);}
  @Override protected void onMeasure(int w,int h){int width=MeasureSpec.getSize(w);setMeasuredDimension(width,Math.round(width*16f/9));}
 }
 final class Card{
  final int number,revision;final Scene scene;final LinearLayout box;final Thumb thumb;final TextView state;final CheckBox check;final ProgressBar bar;final Button menu;Bitmap still;boolean dynamic=false;
  Card(BatchBook.Entry e){
   number=e.number;revision=e.revision;scene=e.scene;box=new LinearLayout(owner);box.setOrientation(VERTICAL);box.setPadding(dp(3),dp(3),dp(3),dp(3));box.setBackgroundColor(MainActivity.PANEL);
   thumb=new Thumb();thumb.setContentDescription("Предпросмотр сцены "+number);thumb.setOnClickListener(v->open(true));box.addView(thumb,new LayoutParams(-1,-2));
   TextView name=label(e.number+". "+e.name,12,MainActivity.TEXT);name.setMaxLines(2);name.setEllipsize(android.text.TextUtils.TruncateAt.END);name.setContentDescription(e.name);box.addView(name,new LayoutParams(-1,dp(36)));
   box.addView(label(e.scene.seconds+" с · "+e.scene.fps+" FPS",11,MainActivity.MUTED));
   LinearLayout r=row();check=new CheckBox(owner);check.setButtonTintList(android.content.res.ColorStateList.valueOf(MainActivity.ACCENT));check.setContentDescription("Выбрать сцену "+number);check.setPadding(0,0,0,0);r.addView(check,new LayoutParams(0,dp(40),1));
   menu=button("⋯",()->options());menu.setContentDescription("Действия сцены "+number);r.addView(menu,new LayoutParams(dp(34),dp(40)));box.addView(r);
   state=label("",11,MainActivity.MUTED);state.setMaxLines(2);box.addView(state,new LayoutParams(-1,dp(32)));
   bar=new ProgressBar(owner,null,android.R.attr.progressBarStyleHorizontal);bar.setMax(100);box.addView(bar,new LayoutParams(-1,dp(5)));
   check.setOnClickListener(v->{if(book!=null&&!BatchExportService.active()){book.entry(number).selected=check.isChecked();persist();renderStates();}});
  }
  void open(boolean preview){if(book==null||BatchExportService.active()){message("Экспорт выполняется");return;}owner.openBatchScene(book.id,book.entry(number),preview);}
  void options(){
   if(book==null||BatchExportService.active())return;
   new AlertDialog.Builder(owner).setTitle(book.entry(number).name).setItems(new String[]{"На весь экран","Редактор","Удалить из пакета"},(d,i)->{if(i==0)open(true);else if(i==1)open(false);else new AlertDialog.Builder(owner).setTitle("Удалить сцену?").setMessage("Уже готовое видео не удаляется.").setPositiveButton("Удалить",(x,y)->{book.entries.remove(book.entry(number));persist();generation++;rebuild();}).setNegativeButton("Отмена",null).show();}).show();
  }
 }
 static String state(BatchBook.Entry e){switch(e.state){case READY:return "Проверено";case QUEUED:return "В очереди";case RUNNING:return "Рендер";case DONE:return "Готово";case FAILED:return "Ошибка";case CANCELLED:return "Отменено";default:return "Прервано";}}
 void renderStates(){
  if(book==null){updateControls();return;}
  int selected=0,done=0,failed=0;boolean active=BatchExportService.active();
  for(BatchBook.Entry e:book.entries){
   if(e.selected)selected++;if(e.state==BatchBook.State.DONE)done++;if(e.state==BatchBook.State.FAILED||e.state==BatchBook.State.INTERRUPTED||e.state==BatchBook.State.CANCELLED)failed++;
   Card c=cards.get(e.number);if(c==null)continue;int p=e.state==BatchBook.State.RUNNING&&book.id.equals(BatchExportService.activeId)&&e.number==BatchExportService.activeNumber?BatchExportService.percent:e.progress;
   c.check.setChecked(e.selected);c.check.setEnabled(!active);c.menu.setEnabled(!active);c.state.setText(state(e)+(e.state==BatchBook.State.RUNNING?" "+p+"%":""));c.state.setContentDescription(e.error.isEmpty()?state(e):e.error);c.state.setOnClickListener(v->{if(!e.error.isEmpty())new AlertDialog.Builder(owner).setTitle(e.name).setMessage(e.error).setPositiveButton("OK",null).show();});c.bar.setProgress(p);
  }
  int aggregate=BatchExportService.total==0?0:Math.min(100,(BatchExportService.finished*100+BatchExportService.percent)/BatchExportService.total);
  summary.setText("Выбрано "+selected+" · Готово "+done+" · Ошибки/прервано "+failed+(active?" · Очередь "+aggregate+"%":""));
  updateControls();
 }
 void updateControls(){
  boolean active=BatchExportService.active(),has=book!=null&&!book.entries.isEmpty();
  all.setEnabled(has&&!active);none.setEnabled(has&&!active);choose.setEnabled(!active);play.setEnabled(has&&!active&&!running);halt.setEnabled(running);
  boolean pending=false;if(book!=null)for(BatchBook.Entry e:book.entries)pending|=e.selected&&e.state!=BatchBook.State.DONE;export.setEnabled(has&&pending&&!ExportGate.busy());cancel.setEnabled(active&&BatchExportService.activeNumber>0);stop.setEnabled(active);
 }
 void startExport(){
  if(book==null||ExportGate.busy())return;stopPreview();
  try{BatchExportService.start(owner,book.id);statusGeneration=-1;renderStates();
   if(Build.VERSION.SDK_INT>=33&&owner.checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS)!=android.content.pm.PackageManager.PERMISSION_GRANTED)owner.requestPermissions(new String[]{android.Manifest.permission.POST_NOTIFICATIONS},533);
  }catch(Exception e){message(e.getMessage());show(book.id);}
 }
 final Runnable tick=new Runnable(){@Override public void run(){
  if(closed)return;
  if(shown&&book!=null){
   long v=BatchExportService.changes.get();if(v!=statusGeneration){statusGeneration=v;try{book=BatchStore.load(owner,book.id);}catch(IOException e){message(e.getMessage());} }
   if(SystemClock.elapsedRealtime()-lastUiUpdate>=300){renderStates();lastUiUpdate=SystemClock.elapsedRealtime();}if(!BatchExportService.active()&&!ExportGate.busy())submit();
  }ui.postDelayed(this,100);
 }};
 void submit(){
  if(!busy.compareAndSet(false,true))return;
  long gen=generation;ArrayList<Card> lacking=new ArrayList<>(),visible=new ArrayList<>();
  for(Card c:cards.values()){if(c.still==null)lacking.add(c);else if(running&&c.thumb.isShown()&&c.thumb.getLocalVisibleRect(new Rect()))visible.add(c);}
  if(lacking.isEmpty()&&visible.isEmpty()){busy.set(false);return;}
  // Static thumbnails first, then visible cards only. Rotate groups every ~3 seconds.
  Card first=lacking.isEmpty()?null:lacking.get(0);ArrayList<Card> active=new ArrayList<>();
  if(first==null&&running&&!visible.isEmpty()){int start=(cycle++/30*adaptiveMax)%visible.size();for(int i=0;i<Math.min(adaptiveMax,visible.size());i++)active.add(visible.get((start+i)%visible.size()));}
  for(Card c:cards.values())if(c.dynamic&&!active.contains(c)){c.dynamic=false;c.thumb.setImageBitmap(c.still);}
  worker.execute(()->{
   long started=SystemClock.elapsedRealtime();
   try{
    if(gen!=generation||closed)return;
    if(worldGeneration!=gen){worlds.clear();worldGeneration=gen;}
    if(first!=null){SceneWorld w=new SceneWorld(first.scene);long deadline=SystemClock.elapsedRealtime()+500;int max=first.scene.seconds*SceneWorld.HZ;
     int target=Math.min(max,SceneWorld.HZ);while(w.tick<max&&!w.stopped&&gen==generation&&!ExportGate.busy()){w.step(null);if(w.tick>=target&&(w.ballCount()>0||w.tick>=Math.min(max,SceneWorld.HZ*3)&&!w.bodies.isEmpty()))break;if(w.tick%16==0&&SystemClock.elapsedRealtime()>deadline)break;}
     if(gen==generation&&!closed&&!ExportGate.busy()){Bitmap b=bitmap(w);ui.post(()->{if(gen==generation&&cards.get(first.number)==first){first.still=b;first.thumb.setImageBitmap(b);}});}
    }else{
     HashSet<Integer> keep=new HashSet<>();for(Card c:active)keep.add(c.number);worlds.keySet().retainAll(keep);
     for(Card c:active){if(closed||gen!=generation||!running||ExportGate.busy())break;SceneWorld w=worlds.get(c.number);if(w==null||w.stopped||w.tick>=c.scene.seconds*SceneWorld.HZ){w=new SceneWorld(c.scene);worlds.put(c.number,w);}
      // 24 exact physics ticks at 10 fps; slow machine plays slower, never skips ticks.
      for(int i=0;i<24&&!w.stopped&&w.tick<c.scene.seconds*SceneWorld.HZ;i++)w.step(null);
      Bitmap b=bitmap(w);ui.post(()->{if(gen==generation&&running&&cards.get(c.number)==c){c.dynamic=true;c.thumb.setImageBitmap(b);}});
     }
     if(SystemClock.elapsedRealtime()-started>90&&adaptiveMax>1)adaptiveMax--;else if(SystemClock.elapsedRealtime()-started<30&&adaptiveMax<3&&cycle%30==0)adaptiveMax++;
    }
   }catch(RuntimeException|OutOfMemoryError ex){running=false;ui.post(()->{message("Предпросмотр ограничен: "+ex.getMessage());updateControls();});}
   finally{busy.set(false);}
  });
 }
 static Bitmap bitmap(SceneWorld w){Bitmap b=Bitmap.createBitmap(180,320,Bitmap.Config.ARGB_8888);Canvas c=new Canvas(b);c.scale(1f/6f,1f/6f);new SceneRenderer(true).draw(c,w);return b;}
}
