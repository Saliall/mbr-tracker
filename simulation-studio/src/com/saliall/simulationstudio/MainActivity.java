package com.saliall.simulationstudio;

import android.app.*;
import android.content.*;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.media.*;
import android.net.Uri;
import android.os.*;
import android.text.InputType;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.util.*;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.DoubleConsumer;
import java.util.function.IntConsumer;
import java.util.function.Consumer;

public final class MainActivity extends Activity {
 static final int BG=0xff101319,PANEL=0xff192131,TEXT=0xffe6edf7,MUTED=0xff9fadd0,ACCENT=0xff52f5ca;
 ProjectBook book;SceneEditor editor;SceneWorld world;boolean previewing=false,running=false,exporting=false;
 private LinearLayout root,studioPane,importPane,editTools,previewTools,draftControls;private Button studioTab,importTab,batchTab,generationTab,copyTemplate;BatchPanel batchPanel;GenerationPanel generationPanel;private boolean generationDraft;private String batchDraftId,batchDraftName;private int batchDraftNumber;private boolean draftDirty;private EditText templateInput;private TextView templateError;private Button fileImportButton;private int fileImportGeneration;private TextView projectTitle,status,selection;private Button play,mode,export,cancel,undo,redo;private Preview canvas;
 private ProgressBar progress;private long previousFrame;private double remainder;
 private AtomicBoolean cancellation;private PreviewAudio previewAudio;private Consumer<String> importedAudio;private final ArrayList<View> buttons=new ArrayList<>();private boolean libraryReadable=true;
 @Override public void onCreate(Bundle bundle){
  super.onCreate(bundle);getWindow().setStatusBarColor(BG);getWindow().setNavigationBarColor(BG);
  try{book=ProjectStore.load(this);}catch(IOException e){libraryReadable=false;book=new ProjectBook(Scene.legacy(Settings.load(this)));new AlertDialog.Builder(this).setTitle("Библиотека сохранена без изменений").setMessage("Не удалось прочитать проекты. Используется временная сцена, автосохранение отключено. "+e.getMessage()).setPositiveButton("OK",null).show();}
  editor=new SceneEditor(book.current().scene);build();refresh();handleTemplateIntent(getIntent());
 }
 private int dp(float v){return Math.round(v*getResources().getDisplayMetrics().density);}
 private TextView label(String t,int sp,int color){TextView v=new TextView(this);v.setText(t);v.setTextSize(sp);v.setTextColor(color);return v;}
 private GradientDrawable shape(int color,int radius){GradientDrawable d=new GradientDrawable();d.setColor(color);d.setCornerRadius(dp(radius));return d;}
 private Button btn(String t,Runnable action){Button b=new Button(this);b.setText(t);b.setTextColor(TEXT);b.setTextSize(13);b.setAllCaps(false);b.setPadding(dp(4),dp(2),dp(4),dp(2));b.setMinWidth(0);b.setMinimumWidth(0);b.setSingleLine(false);b.setMaxLines(2);b.setAutoSizeTextTypeUniformWithConfiguration(11,13,1,android.util.TypedValue.COMPLEX_UNIT_SP);b.setMinHeight(dp(44));b.setMinimumHeight(dp(44));b.setBackground(shape(PANEL,9));b.setOnClickListener(v->action.run());return b;}
 private void weight(LinearLayout row,View v){LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(0,dp(48),1);lp.setMargins(dp(2),dp(2),dp(2),dp(2));row.addView(v,lp);}
 private LinearLayout row(){LinearLayout r=new LinearLayout(this);r.setGravity(Gravity.CENTER_VERTICAL);return r;}
 private void build(){
  root=new LinearLayout(this);root.setOrientation(LinearLayout.VERTICAL);root.setPadding(dp(9),dp(6),dp(9),dp(6));root.setBackgroundColor(BG);
  LinearLayout header=row();TextView title=label("KINETORY",19,TEXT);title.setTypeface(null,Typeface.BOLD);LinearLayout brand=new LinearLayout(this);brand.setOrientation(LinearLayout.VERTICAL);brand.addView(title);brand.addView(label("Physics in motion · 0.6.0",10,MUTED));header.addView(brand,new LinearLayout.LayoutParams(0,-2,1));
  Button library=btn("Проекты",this::projects);header.addView(library,new LinearLayout.LayoutParams(dp(96),dp(44)));buttons.add(library);root.addView(header);
  LinearLayout nav=row();studioTab=btn("Студия",()->showImport(false));importTab=btn("Импорт шаблона",()->showImport(true));batchTab=btn("Пакеты",()->showBatch(null));generationTab=btn("Генерация",this::showGeneration);copyTemplate=btn("Копировать шаблон",this::copyTemplate);
  weight(nav,studioTab);weight(nav,importTab);weight(nav,batchTab);weight(nav,generationTab);buttons.addAll(Arrays.asList(studioTab,importTab,batchTab,generationTab,copyTemplate));root.addView(nav);
  LinearLayout shell=root;studioPane=new LinearLayout(this);studioPane.setOrientation(LinearLayout.VERTICAL);shell.addView(studioPane,new LinearLayout.LayoutParams(-1,0,1));root=studioPane;
  projectTitle=label("",12,MUTED);LinearLayout projectRow=row();projectRow.addView(projectTitle,new LinearLayout.LayoutParams(0,-2,1));projectRow.addView(copyTemplate,new LinearLayout.LayoutParams(dp(118),dp(40)));root.addView(projectRow);
  canvas=new Preview();canvas.setContentDescription("Сцена 9:16");canvas.setTag("scene-canvas");canvas.setBackground(shape(PANEL,8));root.addView(canvas,new LinearLayout.LayoutParams(-1,0,1));
  status=label("",12,MUTED);status.setPadding(0,dp(4),0,dp(4));root.addView(status);
  LinearLayout main=row();mode=btn("Предпросмотр",this::toggleMode);Button scene=btn("Настройки сцены",this::sceneSettings);Button objs=btn("Объекты",this::objects);
  weight(main,mode);weight(main,scene);weight(main,objs);buttons.add(mode);buttons.add(scene);buttons.add(objs);root.addView(main);
  editTools=new LinearLayout(this);editTools.setOrientation(LinearLayout.VERTICAL);selection=label("",13,TEXT);selection.setPadding(dp(3),dp(3),dp(3),dp(3));editTools.addView(selection);
  LinearLayout first=row();Button add=btn("+ Объект",this::addObject);Button properties=btn("Параметры",this::properties);Button dup=btn("Копия",()->{if(editor.selected()!=null){change(()->editor.selected=editor.scene.duplicate(editor.selected).id);}});
  weight(first,add);weight(first,properties);weight(first,dup);editTools.addView(first);buttons.add(add);buttons.add(properties);buttons.add(dup);
  LinearLayout second=row();undo=btn("↶",()->{if(editor.undo())saveRefresh();});redo=btn("↷",()->{if(editor.redo())saveRefresh();});Button lower=btn("Назад",()->{if(editor.selected()!=null)change(()->editor.scene.reorder(editor.selected,-1));});Button upper=btn("Вперёд",()->{if(editor.selected()!=null)change(()->editor.scene.reorder(editor.selected,1));});Button del=btn("Удалить",()->{if(editor.selected()!=null)change(()->{editor.scene.remove(editor.selected);editor.selected=-1;});});
  weight(second,undo);weight(second,redo);weight(second,lower);weight(second,upper);weight(second,del);editTools.addView(second);LinearLayout extras=row();Button behavior=btn("Правила поведения",this::rules),visual=btn("Стиль",this::styleMenu),captions=btn("Текст",this::captionList);weight(extras,behavior);weight(extras,visual);weight(extras,captions);editTools.addView(extras);buttons.add(behavior);buttons.add(visual);buttons.add(captions);buttons.addAll(Arrays.asList(undo,redo,lower,upper,del));root.addView(editTools);
  previewTools=row();play=btn("Старт",()->{if(!running&&(world.stopped||world.tick>=world.scene.seconds*(long)SceneWorld.HZ))resetPreview();running=!running;if(previewAudio!=null){if(running)previewAudio.resume();else previewAudio.pause();}previousFrame=0;remainder=0;play.setText(running?"Пауза":"Старт");canvas.invalidate();});Button reset=btn("Сначала",this::resetPreview);weight(previewTools,play);weight(previewTools,reset);buttons.add(play);buttons.add(reset);root.addView(previewTools);
  progress=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);progress.setMax(100);progress.setVisibility(View.GONE);root.addView(progress,new LinearLayout.LayoutParams(-1,dp(9)));
  LinearLayout bottom=row();export=btn("Экспорт MP4",this::startExport);export.setBackground(shape(0xff136b61,9));cancel=btn("Отмена",()->{if(cancellation!=null)cancellation.set(true);cancel.setEnabled(false);status.setText("Отмена…");});
  weight(bottom,export);weight(bottom,cancel);cancel.setVisibility(View.GONE);root.addView(bottom);
  draftControls=row();Button saveDraft=btn("Сохранить в пакет",this::saveBatchDraft),backDraft=btn("К пакету",this::backToCollection);weight(draftControls,saveDraft);weight(draftControls,backDraft);root.addView(draftControls);draftControls.setVisibility(View.GONE);
  root=shell;buildImport();batchPanel=new BatchPanel(this);root.addView(batchPanel,new LinearLayout.LayoutParams(-1,0,1));batchPanel.setVisibility(View.GONE);generationPanel=new GenerationPanel(this);root.addView(generationPanel,new LinearLayout.LayoutParams(-1,0,1));generationPanel.setVisibility(View.GONE);setContentView(root);showImport(false);
 
 }
 private void buildImport(){
  importPane=new LinearLayout(this);importPane.setOrientation(LinearLayout.VERTICAL);importPane.setPadding(dp(4),dp(10),dp(4),dp(4));importPane.setFocusableInTouchMode(true);
  TextView title=label("Готовый шаблон",20,TEXT);title.setTypeface(null,Typeface.BOLD);importPane.addView(title);
  TextView hint=label("Вставьте текст или откройте JSON-файл: одна сцена либо пакет до 10. Существующие проекты не изменятся.",14,MUTED);hint.setPadding(0,dp(5),0,dp(8));importPane.addView(hint);
  templateInput=new EditText(this);templateInput.setHint("JSON или Markdown-блок json");templateInput.setContentDescription("Текст шаблона");templateInput.setTag("template-input");templateInput.setSingleLine(false);
  templateInput.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_FLAG_MULTI_LINE|InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);templateInput.setTypeface(Typeface.MONOSPACE);templateInput.setTextSize(13);templateInput.setTextColor(TEXT);templateInput.setHintTextColor(MUTED);templateInput.setGravity(Gravity.TOP|Gravity.START);templateInput.setPadding(dp(10),dp(10),dp(10),dp(10));templateInput.setBackground(shape(PANEL,8));templateInput.setVerticalScrollBarEnabled(true);
  importPane.addView(templateInput,new LinearLayout.LayoutParams(-1,0,1));
  templateError=label("",13,0xffff8591);templateError.setContentDescription("Ошибка импорта");templateError.setPadding(0,dp(6),0,dp(6));templateError.setVisibility(View.GONE);importPane.addView(templateError);
  LinearLayout actions=row();Button paste=btn("Вставить из буфера",this::pasteTemplate),create=btn("Создать сцену",this::createTemplate);fileImportButton=btn("Из файла",this::chooseTemplateFile);create.setBackground(shape(0xff136b61,9));weight(actions,paste);weight(actions,fileImportButton);weight(actions,create);buttons.add(paste);buttons.add(fileImportButton);buttons.add(create);importPane.addView(actions);
  root.addView(importPane,new LinearLayout.LayoutParams(-1,0,1));
 }
 private void showImport(boolean show){
  if(exporting)return;if(generationPanel!=null){generationPanel.hide();generationPanel.setVisibility(View.GONE);generationTab.setBackground(shape(PANEL,9));}if(batchPanel!=null){batchPanel.hide();batchPanel.setVisibility(View.GONE);batchTab.setBackground(shape(PANEL,9));}
  if(show){running=false;if(previewAudio!=null)previewAudio.pause();play.setText("Старт");studioPane.setVisibility(View.GONE);importPane.setVisibility(View.VISIBLE);copyTemplate.setVisibility(View.GONE);importPane.requestFocus();}
  else{hideKeyboard();importPane.setVisibility(View.GONE);studioPane.setVisibility(View.VISIBLE);copyTemplate.setVisibility(View.VISIBLE);}
  studioTab.setBackground(shape(show?PANEL:0xff136b61,9));importTab.setBackground(shape(show?0xff136b61:PANEL,9));
 }
 private void showBatch(String id){
  if(exporting)return;
  if(batchDraftId!=null&&draftDirty){new AlertDialog.Builder(this).setTitle("Сохранить изменения?").setPositiveButton("Сохранить",(d,w)->{if(saveDraftNow())openBatchPanel(id);}).setNegativeButton("Не сохранять",(d,w)->{clearDraft();editor=new SceneEditor(book.current().scene);openBatchPanel(id);}).setNeutralButton("Отмена",null).show();return;}
  openBatchPanel(id);
 }
 private void openBatchPanel(String id){
  if(generationPanel!=null){generationPanel.hide();generationPanel.setVisibility(View.GONE);generationTab.setBackground(shape(PANEL,9));}
  hideKeyboard();running=false;closePreviewAudio();play.setText("Старт");previewing=false;world=null;
  if(batchDraftId!=null){if(id==null)id=batchDraftId;clearDraft();editor=new SceneEditor(book.current().scene);}
  refresh();importPane.setVisibility(View.GONE);studioPane.setVisibility(View.GONE);batchPanel.setVisibility(View.VISIBLE);copyTemplate.setVisibility(View.GONE);
  batchTab.setBackground(shape(0xff136b61,9));studioTab.setBackground(shape(PANEL,9));importTab.setBackground(shape(PANEL,9));batchPanel.show(id);
 }
 private void backToCollection(){if(generationDraft)showGeneration();else showBatch(batchDraftId);}
 private void showGeneration(){
  if(exporting)return;
  if(batchDraftId!=null&&draftDirty){new AlertDialog.Builder(this).setTitle("Сохранить изменения?").setPositiveButton("Сохранить",(d,w)->{if(saveDraftNow())openGenerationPanel();}).setNegativeButton("Не сохранять",(d,w)->openGenerationPanel()).setNeutralButton("Отмена",null).show();return;}
  openGenerationPanel();
 }
 private void openGenerationPanel(){
  hideKeyboard();running=false;closePreviewAudio();play.setText("Старт");previewing=false;world=null;
  if(batchDraftId!=null){clearDraft();editor=new SceneEditor(book.current().scene);}
  batchPanel.hide();batchPanel.setVisibility(View.GONE);importPane.setVisibility(View.GONE);studioPane.setVisibility(View.GONE);copyTemplate.setVisibility(View.GONE);
  generationPanel.setVisibility(View.VISIBLE);generationTab.setBackground(shape(0xff136b61,9));studioTab.setBackground(shape(PANEL,9));batchTab.setBackground(shape(PANEL,9));importTab.setBackground(shape(PANEL,9));generationPanel.show();
 }
 private String sceneName(){return batchDraftId!=null?batchDraftName:book.current().name;}
 private void clearDraft(){generationDraft=false;batchDraftId=null;batchDraftName=null;batchDraftNumber=0;draftDirty=false;}
 void openBatchScene(String id,BatchBook.Entry e,boolean preview){generationDraft=false;openBatchSceneInternal(id,e,preview);}
 void openGeneratedScene(String id,BatchBook.Entry e,boolean preview){generationDraft=true;openBatchSceneInternal(id,e,preview);}
 private void openBatchSceneInternal(String id,BatchBook.Entry e,boolean preview){
  if(exporting||BatchExportService.active())return;batchDraftId=id;batchDraftName=e.name;batchDraftNumber=e.number;draftDirty=false;
  editor=new SceneEditor(e.scene.copy());closePreviewAudio();previewing=preview;running=false;world=preview?new SceneWorld(editor.scene):null;
  if(preview)resetAudio();previousFrame=0;remainder=0;play.setText("Старт");showImport(false);refresh();
 }
 private boolean saveDraftNow(){
  if(batchDraftId==null)return true;
  try{BatchBook b=BatchStore.load(this,batchDraftId);b.edit(batchDraftNumber,editor.scene);BatchStore.save(this,b);draftDirty=false;toast("Сохранено в пакет");return true;}
  catch(Exception e){toast("Ошибка сохранения: "+e.getMessage());return false;}
 }
 private void saveBatchDraft(){if(!BatchExportService.active()&&saveDraftNow())refresh();}
 private void hideKeyboard(){if(templateInput!=null){android.view.inputmethod.InputMethodManager manager=(android.view.inputmethod.InputMethodManager)getSystemService(INPUT_METHOD_SERVICE);if(manager!=null&&templateInput.getWindowToken()!=null)manager.hideSoftInputFromWindow(templateInput.getWindowToken(),0);templateInput.clearFocus();}}
 private void importError(String message){templateError.setText(message);templateError.setVisibility(View.VISIBLE);}
 private void clearImportError(){templateError.setText("");templateError.setVisibility(View.GONE);}
 private android.content.ClipboardManager clipboard(){return (android.content.ClipboardManager)getSystemService(CLIPBOARD_SERVICE);}
 private void pasteTemplate(){
  fileImportGeneration++;if(fileImportButton!=null)fileImportButton.setEnabled(true);
  try{ClipData clip=clipboard().getPrimaryClip();if(clip==null||clip.getItemCount()==0||clip.getItemAt(0).getText()==null){importError("В буфере обмена нет текста.");return;}
   CharSequence text=clip.getItemAt(0).getText();if(text.length()>BatchCodec.MAX_CHARS){importError("Шаблон превышает "+BatchCodec.MAX_CHARS+" символов.");return;}templateInput.setText(text);templateInput.setSelection(0);clearImportError();hideKeyboard();
  }catch(RuntimeException e){importError("Не удалось прочитать буфер обмена.");}
 }
 private void chooseTemplateFile(){
  if(exporting)return;
  Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT);i.addCategory(Intent.CATEGORY_OPENABLE);
  i.setType("*/*");i.putExtra(Intent.EXTRA_MIME_TYPES,new String[]{"application/json","text/json","text/plain","application/octet-stream","application/x-json"});
  i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
  try{startActivityForResult(i,42);}catch(ActivityNotFoundException e){importError("Системный выбор файла недоступен");}
 }
 private void handleTemplateIntent(Intent intent){
  if(intent==null)return;Uri uri=null;
  if(Intent.ACTION_VIEW.equals(intent.getAction()))uri=intent.getData();
  else if(Intent.ACTION_SEND.equals(intent.getAction())){Object stream=intent.getParcelableExtra(Intent.EXTRA_STREAM);if(stream instanceof Uri)uri=(Uri)stream;}
  if(uri!=null){if(exporting){toast("Сначала завершите экспорт");return;}showImport(true);importTemplateUri(uri);}
 }
 @Override protected void onNewIntent(Intent intent){super.onNewIntent(intent);setIntent(intent);handleTemplateIntent(intent);}
 private void importTemplateUri(Uri uri){
  if(exporting)return;showImport(true);clearImportError();final int generation=++fileImportGeneration;
  if(uri==null||!"content".equals(uri.getScheme())){importError("Откройте JSON через системный выбор файла");return;}
  fileImportButton.setEnabled(false);templateError.setText("Чтение файла…");templateError.setVisibility(View.VISIBLE);
  new Thread(()->{
   String text=null,error=null;
   try(InputStream in=getContentResolver().openInputStream(uri)){text=TemplateFileReader.read(in);}
   catch(IOException|RuntimeException e){error=e.getMessage()==null?"Ошибка чтения файла":e.getMessage();}
   final String received=text,problem=error;
   runOnUiThread(()->{
    if(isDestroyed()||generation!=fileImportGeneration)return;
    fileImportButton.setEnabled(true);
    if(importPane.getVisibility()!=View.VISIBLE){toast("Импорт отменён; выберите файл повторно");return;}
    if(problem!=null){importError(problem);return;}
    templateInput.setText(received);templateInput.setSelection(0);clearImportError();createTemplate();
   });
  },"kinetory-file-import").start();
 }
 private void copyTemplate(){
  if(exporting)return;try{String json=ScenarioCodec.encode(sceneName(),editor.scene);clipboard().setPrimaryClip(ClipData.newPlainText("KINETORY JSON",json));toast("Шаблон скопирован");}
  catch(RuntimeException e){new AlertDialog.Builder(this).setTitle("Не удалось скопировать шаблон").setMessage(e.getMessage()).setPositiveButton("OK",null).show();}
 }
 private void createTemplate(){
  if(exporting)return;fileImportGeneration++;if(fileImportButton!=null)fileImportButton.setEnabled(true);hideKeyboard();clearImportError();
  if(!libraryReadable){importError("Библиотека проектов недоступна. Импорт остановлен, чтобы не потерять данные.");return;}
  try{
   AudioFiles audio=new AudioFiles(this);BatchCodec.Result importResult=BatchCodec.decode(templateInput.getText().toString(),id->{File file=audio.path(id);return file.isFile()&&file.canRead()&&file.length()>0&&file.length()<=5760000&&file.length()%2==0;});
   if(importResult.batch){if(BatchExportService.active())throw new IllegalArgumentException("Дождитесь очереди");BatchBook batch=BatchBook.from(importResult);BatchStore.create(this,batch);templateInput.setText("");showBatch(batch.id);return;}
   if(batchDraftId!=null&&draftDirty){importError("Сохраните изменения сцены в пакете перед импортом.");return;}
   ScenarioCodec.Template imported=importResult.entries.get(0).template;
   // Validate world creation before modifying anything; save a candidate book, then swap.
   SceneWorld nextWorld=new SceneWorld(imported.scene);ProjectBook candidate=book.withCreated(imported.name,imported.scene);ProjectStore.save(this,candidate);
   book=candidate;clearDraft();closePreviewAudio();editor=new SceneEditor(book.current().scene);world=nextWorld;previewing=true;running=false;previousFrame=0;remainder=0;play.setText("Старт");resetAudio();templateInput.setText("");showImport(false);refresh();
  }catch(IllegalArgumentException|IOException e){importError(e.getMessage()==null?"Ошибка импорта":e.getMessage());}
  catch(RuntimeException e){importError("Не удалось создать проект: "+e.getMessage());}
 }
 @Override public void onBackPressed(){if(batchPanel!=null&&batchPanel.getVisibility()==View.VISIBLE&&!exporting){showImport(false);return;}if(importPane!=null&&importPane.getVisibility()==View.VISIBLE&&!exporting){showImport(false);return;}if(batchDraftId!=null&&!exporting){showBatch(batchDraftId);return;}super.onBackPressed();}
 private void change(Runnable r){if(exporting||previewing)return;try{editor.change(r);saveRefresh();}catch(RuntimeException e){toast(e.getMessage());refresh();}}
 private void saveRefresh(){if(batchDraftId!=null)draftDirty=true;else{book.current().scene=editor.scene;save();}refresh();}
 private void save(){if(!libraryReadable)return;try{ProjectStore.save(this,book);}catch(IOException|RuntimeException e){toast("Ошибка сохранения: "+e.getMessage());}}
 private void toast(String msg){Toast.makeText(this,msg,Toast.LENGTH_SHORT).show();}
 private void refresh(){
  projectTitle.setText(sceneName()+"  ·  0.6.0  ·  1080×1920"+(draftDirty?" · *":""));draftControls.setVisibility(batchDraftId!=null?View.VISIBLE:View.GONE);export.setVisibility(batchDraftId!=null?View.GONE:View.VISIBLE);mode.setText(previewing?"Редактор":"Предпросмотр");
  editTools.setVisibility(previewing?View.GONE:View.VISIBLE);previewTools.setVisibility(previewing?View.VISIBLE:View.GONE);Scene.Body b=editor.selected();
  selection.setText(b==null?"Коснитесь объекта или добавьте новый":b.name+"  ·  "+type(b.kind)+"  ·  "+modeName(b.mode)+"  ·  X "+Math.round(b.x)+" / Y "+Math.round(b.y));
  undo.setEnabled(!exporting&&editor.canUndo());redo.setEnabled(!exporting&&editor.canRedo());
  if(!exporting)updateStatus();canvas.invalidate();
 }
 private void updateStatus(){if(previewing&&world!=null)status.setText("Шариков: "+world.ballCount()+" · счёт: "+world.counter+" · выходов: "+world.escaped+" · "+String.format(Locale.ROOT,"%.1f с",world.tick/(double)SceneWorld.HZ)+(world.capacityReached?" · лимит размножения":""));else status.setText("Объектов: "+editor.scene.objects.size()+"  ·  редактор · перетащите / масштабируйте двумя пальцами");}
 private void switchProject(){clearDraft();showImport(false);previewing=false;running=false;editor=new SceneEditor(book.current().scene);world=null;closePreviewAudio();play.setText("Старт");save();refresh();}
 private void toggleMode(){if(exporting)return;previewing=!previewing;running=false;play.setText("Старт");if(previewing){world=new SceneWorld(editor.scene);resetAudio();previousFrame=0;remainder=0;}else{world=null;closePreviewAudio();}refresh();}
 private void resetPreview(){world=new SceneWorld(editor.scene);resetAudio();previousFrame=0;remainder=0;canvas.invalidate();updateStatus();}
 private static String type(Scene.Kind k){switch(k){case BALL:return "Шарик";case RING:return "Кольцо";case RECT:return "Прямоугольник";case POLYGON:return "Многоугольник";case LINE:return "Линия";case ARC:return "Дуга";case LASER:return "Лазер";case GENERATOR:return "Генератор";case FIELD:return "Поле сил";case PORTAL:return "Портал";case ZONE:return "Зона скорости";default:return k.name();}}
 private static String modeName(Scene.Mode m){switch(m){case STATIC:return "Статический";case DYNAMIC:return "Динамический";default:return "Кинематический";}}
 private void projects(){
  if(exporting)return;if(batchDraftId!=null&&draftDirty){toast("Сначала сохраните сцену в пакет");return;}running=false;if(previewAudio!=null)previewAudio.pause();play.setText("Старт");
  String[] names=new String[book.projects.size()];for(int i=0;i<names.length;i++){ProjectBook.Project p=book.projects.get(i);names[i]=(p.id==book.current().id?"● ":"")+p.name;}
  new AlertDialog.Builder(this).setTitle("Проекты").setItems(names,(d,i)->{book.select(book.projects.get(i).id);switchProject();})
   .setPositiveButton("+ Новый",(d,w)->newProject()).setNeutralButton("Управление",(d,w)->manageProject()).setNegativeButton("Закрыть",null).show();
 }
 private void newProject(){String[] choices=new String[Templates.NAMES.length+1];choices[0]="Пустая сцена";System.arraycopy(Templates.NAMES,0,choices,1,Templates.NAMES.length);
  new AlertDialog.Builder(this).setTitle("Создать проект").setItems(choices,(d,i)->{try{book.create(choices[i],i==0?new Scene():Templates.make(i-1));switchProject();}catch(RuntimeException e){toast(e.getMessage());}}).show();
 }
 private void manageProject(){new AlertDialog.Builder(this).setTitle(book.current().name).setItems(new String[]{"Переименовать","Дублировать проект","Удалить проект"},(d,i)->{if(i==0){EditText field=new EditText(this);field.setSingleLine(true);field.setContentDescription("Название проекта");field.setText(book.current().name);AlertDialog dialog=new AlertDialog.Builder(this).setTitle("Название проекта").setView(field).setPositiveButton("Сохранить",null).setNegativeButton("Отмена",null).create();dialog.setOnShowListener(x->dialog.getButton(-1).setOnClickListener(v->{try{book.rename(field.getText().toString());save();refresh();dialog.dismiss();}catch(RuntimeException e){field.setError(e.getMessage());}}));dialog.show();}
  else if(i==1){try{book.duplicate();switchProject();}catch(RuntimeException e){toast(e.getMessage());}}
  else new AlertDialog.Builder(this).setTitle("Удалить проект?").setMessage(book.current().name).setPositiveButton("Удалить",(x,w)->{book.remove();switchProject();}).setNegativeButton("Отмена",null).show();
 }).show();}
 private void objects(){if(exporting)return;if(previewing){toast("Перейдите в редактор");return;}String[] labels=new String[editor.scene.objects.size()];for(int i=0;i<labels.length;i++){Scene.Body b=editor.scene.objects.get(i);labels[i]=(b.id==editor.selected?"● ":"")+b.name+" · "+type(b.kind)+" · "+modeName(b.mode);}if(labels.length==0){addObject();return;}
  new AlertDialog.Builder(this).setTitle("Объекты · порядок от заднего к переднему").setItems(labels,(d,i)->{editor.selected=editor.scene.objects.get(i).id;refresh();}).setPositiveButton("+ Объект",(d,w)->addObject()).setNegativeButton("Закрыть",null).show();}
 private void addObject(){if(previewing||exporting)return;String[] names=new String[Scene.Kind.values().length];for(int i=0;i<names.length;i++)names[i]=type(Scene.Kind.values()[i]);new AlertDialog.Builder(this).setTitle("Добавить объект").setItems(names,(d,i)->change(()->{if(editor.scene.objects.size()>=1000)throw new IllegalArgumentException("Лимит 1000 объектов");Scene.Body b=editor.scene.add(Scene.Kind.values()[i]);b.name=names[i]+" "+b.id;editor.selected=b.id;if(b.kind==Scene.Kind.BALL){b.radius=20;b.vx=250;b.vy=-180;}if(b.kind==Scene.Kind.RING){b.mode=Scene.Mode.KINEMATIC;b.rotation=45;} })).show();}
 private final class Form {
  final LinearLayout box=new LinearLayout(MainActivity.this);final ScrollView scroll=new ScrollView(MainActivity.this);final ArrayList<Runnable> reads=new ArrayList<>();
  Form(){box.setOrientation(LinearLayout.VERTICAL);box.setPadding(dp(18),dp(7),dp(18),dp(8));scroll.addView(box);}
  EditText field(String name,String val,int input){TextView l=label(name,12,MUTED);box.addView(l);EditText v=new EditText(MainActivity.this);v.setText(val);v.setSingleLine(true);v.setTextColor(TEXT);v.setInputType(input);v.setSelectAllOnFocus(true);v.setContentDescription(name);box.addView(v,new LinearLayout.LayoutParams(-1,dp(48)));return v;}
  void number(String name,double val,DoubleConsumer set){EditText e=field(name,format(val),InputType.TYPE_CLASS_NUMBER|InputType.TYPE_NUMBER_FLAG_DECIMAL|InputType.TYPE_NUMBER_FLAG_SIGNED);reads.add(()->{try{double n=Double.parseDouble(e.getText().toString().trim().replace(',','.'));if(!Double.isFinite(n))throw new NumberFormatException();set.accept(n);}catch(NumberFormatException ex){e.setError("Введите число");throw new IllegalArgumentException(name);}});}
  void integer(String name,int val,IntConsumer set){EditText e=field(name,Integer.toString(val),InputType.TYPE_CLASS_NUMBER|InputType.TYPE_NUMBER_FLAG_SIGNED);reads.add(()->{try{set.accept(Integer.parseInt(e.getText().toString().trim()));}catch(NumberFormatException ex){e.setError("Введите целое число");throw new IllegalArgumentException(name);}});}
  void text(String name,String val,Consumer<String> set){EditText e=field(name,val,InputType.TYPE_CLASS_TEXT);reads.add(()->set.accept(e.getText().toString().trim()));}
  void color(String name,int val,IntConsumer set){EditText e=field(name,String.format(Locale.ROOT,"#%06X",val&0xffffff),InputType.TYPE_CLASS_TEXT);reads.add(()->{String s=e.getText().toString().trim();if(!s.matches("#?[0-9A-Fa-f]{6}")){e.setError("#RRGGBB");throw new IllegalArgumentException(name);}set.accept(Color.parseColor(s.startsWith("#")?s:"#"+s));});}
  void check(String name,boolean val,Consumer<Boolean> setter){CheckBox c=new CheckBox(MainActivity.this);c.setText(name);c.setTextColor(TEXT);c.setChecked(val);box.addView(c);reads.add(()->setter.accept(c.isChecked()));}
  void choice(String name,String[] names,int val,IntConsumer set){box.addView(label(name,12,MUTED));Spinner sp=new Spinner(MainActivity.this);ArrayAdapter<String> a=new ArrayAdapter<>(MainActivity.this,android.R.layout.simple_spinner_item,names);a.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);sp.setAdapter(a);sp.setSelection(val);sp.setContentDescription(name);box.addView(sp,new LinearLayout.LayoutParams(-1,dp(48)));reads.add(()->set.accept(sp.getSelectedItemPosition()));}
  void show(String title,Runnable apply){AlertDialog d=new AlertDialog.Builder(MainActivity.this).setTitle(title).setView(scroll).setPositiveButton("Применить",null).setNegativeButton("Отмена",null).create();d.setOnShowListener(x->d.getButton(-1).setOnClickListener(v->{try{for(Runnable read:reads)read.run();apply.run();d.dismiss();}catch(RuntimeException ex){toast("Проверьте параметры: "+ex.getMessage());}}));d.show();}
 }
 private static String format(double x){return x==Math.rint(x)?Long.toString((long)x):String.format(Locale.ROOT,"%.4f",x).replaceAll("0+$","").replaceAll("\\.$","");}
 private void properties(){
  Scene.Body selected=editor.selected();if(previewing||exporting||selected==null){toast("Сначала выберите объект");return;}Scene.Body b=selected.copy();Form f=new Form();
  f.text("Название",b.name,x->b.name=x);f.text("Группа",b.group,x->b.group=x);f.number("Прочность",b.health,x->b.health=x);f.choice("Тип движения",b.supportsDynamic()?new String[]{"Статический","Динамический","Кинематический"}:new String[]{"Статический","Кинематический"},b.supportsDynamic()?b.mode.ordinal():(b.mode==Scene.Mode.STATIC?0:1),i->b.mode=b.supportsDynamic()?Scene.Mode.values()[i]:(i==0?Scene.Mode.STATIC:Scene.Mode.KINEMATIC));
  f.number("X, px",b.x,x->b.x=x);f.number("Y, px",b.y,x->b.y=x);
  if(b.kind==Scene.Kind.RECT){f.number("Ширина, px",b.w,x->b.w=x);f.number("Высота, px",b.h,x->b.h=x);}
  else if(b.kind==Scene.Kind.LINE)f.number("Длина, px",b.w,x->b.w=x);
  else f.number("Радиус, px",b.radius,x->b.radius=x);
  if(b.kind==Scene.Kind.RING||b.kind==Scene.Kind.ARC||b.kind==Scene.Kind.LINE)f.number("Толщина, px",b.thickness,x->b.thickness=x);
  if(b.kind==Scene.Kind.POLYGON)f.integer("Стороны 3–12",b.sides,x->b.sides=x);
  if(b.kind==Scene.Kind.RING){f.number("Отверстие, °",b.gap,x->b.gap=x);f.check("Заменять вышедший шарик",b.replaceOnExit,x->b.replaceOnExit=x);f.integer("Новых шариков 0–4",b.spawn,x->b.spawn=x);f.number("Скорость новых шариков",b.spawnSpeed,x->b.spawnSpeed=x);}
  if(b.kind==Scene.Kind.ARC)f.number("Длина дуги, °",b.sweep,x->b.sweep=x);
  f.color("Цвет",b.color,x->b.color=x);f.number("Угол, °",b.angle,x->b.angle=x);f.number("Вращение, °/с",b.rotation,x->b.rotation=x);
  f.number("Скорость X, px/с",b.vx,x->b.vx=x);f.number("Скорость Y, px/с",b.vy,x->b.vy=x);f.number("Упругость 0–1",b.restitution,x->b.restitution=x);
  if(b.supportsDynamic()){f.number("Масса 0.1–100",b.mass,x->b.mass=x);f.number("Множитель гравитации",b.gravityScale,x->b.gravityScale=x);}
  mechanicsForm(f,b);f.check("Столкновения",b.collision,x->b.collision=x);f.check("Звук столкновений",b.sound,x->b.sound=x);soundForm(f,b.audio);
  f.show(type(b.kind),()->{b.validate();if(b.name.isEmpty())throw new IllegalArgumentException("Название");change(()->editor.scene.objects.set(editor.scene.objects.indexOf(editor.scene.find(b.id)),b));});
 }
 private String[] enumNames(Enum<?>[] values,String[] names){return names;}
 private void rules(){
  String[] rows=new String[editor.scene.rules.size()];for(int i=0;i<rows.length;i++){Rule r=editor.scene.rules.get(i);rows[i]=r.name+" · "+r.trigger+" → "+r.action;}
  new AlertDialog.Builder(this).setTitle("Правила поведения").setItems(rows,(d,i)->new AlertDialog.Builder(this).setTitle(rows[i]).setItems(new String[]{"Редактировать","Дублировать","Удалить"},(x,j)->{if(j==0)ruleEdit(i);else if(j==1)change(()->editor.scene.rules.add(editor.scene.rules.get(i).copy()));else change(()->editor.scene.rules.remove(i));}).show()).setPositiveButton("+ Правило",(d,w)->ruleEdit(-1)).setNegativeButton("Закрыть",null).show();
 }
 private void ruleEdit(int index){
  Rule r=index<0?new Rule():editor.scene.rules.get(index).copy();Form f=new Form();
  f.text("Название правила",r.name,x->r.name=x);
  f.choice("Событие",new String[]{"Запуск","Столкновение","Вход в область","Выход из области","Время","Количество","Таймер"},r.trigger.ordinal(),i->r.trigger=Rule.Trigger.values()[i]);
  selector(f,"Объект события",r.source,x->r.source=x,false);selector(f,"Второй объект столкновения",r.other,x->r.other=x,false);
  f.number("Область X",r.x,x->r.x=x);f.number("Область Y",r.y,x->r.y=x);f.number("Радиус области",r.radius,x->r.radius=x);f.number("Время / период, с",r.period,x->r.period=x);f.integer("Порог количества объектов",r.countThreshold<0?(int)r.a:r.countThreshold,x->r.countThreshold=x);
  String[] cond={"Всегда","Скорость ≥","Шариков ≥","Шариков ≤","Время ≥","Сила удара ≥"};
  f.choice("Условие 1",cond,r.first.ordinal(),i->r.first=Rule.Condition.values()[i]);f.number("Порог 1",r.threshold1,x->r.threshold1=x);
  f.choice("Условие 2",cond,r.second.ordinal(),i->r.second=Rule.Condition.values()[i]);f.number("Порог 2",r.threshold2,x->r.threshold2=x);f.check("ИЛИ (иначе И)",r.any,x->r.any=x);
  f.number("Вероятность 0–1",r.chance,x->r.chance=x);f.integer("Максимум повторов (0 = без ограничения)",r.repeat,x->r.repeat=x);f.number("Задержка, с",r.delay,x->r.delay=x);
  f.choice("Действие",new String[]{"Создать","Размножить","Удалить","Цвет","Размер ×","Скорость","Направление, °","Гравитация","Вращение","Урон","Звук","Счётчик","Стоп"},r.action.ordinal(),i->r.action=Rule.Action.values()[i]);
  selector(f,"Цель действия",r.target,x->r.target=x,true);f.number("Значение / количество",r.a,x->r.a=x);f.number("Начальная скорость создаваемого объекта",r.b,x->r.b=x);f.color("Новый цвет",r.color,x->r.color=x);soundForm(f,r.audio);
  String[] kinds=new String[Scene.Kind.values().length];for(int i=0;i<kinds.length;i++)kinds[i]=type(Scene.Kind.values()[i]);f.choice("Тип создаваемого объекта",kinds,r.kind.ordinal(),i->r.kind=Scene.Kind.values()[i]);
  f.show("Редактор правила",()->{r.validate();change(()->{if(index<0)editor.scene.rules.add(r);else if(index<editor.scene.rules.size())editor.scene.rules.set(index,r);});});
 }
 private void selector(Form f,String title,String current,Consumer<String> set,boolean event){
  ArrayList<String> keys=new ArrayList<>(),labels=new ArrayList<>();if(event){keys.add("event");labels.add("Объект события");keys.add("other");labels.add("Второй объект");}keys.add("*");labels.add("Все объекты");
  for(Scene.Kind k:Scene.Kind.values()){keys.add(k.name());labels.add(type(k)+" (тип)");}
  TreeSet<String> groups=new TreeSet<>();for(Scene.Body b:editor.scene.objects){keys.add("#"+b.id);labels.add(b.name+" #"+b.id);if(!b.group.isEmpty())groups.add(b.group);}for(String g:groups){keys.add("@"+g);labels.add("Группа: "+g);}
  if(!keys.contains(current)){keys.add(current);labels.add(current+" (не найдено)");}f.choice(title,labels.toArray(new String[0]),keys.indexOf(current),i->set.accept(keys.get(i)));
 }
 private void mechanicsForm(Form f,Scene.Body b){Mechanics m=b.mechanics;
  if(!b.special()){f.choice("Оптика поверхности",new String[]{"Пропускает","Отражает","Разделяет","Поглощает"},m.optic.ordinal(),i->m.optic=Mechanics.Optic.values()[i]);f.number("Угол разделения",m.splitAngle,x->m.splitAngle=x);f.check("Разрушаемый",m.destructible,x->m.destructible=x);f.number("Урон при ударе",m.damage,x->m.damage=x);}
  if(b.kind==Scene.Kind.LASER)f.integer("Максимум отражений 0–32",m.bounces,x->m.bounces=x);
  if(b.kind==Scene.Kind.GENERATOR){f.number("Интервал, с",m.interval,x->m.interval=x);f.integer("Количество за раз",m.quantity,x->m.quantity=x);f.integer("Лимит выпуска",m.limit,x->m.limit=x);f.number("Радиус частиц",m.particleRadius,x->m.particleRadius=x);f.number("Скорость выпуска",b.spawnSpeed,x->b.spawnSpeed=x);f.check("Частицы без столкновений",m.particles,x->m.particles=x);}
  if(b.kind==Scene.Kind.FIELD){f.choice("Тип поля",new String[]{"Притяжение / отталкивание","Векторное поле","Локальная гравитация"},m.field.ordinal(),i->m.field=Mechanics.Field.values()[i]);f.number("Сила (+ притяжение / − отталкивание)",m.strength,x->m.strength=x);}
  if(b.kind==Scene.Kind.ZONE)f.number("Множитель скорости при входе",m.speedFactor,x->m.speedFactor=x);
  if(b.kind==Scene.Kind.PORTAL){ArrayList<Long> ids=new ArrayList<>();ArrayList<String> names=new ArrayList<>();ids.add(0L);names.add("Не связан");for(Scene.Body q:editor.scene.objects)if(q.kind==Scene.Kind.PORTAL&&q.id!=b.id){ids.add(q.id);names.add(q.name+" #"+q.id);}f.choice("Портал назначения",names.toArray(new String[0]),Math.max(0,ids.indexOf(m.portalTarget)),i->m.portalTarget=ids.get(i));}
 }
 private void resetAudio(){closePreviewAudio();previewAudio=new PreviewAudio(editor.scene,new AudioFiles(this));if(!running)previewAudio.pause();}
 private void closePreviewAudio(){if(previewAudio!=null){previewAudio.close();previewAudio=null;}}
 private void soundForm(Form f,SoundStyle sound){
  f.choice("Тембр",new String[]{"По умолчанию","Щелчок","Дерево","Колокольчик","Ноты","Импортированный WAV","Без звука"},sound.kind.ordinal(),i->sound.kind=SoundStyle.Kind.values()[i]);
  f.number("Громкость 0–1",sound.volume,x->sound.volume=x);f.number("Высота тона ×",sound.pitch,x->sound.pitch=x);
  Button importSound=btn(sound.asset.isEmpty()?"Импорт WAV":"Заменить WAV",()->chooseAudio(id->{sound.asset=id;sound.kind=SoundStyle.Kind.CUSTOM;toast("Звук импортирован. Выберите WAV в поле Тембр.");}));f.box.addView(importSound);
 }
 private void chooseAudio(Consumer<String> callback){importedAudio=callback;Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT);i.setType("audio/*");i.addCategory(Intent.CATEGORY_OPENABLE);startActivityForResult(i,41);}
 @Override protected void onActivityResult(int request,int result,Intent data){super.onActivityResult(request,result,data);if(request==42){if(result==RESULT_OK&&data!=null&&data.getData()!=null)importTemplateUri(data.getData());return;}if(request==41&&result==RESULT_OK&&data!=null&&data.getData()!=null&&importedAudio!=null){Consumer<String> callback=importedAudio;try{callback.accept(new AudioFiles(this).importWav(data.getData()));}catch(Exception e){toast("Импорт: "+e.getMessage());}}importedAudio=null;}
 private void appearance(Form f,Appearance a){
  f.check("Градиент",a.gradient,x->a.gradient=x);f.color("Второй цвет",a.second,x->a.second=x);f.color("Контур",a.outline,x->a.outline=x);f.number("Толщина контура",a.stroke,x->a.stroke=x);f.color("Цвет свечения",a.glow,x->a.glow=x);f.number("Радиус свечения",a.halo,x->a.halo=x);f.number("Непрозрачность",a.opacity,x->a.opacity=x);f.number("След, секунды",a.trail,x->a.trail=x);f.number("Затухание следа",a.fade,x->a.fade=x);f.check("Плавная смена цвета",a.cycle,x->a.cycle=x);f.check("Эффект столкновения",a.impact,x->a.impact=x);
 }
 private void styleMenu(){new AlertDialog.Builder(this).setTitle("Визуальная и звуковая студия").setItems(new String[]{"Стиль объекта","Фон сцены","Палитра","Сохранить стиль","Применить сохранённый стиль","Импорт фонового WAV","Удалить фоновый звук"},(d,i)->{
  Scene.Body b=editor.selected();if(i==1){Appearance a=editor.scene.backgroundStyle.copy();Form f=new Form();f.check("Градиентный фон",a.gradient,x->a.gradient=x);f.color("Второй цвет фона",a.second,x->a.second=x);f.show("Фон",()->change(()->editor.scene.backgroundStyle=a));}
  else if(i==5)chooseAudio(id->change(()->editor.scene.backgroundAudio=id));else if(i==6)change(()->editor.scene.backgroundAudio="");
  else if(b==null)toast("Выберите объект");else if(i==0){Appearance a=b.style.copy();Form f=new Form();appearance(f,a);f.show("Стиль объекта",()->{a.validate();change(()->editor.scene.find(b.id).style=a);});}
  else if(i==2){String[] names={"Бирюза / апельсин","Синий / фиолетовый","Монохром","Розовый / жёлтый"};int[][] colors={{0xff2dd4bf,0xfffb923c},{0xff60a5fa,0xffa78bfa},{0xfffafafa,0xff64748b},{0xfff472b6,0xfffacc15}};new AlertDialog.Builder(this).setTitle("Палитры").setItems(names,(x,j)->change(()->{b.color=colors[j][0];b.style.second=colors[j][1];b.style.gradient=true;})).show();}
  else if(i==3){EditText name=new EditText(this);name.setSingleLine(true);new AlertDialog.Builder(this).setTitle("Название стиля").setView(name).setPositiveButton("Сохранить",(x,w)->{try{ByteArrayOutputStream buf=new ByteArrayOutputStream();DataOutputStream out=new DataOutputStream(buf);out.writeInt(b.color);b.style.write(out);getSharedPreferences("styles-v1",0).edit().putString(name.getText().toString(),android.util.Base64.encodeToString(buf.toByteArray(),0)).apply();}catch(IOException e){toast(e.getMessage());}}).setNegativeButton("Отмена",null).show();}
  else{Map<String,?> styles=getSharedPreferences("styles-v1",0).getAll();String[] names=styles.keySet().toArray(new String[0]);new AlertDialog.Builder(this).setTitle("Мои стили").setItems(names,(x,j)->{try{DataInputStream in=new DataInputStream(new ByteArrayInputStream(android.util.Base64.decode((String)styles.get(names[j]),0)));int color=in.readInt();Appearance a=Appearance.read(in);change(()->{b.color=color;b.style=a;});}catch(Exception e){toast("Стиль повреждён");}}).show();}
 }).show();}
 private void captionList(){String[] items=new String[editor.scene.captions.size()];for(int i=0;i<items.length;i++)items[i]=editor.scene.captions.get(i).text;new AlertDialog.Builder(this).setTitle("Текст и счётчики").setItems(items,(d,i)->new AlertDialog.Builder(this).setTitle(items[i]).setItems(new String[]{"Редактировать","Дублировать","Удалить"},(x,j)->{if(j==0)captionEdit(i);else if(j==1)change(()->editor.scene.captions.add(editor.scene.captions.get(i).copy()));else change(()->editor.scene.captions.remove(i));}).show()).setPositiveButton("+ Текст",(d,w)->captionEdit(-1)).setNegativeButton("Закрыть",null).show();}
 private void captionEdit(int index){Caption c=index<0?new Caption():editor.scene.captions.get(index).copy();Form f=new Form();f.box.addView(label("Переменные: {balls}, {objects}, {time}, {counter}, {gravity}",13,MUTED));f.text("Текст",c.text,x->c.text=x);f.color("Цвет",c.color,x->c.color=x);f.number("X",c.x,x->c.x=x);f.number("Y",c.y,x->c.y=x);f.number("Размер",c.size,x->c.size=x);f.choice("Выравнивание",new String[]{"Слева","По центру","Справа"},c.align,x->c.align=x);f.show("Текст",()->{c.validate();change(()->{if(index<0)editor.scene.captions.add(c);else editor.scene.captions.set(index,c);});});}
 private void sceneSettings(){
  if(exporting||previewing){toast("Настройки доступны в редакторе");return;}Scene s=editor.scene.copy();Form f=new Form();f.number("Гравитация, px/с²",s.gravity,x->s.gravity=x);f.color("Фон",s.background,x->s.background=x);f.color("Цвет счётчика",s.counterColor,x->s.counterColor=x);f.check("Счётчик шариков",s.counter,x->s.counter=x);f.check("Звук столкновений",s.sound,x->s.sound=x);soundForm(f,s.audio);f.number("Громкость фона",s.backgroundVolume,x->s.backgroundVolume=x);f.choice("Частота видео",new String[]{"30 FPS","60 FPS"},s.fps==30?0:1,x->s.fps=x==0?30:60);f.integer("Длительность 1–60 с",s.seconds,x->s.seconds=x);f.text("Seed",Long.toString(s.seed),x->s.seed=Long.parseLong(x));f.show("Настройки сцены",()->{s.validate();change(()->editor.scene=s);});
 }
 private final class Preview extends View{
  final SceneRenderer render=new SceneRenderer();float scale=1,ox,oy;Scene before;Scene.Body origin;float startX,startY,dist,angle;boolean changed,pinch,blocked;
  Preview(){super(MainActivity.this);}
  @Override protected void onDraw(Canvas c){
   super.onDraw(c);if(previewing&&running&&!exporting&&world!=null){long now=SystemClock.elapsedRealtimeNanos();if(previousFrame!=0)remainder+=Math.min(.1,(now-previousFrame)/1e9);previousFrame=now;while(remainder>=1.0/SceneWorld.HZ){world.step(e->{if(previewAudio!=null)previewAudio.event(e);});if(previewAudio!=null)previewAudio.send(world.tick);remainder-=1.0/SceneWorld.HZ;if(world.stopped||world.tick>=world.scene.seconds*(long)SceneWorld.HZ){running=false;if(previewAudio!=null)previewAudio.pause();play.setText("Старт");break;}}updateStatus();}
   scale=Math.min(getWidth()/1080f,getHeight()/1920f);ox=(getWidth()-1080*scale)/2;oy=(getHeight()-1920*scale)/2;
   c.save();c.translate(ox,oy);c.scale(scale,scale);c.clipRect(0,0,1080,1920);if(previewing&&world!=null)render.draw(c,world);else{render.draw(c,editor.scene);Scene.Body b=editor.selected();if(b!=null)render.selection(c,b,1/scale);}c.restore();if(previewing&&running&&!exporting)postInvalidateOnAnimation();
  }
  float sx(float x){return (x-ox)/Math.max(.001f,scale);}float sy(float y){return (y-oy)/Math.max(.001f,scale);}
  @Override public boolean onTouchEvent(android.view.MotionEvent e){
   if(previewing||exporting)return true;int a=e.getActionMasked();
   if(a==MotionEvent.ACTION_DOWN){getParent().requestDisallowInterceptTouchEvent(true);float x=sx(e.getX()),y=sy(e.getY());editor.selected=editor.hit(x,y,dp(13)/scale);origin=editor.selected()==null?null:editor.selected().copy();before=origin==null?null:editor.scene.copy();startX=x;startY=y;changed=false;pinch=false;blocked=false;refresh();return true;}
   if(a==MotionEvent.ACTION_POINTER_DOWN&&e.getPointerCount()==2&&origin!=null){Scene.Body b=editor.selected();if(b==null)return true;origin=b.copy();startX=sx((e.getX(0)+e.getX(1))/2);startY=sy((e.getY(0)+e.getY(1))/2);dist=Math.max(1,(float)Math.hypot(e.getX(1)-e.getX(0),e.getY(1)-e.getY(0)));angle=(float)Math.atan2(e.getY(1)-e.getY(0),e.getX(1)-e.getX(0));pinch=true;return true;}
   if(a==MotionEvent.ACTION_MOVE&&origin!=null&&!blocked){Scene.Body b=editor.selected();if(b==null)return true;float x,y;if(pinch&&e.getPointerCount()>=2){x=sx((e.getX(0)+e.getX(1))/2);y=sy((e.getY(0)+e.getY(1))/2);double q=Math.hypot(e.getX(1)-e.getX(0),e.getY(1)-e.getY(0))/dist;SceneEditor.scale(b,origin,q);double theta=Math.atan2(e.getY(1)-e.getY(0),e.getX(1)-e.getX(0));b.angle=origin.angle+Math.toDegrees(SceneWorld.wrap(theta-angle));changed=true;}else if(!pinch){x=sx(e.getX());y=sy(e.getY());if(Math.hypot(x-startX,y-startY)>dp(2)/scale)changed=true;}else return true;
    if(changed){b.x=SceneEditor.clamp(origin.x+x-startX,-10000,10000);b.y=SceneEditor.clamp(origin.y+y-startY,-10000,10000);refresh();}return true;}
   if(a==MotionEvent.ACTION_POINTER_UP){blocked=true;return true;}
   if(a==MotionEvent.ACTION_UP||a==MotionEvent.ACTION_CANCEL){getParent().requestDisallowInterceptTouchEvent(false);if(changed&&before!=null){if(a==MotionEvent.ACTION_CANCEL)editor.scene=before;else{editor.scene.validate();editor.commit(before);}saveRefresh();}before=null;origin=null;performClick();return true;}return true;
  }
  @Override public boolean performClick(){super.performClick();return true;}
 }
 private void startExport(){
  if(exporting)return;if(!ExportGate.acquire()){toast("Другой экспорт уже выполняется");return;}save();Scene snapshot=editor.scene.copy();running=false;if(previewAudio!=null)previewAudio.pause();play.setText("Старт");exporting=true;cancellation=new AtomicBoolean(false);
  for(View v:buttons)v.setEnabled(false);export.setEnabled(false);cancel.setEnabled(true);cancel.setVisibility(View.VISIBLE);progress.setVisibility(View.VISIBLE);progress.setProgress(0);getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);status.setText("Рендеринг 1080×1920…");
  AtomicBoolean token=cancellation;new Thread(()->{
   File file=null;Uri uri=null;String error=null;try{file=VideoExporter.render(getApplicationContext(),snapshot,p->runOnUiThread(()->{progress.setProgress(p);status.setText("Экспорт · "+p+"%");}),token);uri=VideoExporter.publish(getApplicationContext(),file,"SimulationStudio_"+System.currentTimeMillis()+".mp4",token);}
   catch(Exception|OutOfMemoryError e){error=token.get()?"Экспорт отменён":"Ошибка экспорта: "+e.getMessage();android.util.Log.e("SimulationStudio","export",e);}finally{if(file!=null)file.delete();ExportGate.release();}
   final Uri done=uri;final String message=error;runOnUiThread(()->{if(isDestroyed())return;exporting=false;for(View v:buttons)v.setEnabled(true);export.setEnabled(true);cancel.setVisibility(View.GONE);progress.setVisibility(View.GONE);getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);refresh();status.setText(done!=null?"Сохранено в Movies/Simulation Studio":message);if(done!=null)new AlertDialog.Builder(this).setTitle("Видео сохранено").setMessage("Movies/Simulation Studio · 1080×1920 MP4").setPositiveButton("Открыть",(d,w)->{try{startActivity(new Intent(Intent.ACTION_VIEW).setDataAndType(done,"video/mp4").addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION));}catch(Exception e){toast("Откройте видео в галерее");}}).setNegativeButton("Закрыть",null).show();});
  },"scene-export").start();
 }
 @Override protected void onPause(){super.onPause();running=false;if(previewAudio!=null)previewAudio.pause();if(play!=null)play.setText("Старт");if(batchPanel!=null)batchPanel.hide();if(generationPanel!=null)generationPanel.hide();if(book!=null&&editor!=null&&batchDraftId==null){book.current().scene=editor.scene;save();}}
 @Override protected void onResume(){super.onResume();if(batchPanel!=null&&batchPanel.getVisibility()==View.VISIBLE)batchPanel.resume();if(generationPanel!=null&&generationPanel.getVisibility()==View.VISIBLE)generationPanel.show();}
 @Override protected void onDestroy(){fileImportGeneration++;if(cancellation!=null)cancellation.set(true);if(batchPanel!=null)batchPanel.close();if(generationPanel!=null)generationPanel.close();closePreviewAudio();super.onDestroy();}
}


