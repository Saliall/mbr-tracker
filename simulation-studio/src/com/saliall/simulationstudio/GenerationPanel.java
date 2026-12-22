package com.saliall.simulationstudio;

import android.app.*;
import android.content.*;
import android.graphics.*;
import android.os.*;
import android.view.*;
import android.widget.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import java.io.IOException;

/** Virtualized collection; one serial generator worker and one bounded preview worker. */
final class GenerationPanel extends LinearLayout {
 final MainActivity owner;final Handler ui=new Handler(Looper.getMainLooper());
 final ExecutorService generator=Executors.newSingleThreadExecutor(r->new Thread(r,"kinetory-generate"));
 final ExecutorService preview=Executors.newSingleThreadExecutor(r->new Thread(r,"kinetory-gen-preview"));
 final AtomicBoolean previewBusy=new AtomicBoolean(),cancel=new AtomicBoolean();
 final GridView grid;final CardAdapter adapter;final Spinner families,counts,durations,fps,effects;final CheckBox heuristics;
 final TextView summary;final Button go,stop,collections,presets,all,none,favorites,filter,delete,export,stopExport;
 final ArrayList<BatchBook.Entry> entries=new ArrayList<>(),filtered=new ArrayList<>();
 final LinkedHashMap<Integer,GenerationStore.Meta> metas=new LinkedHashMap<>();
 final android.util.LruCache<Integer,Bitmap> stills=new android.util.LruCache<>(12);
 final HashMap<Integer,SceneWorld> worlds=new HashMap<>(); // accessed only on preview worker
 BatchBook book;GenerationStore.Collection collection;
 volatile boolean generating,shown,closed;volatile long generation;long workerGeneration=-1,lastUpdate=-1;int cycle;volatile int activeMax=3;
 boolean favoriteOnly;GenerationStudio.Family familyFilter;int requested,attempted,rejected,duplicates;long started,firstFrameMs=-1;String metrics="";
 GenerationPanel(MainActivity a){
  super(a);owner=a;setOrientation(VERTICAL);setPadding(dp(2),dp(3),dp(2),dp(2));
  LinearLayout r=row();families=spin(new String[]{"Смешанный","Побег","Разрушение","Заполнение","Противостояние","Гонки","Цепная реакция","Оптика","Циклы"});counts=spin(new String[]{"10","20","50","100"});weight(r,families,2);weight(r,counts,1);addView(r);
  r=row();durations=spin(new String[]{"12 с","14 с","15 с","20 с"});durations.setSelection(1);fps=spin(new String[]{"30 FPS","60 FPS"});effects=spin(new String[]{"Без эффектов","Эффекты","Больше эффектов"});effects.setSelection(1);weight(r,durations,1);weight(r,fps,1);weight(r,effects,2);addView(r);
  heuristics=new CheckBox(a);heuristics.setText("Фильтр бездействия");heuristics.setTextColor(MainActivity.TEXT);heuristics.setChecked(true);addView(heuristics,new LayoutParams(-1,dp(35)));
  r=row();go=button("Генерировать",()->start(null,0,"",count()));stop=button("Стоп",()->cancel.set(true));collections=button("Подборки",this::collections);presets=button("Пресеты",this::presets);for(Button b:new Button[]{go,stop,collections,presets})weight(r,b,1);addView(r);
  summary=label("Нет подборки",12,MainActivity.MUTED);summary.setMaxLines(3);addView(summary);
  grid=new GridView(a);grid.setNumColumns(getResources().getConfiguration().screenWidthDp>=360?3:2);grid.setVerticalSpacing(dp(5));grid.setHorizontalSpacing(dp(4));grid.setStretchMode(GridView.STRETCH_COLUMN_WIDTH);adapter=new CardAdapter();grid.setAdapter(adapter);addView(grid,new LayoutParams(-1,0,1));
  r=row();all=button("Все",()->select(true));none=button("Снять",()->select(false));favorites=button("★",()->{favoriteOnly=!favoriteOnly;refresh(false);});filter=button("Фильтр",this::filter);delete=button("Удалить",this::deleteUnselected);for(Button b:new Button[]{all,none,favorites,filter,delete})weight(r,b,1);addView(r);
  r=row();export=button("Экспорт выбранных",this::export);export.setBackgroundTintList(android.content.res.ColorStateList.valueOf(0xff136b61));stopExport=button("Стоп очереди",()->BatchExportService.stopAll());weight(r,export,2);weight(r,stopExport,1);addView(r);
  controls();
 }
 int dp(float v){return Math.round(v*getResources().getDisplayMetrics().density);}
 LinearLayout row(){LinearLayout r=new LinearLayout(owner);r.setGravity(Gravity.CENTER_VERTICAL);return r;}
 void weight(LinearLayout r,View v,int x){LayoutParams p=new LayoutParams(0,dp(43),x);p.setMargins(dp(1),dp(1),dp(1),dp(1));r.addView(v,p);}
 TextView label(String t,int size,int color){TextView v=new TextView(owner);v.setText(t);v.setTextSize(size);v.setTextColor(color);return v;}
 Button button(String t,Runnable action){Button b=new Button(owner);b.setText(t);b.setAllCaps(false);b.setTextSize(11);b.setTextColor(MainActivity.TEXT);b.setPadding(dp(2),0,dp(2),0);b.setMinWidth(0);b.setMinimumWidth(0);b.setMinHeight(0);b.setOnClickListener(v->action.run());return b;}
 Spinner spin(String[] names){Spinner s=new Spinner(owner);ArrayAdapter<String> a=new ArrayAdapter<>(owner,android.R.layout.simple_spinner_item,names);a.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);s.setAdapter(a);return s;}
 int count(){return new int[]{10,20,50,100}[counts.getSelectedItemPosition()];}
 int seconds(){return new int[]{12,14,15,20}[durations.getSelectedItemPosition()];}
 GenerationStudio.Family family(){int p=families.getSelectedItemPosition();return p==0?null:GenerationStudio.Family.values()[p-1];}
 boolean blocked(){return generating||BatchExportService.active();}
 void msg(String s){Toast.makeText(owner,s,Toast.LENGTH_LONG).show();}
 void show(){shown=true;if(book==null&&!generating){String id=GenerationStore.last(owner);if(!id.isEmpty())try{open(id);}catch(Exception e){msg(e.getMessage());}}
  else if(book!=null&&!generating)reload();ui.removeCallbacks(tick);ui.post(tick);controls();
 }
 void hide(){shown=false;generation++;ui.removeCallbacks(tick);}
 void close(){closed=true;shown=false;cancel.set(true);generation++;ui.removeCallbacks(tick);generator.shutdown();preview.shutdownNow();}
 void open(String id)throws IOException{
  BatchBook b=BatchStore.load(owner,id);GenerationStore.Collection m=GenerationStore.load(owner,id);
  if(!BatchExportService.active())BatchExportService.recover(owner,b);
  book=b;collection=m;entries.clear();entries.addAll(b.entries);metas.clear();metas.putAll(m.items);generation++;stills.evictAll();firstFrameMs=-1;metrics="";requested=b.entries.size();attempted=0;rejected=0;duplicates=0;favoriteOnly=false;familyFilter=null;refresh(true);
 }
 void reload(){if(book==null||generating)return;try{BatchBook b=BatchStore.load(owner,book.id);for(BatchBook.Entry e:b.entries)try{if(book.entry(e.number).revision!=e.revision)stills.remove(e.number);}catch(IllegalArgumentException ignored){}book=b;entries.clear();entries.addAll(b.entries);refresh(false);if(!BatchExportService.active()){GenerationStore.register(owner,collection,book);}}catch(IOException e){msg(e.getMessage());}}
 void refresh(boolean reset){filtered.clear();for(BatchBook.Entry e:entries){GenerationStore.Meta m=metas.get(e.number);if(m!=null&&(familyFilter==null||m.recipe.family==familyFilter)&&(!favoriteOnly||m.favorite))filtered.add(e);}
  adapter.notifyDataSetChanged();if(reset)grid.setSelection(0);controls();}
 void controls(){boolean busy=blocked(),ready=!entries.isEmpty()&&!busy&&book!=null;
  go.setEnabled(!busy);stop.setEnabled(generating);collections.setEnabled(!busy);presets.setEnabled(!busy);all.setEnabled(ready);none.setEnabled(ready);delete.setEnabled(ready);favorites.setEnabled(!entries.isEmpty());filter.setEnabled(!entries.isEmpty());stopExport.setEnabled(BatchExportService.active());int selected=0,done=0;for(BatchBook.Entry e:entries){if(e.selected&&e.state!=BatchBook.State.DONE)selected++;if(e.state==BatchBook.State.DONE)done++;}
  export.setEnabled(ready&&selected>0&&!ExportGate.busy());String run=generating?"Генерация "+entries.size()+"/"+requested+" · ":"Сцен "+entries.size()+" · ";
  summary.setText(run+"отклонено "+rejected+" · повторы "+duplicates+" · выбрано "+selected+" · готово "+done+(BatchExportService.active()?" · экспорт "+BatchExportService.finished+"/"+BatchExportService.total+" "+BatchExportService.percent+"%":"")+(metrics.isEmpty()?"":"\n"+metrics+(firstFrameMs>=0?" · кадр "+firstFrameMs+" мс":"")));
 }
 void start(GenerationStudio.Recipe parent,int locks,String parentId,int n){
  if(blocked()||ExportGate.busy())return;
  final GenerationStudio.Family mode=family();final int sec=seconds(),rate=fps.getSelectedItemPosition()==0?30:60,fx=effects.getSelectedItemPosition();final boolean optional=heuristics.isChecked();
  final BatchBook previous=book;final GenerationStore.Collection previousMeta=collection;
  generating=true;cancel.set(false);generation++;book=null;collection=null;entries.clear();metas.clear();stills.evictAll();requested=n;attempted=rejected=duplicates=0;started=SystemClock.elapsedRealtime();firstFrameMs=-1;metrics="";favoriteOnly=false;familyFilter=null;refresh(true);
  final long token=generation;generator.execute(()->{
   try{
    // Refresh exported markers before searching. All I/O and physics run here.
    if(previous!=null&&previousMeta!=null)GenerationStore.register(owner,previousMeta,previous);
    List<GenerationSearch.Seen> history=GenerationStore.history(owner);
    BatchBook out=BatchBook.local("Generation "+new java.text.SimpleDateFormat("MM-dd HH:mm:ss",Locale.ROOT).format(new Date()));GenerationStore.Collection meta=new GenerationStore.Collection(out.id);
    long[] last={0};long seed=new java.security.SecureRandom().nextLong();GenerationSearch.Stats stats=GenerationSearch.run(mode,n,sec,rate,fx,seed,parent,parentId,locks,optional,history,()->cancel.get()||closed,item->{
     BatchBook.Entry e=out.appendLocal(item.candidate.title,item.candidate.scene);GenerationStore.Meta m=new GenerationStore.Meta(e.number,item.candidate,item.result,item.parent);meta.items.put(e.number,m);
     ui.post(()->{if(closed)return;entries.add(e);metas.put(e.number,m);refresh(false);});
    },st->{long now=SystemClock.elapsedRealtime();if(now-last[0]<100)return;last[0]=now;int a=st.attempted,r=st.rejected,d=st.duplicate;ui.post(()->{if(closed)return;attempted=a;rejected=r;duplicates=d;controls();});});
    if(!out.entries.isEmpty()){BatchStore.create(owner,out);GenerationStore.save(owner,meta);GenerationStore.register(owner,meta,out);}
    final String report=String.format(Locale.ROOT,"%.2f с · физика %.2f с · %d попыток",stats.totalNanos/1e9,stats.physicsNanos/1e9,stats.attempted);
    android.util.Log.i("KINETORY","GENERATION_METRICS seed="+seed+" count="+n+" accepted="+out.entries.size()+" rejected="+stats.rejected+" duplicates="+stats.duplicate+" generation_ns="+stats.generationNanos+" physics_ns="+stats.physicsNanos+" first_ns="+stats.firstNanos+" total_ns="+stats.totalNanos+" heap_sample="+stats.peakHeap+" pss_kb="+android.os.Debug.getPss());
    ui.post(()->{if(closed)return;generating=false;attempted=stats.attempted;rejected=stats.rejected;duplicates=stats.duplicate;
     if(out.entries.isEmpty()){book=previous;collection=previousMeta;entries.clear();metas.clear();if(previous!=null){entries.addAll(previous.entries);metas.putAll(previousMeta.items);}metrics="Нет новых подходящих вариантов";}
     else{book=out;collection=meta;metrics=report+(stats.cancelled?" · остановлено":"");}
     refresh(false);
    });
   }catch(Exception|OutOfMemoryError ex){ui.post(()->{if(closed)return;generating=false;book=previous;collection=previousMeta;entries.clear();metas.clear();if(previous!=null){entries.addAll(previous.entries);metas.putAll(previousMeta.items);}refresh(false);msg("Генерация: "+ex.getMessage());});}
  });
 }
 void persist(){if(book==null||collection==null)return;try{BatchStore.save(owner,book);GenerationStore.save(owner,collection);}catch(IOException e){msg(e.getMessage());}}
 void select(boolean yes){if(blocked())return;for(BatchBook.Entry e:filtered)if(e.state!=BatchBook.State.DONE)e.selected=yes;persist();refresh(false);}
 void filter(){String[] names={"Все семейства","Побег","Разрушение","Заполнение","Противостояние","Гонки","Цепная реакция","Оптика","Циклы"};new AlertDialog.Builder(owner).setTitle("Семейство").setItems(names,(d,i)->{familyFilter=i==0?null:GenerationStudio.Family.values()[i-1];refresh(true);}).show();}
 void deleteUnselected(){if(blocked()||book==null)return;new AlertDialog.Builder(owner).setTitle("Очистить подборку").setItems(new String[]{"Удалить невыбранные","Оставить только избранное"},(d,i)->new AlertDialog.Builder(owner).setTitle("Удалить сцены?").setMessage("Готовые видео останутся в галерее.").setPositiveButton("Удалить",(x,y)->{
  book.entries.removeIf(e->{GenerationStore.Meta m=metas.get(e.number);return e.state!=BatchBook.State.DONE&&(m==null||!m.favorite)&&(i==1||!e.selected);});Set<Integer> keep=new HashSet<>();for(BatchBook.Entry e:book.entries)keep.add(e.number);collection.items.keySet().retainAll(keep);metas.keySet().retainAll(keep);entries.clear();entries.addAll(book.entries);generation++;stills.evictAll();persist();refresh(true);
 }).setNegativeButton("Отмена",null).show()).setNegativeButton("Отмена",null).show();}
 void collections(){List<BatchStore.Ref> list=GenerationStore.list(owner);if(list.isEmpty()){msg("Нет сохранённых подборок");return;}String[] names=list.stream().map(r->r.name).toArray(String[]::new);
  AlertDialog.Builder b=new AlertDialog.Builder(owner).setTitle("Подборки").setItems(names,(d,i)->{try{open(list.get(i).id);}catch(IOException e){msg(e.getMessage());}}).setNegativeButton("Закрыть",null);
  if(book!=null)b.setNeutralButton("Удалить текущую",(d,w)->new AlertDialog.Builder(owner).setTitle("Удалить подборку?").setPositiveButton("Удалить",(x,y)->{try{GenerationStore.register(owner,collection,book);BatchStore.delete(owner,book.id);new android.util.AtomicFile(GenerationStore.path(owner,book.id)).delete();book=null;collection=null;entries.clear();metas.clear();generation++;stills.evictAll();refresh(true);}catch(IOException e){msg(e.getMessage());}}).setNegativeButton("Отмена",null).show());b.show();
 }
 void presets(){List<String> items=GenerationStore.presets(owner);if(items.isEmpty()){msg("Сохраните рецепт из меню сцены");return;}String[] names=items.stream().map(k->{GenerationStudio.Recipe r=GenerationStudio.Recipe.parse(k);return r.family+" · "+r.geometry+" · "+r.count+" · "+r.seconds+" с";}).toArray(String[]::new);
  new AlertDialog.Builder(owner).setTitle("Пресеты").setItems(names,(d,i)->new AlertDialog.Builder(owner).setTitle(names[i]).setItems(new String[]{"Ещё похожие","Удалить пресет"},(a,n)->{if(n==0)similar(GenerationStudio.Recipe.parse(items.get(i)),"preset");else GenerationStore.removePreset(owner,i);}).show()).setNegativeButton("Закрыть",null).show();}
 void similar(GenerationStudio.Recipe r,String parentId){boolean[] locks=new boolean[7];new AlertDialog.Builder(owner).setTitle("Зафиксировать параметры").setMultiChoiceItems(GenerationStudio.LOCK_NAMES,locks,(d,i,on)->locks[i]=on).setPositiveButton("Далее",(d,x)->{
  int bits=0;for(int i=0;i<locks.length;i++)if(locks[i])bits|=1<<i;final int mask=bits;
  new AlertDialog.Builder(owner).setTitle("Ещё похожие").setItems(new String[]{"5","10","20"},(a,i)->start(r,mask,parentId,new int[]{5,10,20}[i])).setNegativeButton("Отмена",null).show();
 }).setNegativeButton("Отмена",null).show();}
 void copy(String label,String s){((android.content.ClipboardManager)owner.getSystemService(Context.CLIPBOARD_SERVICE)).setPrimaryClip(ClipData.newPlainText(label,s));msg("Скопировано");}
 void options(int number){if(generating||book==null)return;BatchBook.Entry e=book.entry(number);GenerationStore.Meta m=metas.get(number);
  String[] menu={"На весь экран","Редактор","Ещё похожие",m.favorite?"Убрать из избранного":"В избранное","Сохранить пресет","Копировать заголовок","Копировать описание с хештегами","Удалить сцену"};
  new AlertDialog.Builder(owner).setTitle(e.name+(e.revision>1?" (изменён)":"")).setItems(menu,(d,i)->{if(i==5){copy("YouTube title",e.name);return;}if(i==6){copy("YouTube description",m.description);return;}if(blocked())return;
   if(i==0||i==1)owner.openGeneratedScene(book.id,e,i==0);else if(i==2)similar(m.recipe,m.exact);else if(i==3){m.favorite=!m.favorite;persist();refresh(false);}else if(i==4){GenerationStore.addPreset(owner,m.recipe);msg("Пресет сохранён");}else if(i==7)new AlertDialog.Builder(owner).setTitle("Удалить сцену?").setPositiveButton("Удалить",(a,w)->{book.entries.remove(e);collection.items.remove(number);entries.remove(e);metas.remove(number);stills.remove(number);persist();refresh(false);}).setNegativeButton("Отмена",null).show();
  }).show();}
 void export(){if(blocked()||book==null||ExportGate.busy())return;persist();try{BatchExportService.start(owner,book.id);lastUpdate=-1;controls();if(Build.VERSION.SDK_INT>=33&&owner.checkSelfPermission(android.Manifest.permission.POST_NOTIFICATIONS)!=android.content.pm.PackageManager.PERMISSION_GRANTED)owner.requestPermissions(new String[]{android.Manifest.permission.POST_NOTIFICATIONS},533);}catch(Exception e){msg(e.getMessage());}}
 final class Thumb extends ImageView{Thumb(){super(GenerationPanel.this.owner);setScaleType(ScaleType.FIT_CENTER);setBackgroundColor(MainActivity.BG);}@Override protected void onMeasure(int w,int h){int x=MeasureSpec.getSize(w);setMeasuredDimension(x,Math.round(x*16f/9));}}
 final class Card extends LinearLayout{
  int number=-1;long bind;final Thumb thumb;final TextView name,info;final CheckBox selected;final Button menu,star;
  Card(){super(GenerationPanel.this.owner);setOrientation(VERTICAL);setPadding(dp(2),dp(2),dp(2),dp(2));setBackgroundColor(MainActivity.PANEL);thumb=new Thumb();addView(thumb,new LayoutParams(-1,-2));name=label("",11,MainActivity.TEXT);name.setMaxLines(2);addView(name,new LayoutParams(-1,dp(34)));info=label("",10,MainActivity.MUTED);info.setMaxLines(2);addView(info,new LayoutParams(-1,dp(28)));LinearLayout r=row();selected=new CheckBox(owner);selected.setPadding(0,0,0,0);r.addView(selected,new LayoutParams(0,dp(34),1));star=button("☆",()->{if(blocked()||book==null)return;GenerationStore.Meta m=metas.get(number);if(m!=null){m.favorite=!m.favorite;persist();refresh(false);}});r.addView(star,new LayoutParams(dp(28),dp(34)));menu=button("⋯",()->options(number));r.addView(menu,new LayoutParams(dp(28),dp(34)));addView(r);thumb.setOnClickListener(v->{if(!blocked()&&book!=null)owner.openGeneratedScene(book.id,book.entry(number),true);});selected.setOnClickListener(v->{if(!blocked()&&book!=null){book.entry(number).selected=selected.isChecked();persist();controls();}});
  }
  void bind(BatchBook.Entry e){number=e.number;bind++;GenerationStore.Meta m=metas.get(number);name.setText(e.name);info.setText((m==null?"":m.recipe.family.name())+" · "+e.scene.seconds+"с"+(e.state==BatchBook.State.DONE?" · ✓":e.state==BatchBook.State.RUNNING?" · "+BatchExportService.percent+"%":""));selected.setChecked(e.selected);selected.setEnabled(!blocked()&&e.state!=BatchBook.State.DONE);star.setText(m!=null&&m.favorite?"★":"☆");star.setEnabled(!blocked());menu.setEnabled(!generating);thumb.setContentDescription("Предпросмотр "+e.name);thumb.setImageBitmap(stills.get(number));}
 }
 final class CardAdapter extends BaseAdapter{
  public int getCount(){return filtered.size();}public Object getItem(int position){return filtered.get(position);}public long getItemId(int position){return filtered.get(position).number;}
  public View getView(int pos,View view,android.view.ViewGroup root){Card c=view instanceof Card?(Card)view:new Card();c.bind(filtered.get(pos));return c;}
 }
 static final class Request{final int number;final Scene scene;final Card card;final long bind;Request(int n,Scene s,Card c){number=n;scene=s;card=c;bind=c.bind;}}
 final Runnable tick=new Runnable(){public void run(){if(closed||!shown)return;
  long change=BatchExportService.changes.get();if(!generating&&book!=null&&change!=lastUpdate){lastUpdate=change;reload();}
  if(!ExportGate.busy())submit();controls();ui.postDelayed(this,110);
 }};
 void submit(){
  if(!previewBusy.compareAndSet(false,true))return;ArrayList<Request> visible=new ArrayList<>();
  for(int i=0;i<grid.getChildCount();i++){View v=grid.getChildAt(i);if(!(v instanceof Card))continue;Card c=(Card)v;if(c.number<1)continue;for(BatchBook.Entry e:filtered)if(e.number==c.number){visible.add(new Request(c.number,e.scene,c));break;}}
  if(visible.isEmpty()){previewBusy.set(false);return;}int start=(cycle++/25*Math.max(1,activeMax))%visible.size();ArrayList<Request> active=new ArrayList<>();for(int i=0;i<Math.min(activeMax,visible.size());i++)active.add(visible.get((start+i)%visible.size()));
  long gen=generation;preview.execute(()->{long startMs=SystemClock.elapsedRealtime();try{
   if(closed||gen!=generation||!shown)return;if(workerGeneration!=gen){workerGeneration=gen;worlds.clear();}
   Set<Integer> keep=new HashSet<>();for(Request r:active)keep.add(r.number);worlds.keySet().retainAll(keep);
   for(Request r:active){if(closed||gen!=generation||!shown||ExportGate.busy())break;
    SceneWorld w=worlds.get(r.number);boolean fresh=w==null||w.stopped||w.tick>=r.scene.seconds*SceneWorld.HZ;if(fresh){w=new SceneWorld(r.scene);worlds.put(r.number,w);}
    for(int k=0;k<(fresh?Math.min(96,r.scene.seconds*SceneWorld.HZ):24)&&!w.stopped&&w.tick<r.scene.seconds*SceneWorld.HZ;k++)w.step(null);
    Bitmap bitmap=BatchPanel.bitmap(w);ui.post(()->{if(closed||gen!=generation||!shown)return;stills.put(r.number,bitmap);if(r.card.number==r.number&&r.card.bind==r.bind)r.card.thumb.setImageBitmap(bitmap);if(firstFrameMs<0&&started>0){firstFrameMs=SystemClock.elapsedRealtime()-started;android.util.Log.i("KINETORY","GENERATION_FIRST_PREVIEW_MS "+firstFrameMs);}});
   }
   long elapsed=SystemClock.elapsedRealtime()-startMs;if(elapsed>100&&activeMax>1)activeMax--;else if(elapsed<35&&activeMax<3&&cycle%30==0)activeMax++;
  }catch(RuntimeException|OutOfMemoryError ex){worlds.clear();activeMax=1;}finally{previewBusy.set(false);}});
 }
}
