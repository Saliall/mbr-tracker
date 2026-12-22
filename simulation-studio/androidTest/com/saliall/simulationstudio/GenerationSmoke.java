package com.saliall.simulationstudio;

import android.content.Context;
import android.os.SystemClock;
import java.io.*;
import java.util.*;
import java.util.function.BooleanSupplier;

/** Actual packaged Android Generation Studio, bounded previews and native queue. */
final class GenerationSmoke {
 static void check(boolean b,String m){Smoke.check(b,m);}
 static boolean ui(Smoke s,BooleanSupplier f){boolean[] b={false};s.runOnMainSync(()->b[0]=f.getAsBoolean());return b[0];}
 static void waitFor(Smoke s,BooleanSupplier f,long timeout,String m)throws Exception{long end=SystemClock.elapsedRealtime()+timeout;while(SystemClock.elapsedRealtime()<end){if(ui(s,f))return;Thread.sleep(150);}check(ui(s,f),m);}
 static android.view.accessibility.AccessibilityNodeInfo find(android.view.accessibility.AccessibilityNodeInfo n,String text){if(n==null)return null;if(n.getText()!=null&&text.equalsIgnoreCase(n.getText().toString()))return n;for(int i=0;i<n.getChildCount();i++){android.view.accessibility.AccessibilityNodeInfo result=find(n.getChild(i),text);if(result!=null)return result;}return null;}
 static void tap(Smoke s,String text)throws Exception{long end=SystemClock.elapsedRealtime()+8000;while(SystemClock.elapsedRealtime()<end){android.view.accessibility.AccessibilityNodeInfo node=find(s.getUiAutomation().getRootInActiveWindow(),text);if(node!=null&&FileImportSmoke.clickNode(node)){s.waitForIdleSync();return;}Thread.sleep(150);}throw new AssertionError("Missing dialog "+text);}
 static void line(Context c,String m)throws IOException{try(FileOutputStream f=new FileOutputStream(new File(c.getFilesDir(),"generation-metrics.txt"),true)){f.write((m+"\n").getBytes(java.nio.charset.StandardCharsets.UTF_8));}android.util.Log.i("KINETORY",m);}
 static void run(Smoke s,MainActivity a,Context c)throws Exception{
  s.click(a,"Генерация");GenerationPanel p=a.generationPanel;
  int[] sizes={10,20,50,100};
  for(int k=0;k<sizes.length;k++){final int ix=k;final int n=sizes[k];s.runOnMainSync(()->{p.families.setSelection(0);p.counts.setSelection(ix);p.durations.setSelection(0);p.fps.setSelection(0);p.effects.setSelection(1);});
   long started=SystemClock.elapsedRealtime();s.click(a,"Генерировать");
   waitFor(s,()->p.generating||p.book!=null,5000,"started generation");
   waitFor(s,()->!p.generating&&p.book!=null&&p.entries.size()>=Math.ceil(n*.75),180000,"generated "+n);
   waitFor(s,()->p.firstFrameMs>=0&&p.grid.getChildCount()>0,20000,"dynamic preview "+n);
   final String[] metric={""};s.runOnMainSync(()->{Set<GenerationStudio.Family> fs=new HashSet<>();Set<String> exact=new HashSet<>(),structure=new HashSet<>();for(GenerationStore.Meta m:p.metas.values()){fs.add(m.recipe.family);exact.add(m.exact);structure.add(m.structure);}
    check(fs.size()>=Math.min(n,6),"mixed families "+n);check(exact.size()==p.entries.size(),"unique exact");check(p.grid.getChildCount()<p.entries.size()||p.entries.size()<=10,"virtual grid");metric[0]="ANDROID_GENERATION requested="+n+" accepted="+p.entries.size()+" rejected="+p.rejected+" duplicates="+p.duplicates+" attempted="+p.attempted+" families="+fs.size()+" structures="+structure.size()+" first_preview_ms="+p.firstFrameMs+" wall_ms="+(SystemClock.elapsedRealtime()-started)+" pss_kb="+android.os.Debug.getPss()+" heap_bytes="+(Runtime.getRuntime().totalMemory()-Runtime.getRuntime().freeMemory())+" visible_cards="+p.grid.getChildCount();});
   line(c,metric[0]);if(n==100)s.screenshot(c,"generation-grid.png");
  }
  final GenerationStore.Meta[] parent={null};final String[] firstId={null};final int[] firstNumber={0};
  s.runOnMainSync(()->{firstId[0]=p.book.id;for(GenerationStore.Meta m:p.metas.values())if(m.recipe.family==GenerationStudio.Family.FILL){parent[0]=m;break;}check(parent[0]!=null,"parent");firstNumber[0]=p.entries.get(0).number;
   // Actual virtual card selection + favorite interaction and persisted state.
   GenerationPanel.Card card=(GenerationPanel.Card)p.grid.getChildAt(0);card.selected.performClick();check(p.book.entry(card.number).selected,"native selection");card.star.performClick();check(p.metas.get(card.number).favorite,"native favorite");
   GenerationStore.addPreset(a,parent[0].recipe);check(!GenerationStore.presets(a).isEmpty(),"preset saved");
  });
  // Open the existing editor/preview with the actual generated scene, then return to the collection.
  s.runOnMainSync(()->a.openGeneratedScene(p.book.id,p.book.entry(firstNumber[0]),true));s.click(a,"К пакету");waitFor(s,()->p.book!=null&&p.book.id.equals(firstId[0]),5000,"collection return");
  // Select two actual generated scenes through the collection; same foreground encoder.
  s.runOnMainSync(()->{for(BatchBook.Entry e:p.book.entries)e.selected=false;int selected=0;for(BatchBook.Entry e:p.book.entries){GenerationStore.Meta m=p.metas.get(e.number);if(m.recipe.family==GenerationStudio.Family.DESTRUCTION&&selected<2){e.selected=true;selected++;}}check(selected==2,"two generated exports");p.persist();p.refresh(false);});
  long start=SystemClock.elapsedRealtime();s.runOnMainSync(()->p.export.performClick());long end=SystemClock.elapsedRealtime()+240000;while(BatchExportService.active()&&SystemClock.elapsedRealtime()<end)Thread.sleep(300);check(!BatchExportService.active(),"generation queue timeout");
  BatchBook saved=BatchStore.load(c,firstId[0]);int done=0;for(BatchBook.Entry e:saved.entries)if(e.state==BatchBook.State.DONE){done++;BatchSmoke.copyGallery(c,e,"generated"+done+".mp4");}
  check(done==2,"generated videos completed "+done);check(GenerationStore.history(c).stream().anyMatch(x->x.exported),"export recorded");
  line(c,"GENERATION_EXPORT_OK count=2 wall_ms="+(SystemClock.elapsedRealtime()-start));s.screenshot(c,"generation-export.png");
  // Similar with exact recipe locks; new collection stores lineage and old collection remains.
  s.runOnMainSync(()->p.options(parent[0].number));tap(s,"Копировать заголовок");check(ui(s,()->((android.content.ClipboardManager)a.getSystemService(Context.CLIPBOARD_SERVICE)).getPrimaryClip().getItemAt(0).getText().toString().equals(p.book.entry(parent[0].number).name)),"metadata title");
  s.runOnMainSync(()->p.options(parent[0].number));tap(s,"Копировать описание с хештегами");check(ui(s,()->((android.content.ClipboardManager)a.getSystemService(Context.CLIPBOARD_SERVICE)).getPrimaryClip().getItemAt(0).getText().toString().contains("#Shorts")),"metadata description");
  s.runOnMainSync(()->p.options(parent[0].number));tap(s,"Ещё похожие");tap(s,"Геометрия");tap(s,"Палитра");tap(s,"Длительность");tap(s,"Далее");tap(s,"5");
  waitFor(s,()->!p.generating&&p.book!=null&&!p.book.id.equals(firstId[0])&&p.entries.size()>=2,180000,"similar generated");
  check(ui(s,()->{for(GenerationStore.Meta m:p.metas.values())if(m.recipe.geometry!=parent[0].recipe.geometry||m.recipe.palette!=parent[0].recipe.palette||m.recipe.seconds!=parent[0].recipe.seconds||!m.parent.equals(parent[0].exact)||m.structure.equals(parent[0].structure))return false;return true;}),"similar locks/lineage");
  s.screenshot(c,"generation-similar.png");check(GenerationStore.load(c,firstId[0]).items.size()>=75,"saved original collection");
  line(c,"GENERATION_SMOKE_OK virtual grid, selection/favorites, preset, editor return, similar locks/lineage, 2 real exports");
 }
}
