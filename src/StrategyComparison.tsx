import { MatrixFill } from "./MatrixFill";
import {useEffect,useMemo,useState} from "react";
import {useLanguage} from "./i18n";
import {call} from "./data";
import {frequency,STATS} from "./StatInfo";
import {matrixClasses} from "./rangeLabUI";
import {archivePath,StudyLayer,study,readStrategy} from "./StudyLayer";
import {Trainer} from "./Trainer";
import type {Archive} from "./trainerModel";
import type {ComboModel,Strategy} from "./strategyModel";
import type {StatData} from "./StatDetail";
import {compare,conditions,conflicts,scopeKey,smallSample,supported,type Physical,type Situation} from "./comparisonModel";
import {displayCell,type View} from "./comparisonCell";
import "./comparison.css";

type Link={id:string;name:string;actions:string[];stale:boolean;context:Strategy["context"]};
type Data=StatData&{physical:Physical};
type Cell=ReturnType<typeof compare>;
const fmt=(n:number|null)=>n===null?"—":frequency(n*100,1);
const gap=(n:number|null)=>n===null?"—":(n>0?"+":"")+(100*n).toFixed(1);
function sourceText(query:Situation,ru:boolean){
 const {hero,stage,players,low,high,unknownDepth}=conditions(query);
 const details=(k:string,v:unknown)=>k+" "+(typeof v==="object"?JSON.stringify(v):String(v));
 const p=(query.popup_scope??{}) as Situation;
 return [stage==="rush"?"Rush":stage==="final"?"Final":stage,hero||(ru?"Все позиции":"All positions"),
  players&&players+(ru?" игр.":" players"),unknownDepth?(ru?"Эфф. стек неизвестен":"Unknown effective stack"):(low||isFinite(high))?(low+"–"+(isFinite(high)?"<"+high:"∞")+" BB"):"",
  ...Object.entries(p).filter(([k])=>!["position","depth","seats","context_stat"].includes(k)).map(([k,v])=>details(k,v)),
  ...Object.entries(query).filter(([k,v])=>!!v&&!["popup_scope","chosen","position","profile_depth","stage","stat","seats","min_bb","max_bb","research"].includes(k)).map(([k,v])=>details(k,v)),
  ...Object.entries(query.research??{}).filter(([,v])=>v!==undefined&&v!==null&&v!=="").map(([k,v])=>details(k,v))
 ].filter(Boolean).join(" · ");
}
function Grid({cells,mode,comparable,hand,pick}:{cells:Record<string,Cell>;mode:View;comparable:boolean;hand:string;pick:(h:string)=>void}){
 const ru=useLanguage()==="ru";
 return <div className="uc-grid" data-view={mode}>{matrixClasses.map(h=>{
   const c=cells[h];
   const {value:v,n,hits,reference}=displayCell(c,mode,comparable);
   const small=n>0&&n<smallSample;
   const value=v===null?(!c.n&&mode!=="target"?"∅":"—"):mode==="delta"?gap(v):v>0&&v<.005?"<1":v<1&&v>=.995?">99":Math.round(v*100)+"";
   const color=mode==="delta"?(v!==null&&v<0?"#ae5727":"#137e71"):mode==="target"?"#17786f":undefined;
   return <button key={h} data-class={h} aria-pressed={h===hand} data-small={small} data-no-sample={!n}
    data-unassigned={value==="—"} onClick={()=>pick(h)}
    title={h+" · "+(comparable?(ru?"Сопоставлено ":"Matched "):"")+hits+"/"+n+(comparable?" · "+(ru?"Всего ":"All ")+c.hits+"/"+c.n+" · "+(ru?"Эталон ":"Reference ")+fmt(reference):"")}>
    {v!==null&&<MatrixFill parts={[{fraction:Math.abs(v),color}]}/>}{h}<small>{value}</small></button>
 })}</div>
}

function Comparison({query,link,setLink,close,train}:{query:Situation;link?:Link|null;setLink:(l:Link|null)=>void;close:()=>void;train:(id:string,hand?:string)=>void}){
 const ru=useLanguage()==="ru",tr=(en:string,rus:string)=>ru?rus:en;
 const scope=scopeKey(query),stat=String(query.stat),spec=STATS[stat];
 const [source,setSource]=useState<{archive:Archive;model:ComboModel;data:Data}>();
 const [id,select]=useState(link?.id??""),[doc,setDoc]=useState<Strategy>(),[hand,pick]=useState("");
 const [actions,setActions]=useState<string[]>(link&&!link.stale?link.actions:[]);
 const [agreed,agree]=useState(!!link&&!link.stale),[diff,setDiff]=useState(false),[error,setError]=useState("");
 const [busy,setBusy]=useState(false);
 const fail=(e:unknown)=>setError(String(e).replace(/^Error: /,""));
 useEffect(()=>{
   let live=true;
   const abort=new AbortController();
   Promise.all([study<Archive>("list"),study<ComboModel>("model"),call<Data>("night_stat_detail",{...query,physical:true},abort.signal)])
    .then(([archive,model,data])=>{
     if(live){
      setSource({archive,model,data});
      pick(Object.keys(data.classes).sort((a,b)=>data.classes[b].opportunities-data.classes[a].opportunities)[0]??"AA");
     }
    }).catch(e=>{if(live)fail(e)});
   return ()=>{live=false;abort.abort()};
 },[scope]);
 useEffect(()=>{
   if(!id)return;
   let live=true;
   readStrategy(id).then(s=>{if(live)setDoc(s)}).catch(e=>{if(live)fail(e)});
   return ()=>{live=false};
 },[id]);
 const selectedConditions=conditions(query);
 const unspecific=doc&&[(!selectedConditions.hero||!selectedConditions.allowed||selectedConditions.allowed.length>1)&&doc.context.hero&&tr("position","позиция"),
   !selectedConditions.players&&doc.context.players&&tr("players","число игроков"),
   !selectedConditions.low&&!isFinite(selectedConditions.high)&&doc.context.stack&&tr("stack","стек")].filter(Boolean).join(", ");
 const bad=doc?conflicts(query,doc.context):[];
 const comparable=!!doc&&agreed&&!!actions.length&&!bad.length;
 const calculated=useMemo(()=>{
   if(!source)return;
   const {model,data}=source;
   const calc=(keys:string[])=>compare(keys,data.physical,comparable?doc:undefined,actions);
   const cells=Object.fromEntries(matrixClasses.map(h=>[h,calc(model[h])]));
   return {cells,all:calc(Object.values(model).flat())};
 },[source,comparable,doc,actions]);
 const bound=!!link&&!link.stale&&link.id===id&&link.actions.length===actions.length&&link.actions.every(x=>actions.includes(x));
 async function bind(remove=false){
   if(!doc||busy)return;
   setBusy(true);setError("");
   try{setLink(await study<Link|null>(remove?"study_unbind":"study_bind",{scope,id,actions,metadata:[doc.actions,doc.context]}))}
   catch(e){fail(e)}finally{setBusy(false)}
 }
 const cell=calculated?.cells[hand],all=calculated?.all;
 return <StudyLayer back={close} title={tr("Strategy comparison","Сравнение со стратегией")}>
 <div className="ut-root">
  <header className="ut-header"><strong>{spec?.label??stat}</strong><span title={sourceText(query,ru)}>{sourceText(query,ru)}</span>
    {error&&<span role="alert" className="ut-bad">{error}</span>}
    <button className="btn ut-back" onClick={close}>{tr("← Statistics","← К статистике")}</button>
  </header>
  {source&&calculated&&cell&&all?<div className="uc-layout">
   <section className="ut-side">
    <h3>{tr("Reference strategy","Эталонная стратегия")}</h3>
    <select className="uc-strategy" value={id} onChange={e=>{
      const key=e.target.value,known=link&&!link.stale&&link.id===key;
      select(key);setDoc(undefined);setError("");setActions(known?link.actions:[]);agree(!!known);setDiff(false);
    }}>
     <option value="">{tr("Choose from Strategy Lab","Выбрать из Strategy Lab")}</option>
     {source.archive.ranges.map(r=><option key={r.id} value={r.id}>{[r.name,archivePath(source.archive,r.folder)].filter(Boolean).join(" · ")}</option>)}
    </select>
    {!source.archive.ranges.length&&<p>{tr("Create a strategy in Strategy Lab.","Создайте стратегию в Strategy Lab.")}</p>}
    {link?.stale&&<p className="ut-warn">{tr("Check the link: strategy or context differs.","Проверьте привязку: стратегия или контекст отличаются.")}</p>}
    <div className="ut-scroll uc-def">
     <details><summary>{tr("Stat definition","Как считается")} {spec?.label??stat}</summary><p>{ru?spec?.help:spec?.en}</p></details>
     {doc&&<>
      <h3>{tr("Context","Контекст стратегии")}</h3>
      <p>{["format","stage","players","hero","stack","opponents","previous","sizes","description"].map(k=>doc.context[k]&&(k==="players"?doc.context[k]+tr(" players"," игр."):doc.context[k])).filter(Boolean).join(" · ")||tr("No metadata. Verify the situation manually.","Нет описания. Сверьте ситуацию вручную.")}</p>
      {unspecific&&<p className="ut-warn">{tr("Broader selection","Выборка шире стратегии")} · {unspecific}</p>}
      {!!bad.length&&<p className="ut-warn">{tr("Different context","Отличается контекст")} · {bad.map(k=>({hero:tr("position","позиция"),players:tr("players","игроки"),stage:tr("stage","стадия"),stack:tr("stack","стек"),format:tr("game format","формат игры"),previous:tr("prior actions","предыдущие действия"),sizes:tr("opening size","сайзинг открытия"),opponents:tr("opponents","соперники")})[k]).join(", ")}</p>}
      <h3>{tr("Actions counted as","Что считать за")} {spec?.label??stat}</h3>
      {doc.actions.map(a=><label key={a.id}><input type="checkbox" data-map={a.id} checked={actions.includes(a.id)} onChange={e=>{
        setActions(e.target.checked?[...actions,a.id]:actions.filter(x=>x!==a.id));agree(false);
      }}/><i className="ut-dot" style={{background:a.color}}/>{a.name}</label>)}
      <label className="uc-check"><input className="uc-confirm" type="checkbox" disabled={!actions.length||!!bad.length} checked={agreed} onChange={e=>agree(e.target.checked)}/>
      {tr("Same decision, opportunity set and all relevant sizes","Та же ситуация и условия решения. Учтены все нужные сайзинги.")}</label>
      {link&&<button className="btn" onClick={()=>void bind(true)} disabled={busy}>{tr("Unlink","Отвязать")} · {link.name}</button>}
     </>}
    </div>
    <button className="btn uc-bind" disabled={!comparable||bound||busy} onClick={()=>void bind()}>{bound?tr("Linked","Привязано"):tr("Link to these filters","Привязать к этой выборке")}</button>
    {comparable&&cell.defined>0&&<button className="btn uc-train-one" onClick={()=>train(id,hand)}>{tr("Practice only","Только")} {hand} →</button>}
    <button className="btn primary uc-train" disabled={!doc} onClick={()=>train(id)}>{tr("Train strategy","Тренировать стратегию")} →</button>
   </section>
   <div className="uc-content">
    <div className="uc-pair">
     <div><div className="ut-row"><h3>{tr("Actual","Факт")} · %</h3><b>{fmt(displayCell(all,"actual",comparable).value)}</b></div>
      <Grid cells={calculated.cells} comparable={comparable} mode="actual" hand={hand} pick={pick}/></div>
     <div><div className="ut-row"><h3>{diff?tr("Actual − target · pp","Разница · п. п."):tr("Reference","Эталон")+" · %"}</h3>
      <b>{diff?gap(all.delta):fmt(displayCell(all,"target",comparable).value)}</b><button className="btn uc-diff" disabled={!comparable} onClick={()=>setDiff(!diff)}>{diff?tr("Reference","Эталон"):tr("Difference","Разница")}</button></div>
      {comparable?<Grid cells={calculated.cells} comparable={comparable} mode={diff?"delta":"target"} hand={hand} pick={pick}/>:
       <p className="uc-choose">{tr("Choose a strategy, map its actions and verify the situation.","Выберите стратегию, отметьте действия и сверьте условия решения.")}</p>}</div>
    </div>
    <div className="uc-foot">
     <div className="ut-row"><h2>{hand}</h2><span>{tr("All","Всего")} {cell.hits}/{cell.n}</span>
      <span>{tr("Matched","Сопоставлено")} {cell.matchedHits}/{cell.covered}</span>
      <span>{tr("Reference","Эталон")} {fmt(displayCell(cell,"target",comparable).value)}</span>
      <b>{tr("Gap","Разница")} {gap(cell.delta)} {tr("pp","п. п.")}</b>
      <span>{tr("Coverage","Покрытие")} {all.covered}/{source.data.opportunities}</span>
     </div>
     <p>{diff&&<><strong className="uc-up">{tr("+ More","+ Чаще")}</strong> · <strong className="uc-down">{tr("− Less","− Реже")}</strong>　</>}{tr("∅ no observations · — no complete target · amber dot under 30 opportunities · 0 observed zero","∅ нет наблюдений · — нет полного эталона · ● менее 30 возможностей · 0 — действие не выбрано")}</p>
     <p>{tr("Only matched suits enter gaps and totals. Without observations the reference averages all suits. Gaps are descriptive.","Разница и итог — по совпавшим мастям. Без наблюдений эталон усреднён по всем мастям. Расхождение само по себе не означает ошибку.")}</p>
    </div>
   </div>
  </div>:<p>{error||tr("Loading…","Загрузка…")}</p>}
 </div>
 </StudyLayer>
}

export function StrategyEntry({query}:{query:Situation}){
 return <ScopedEntry key={scopeKey(query)} query={query}/>;
}
function ScopedEntry({query}:{query:Situation}){
 const ru=useLanguage()==="ru",scope=scopeKey(query);
 const [link,setLink]=useState<Link|null>(),[open,setOpen]=useState(false),[training,setTraining]=useState<{id:string;hand?:string}>();
 const train=(id:string,hand?:string)=>setTraining({id,hand});
 const [error,setError]=useState("");
 const enabled=supported.has(String(query.stat));
 useEffect(()=>{
   if(!enabled)return;
   let seq=0;
   function refresh(){
    const n=++seq;setLink(undefined);setError("");
    study<Link|null>("study_link",{scope}).then(r=>{if(n===seq)setLink(r&&!r.stale&&conflicts(query,r.context).length?{...r,stale:true}:r)}).catch(e=>{if(n===seq)setError(String(e))});
   }
   refresh();window.addEventListener("mbr-strategy-changed",refresh);
   return ()=>{seq++;window.removeEventListener("mbr-strategy-changed",refresh)};
 },[enabled,scope]);
 if(!enabled)return null;
 return <div className="uc-entry">
   <button className="btn uc-open" disabled={link===undefined&&!error} onClick={()=>setOpen(true)}>{ru?"Сравнить":"Compare"}</button>
   {link&&!link.stale&&<button className="btn uc-direct" title={link.name} onClick={()=>train(link.id)}>{ru?"Тренировать":"Train"} →</button>}
   {error&&<small className="ut-bad">{error}</small>}
   {open&&<Comparison query={query} link={link} setLink={setLink} close={()=>{setOpen(false);window.dispatchEvent(new Event("mbr-strategy-changed"))}} train={train}/>}
   {training&&<Trainer ids={[training.id]} initialHand={training.hand} close={()=>setTraining(undefined)} back={open?(ru?"К сравнению":"Compare"):(ru?"К статистике":"Statistics")}/>}
 </div>
}
