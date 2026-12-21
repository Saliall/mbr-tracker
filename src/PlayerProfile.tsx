import {Layers,Shuffle,ChartNoAxesColumn,Search} from "lucide-react";
import {axesFor,constrain,related,retarget} from "./breakdowns";
import {useEffect,useRef,useState} from "react";
import {createPortal} from "react-dom";
import {leakCell,leakSource} from "./leakSource";
import {frequency,frequencyHelp,STATS} from "./StatInfo";
import {t} from "./i18n";
import {fmt,resultTone} from "./Analytics";
import type {Snapshot,OpenReplay} from "./Explorer";
import {familyOf,templatesFor,statisticRegistry,type CBetMode} from "./popupConfig";
import {StatMatrix,type StatData} from "./StatDetail";
import {usePopupQuery} from "./popupQuery";
import {cellRequest,type ProfilePick,type ProfileQuery,type Outcome} from "./profileInteraction";
import {profileGroups,profilePositionOrder} from "./profileLayout";
import {ProfileHands} from "./ProfileHands";
import {CBetAnalytics} from "./CBetAnalytics";
import "./PlayerProfile.css";

export const smallSample=30;
export const statName=(key:string)=>t(STATS[key]?.label??key);
const rate=(h:number,o:number)=>frequency(o?100*h/o:null,1,"∅");
const labelOf=(pick:ProfilePick)=> (pick.stat==="@sample"?t("Hands"):statName(pick.stat))+" · "+(pick.position??t("Total"));
const depthOptions=[["under10","<10 BB"],["mid10","10–<20 BB"],["mid20","20–<40 BB"],["over40","40+ BB"]];
const positions=profilePositionOrder.map(p=>[p,p]);
const sampleMode=(stat:string)=>stat==="@sample";
type Hover={pick:ProfilePick;x:number;y:number};
type ActivityRows=Record<string,{aggressive:number;calls:number;actions:number;factor:number|null;share:number|null}>;

function Aggression({query,cache}:{query:ProfileQuery;cache:Map<string,unknown>}){
 const ref=useRef<HTMLDivElement>(null);
 const [active,setActive]=useState(false);
 useEffect(()=>{
  if(!ref.current)return;
  const observer=new IntersectionObserver(entries=>{if(entries.some(e=>e.isIntersecting)){setActive(true);observer.disconnect();}},{rootMargin:"80px"});
  observer.observe(ref.current);return ()=>observer.disconnect();
 },[]);
 const d=usePopupQuery<ActivityRows>("night_activity",active?query:null,cache);
 return <div ref={ref} className="profile-aggression" title={t("Aggression factor = (bets + raises) / calls. Action share uses the same numerator divided by legal bets, raises, calls, checks and folds. Missing denominators are not 0%.")}>
  {!d?.value?<span>{d?.error??t("Loading recorded action counts…")}</span>:<table><thead><tr>{["Street","Aggressive","Calls","Actions","Factor","Action share"].map((k,i)=><th key={k} title={t(k)}>{i===4?"AF":i===5?"AFq":t(k)}</th>)}</tr></thead>
  <tbody>{Object.entries(d.value).map(([k,v])=><tr key={k}><th>{t(k)}</th><td>{v.aggressive}</td><td>{v.calls}</td><td>{v.actions}</td><td>{v.factor==null?"—":fmt(v.factor,2)}</td><td>{frequency(v.share===null?null:v.share*100,2)}</td></tr>)}</tbody></table>}
 </div>;
}
function ContextControls({pick,stage,local,setLocal}:{pick:ProfilePick;stage:string;local:ProfileQuery;setLocal:(p:ProfileQuery)=>void}){
 const spec=templatesFor(stage).find(f=>f.id===familyOf(pick.stat));
 const [axis,setAxis]=useState("depth");
 const axes=spec?.axes??[];
 const options:Record<string,[string,string[][]]>={
  ...(!pick.position?{position:["Hero position",positions] as [string,string[][]]}:{}),
  depth:["Profile stack band",depthOptions],
  seats:["Players dealt in",Array.from({length:stage==="final"?8:4},(_,i)=>[String(i+2),String(i+2)])],
  pot:["Pot type",[["unraised","Unraised"],["single","Single-raised pot"],["threebet","3-bet pot"],["fourbet","4-bet pot"]]],
 };
 if(sampleMode(pick.stat))options.result=["Results",[["showdown","Showdown"],["non_showdown","Non-showdown"],["unknown","Unclassified"]]];
 if(axes.includes("opener")||spec?.controls.includes("opponent"))options.opener=["First raiser position",positions];
 if(related(pick.stat))options.aggressor=["Decision aggressor",positions];
 if(pick.stat.includes("direct push")){options.pusher=["Direct pusher position",positions];options.push_depth=["Direct shove effective stack",depthOptions];}
 if(spec?.controls.includes("sizing")||pick.stat.endsWith("vs Steal"))options.sizing=["Open size",[["small","≤2.25 BB"],["medium",">2.25–3 BB"],["large",">3 BB"]]];
 if(spec?.controls.includes("relative")||["Flop","Turn","River","Postflop"].includes(STATS[pick.stat]?.group)){options.street=["Position street",[["flop","Flop"],["turn","Turn"],["river","River"]]];options.relative=["Relative position",[["ip","In position (IP)"],["oop","Out of position (OOP)"]]];}
 const choice=options[axis]??options.depth;
 function update(value:string){
  const next={...local};if(value)next[axis]=value;else delete next[axis];
  if(axis==="aggressor"){if(value)next.context_stat=pick.stat;else delete next.context_stat;}
  if(axis==="relative"){if(value)next.street=next.street??(STATS[pick.stat]?.group.toLowerCase().match(/^(flop|turn|river)$/)?.[0]??"flop");else delete next.street;}
  if(axis==="street"&&!value)delete next.relative;
  setLocal(next);
 }
 return <div className="profile-context">
  <select className="btn" aria-label={t("Detail filter")} value={axis} onChange={e=>setAxis(e.target.value)}>{Object.entries(options).map(([id,[label]])=><option key={id} value={id}>{t(label)}</option>)}</select>
  <select className="btn" aria-label={t(choice[0])} value={String(local[axis]??"")} onChange={e=>update(e.target.value)}><option value="">{t("All")}</option>{choice[1].map(([value,label])=><option key={value} value={value}>{t(label)}</option>)}</select>
  {(spec?.id==="blind"||spec?.id==="cold"||spec?.id==="three")&&<label className="profile-direct"><input type="checkbox" checked={local.direct===true} onChange={e=>{const next={...local};if(e.target.checked)next.direct=true;else delete next.direct;setLocal(next);}}/>{t("Direct response")}</label>}
  {Object.keys(local).filter(k=>k!=="context_stat"&&k!=="direct").map(k=><button type="button" className="profile-filter-chip" key={k} onClick={()=>{const next={...local};delete next[k];if(k==="aggressor")delete next.context_stat;if(k==="street")delete next.relative;setLocal(next);}}>{t(options[k]?.[0]??"Direct response")}: {t(options[k]?.[1].find(([v])=>v===local[k])?.[1]??(local[k]==="unknown"?"Unknown":String(local[k])))} ×</button>)}
 </div>;
}

function DetailMatrix({matrix,pick,cache,onChoose,onHover,holding,delayed=false}:{matrix:ProfileQuery;pick:ProfilePick;cache:Map<string,unknown>;onChoose:(h:string)=>void;onHover:(h:string)=>void;holding?:string;delayed?:boolean}){
 const result=usePopupQuery<StatData>("night_stat_detail",matrix,cache,delayed?180:0);
 const d=result?.value;
 return <div className="profile-matrix-box" data-profile-stat={pick.stat} data-profile-position={pick.position??"total"}>
  {!d?<p role={result?.error?"alert":"status"}>{result?.error??t("Loading opportunities…")}</p>:<>
   <div className="profile-matrix-caption">{sampleMode(pick.stat)?<b>{fmt(d.known_hands)} / {fmt(d.seen)} {t("Hands")}</b>:<><b>{rate(d.hits,d.opportunities)}</b><span>{fmt(d.hits)} / {fmt(d.opportunities)}</span><span>{d.opportunities>0&&d.opportunities<smallSample?t("Small sample"):""}</span></>}
    <span title={t("Unknown or showdown-only cards are excluded from the matrix. This is not an opponent range.")}>{fmt(d.known_hands)} / {fmt(d.seen)} {t("Known cards")}</span></div>
   <StatMatrix compact data={d} distribution={sampleMode(pick.stat)} onHand={onChoose} onHoverHand={onHover} selectedHand={holding} leakQuery={matrix}/>
   {!sampleMode(pick.stat)&&<div className="profile-matrix-legend"><span>0%</span><i/><span>100%</span><span className="profile-no-observation">∅ {t("No known sample")}</span></div>}
  </>}
 </div>;
}
function SampleResults({query,cache}:{query:ProfileQuery;cache:Map<string,unknown>}){
 const result=usePopupQuery<{rows:Record<string,{hands:number;net:number|null;bb100:number|null;evbb100:number|null;showdown:number|null;non_showdown:number|null}>}>("explore",{...query,popup_results:true,popup_group:"total"},cache);
 const row=result?.value?.rows.total;
 if(!row)return <p>{result?.error??t("Loading opportunities…")}</p>;
 return <div className="profile-result-summary">{([["Net Chips",row.net],["BB/100",row.bb100],["EV BB/100",row.evbb100],["Showdown",row.showdown],["Non-showdown",row.non_showdown]] as const).map(([label,n])=><span key={label}>{t(label)} <b className={resultTone(n)}>{n==null?"—":fmt(n,2,true)}</b></span>)}</div>;
}
function OutcomeButtons({outcome,onChange}:{outcome:Outcome;onChange:(m:Outcome)=>void}){
 return <div className="profile-outcomes" role="group" aria-label={t("Hand outcome")} >{([["hits","Event hands"],["opportunities","Opportunities"],["missed","Missed opportunities"]] as const).map(([id,label])=><button className="btn" key={id} aria-pressed={outcome===id} onClick={()=>onChange(id)}>{t(label)}</button>)}</div>;
}

const axisNames:Record<string,string>={aggressor:"Decision aggressor",position:"Hero position",depth:"Effective stack",seats:"Players dealt in",pusher:"Direct pusher position",push_depth:"Direct shove effective stack"};
type Buckets={rows:Record<string,{stats:Record<string,[number,number]>}>};
function Breakdown({query,pick,local,update,cache}:{query:ProfileQuery;pick:ProfilePick;local:ProfileQuery;update:(v:ProfileQuery)=>void;cache:Map<string,unknown>}){
 const axes=axesFor(pick);
 const [selected,choose]=useState(axes[0]);
 const axis=axes.includes(selected)?selected:axes[0];
 const base=cellRequest(query,pick,constrain(local,axis,"",pick.stat));
 const response=usePopupQuery<Buckets>("explore",{...base,popup_stats:[pick.stat],popup_group:axis},cache);
 const keys=Object.keys(response?.value?.rows??{}).filter(k=>k!=="total"&&response?.value?.rows[k].stats[pick.stat]?.[1]);
 const order:string[]=axis==="depth"||axis==="push_depth"?depthOptions.map(([k])=>k):axis==="seats"?["2","3","4","5","6","7","8","9"]:profilePositionOrder;
 keys.sort((a,b)=>(order.indexOf(a)<0?99:order.indexOf(a))-(order.indexOf(b)<0?99:order.indexOf(b)));
 const label=(k:string)=>k==="unknown"?t("Unknown"):depthOptions.find(([id])=>id===k)?.[1]??k;
 return <div className="breakdown">
  <select aria-label={t("Breakdown")} value={axis} onChange={e=>choose(e.target.value)}>
   {axes.map(k=><option key={k} value={k}>{t(k==="aggressor"&&["Fold vs 3bet","Call vs 3bet","4bet"].includes(pick.stat)?"3-bettor":axisNames[k])}</option>)}
  </select>
  {!response?.value?<span>{response?.error??"…"}</span>:!keys.length?<span>{t("No recorded opportunities")}</span>:keys.map(k=>{
   const [h,o]=response.value!.rows[k].stats[pick.stat];
   return <button key={k} aria-pressed={local[axis]===k} data-bucket={k}
     onClick={()=>update(constrain(local,axis,local[axis]===k?"":k,pick.stat))}>
     <b>{label(k)}</b> {rate(h,o)} <small>{h}/{o}</small>
   </button>;
  })}
 </div>;
}

type InitialCell={pick:ProfilePick;hand?:string;mode?:Outcome;constraints?:ProfileQuery};
type Shortcut=InitialCell&{name:string};
function loadShortcuts(key:string):Shortcut[]{
 try{
  const items=JSON.parse(localStorage.getItem(key)??"[]");
  if(!Array.isArray(items))return [];
  return items.filter(s=>s&&typeof s.name==="string"&&s.name.trim()&&s.pick&&
   (s.pick.stat==="@sample"||Object.prototype.hasOwnProperty.call(statisticRegistry,s.pick.stat))&&
   (!s.pick.position||profilePositionOrder.includes(s.pick.position))&&
   typeof s.hand==="string"&&["hits","missed","opportunities"].includes(s.mode)&&
   s.constraints&&typeof s.constraints==="object"&&!Array.isArray(s.constraints)&&
   Object.values(s.constraints).every(v=>typeof v==="string"||v===true));
 }catch{return [];}
}
function SaveShortcut({cell,save}:{cell:InitialCell;save:(s:Shortcut)=>void}){
 const [editing,edit]=useState(false);
 const [name,rename]=useState("");
 if(!editing)return <button className="btn" onClick={()=>{rename([labelOf(cell.pick),cell.hand].filter(Boolean).join(" · "));edit(true);}}>{t("Save spot")}</button>;
 return <form className="spot-form" onSubmit={e=>{e.preventDefault();if(name.trim()){save({...cell,name:name.trim()});edit(false);}}}>
  <input autoFocus aria-label={t("Spot name")} maxLength={70} value={name} onChange={e=>rename(e.target.value)}/>
  <button className="btn" disabled={!name.trim()}>{t("Save")}</button>
  <button className="btn" type="button" onClick={()=>edit(false)}>{t("Cancel")}</button>
  <small>{t("Saves the statistic, detail filters and holding. Uses the active sample.")}</small>
 </form>;
}
export function Inspector({query,pick,change,openReplay,close,caption,hand="",mode="hits",constraints={},save}:InitialCell&{
 query:ProfileQuery;change:(p:ProfilePick)=>void;openReplay:OpenReplay;close:()=>void;caption?:string;save?:(s:Shortcut)=>void;
}){
 const pinned=pick,stage=String(query.stage);
 const [holding,setHolding]=useState(hand),[outcome,setOutcome]=useState<Outcome>(mode);
 const [local,setLocal]=useState<ProfileQuery>(constraints);
 const [advanced,setAdvanced]=useState<CBetMode>();
 const [pinnedHover,setPinnedHover]=useState("");
 const handGrace=useRef<ReturnType<typeof setTimeout>|undefined>(undefined);
 const clearHand=()=>clearTimeout(handGrace.current);
 const leaveHand=()=>{clearHand();handGrace.current=setTimeout(()=>setPinnedHover(""),260);};
 const cache=useRef(new Map<string,unknown>()).current;
 const pinnedMatrixRef=useRef<HTMLDivElement>(null);
 useEffect(()=>{
  const hide=()=>setPinnedHover("");
  document.addEventListener("keydown",hide);
  return ()=>{clearHand();document.removeEventListener("keydown",hide);};
 },[]);
 function narrow(next:ProfileQuery){setLocal(next);setHolding("");setPinnedHover("");}
 const matrix=cellRequest(query,pick,local);
 const fixed=Boolean(query.leak_window);
 const siblings=!fixed&&related(pick.stat);
 const pinnedRect=pinnedMatrixRef.current?.getBoundingClientRect();
 const advancedQuery=matrix?Object.fromEntries(Object.entries(matrix).filter(([k])=>k!=="stat")):{};
 const cbetFamily=pinned&&familyOf(pinned.stat);
 const modes:CBetMode[]=cbetFamily==="cbet"?["hero","vs"]:cbetFamily==="vscbet"?["vs"]:cbetFamily==="delay"?["missed"]: [];
 return <div role="region" className="profile-detail-pane" aria-label={t("Pinned detail")}>
    <div className="profile-detail-head"><strong>{caption&&caption+" · "}{siblings?(pick.position??t("Total")):labelOf(pick)}</strong>
     {siblings&&<select aria-label={t("Related stats")} value={pick.stat} onChange={e=>{
       const next={...pick,stat:e.target.value};
       setLocal(retarget(local,pick,next));setPinnedHover("");change(next);
     }}>{siblings.map(k=><option key={k} value={k}>{statName(k)}</option>)}</select>}
     {save&&<SaveShortcut cell={{pick,mode:outcome,hand:holding,constraints:local}} save={save}/>}
     <button className="btn" onClick={close}>{t("Close detail")}</button>
    </div>
    {!fixed&&!sampleMode(pick.stat)&&<Breakdown query={query} pick={pick} local={local} update={narrow} cache={cache}/>}
    <div className="inspect-controls">
    {!fixed&&<ContextControls key={labelOf(pinned)} pick={pinned} stage={stage} local={local} setLocal={v=>{setLocal(v);setHolding("");setPinnedHover("");}}/>}
    {sampleMode(pinned.stat)&&<SampleResults query={matrix} cache={cache}/>}
    {!sampleMode(pinned.stat)&&<OutcomeButtons outcome={outcome} onChange={setOutcome}/>}
    </div>
    <div className="profile-drill-body"><div ref={pinnedMatrixRef} className="profile-pinned-matrix" onPointerEnter={clearHand} onPointerLeave={leaveHand}>
      <DetailMatrix matrix={matrix} pick={pinned} cache={cache} holding={holding} onHover={h=>{clearHand();setPinnedHover(h===holding?"":h);}} onChoose={h=>{setHolding(holding===h?"":h);setPinnedHover("");}}/>
      {!!pinnedHover&&pinnedRect&&createPortal(<div className="profile-hand-popover" style={{left:Math.max(6,Math.min(innerWidth-336,pinnedRect.left-336)),top:Math.max(6,Math.min(innerHeight-330,pinnedRect.top))}} onPointerEnter={clearHand} onPointerLeave={leaveHand}>
       <ProfileHands key={JSON.stringify([matrix,pinnedHover,outcome])} preview matrix={matrix} holding={pinnedHover} outcome={outcome} cache={cache} openReplay={(id,stage,selection)=>{setHolding(pinnedHover);setPinnedHover("");openReplay(id,stage,selection);}} onPin={()=>{setHolding(pinnedHover);setPinnedHover("");}}/>
      </div>,document.querySelector(".desktop-workspace")??document.body)}
    </div>
    <div className="profile-hand-pane">{holding&&<button className="profile-holding-chip" onClick={()=>setHolding("")}>{holding} × · {t("All")}</button>}
    <ProfileHands key={JSON.stringify([matrix,holding,outcome])} matrix={matrix} holding={holding} outcome={outcome} cache={cache} openReplay={openReplay}/></div></div>
    {modes.length>0&&<div className="profile-extras">{modes.map(m=><button className="btn" key={m} aria-pressed={advanced===m} onClick={()=>setAdvanced(advanced===m?undefined:m)}>{t(m==="hero"?"C-Bet sizing and direct responses":m==="vs"?"Responses to opponent C-Bets":"Response after missed C-Bet OOP")}</button>)}</div>}
    {advanced&&<CBetAnalytics key={JSON.stringify([advanced,matrix])} mode={advanced} query={advancedQuery} cache={cache} openReplay={openReplay}/>}
  </div>;
}

export function PlayerProfile({controls,data:d,stage,chosen,query,openReplay,active=true}:{controls:React.ReactNode;data?:Snapshot;stage:string;chosen:string[];query:ProfileQuery;openReplay:OpenReplay;active?:boolean}) {
 const [focus,setFocus]=useState<InitialCell>();
 const shortcutsKey="mbr-study-shortcuts-v1-"+stage;
 const [shortcuts,setShortcuts]=useState(()=>loadShortcuts(shortcutsKey));
 const [storageError,failed]=useState(false);
 function store(next:Shortcut[]){
  try{localStorage.setItem(shortcutsKey,JSON.stringify(next));setShortcuts(next);failed(false);}
  catch{failed(true);}
 }
 function save(s:Shortcut){
  let name=s.name,index=2;
  while(shortcuts.some(x=>x.name===name))name=s.name+" ("+(index++)+")";
  store([...shortcuts,{...s,name}]);
 }
 const table=useRef<HTMLDivElement>(null);
 useEffect(()=>{
  if(!focus||!active)return;
  const frame=requestAnimationFrame(()=>{
   const selected=table.current?.querySelector<HTMLElement>(".profile-value.selected");
   if(selected)selected.scrollIntoView({block:"nearest",inline:"nearest"});
  });
  return ()=>cancelAnimationFrame(frame);
 },[focus,active,d]);
 const [revision,bump]=useState(0);
 const pinned=focus?.pick;
 const [hideEmpty,setHideEmpty]=useState(false);
 const [search,setSearch]=useState(""),[category,setCategory]=useState("all");
 const [favorites,setFavorites]=useState<string[]>(()=>{
  try{
   const stored=JSON.parse(localStorage.getItem("mbr-ledger-favorites")??"[]");
   return Array.isArray(stored)?stored.filter(k=>typeof k==="string"&&Object.prototype.hasOwnProperty.call(statisticRegistry,k)):[];
  }catch{return [];}
 });
 const [hover,setHover]=useState<Hover>();
 const [hoverHand,setHoverHand]=useState("");
 const [previewOutcome,setPreviewOutcome]=useState<Outcome>("hits");
 const grace=useRef<ReturnType<typeof setTimeout>|undefined>(undefined);
 const cache=useRef(new Map<string,unknown>()).current;
 useEffect(()=>{if(!active){clearTimeout(grace.current);setHover(undefined);setHoverHand("");}},[active]);
 const clearGrace=()=>clearTimeout(grace.current);
 const leave=()=>{clearGrace();grace.current=setTimeout(()=>{setHover(undefined);setHoverHand("");},280);};
 useEffect(()=>()=>{clearTimeout(grace.current);},[]);
 useEffect(()=>{
  const key=(e:KeyboardEvent)=>{if(e.key==="Escape"){setHover(undefined);setHoverHand("");}};
  const outside=(e:PointerEvent)=>{clearGrace();if(e.target instanceof Element&&!e.target.closest(".profile-hover,.profile-hand-popover,.profile-pinned-matrix,[data-profile-cell]")){setHover(undefined);setHoverHand("");}};
  window.addEventListener("keydown",key);document.addEventListener("pointerdown",outside,true);
  return ()=>{window.removeEventListener("keydown",key);document.removeEventListener("pointerdown",outside,true);};
 },[]);
 function pin(pick:ProfilePick,hand="",mode:Outcome="hits"){
  clearGrace();setHover(undefined);setHoverHand("");setFocus({pick,hand,mode});bump(n=>n+1);
 }
 function preview(pick:ProfilePick,el:HTMLElement){
  clearGrace();
  if(pinned?.stat===pick.stat&&pinned.position===pick.position){setHover(undefined);return;}
  const r=el.getBoundingClientRect();
  const x=r.right+380<innerWidth?r.right+4:Math.max(6,r.left-375);
  const y=Math.max(6,Math.min(innerHeight- Math.min(435,innerHeight-12)-6,r.top-14));
  setHover(undefined);grace.current=setTimeout(()=>{setPreviewOutcome("hits");setHoverHand("");setHover({pick,x,y});},550);
 }
 if(!d)return null;
 const snapshot=d;
 const rows=d.positions.filter(r=>!chosen.length||chosen.includes(r.position)).sort((a,b)=>profilePositionOrder.indexOf(a.position)-profilePositionOrder.indexOf(b.position));
 function cell(stat:string,pos?:string) {
  const bag=pos?rows.find(row=>row.position===pos)?.counts:snapshot.stats;
  const [hits,opps]=bag?.[stat]??[0,0],pick={stat,position:pos};
  const request=cellRequest(query,pick);
  return <button type="button" {...leakCell(leakSource(stat,request,[hits,opps],pos))} className={"profile-value"+(opps?"":" quiet")+(pinned?.stat===stat&&pinned.position===pos?" selected":"")}
   data-profile-cell={stat} data-profile-cell-position={pos??"total"} aria-label={statName(stat)+" · "+(pos??t("Total"))+" · "+rate(hits,opps)+" · "+hits+"/"+opps}
   data-stat-tooltip={frequencyHelp(stat,hits,opps)} onPointerEnter={e=>preview(pick,e.currentTarget)} onPointerLeave={leave} onFocus={e=>preview(pick,e.currentTarget)} onBlur={leave}
   style={{"--fill":(opps?100*hits/opps:0)+"%"} as React.CSSProperties}
   onClick={()=>pin(pick)}>{opps?rate(hits,opps):"–"}</button>;
 }
 const previewMatrix=hover?cellRequest(query,hover.pick):undefined;
 const columns=rows.map(r=>r.position);
 const needle=search.toLowerCase().replace(/[\s-]/g,"");
 function matches(k:string){
  return [k,statName(k),k.replace(" vs "," to ")].some(s=>s.toLowerCase().replace(/[\s-]/g,"").includes(needle));
 }
 function star(k:string){
  const on=favorites.includes(k);
  return <button className="stat-star" aria-label={t("Favorites")+" · "+statName(k)} aria-pressed={on} onClick={()=>{
   const next=on?favorites.filter(x=>x!==k):[...favorites,k];
   setFavorites(next);
   try{localStorage.setItem("mbr-ledger-favorites",JSON.stringify(next));}catch{/* session only */}
  }}>{on?"★":"☆"}</button>;
 }
 const visible=(k:string)=>matches(k)&&(!hideEmpty||!!needle||category==="favorites"||!!snapshot.stats[k]?.[1]);
 function ledger(groups:typeof profileGroups,positions:boolean,lane=""){

  const cols=positions?columns:[];
  const parts=groups.map(g=>({...g,stats:g.stats.filter(k=>statisticRegistry[k]&&visible(k))})).filter(g=>g.stats.length);
  if(!parts.length&&!(lane==="opening"&&!needle))return null;
  return <div className={"ledger-lane "+lane}>
   {lane&&<h3>{lane==="opening"?<Layers/>:<Shuffle/>}{t(lane==="opening"?"Opening & defense":"Re-raises & all-ins")}</h3>}
   <table className="profile-table">
   <thead><tr><th>{t("Statistic")}</th><th>{t("Total")}</th>{cols.map(pos=><th key={pos}>{pos}</th>)}</tr></thead>
   {parts.map(g=><tbody key={g.title}>
    <tr className="profile-group-header"><th colSpan={cols.length+2}>{t(g.title)}</th></tr>
    {g.stats.map(k=><tr key={k}><th scope="row">{star(k)}<button onClick={()=>pin({stat:k})}>{statName(k)}</button></th>
     <td>{cell(k)}</td>{cols.map(pos=><td key={pos}>{cell(k,pos)}</td>)}</tr>)}
   </tbody>)}
   {lane==="opening"&&!needle&&<tbody className="position-results">
    <tr className="profile-group-header"><th colSpan={cols.length+2}>{t("Results by position")}</th></tr>
    {(["n","rate","adjusted"] as const).map(key=>{
     const title=key==="n"?t("Hands"):key==="rate"?"BB/100":"EV BB/100";
     const total={n:snapshot.n,rate:snapshot.summary.bb100,adjusted:snapshot.summary.evbb100,position:undefined};
     return <tr key={key}><th scope="row">{title}</th>{[total,...rows].map(r=>{
      const v=r[key],pick={stat:"@sample",position:r.position};
      return <td key={r.position??"total"}><button aria-label={title+" · "+labelOf(pick)}
       className={key==="n"?"":resultTone(v)} onClick={()=>pin(pick)}>
       {key==="n"?fmt(r.n):!r.n||v==null?"–":fmt(v,2,true)}
      </button></td>;
     })}</tr>;
    })}
   </tbody>}
  </table></div>;
 }
 const pre=profileGroups.filter(g=>g.positions);
 const post=profileGroups.filter(g=>!g.positions);
 const streets=["Flop","Turn","River"];
 const patterns=[
  ["C-Bet",...streets.map(s=>s+" cbet")],
  ["Fold vs C-Bet","Fold vs flop cbet","Fold vs Turn cbet","Fold vs River cbet"],
  ...[["Bet","bet"],["Raise","raise"],["Fold vs bet","fold facing wager"],["Check-raise","check-raise"]].map(([label,suffix])=>[label,...streets.map(s=>s+" "+suffix)]),
 ];
 const extra=post.flatMap(g=>g.stats).filter(k=>!patterns.some(row=>row.slice(1).includes(k)));
 const blocks=[
  {title:"Postflop lines",stats:extra.filter(k=>STATS[k]?.group!=="Showdown")},
  {title:"Showdown",stats:extra.filter(k=>STATS[k]?.group==="Showdown")}
 ];
 const section=search?"all":category;
 const group=(title:string,stats:string[])=>({title,stats,positions:true});
 const opening=[
  group("First actions",pre.slice(0,3).flatMap(g=>g.stats)),pre[3],pre[4]
 ];
 const pressure=[
  group("Re-raises",["3bet","4bet","Squeeze","Raise"]),
  group("Facing a re-raise",pre[5].stats.filter(k=>k.includes(" vs "))),pre[6],pre[7]
 ];
 const all=section==="all";
 return <div aria-label={t(stage==="rush"?"Rush statistics":"Final statistics")} className={"pp pro-profile interactive-profile ledger"+(pinned?" investigating":"")}>
  <div className="profile-scope">{controls}
   <div className="profile-summary">
    <button className="profile-summary-value" onClick={()=>pin({stat:"@sample"})} onPointerEnter={e=>preview({stat:"@sample"},e.currentTarget)} onPointerLeave={leave}>{t("Hands")} <b>{fmt(d.n)}</b></button>
    <button className="profile-summary-value" onClick={()=>pin({stat:"@sample"})}>BB/100 <b className={resultTone(d.summary.bb100)}>{!d.n||d.summary.bb100==null?"—":fmt(d.summary.bb100,2,true)}</b></button>
    <button className="profile-summary-value" onClick={()=>pin({stat:"@sample"})}>EV BB/100 <b className={resultTone(d.summary.evbb100)}>{!d.n||d.summary.evbb100==null?"—":fmt(d.summary.evbb100,2,true)}</b></button>
   </div>
   {!!d.summary.unresolved&&<span className="profile-coverage" data-stat-tooltip={t("Partial or unresolved EV:")+" "+fmt(d.summary.unresolved)+" / "+fmt(d.n)+" · "+t("Missing numerical EV")+": "+fmt(d.summary.missing_numeric??0)+" · "+t("Missing EV status")+": "+fmt(d.summary.missing_status??0)}>{t("Partial or unresolved EV:")} {fmt(d.summary.unresolved)}</span>}
  </div>
  <div className="profile-stat-pane">
   <div className="ledger-tools">
    {(["all","pre","post","favorites"] as const).map((id,i)=><button key={id} aria-pressed={section===id} onClick={()=>{setCategory(id);setSearch("");}}>
     {t(["All","Preflop","Postflop","Favorites"][i])}</button>)}
    <label className="stat-search"><Search size={15}/><input type="search" value={search} onChange={e=>setSearch(e.target.value)} placeholder={t("Find stat")} aria-label={t("Find stat")}/></label>
    <label className="hide-empty"><input type="checkbox" checked={hideEmpty} disabled={!!needle||section==="favorites"} onChange={e=>setHideEmpty(e.target.checked)}/>{t("Hide empty rows")}</label>
   </div>
   {storageError&&<span role="alert">{t("Cannot save spot")}</span>}
   {shortcuts.length>0&&<div className="spot-list">
    {shortcuts.map((s,i)=><span key={s.name}>
     <button title={t("Apply to active sample")} onClick={()=>{setFocus(s);bump(n=>n+1);setSearch("");setCategory("all");}}>{s.name}</button>
     <button aria-label={t("Delete")+" "+s.name} onClick={()=>store(shortcuts.filter((_,k)=>k!==i))}>×</button>
    </span>)}
   </div>}
   {!d.n&&<p>{t("No hands match the current filters.")}</p>}
   <div ref={table} className="profile-stat-scroll">
    {section==="favorites"&&!favorites.length&&<p>{t("Mark rows with ☆ to build your own table.")}</p>}
    {needle&&!profileGroups.some(g=>g.stats.some(matches))&&<p>{t("No matching stats")}</p>}
    {section==="favorites"&&ledger([group("Favorites",favorites)],true)}
    {(all||section==="pre")&&ledger(opening,true,"opening")}
    {(all||section==="pre")&&ledger(pressure,true,"pressure")}
    {(all||section==="post")&&(!needle||post.some(g=>g.stats.some(matches)))&&<div className="post-lane">
     <h3><ChartNoAxesColumn/>{t("Postflop")}</h3>
     {needle?ledger(post,false):<>
      <table className="profile-table street-grid">
       <thead><tr><th>{t("Action")}</th>{streets.map(s=><th key={s}>{t(s)}</th>)}</tr></thead>
       <tbody>{patterns.filter(row=>row.slice(1).some(visible)).map(([label,...stats])=><tr key={label}>
        <th scope="row">{t(label)}</th>{stats.map(k=><td key={k}>{star(k)}{cell(k)}</td>)}
       </tr>)}</tbody>
      </table>
      {blocks.map(g=>g.stats.some(visible)&&<section className="line-stats" key={g.title}>
       <h4>{t(g.title)}</h4>
       {g.stats.filter(visible).map(k=>{
        const [h,o]=snapshot.stats[k]??[0,0];
        return <div key={k}>{star(k)}<button onClick={()=>pin({stat:k})}>{statName(k)}</button>
         <small>{o?fmt(h)+" / "+fmt(o):""}</small>{cell(k)}</div>;
       })}
      </section>)}
     </>}
     {!needle&&<details className="activity-counts" open><summary>{t("Aggression")}</summary><Aggression query={query} cache={cache}/></details>}
    </div>}
   </div>
  </div>
  {focus&&<Inspector save={save} key={revision} {...focus} query={query} change={pick=>setFocus({...focus,pick})} close={()=>setFocus(undefined)} openReplay={openReplay}/>}
  {hover&&previewMatrix&&createPortal(<div className={"profile-hover"+(hoverHand?" with-hands":"")} role="region" aria-label={t("Matrix preview")} style={{left:hover.x,top:hover.y,maxWidth:innerWidth-hover.x-5}}
   onPointerEnter={clearGrace} onPointerLeave={leave}>
    <div className="profile-hover-main"><div className="profile-detail-head"><b>{labelOf(hover.pick)}</b><button className="btn" onClick={()=>pin(hover.pick)}>{t("Pin detail")}</button></div>
     <DetailMatrix matrix={previewMatrix} pick={hover.pick} cache={cache} delayed holding={hoverHand} onHover={setHoverHand} onChoose={h=>pin(hover.pick,h,previewOutcome)}/>
    </div>
    {hoverHand&&<div className="profile-hover-hands">{!sampleMode(hover.pick.stat)&&<OutcomeButtons outcome={previewOutcome} onChange={setPreviewOutcome}/>}
      <ProfileHands key={JSON.stringify([previewMatrix,hoverHand,previewOutcome])} preview matrix={previewMatrix} holding={hoverHand} outcome={previewOutcome} cache={cache} openReplay={(id,stage,selection)=>{pin(hover.pick,hoverHand,previewOutcome);openReplay(id,stage,selection);}} onPin={()=>pin(hover.pick,hoverHand,previewOutcome)}/></div>}
   </div>,document.querySelector(".desktop-workspace")??document.body)}
 </div>;
}
