import {useHandGrid} from "./feltarc/useHandGrid";
import {useEffect,useMemo,useRef,useState} from "react";
import {useLanguage} from "./i18n";
import {archivePath,StudyLayer,study,readStrategy} from "./StudyLayer";
import {matrixClasses} from "./rangeLabUI";
import {aggregate,type Strategy,type ComboModel} from "./strategyModel";
import {deal,foldFilter,folderIds,makePool,snapshotConfig,type Archive,type Config,type Question,type Session} from "./trainerModel";
import {persistSession} from "./studyPersistence";
import {Results,Table} from "./TrainingTable";

type Index={sets:{name:string;config:Config}[];history:{id:string;name:string;created:number;count:number}[];total:number};
const empty:Config={count:20,rng:false,skipFolds:false,weights:{},folds:{},hands:[]};
export function Trainer({ids,close,back,initialHand}:{initialHand?:string;ids:string[];close:()=>void;back:string}){
 const ru=useLanguage()==="ru",tr=(en:string,rus:string)=>ru?rus:en;
 const [archive,setArchive]=useState<Archive>({folders:[],ranges:[]}),[model,setModel]=useState<ComboModel>({});
 const [index,setIndex]=useState<Index>({sets:[],history:[],total:0}),[page,setPage]=useState(0);
 const [config,setConfig]=useState<Config>(()=>({...empty,hands:initialHand?[initialHand]:[],weights:Object.fromEntries(ids.map(id=>[id,1]))}));
 const [docs,setDocs]=useState<Record<string,Strategy>>({}),[error,setError]=useState(""),[notice,setNotice]=useState("");
 const [pastTitle,setPastTitle]=useState(""),[name,setName]=useState(""),[search,setSearch]=useState(""),[filter,setFilter]=useState("root");
 const [session,setSession]=useState<Session>(),[questions,setQuestions]=useState<Question[]>([]);
 const [saving,setSaving]=useState(false),[unsaved,setUnsaved]=useState(false),[run,setRun]=useState(0);
 const historyEpoch=useRef(0);
 useEffect(()=>()=>{historyEpoch.current++},[]);
 const active=Object.keys(config.weights);
 const selected=JSON.stringify(active);
 const fail=(e:unknown)=>setError(String(e).replace(/^Error: /,""));
 function update(p:Partial<Config>){setConfig(v=>({...v,...p}));setNotice("");setError("")}
 function pick(keys:string[],add:boolean){
  const weights={...config.weights};
  for(const key of keys){if(add)weights[key]??=1;else delete weights[key]}
  update({weights});
 }
 useEffect(()=>{
   let live=true;
   Promise.all([study<Archive>("list"),study<ComboModel>("model")]).then(([a,m])=>{
    if(live){setArchive(a);setModel(m)}
   }).catch(fail);return ()=>{live=false};
 },[]);
 useEffect(()=>{
   let live=true;
   study<Index>("study_index",{offset:page*25}).then(data=>{if(live)setIndex(data)}).catch(fail);
   return ()=>{live=false};
 },[page,run]);
 useEffect(()=>{
   let live=true;
   async function load(){
     for(const id of active){
       if(!live)return;
       if(docs[id]||!entries.has(id))continue;
       const s=await readStrategy(id);
       if(!live)return;
       setDocs(old=>({...old,[id]:s}));
     }
   }
   void load().catch(fail);return ()=>{live=false};
 },[selected,archive]);
 const pools=useMemo(()=>Object.keys(config.weights).filter(id=>docs[id]).map(id=>makePool(id,docs[id],model,config)),[config,docs,model]);
 const total=Object.values(config.weights).reduce((a,b)=>a+b,0);
 const ready=!!active.length&&active.length===pools.length&&pools.every(p=>p.rows.length&&Number.isInteger(p.weight)&&p.weight>=1&&p.weight<=1000)&&Number.isInteger(config.count)&&config.count>=1&&config.count<=200;
 const entries=useMemo(()=>new Map(archive.ranges.map(x=>[x.id,x])),[archive]);
 const entry=(id:string)=>entries.get(id);
 const byPool=new Map(pools.map(p=>[p.id,p]));
 const completed=useMemo(()=>new Map(Object.entries(docs).map(([id,s])=>[id,aggregate(s).full])),[docs]);
 const visible=folderIds(archive,filter).filter(id=>entry(id)!.name.toLowerCase().includes(search.trim().toLowerCase()));
 const title=pastTitle||name.trim()||entry(active[0])?.name||tr("Practice","Тренировка");
 async function openHistory(row:Index["history"][number]){
   const ticket=++historyEpoch.current;
   try{
     const snapshot=await study<Session>("study_session",{id:row.id});
     if(ticket!==historyEpoch.current)return;
     setPastTitle(row.name);setQuestions([]);setSession(snapshot);setError("");setNotice("");
   }catch(e){if(ticket===historyEpoch.current)fail(e)}
 }
 function start(){
   if(!ready)return;
   historyEpoch.current++;
   const qs=Array.from({length:config.count},()=>deal(pools,config.rng));
   const spots=Object.fromEntries([...new Set(qs.map(q=>q.id))].map(id=>{
     const {actions,context}=docs[id];return [id,{actions,context,name:entry(id)!.name}];
   }));
   setError("");setNotice("");setSession({spots,answers:[]});setQuestions(qs);
 }
 async function save(s:Session){
   setSaving(true);setError("");
   try{
     await persistSession(study,title,s);
     setPage(0);setRun(x=>x+1);setUnsaved(false);
   }catch(e){setUnsaved(true);fail(e)}finally{setSaving(false)}
 }
 function finish(){
   setQuestions([]);
   if(!session?.answers.length){reset();return}
   const used=new Set(session.answers.map(a=>a.id));
   const data={...session,spots:Object.fromEntries(Object.entries(session.spots).filter(([id])=>used.has(id)))};
   setSession(data);void save(data);
 }
 function reset(){historyEpoch.current++;setPastTitle("");setSession(undefined);setError("");setNotice("");setUnsaved(false)}
 const handGrid=useHandGrid();
 const playing=!!questions.length;
 function goBack(){if(saving)return;if(playing)finish();else if(session)reset();else close()}
 const existing=index.sets.some(s=>s.name===name.trim());
 async function editSet(remove:boolean){
   try{
    setIndex(await study<Index>(remove?"study_remove":"study_set",{name:name.trim(),config:remove?config:snapshotConfig(config,docs),offset:page*25}));
    if(remove)setName("");
    setNotice(remove?tr("Removed","Набор удалён"):tr("Saved locally","Набор сохранён"));
   }catch(e){fail(e)}
 }
 return <StudyLayer back={goBack} title={tr("Trainer","Тренажёр")}>
  <div className="ut-root">
   <header className="ut-header"><i className="fa-signet" aria-hidden="true"/><strong>{tr("Trainer","Тренажёр")}</strong><span>{session?title:tr("Training setup","Настройка тренировки")}</span>
    {saving&&<small>{tr("Saving…","Сохранение…")}</small>}
    {error&&<span role="alert" className="ut-bad">{error}</span>}
    {notice&&<span className="ut-ok">{notice}</span>}
    {unsaved&&session&&<button className="btn" onClick={()=>void save(session)}>{tr("Retry save","Повторить запись")}</button>}
    <button className="btn ut-back" disabled={saving} onClick={goBack}>{playing?tr("End session","Завершить тренировку"):session?tr("← Setup","← Настройки"):"← "+back}</button>
   </header>
   {session?playing?<Table session={session} questions={questions} answer={a=>setSession(s=>s&&s.answers.length===session.answers.length?{...s,answers:[...s.answers,a]}:s)} finish={finish}/>:
    <div className="ut-result-wrap" inert={saving}><Results session={session} retry={qs=>{setSession({...session,retry:true,answers:[]});setQuestions(qs);setUnsaved(false);setError("")}} reset={reset}/></div>:
    <div className="ut-setup">
     <section className="ut-side">
       <h3>{tr("My drills","Мои наборы")}</h3>
       <div className="ut-sets">
        {index.sets.map(row=><button key={row.name} aria-pressed={name===row.name} onClick={()=>{setName(row.name);update(row.config);setSearch("");setFilter("root")}}>{row.name} <small>{row.config.count}</small></button>)}
        {!index.sets.length&&<p>{tr("Save a selection to reuse these settings.","Сохраните набор, чтобы вернуться к этим настройкам.")}</p>}
       </div>
       <input className="ut-name" aria-label={tr("Drill name","Название набора")} placeholder={tr("Drill name","Название набора")} maxLength={100} value={name} onChange={e=>{setName(e.target.value);setNotice("")}}/>
       <div className="ut-row"><button className="btn ut-save" disabled={!name.trim()||!ready} onClick={()=>void editSet(false)}>{existing?tr("Update drill","Обновить набор"):tr("Save drill","Сохранить набор")}</button>
       {existing&&<button className="btn" onClick={()=>void editSet(true)}>{tr("Delete","Удалить")}</button>}</div>
       <div className="ut-row"><h3>{tr("History","История")} · {index.total}</h3><div className="ut-pages" hidden={page===0&&index.total<=25}><button className="btn" disabled={!page} onClick={()=>setPage(page-1)}>‹</button><button className="btn" disabled={index.total<=(page+1)*25} onClick={()=>setPage(page+1)}>›</button></div></div>
       <div className="ut-scroll ut-history">{index.history.map(row=><button key={row.id} onClick={()=>void openHistory(row)}>{row.name}<small>{new Date(row.created*1000).toLocaleString(ru?"ru":"en",{dateStyle:"short",timeStyle:"short"})} · {tr("Hands","Раздач")} {row.count}</small></button>)}</div>
     </section>
     <section className="ut-side ut-select">
       <div className="ut-row"><h2>{tr("Situations","Игровые ситуации")} · {active.length}</h2><button className="btn" onClick={()=>update({weights:{}})}>{tr("Clear","Сбросить выбор")}</button></div>
       <div className="ut-row"><select aria-label={tr("Folder","Папка")} value={filter} onChange={e=>setFilter(e.target.value)}>{archive.folders.map(f=><option key={f.id} value={f.id}>{archivePath(archive,f.id)||tr("Archive","Весь архив")}</option>)}</select>
        <input placeholder={tr("Find strategy","Найти стратегию")} value={search} onChange={e=>setSearch(e.target.value)}/>
        <button className="btn ut-add" disabled={!visible.length} onClick={()=>pick(visible,true)}>+ {tr("All","Все")} ({visible.length})</button></div>
       <div className="ut-scroll ut-pick">{visible.map(id=><label key={id}><input type="checkbox" checked={id in config.weights} onChange={e=>pick([id],e.target.checked)}/>{entry(id)!.name}<small>{archivePath(archive,entry(id)!.folder)}</small></label>)}
       {!visible.length&&<p>{archive.ranges.length?tr("No matches","Нет совпадений"):tr("Create a strategy in Strategy Lab first.","Создайте стратегию в Strategy Lab.")}</p>}</div>
       <div className="ut-row"><h3>{tr("Dealing weights","Частота появления")}</h3><small>{tr("Relative weights · 1–1000","Относительные веса · 1–1000")}</small></div>
       {active.length>1&&total>0&&<div className="fa-pool-weight" aria-hidden="true">{active.map((id,i)=><i key={id} style={{width:(100*config.weights[id]/total)+"%",background:["#72f3cc","#82afff","#eac17d","#bf9fea"][i%4]}}/>)}</div>}
       <div className="ut-scroll ut-weight-list">{active.map(id=>{
        const s=docs[id],pool=byPool.get(id),n=pool?.rows.length,fold=s?foldFilter(id,s,config):undefined;
        return <div key={id} className="ut-weight"><div><b>{entry(id)?.name??tr("Deleted strategy","Стратегия удалена")}</b>
         {s&&<small className={n?"":"ut-warn"}>{n} / {completed.get(id)} {tr("eligible / complete combos","в игре / заполнено")}</small>}
         {s&&config.skipFolds&&<label>Fold <select value={fold?.id??""} onChange={e=>update({folds:{...config.folds,[id]:e.target.value}})}>{fold?.missing&&<option value={fold.id} disabled>{tr("Action removed — choose again","Действие удалено — выберите другое")}</option>}<option value="">{tr("None","Не исключать")}</option>{s.actions.map(a=><option key={a.id} value={a.id}>{a.name}</option>)}</select></label>}</div>
         <input type="number" aria-label={tr("Weight","Вес")+" "+entry(id)?.name} min={1} max={1000} value={config.weights[id]||""} onChange={e=>update({weights:{...config.weights,[id]:+e.target.value}})}/>
         <span>{total?(100*config.weights[id]/total).toFixed(1)+"%":"—"}</span><button className="btn" aria-label={tr("Remove","Убрать")+" "+entry(id)?.name} onClick={()=>pick([id],false)}>×</button></div>
       })}</div>
       <small>{tr("Only 100% assigned combos. Each eligible physical pair is equally likely within a spot.","В игре только полностью заполненные комбинации. Внутри ситуации каждая пара карт равновероятна.")}</small>
     </section>
     <section className="ut-side ut-options">
       <div className="ut-row ut-options-hands"><h3>{tr("Starting hands","Стартовые руки")}</h3><small>{config.hands.length||169} / 169</small><button className="btn" disabled={!config.hands.length} onClick={()=>update({hands:[]})}>{tr("Select all","Все руки")}</button></div>
       <div className="fa-presets">{[tr("Pairs","Пары"),tr("Suited","Одномастные"),tr("Offsuit","Разномастные")].map((label,i)=>{
         const hands=matrixClasses.filter(h=>i===0?h.length===2:h.endsWith(i===1?"s":"o"));
         const chosen=hands.length===config.hands.length&&hands.every(h=>config.hands.includes(h));
         return <button key={i} className="btn" aria-pressed={chosen} onClick={()=>update({hands:chosen?[]:hands})}>{label}</button>;
       })}</div>
       <div className="ut-grid" title={tr("Clear the selection to use all hands","Пустой выбор включает все руки")}>{matrixClasses.map((h,i)=><button key={h} {...handGrid(i)} aria-pressed={config.hands.includes(h)} data-lit={config.hands.includes(h)} onClick={()=>update({hands:config.hands.includes(h)?config.hands.filter(x=>x!==h):[...config.hands,h]})}>{h}</button>)}</div>

       <label><input type="checkbox" className="ut-fold" checked={config.skipFolds} onChange={e=>update({skipFolds:e.target.checked})}/>{tr("Exclude 100% folds","Исключить чистые фолды")}</label>
       <label><input type="checkbox" className="ut-use-rng" checked={config.rng} onChange={e=>update({rng:e.target.checked})}/>{tr("Match an RNG interval","Играть по RNG")}</label>
       <label className="ut-row">{tr("Hands per session","Раздач за тренировку")}<input type="number" min={1} max={200} value={config.count||""} onChange={e=>update({count:+e.target.value})}/></label>
       {pools.some(p=>!p.rows.length)&&<small className="ut-warn">{tr("Remove empty situations or change filters.","Уберите пустые ситуации или измените фильтры.")}</small>}
       <button className="btn primary ut-start" disabled={!ready} onClick={start}>{tr("Start training","Начать тренировку")} →</button>
     </section>
    </div>}
  </div>
 </StudyLayer>
}
