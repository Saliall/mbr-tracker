package com.saliall.simulationstudio;
import android.app.Instrumentation;
import android.content.*;
import android.database.Cursor;
import android.graphics.Bitmap;
import android.media.*;
import android.net.Uri;
import android.os.Bundle;
import android.provider.MediaStore;
import android.view.View;
import android.view.MotionEvent;
import android.view.accessibility.AccessibilityNodeInfo;
import android.graphics.Rect;
import android.view.ViewGroup;
import android.widget.Button;
import java.io.*;
import java.util.concurrent.atomic.AtomicBoolean;

public final class Smoke extends Instrumentation {
    @Override public void onCreate(Bundle args){super.onCreate(args);start();}
    static void check(boolean b,String m){if(!b)throw new AssertionError(m);}
    private static Button button(View v,String name){
        if(v instanceof Button&&name.contentEquals(((Button)v).getText()))return (Button)v;
        if(v instanceof ViewGroup){ViewGroup g=(ViewGroup)v;for(int i=0;i<g.getChildCount();i++){Button b=button(g.getChildAt(i),name);if(b!=null)return b;}}
        return null;
    }
    void click(MainActivity a,String text){runOnMainSync(()->{Button b=button(a.getWindow().getDecorView(),text);check(b!=null,"Missing control "+text);b.performClick();});}
    private AccessibilityNodeInfo find(AccessibilityNodeInfo root,String value,boolean description){
        if(root==null)return null;CharSequence s=description?root.getContentDescription():root.getText();
        if(s!=null&&value.equalsIgnoreCase(s.toString()))return root;
        for(int i=0;i<root.getChildCount();i++){AccessibilityNodeInfo n=find(root.getChild(i),value,description);if(n!=null)return n;}return null;
    }
    private AccessibilityNodeInfo node(String text,boolean desc)throws Exception{
        for(int i=0;i<60;i++){Thread.sleep(100);AccessibilityNodeInfo n=find(getUiAutomation().getRootInActiveWindow(),text,desc);if(n!=null)return n;}
        throw new AssertionError("Missing dialog element "+text);
    }
    private void tap(String name)throws Exception{
        AccessibilityNodeInfo n=node(name,false);while(n!=null&&!n.isClickable())n=n.getParent();check(n!=null&&n.performAction(AccessibilityNodeInfo.ACTION_CLICK),"Tap "+name);waitForIdleSync();
    }
    private void entry(String name,String value)throws Exception{
        AccessibilityNodeInfo n=node(name,true);Bundle b=new Bundle();b.putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE,value);
        check(n.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT,b),"Edit "+name);
    }
    private void drag(Scene.Body b)throws Exception{
        AccessibilityNodeInfo n=node("Сцена 9:16",true);Rect r=new Rect();n.getBoundsInScreen(r);float scale=Math.min(r.width()/1080f,r.height()/1920f),x=r.left+(r.width()-1080*scale)/2+(float)b.x*scale,y=r.top+(r.height()-1920*scale)/2+(float)b.y*scale;
        long t=android.os.SystemClock.uptimeMillis();sendPointerSync(MotionEvent.obtain(t,t,MotionEvent.ACTION_DOWN,x,y,0));sendPointerSync(MotionEvent.obtain(t,t+100,MotionEvent.ACTION_MOVE,x+60*scale,y+40*scale,0));sendPointerSync(MotionEvent.obtain(t,t+160,MotionEvent.ACTION_UP,x+60*scale,y+40*scale,0));waitForIdleSync();
    }
    private void pinch(MainActivity app,Scene.Body b){
        runOnMainSync(()->{
            View v=app.getWindow().getDecorView().findViewWithTag("scene-canvas");
            float scale=Math.min(v.getWidth()/1080f,v.getHeight()/1920f),x=(v.getWidth()-1080*scale)/2+(float)b.x*scale,y=(v.getHeight()-1920*scale)/2+(float)b.y*scale;
            long time=android.os.SystemClock.uptimeMillis();v.dispatchTouchEvent(MotionEvent.obtain(time,time,MotionEvent.ACTION_DOWN,x,y,0));
            MotionEvent.PointerProperties p0=new MotionEvent.PointerProperties(),p1=new MotionEvent.PointerProperties();p0.id=0;p1.id=1;p0.toolType=p1.toolType=MotionEvent.TOOL_TYPE_FINGER;
            MotionEvent.PointerCoords c0=new MotionEvent.PointerCoords(),c1=new MotionEvent.PointerCoords();c0.x=x;c0.y=y;c1.x=x+60*scale;c1.y=y;c0.pressure=c1.pressure=1;c0.size=c1.size=1;
            MotionEvent.PointerProperties[] props={p0,p1};MotionEvent.PointerCoords[] coords={c0,c1};
            v.dispatchTouchEvent(MotionEvent.obtain(time,time+10,MotionEvent.ACTION_POINTER_DOWN|(1<<MotionEvent.ACTION_POINTER_INDEX_SHIFT),2,props,coords,0,0,1,1,0,0,android.view.InputDevice.SOURCE_TOUCHSCREEN,0));
            c1.x=x+90*scale;c1.y=y+90*scale;
            v.dispatchTouchEvent(MotionEvent.obtain(time,time+100,MotionEvent.ACTION_MOVE,2,props,coords,0,0,1,1,0,0,android.view.InputDevice.SOURCE_TOUCHSCREEN,0));
            v.dispatchTouchEvent(MotionEvent.obtain(time,time+120,MotionEvent.ACTION_POINTER_UP|(1<<MotionEvent.ACTION_POINTER_INDEX_SHIFT),2,props,coords,0,0,1,1,0,0,android.view.InputDevice.SOURCE_TOUCHSCREEN,0));
            v.dispatchTouchEvent(MotionEvent.obtain(time,time+160,MotionEvent.ACTION_UP,x,y,0));
        });
    }
    void screenshot(Context c,String name)throws Exception{
        Bitmap b=getUiAutomation().takeScreenshot();check(b!=null,"screenshot");
        try(OutputStream out=new FileOutputStream(new File(c.getFilesDir(),name))){b.compress(Bitmap.CompressFormat.PNG,100,out);}finally{b.recycle();}
    }
    static void verify(File f,int fps)throws Exception{verify(f,fps,2);}
    static void verify(File f,int fps,int seconds)throws Exception{
        MediaExtractor e=new MediaExtractor();boolean video=false,audio=false;
        try{
            e.setDataSource(f.toString());
            for(int i=0;i<e.getTrackCount();i++){
                MediaFormat m=e.getTrackFormat(i);String type=m.getString(MediaFormat.KEY_MIME);
                if("video/avc".equals(type)){
                    video=true;check(m.getInteger(MediaFormat.KEY_WIDTH)==1080&&m.getInteger(MediaFormat.KEY_HEIGHT)==1920,"dimensions");
                    long duration=m.getLong(MediaFormat.KEY_DURATION);check(Math.abs(duration-seconds*1_000_000L)<100000,"video duration "+duration);
                    e.selectTrack(i);int n=0;long last=-1;while(e.getSampleTime()>=0){check(e.getSampleTime()>last,"nonmonotonic frames");last=e.getSampleTime();n++;e.advance();}e.unselectTrack(i);
                    check(n==fps*seconds,"frame count "+n);
                }else if("audio/mp4a-latm".equals(type)){audio=true;check(m.getInteger(MediaFormat.KEY_SAMPLE_RATE)==48000,"audio rate");check(Math.abs(m.getLong(MediaFormat.KEY_DURATION)-seconds*1_000_000L)<120000,"audio duration");}
            }
        }finally{e.release();}
        check(video&&audio,"H264+AAC required");
    }
    @Override public void onStart(){
        Bundle result=new Bundle();Context c=getTargetContext();MainActivity a=null;
        try{
            Config cfg=new Config();cfg.count=1;cfg.radius=240;cfg.gap=0;cfg.speed=1000;cfg.gravity=0;cfg.seconds=2;cfg.fps=30;cfg.seed=7;
            check(Settings.load(c).fps==30&&Settings.load(c).seed==7,"legacy preferences survived APK update");
            Intent i=new Intent(Intent.ACTION_MAIN).setClassName(c,"com.saliall.simulationstudio.MainActivity").addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
            a=(MainActivity)startActivitySync(i);waitForIdleSync();Thread.sleep(500);
            check(a.book.projects.size()==1&&a.editor.scene.objects.size()==2&&a.editor.scene.fps==30&&a.editor.scene.seed==7,"legacy migration");
            check(a.editor.scene.objects.get(0).radius==240&&a.editor.scene.objects.get(1).radius==18,"legacy dimensions");
            screenshot(c,"studio-ui.png");click(a,"Предпросмотр");click(a,"Старт");Thread.sleep(500);click(a,"Пауза");check(a.world.tick>0,"preview stepped");
            long tick=a.world.tick;Thread.sleep(250);check(a.world.tick==tick,"pause");
            click(a,"Сначала");check(a.world.tick==0,"reset");
            click(a,"Экспорт MP4");
            Uri found=null;long until=System.currentTimeMillis()+240000;
            while(found==null&&System.currentTimeMillis()<until){
                Thread.sleep(800);
                try(Cursor q=c.getContentResolver().query(MediaStore.Video.Media.EXTERNAL_CONTENT_URI,new String[]{"_id","_display_name","is_pending"},"_display_name LIKE ? AND is_pending=0",new String[]{"SimulationStudio_%.mp4"},"_id DESC")){
                    if(q!=null&&q.moveToFirst())found=ContentUris.withAppendedId(MediaStore.Video.Media.EXTERNAL_CONTENT_URI,q.getLong(0));
                }
            }
            check(found!=null,"UI export did not publish to Gallery");File f30=new File(c.getFilesDir(),"smoke30.mp4");
            try(InputStream in=c.getContentResolver().openInputStream(found);OutputStream out=new FileOutputStream(f30)){check(in!=null,"media file");byte[] b=new byte[65536];int n;while((n=in.read(b))!=-1)out.write(b,0,n);}
            verify(f30,30);screenshot(c,"studio-export.png");
            cfg.fps=60;File temp=VideoExporter.render(c,cfg,p->{},new AtomicBoolean(false));File f60=new File(c.getFilesDir(),"smoke60.mp4");
            check(temp.renameTo(f60),"move smoke video");verify(f60,60);
            // Dismiss UI confirmation, create empty project using actual dialogs.
            tap("Закрыть");click(a,"Редактор");click(a,"Проекты");tap("+ Новый");tap("Пустая сцена");
            check(a.editor.scene.objects.isEmpty()&&a.book.projects.size()==2,"create blank project");
            String[] types={"Шарик","Кольцо","Прямоугольник","Многоугольник","Линия","Дуга"};
            for(int k=0;k<types.length;k++){
                click(a,"+ Объект");tap(types[k]);check(a.editor.selected().kind==Scene.Kind.values()[k],"add "+types[k]);
                click(a,"Параметры");entry("X, px",Integer.toString(k==0?130:220+k*110));entry("Y, px",Integer.toString(k==0?200:500+(k%2)*360));tap("Применить");
                check(a.editor.selected().x==(k==0?130:220+k*110)&&a.editor.selected().y==(k==0?200:500+(k%2)*360),"edit "+types[k]);
            }
            check(a.editor.scene.objects.size()==6,"six objects");click(a,"Правила поведения");tap("+ Правило");tap("Применить");check(a.editor.scene.rules.size()==1,"create rule through UI");click(a,"Текст");tap("+ Текст");tap("Применить");check(a.editor.scene.captions.size()==1,"create caption through UI");
            // Use the isolated ball for touch selection and drag.
            Scene.Body ball=a.editor.scene.objects.get(0);double x0=ball.x,y0=ball.y;drag(ball);
            check(a.editor.selected().id==ball.id && Math.abs(a.editor.selected().x-x0-60)<8 && Math.abs(a.editor.selected().y-y0-40)<8,"touch drag");
            click(a,"↶");check(Math.abs(a.editor.scene.find(ball.id).x-x0)<.001,"undo drag");click(a,"↷");check(a.editor.scene.find(ball.id).x>x0+45,"redo drag");
            double r0=a.editor.selected().radius,angle0=a.editor.selected().angle;pinch(a,a.editor.selected());check(a.editor.selected().radius>r0*1.5&&a.editor.selected().angle>angle0+20,"pinch scale and rotate");
            click(a,"Копия");check(a.editor.scene.objects.size()==7,"duplicate");
            long copy=a.editor.selected;click(a,"Назад");check(a.editor.scene.find(copy)!=null,"z order");click(a,"Удалить");check(a.editor.scene.objects.size()==6,"delete");
            screenshot(c,"studio-editor.png");
            ProjectBook disk=ProjectStore.load(c);check(disk.projects.size()==2&&disk.current().scene.objects.size()==6,"autosave saved all objects");
            click(a,"Проекты");tap("Управление");tap("Переименовать");entry("Название проекта","Контрольная сцена");tap("Сохранить");check(a.book.current().name.equals("Контрольная сцена"),"rename project");
            click(a,"Проекты");tap("Управление");tap("Дублировать проект");check(a.book.projects.size()==3,"duplicate project");
            click(a,"Проекты");tap("Управление");tap("Удалить проект");tap("Удалить");check(a.book.projects.size()==2,"confirmed delete");
            click(a,"Проекты");tap("Кольцо 0.1.0");check(a.editor.scene.objects.size()==2,"open migrated project");
            click(a,"Проекты");tap("Контрольная сцена");check(a.editor.scene.objects.size()==6,"open arbitrary project");
            // Template export uses all normal scene objects; a controlled bouncing ball guarantees audio.
            Scene mix=Templates.make(2);mix.seconds=2;mix.fps=30;mix.gravity=400;
            Scene.Body falling=mix.add(Scene.Kind.BALL);falling.x=540;falling.y=620;falling.radius=20;falling.vy=900;falling.style.gradient=true;falling.style.halo=18;falling.style.impact=true;falling.style.trail=1.5;falling.audio.kind=SoundStyle.Kind.NOTE;Caption title=new Caption();title.text="STUDIO {balls}";title.y=210;mix.captions.add(title);mix.backgroundStyle.gradient=true;mix.backgroundStyle.second=0xff25234a;
            Scene.Body bar=mix.add(Scene.Kind.LINE);bar.x=540;bar.y=920;bar.w=520;bar.thickness=20;
            Scene.Body arc=mix.add(Scene.Kind.ARC);arc.x=540;arc.y=1240;arc.radius=95;arc.sweep=170;arc.color=0xff67e8f9;
            File mixed=VideoExporter.render(c,mix,p->{},new AtomicBoolean(false));File fm=new File(c.getFilesDir(),"mixed30.mp4");check(mixed.renameTo(fm),"mixed file");verify(fm,30);
            // New scene mechanics, actual app UI addition and exported optically active scene.
            click(a,"+ Объект");tap("Лазер");check(a.editor.selected().kind==Scene.Kind.LASER,"laser UI");
            click(a,"+ Объект");tap("Генератор");check(a.editor.selected().kind==Scene.Kind.GENERATOR,"generator UI");
            click(a,"+ Объект");tap("Поле сил");check(a.editor.selected().kind==Scene.Kind.FIELD,"field UI");
            click(a,"+ Объект");tap("Портал");check(a.editor.selected().kind==Scene.Kind.PORTAL,"portal UI");
            click(a,"+ Объект");tap("Зона скорости");check(a.editor.selected().kind==Scene.Kind.ZONE,"zone UI");
            screenshot(c,"studio-advanced.png");
            Scene expanded=Templates.make(10);expanded.seconds=2;expanded.fps=60;expanded.gravity=400;
            Scene.Body emitter=expanded.add(Scene.Kind.GENERATOR);emitter.x=540;emitter.y=400;emitter.angle=90;emitter.mechanics.interval=.2;emitter.mechanics.limit=8;emitter.audio.kind=SoundStyle.Kind.NOTE;emitter.style.trail=1;emitter.style.impact=true;
            Scene.Body floor=expanded.add(Scene.Kind.LINE);floor.x=540;floor.y=850;floor.w=600;floor.thickness=15;
            File advanced=VideoExporter.render(c,expanded,p->{},new AtomicBoolean(false));File fa=new File(c.getFilesDir(),"expanded60.mp4");check(advanced.renameTo(fa),"advanced file");verify(fa,60);
            // Import the independently authored JSON fixture, via real clipboard and UI.
            final MainActivity activity=a;String template;
            try(InputStream in=getContext().getAssets().open("01-neon-ricochet.json");ByteArrayOutputStream out=new ByteArrayOutputStream()){byte[] bytes=new byte[4096];int n;while((n=in.read(bytes))!=-1)out.write(bytes,0,n);template=new String(out.toByteArray(),java.nio.charset.StandardCharsets.UTF_8);}
            ScenarioCodec.Template expected=ScenarioCodec.decode(template,h->false);int previousProjects=a.book.projects.size();long previousId=a.book.current().id;
            click(a,"Импорт шаблона");entry("Текст шаблона","{\"format\":\"simulation-studio\",\"version\":99,\"objects\":[]}");
            click(a,"Создать сцену");check(a.book.projects.size()==previousProjects&&a.book.current().id==previousId,"invalid import preserved library");node("Ошибка импорта",true);screenshot(c,"template-error.png");
            runOnMainSync(()->((android.content.ClipboardManager)activity.getSystemService(Context.CLIPBOARD_SERVICE)).setPrimaryClip(ClipData.newPlainText("fixture","```json\n"+template+"\n```")));
            click(a,"Вставить из буфера");screenshot(c,"template-import.png");click(a,"Создать сцену");
            check(a.previewing&&a.world!=null&&a.book.projects.size()==previousProjects+1&&a.book.current().name.equals(expected.name),"import opens preview and creates project");
            check(ScenarioCodec.encode(a.book.current().name,a.editor.scene).equals(ScenarioCodec.encode(expected.name,expected.scene)),"imported configuration");
            check(ProjectStore.load(c).current().name.equals(expected.name),"import saved automatically");
            click(a,"Старт");Thread.sleep(350);click(a,"Пауза");check(a.world.tick>0,"imported preview plays");screenshot(c,"template-preview.png");
            click(a,"Редактор");click(a,"Копировать шаблон");final String[] clipboard={null};runOnMainSync(()->{ClipData clip=((android.content.ClipboardManager)activity.getSystemService(Context.CLIPBOARD_SERVICE)).getPrimaryClip();clipboard[0]=clip.getItemAt(0).getText().toString();});
            check(clipboard[0].equals(ScenarioCodec.encode(expected.name,expected.scene)),"copy exact scene");
            click(a,"Импорт шаблона");click(a,"Вставить из буфера");click(a,"Создать сцену");check(a.previewing&&a.book.projects.size()==previousProjects+2,"reimport clipboard");
            // Export from original user entry point; distinguish from previous gallery export.
            final Uri earlier=found;Uri importedUri=null;click(a,"Экспорт MP4");long deadline=System.currentTimeMillis()+240000;
            while(importedUri==null&&System.currentTimeMillis()<deadline){Thread.sleep(800);try(Cursor q=c.getContentResolver().query(MediaStore.Video.Media.EXTERNAL_CONTENT_URI,new String[]{"_id","_display_name","is_pending"},"_display_name LIKE ? AND is_pending=0",new String[]{"SimulationStudio_%.mp4"},"_id DESC")){if(q!=null&&q.moveToFirst()){Uri candidate=ContentUris.withAppendedId(MediaStore.Video.Media.EXTERNAL_CONTENT_URI,q.getLong(0));if(!candidate.equals(earlier))importedUri=candidate;}}}
            check(importedUri!=null,"imported UI export");File importedFile=new File(c.getFilesDir(),"imported60.mp4");try(InputStream in=c.getContentResolver().openInputStream(importedUri);OutputStream out=new FileOutputStream(importedFile)){byte[] bytes=new byte[65536];int n;while((n=in.read(bytes))!=-1)out.write(bytes,0,n);}verify(importedFile,60);
            android.util.Log.i("SimulationStudio","TEMPLATE_UI_OK invalid transaction, Markdown clipboard, create and save, preview, export clipboard, reimport, gallery MP4");
            AtomicBoolean canceled=new AtomicBoolean(true);
            try{VideoExporter.render(c,cfg,p->{},canceled);throw new AssertionError("Cancellation ignored");}catch(IOException cancellationExpected){}
            tap("Закрыть");FileImportSmoke.run(this,a,c);GenerationSmoke.run(this,a,c);BatchSmoke.run(this,a,c);
            result.putString("stream","\nSIMULATION_SMOKE_OK upgrade+legacy migration, UI start/pause/reset, create/edit six objects, touch drag, undo redo, clone/delete/reorder, save/open projects, gallery export 30fps, legacy 60fps, mixed 30fps, template UI import/copy/reimport/gallery export, cancellation\n");finish(-1,result);
        }catch(Throwable ex){android.util.Log.e("SimulationSmoke","failure",ex);result.putString("stream","\nSIMULATION_SMOKE_FAILED "+android.util.Log.getStackTraceString(ex));finish(0,result);}
    }
}


