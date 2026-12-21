import type {ViewControls} from "./ProfileViews";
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
import {cellRequest,selectCell,stealResponses,type ProfilePick,type ProfileQuery,type Outcome} from "./profileInteraction";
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
  {!d?.value?<span>{d?.error??t("Loading recorded action counts…")}</span>:<table><thead><tr>{["Street","Aggressive","Calls","Actions","Factor","Action share"].map(k=><th key={k}>{t(k)}</th>)}</tr></thead>
  <tbody>{Object.entries(d.value).map(([k,v])=><tr key={k}><th>{t(k)}</th><td>{v.aggressive}</td><td>{v.calls}</td><td>{v.actions}</td><td>{v.factor==null?"—":fmt(v.factor,2)}</td><td>{frequency(v.share===null?null:v.share*100,2)}</td></tr>)}</tbody></table>}
 </div>;
}
function ContextControls({pick,stage,local,setLocal}:{pick:ProfilePick;stage:string;local:ProfileQuery;setLocal:(p:ProfileQuery)=>void}){
 const defense=stealResponses.includes(pick.stat);
 const spec=templatesFor(stage).find(f=>f.id===(defense?"blind":familyOf(pick.stat)));
 const [axis,setAxis]=useState(defense?"opener":"depth");
 const axes=spec?.axes??[];
 const options:Record<string,[string,string[][]]>={
  ...(!pick.position?{position:["Hero position",positions] as [string,string[][]]}:{}),
  depth:["Profile stack band",depthOptions],
  seats:["Players dealt in",Array.from({length:stage==="final"?8:4},(_,i)=>[String(i+2),String(i+2)])],
  pot:["Pot type",[["unraised","Unraised"],["single","Single-raised pot"],["threebet","3-bet pot"],["fourbet","4-bet pot"]]],
 };
 if(sampleMode(pick.stat))options.result=["Results",[["showdown","Showdown"],["non_showdown","Non-showdown"],["unknown","Unclassified"]]];
 if(axes.includes("opener")||spec?.controls.includes("opponent"))options.opener=["First raiser position",positions];
 if(axes.includes("aggressor"))options.aggressor=["Decision aggressor",positions];
 if(pick.stat.includes("direct push")){options.pusher=["Direct pusher position",positions];options.push_depth=["Direct shove effective stack",depthOptions];}
 if(spec?.controls.includes("sizing"))options.sizing=["Open size",[["small","≤2.25 BB"],["medium",">2.25–3 BB"],["large",">3 BB"]]];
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
  {(spec?.id==="blind"||spec?.id==="cold"||spec?.id==="three")&&<label className="profile-direct" title={t("First-in raise with no intervening calls or raises")}><input type="checkbox" checked={local.direct===true} onChange={e=>{const next={...local};if(e.target.checked)next.direct=true;else delete next.direct;setLocal(next);}}/>{t("Direct response")}</label>}
  {Object.keys(local).filter(k=>k!=="context_stat"&&k!=="direct").map(k=><button type="button" className="profile-filter-chip" key={k} onClick={()=>{const next={...local};delete next[k];if(k==="aggressor")delete next.context_stat;if(k==="street")delete next.relative;setLocal(next);}}>{t(options[k]?.[0]??k)+" · "+t(options[k]?.[1].find(([v])=>v===local[k])?.[1]??String(local[k]))} ×</button>)}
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

export function PlayerProfile({data:d,stage,chosen,query,openReplay,active=true,view,change}:ViewControls&{data:Snapshot;stage:string;chosen:string[];query:ProfileQuery;openReplay:OpenReplay;active?:boolean}) {
 const {pinned,holding,outcome,local,advanced,search,expanded}=view;
 const setHolding=(holding:string)=>change({...view,holding});
 const setOutcome=(outcome:Outcome)=>change({...view,outcome});
 const setAdvanced=(advanced?:CBetMode)=>change({...view,advanced});
 const term=search.trim().toLowerCase();
 const matches=(label:string)=>!term||label.toLowerCase().includes(term);
 const groups=profileGroups.map(group=>({...group,stats:group.stats.filter(stat=>
   statisticRegistry[stat] && (matches(stat)||matches(statName(stat))||matches(group.title)||matches(t(group.title))))})).filter(g=>g.stats.length);
 const [hover,setHover]=useState<Hover>();
 const [hoverHand,setHoverHand]=useState("");
 const [pinnedHover,setPinnedHover]=useState("");
 const [previewOutcome,setPreviewOutcome]=useState<Outcome>("hits");
 const grace=useRef<ReturnType<typeof setTimeout>|undefined>(undefined),handGrace=useRef<ReturnType<typeof setTimeout>|undefined>(undefined);
 const cache=useRef(new Map<string,unknown>()).current;
 const pinnedMatrixRef=useRef<HTMLDivElement>(null);
 useEffect(()=>{if(!active){setHover(undefined);setHoverHand("");setPinnedHover("");}},[active]);
 const clearGrace=()=>clearTimeout(grace.current);
 const leave=()=>{clearGrace();grace.current=setTimeout(()=>{setHover(undefined);setHoverHand("");},280);};
 const clearHand=()=>clearTimeout(handGrace.current);
 const leaveHand=()=>{clearHand();handGrace.current=setTimeout(()=>setPinnedHover(""),260);};
 useEffect(()=>()=>{clearTimeout(grace.current);clearTimeout(handGrace.current);},[]);
 useEffect(()=>{
  const key=(e:KeyboardEvent)=>{if(e.key==="Escape"){setHover(undefined);setHoverHand("");setPinnedHover("");}};
  const outside=(e:PointerEvent)=>{if(e.target instanceof Element&&!e.target.closest(".profile-hover,.profile-hand-popover,.profile-pinned-matrix,[data-profile-cell]")){setHover(undefined);setHoverHand("");setPinnedHover("");}};
  window.addEventListener("keydown",key);document.addEventListener("pointerdown",outside,true);
  return ()=>{window.removeEventListener("keydown",key);document.removeEventListener("pointerdown",outside,true);};
 },[]);
 function pin(pick:ProfilePick,hand="",mode:Outcome="hits"){
  clearGrace();clearHand();change(selectCell(view,pick,hand,mode));setPinnedHover("");setHover(undefined);setHoverHand("");
 }
 function preview(pick:ProfilePick,el:HTMLElement){
  clearGrace();
  if(pinned?.stat===pick.stat&&pinned.position===pick.position){setHover(undefined);return;}
  const r=el.getBoundingClientRect();
  const x=r.right+395<=innerWidth?r.right+5:Math.max(6,r.left-395);
  const y=Math.max(6,Math.min(innerHeight- Math.min(435,innerHeight-12)-6,r.top-14));
  setPreviewOutcome("hits");setHoverHand("");setHover({pick,x,y});
 }
 const rows=d.positions.filter(r=>!chosen.length||chosen.includes(r.position)).sort((a,b)=>profilePositionOrder.indexOf(a.position)-profilePositionOrder.indexOf(b.position));
 function cell(stat:string,pos?:string) {
  const bag=pos?rows.find(row=>row.position===pos)?.counts:d.stats;
  const [hits,opps]=bag?.[stat]??[0,0],pick={stat,position:pos};
  const request=cellRequest(query,pick);
  return <button type="button" {...leakCell(leakSource(stat,request,[hits,opps],pos))} className={"profile-value"+(opps?"":" quiet")+(pinned?.stat===stat&&pinned.position===pos?" selected":"")}
   data-profile-cell={stat} data-profile-cell-position={pos??"total"} aria-label={statName(stat)+" · "+(pos??t("Total"))+" · "+rate(hits,opps)+" · "+hits+"/"+opps}
   data-stat-tooltip={frequencyHelp(stat,hits,opps)} onPointerEnter={e=>preview(pick,e.currentTarget)} onPointerLeave={leave} onFocus={e=>preview(pick,e.currentTarget)} onBlur={leave}
   onClick={()=>pin(pick)}>{d.n?rate(hits,opps):"—"}</button>;
 }
 const matrix=pinned?cellRequest(query,pinned,local):undefined;
 const previewMatrix=hover?cellRequest(query,hover.pick,selectCell(view,hover.pick).local):undefined;
 const pinnedRect=pinnedMatrixRef.current?.getBoundingClientRect();
 const advancedQuery=matrix?Object.fromEntries(Object.entries(matrix).filter(([k])=>k!=="stat")):{};
 const cbetFamily=pinned&&familyOf(pinned.stat);
 const modes:CBetMode[]=cbetFamily==="cbet"?["hero","vs"]:cbetFamily==="vscbet"?["vs"]:cbetFamily==="delay"?["missed"]: [];
 const columns=rows.map(r=>r.position);
 return <div className={"pp pro-profile interactive-profile"+(pinned?" has-detail":"")+(pinned&&expanded?" profile-expanded":"")} aria-label={t(stage==="final"?"Final statistics":"Rush statistics")}>
  <div className="profile-stat-pane">
   <div className="profile-summary">
    <button className="profile-summary-value" onClick={()=>pin({stat:"@sample"})} onPointerEnter={e=>preview({stat:"@sample"},e.currentTarget)} onPointerLeave={leave}>{t("Hands")} <b>{fmt(d.n)}</b></button>
    <button className="profile-summary-value" onClick={()=>pin({stat:"@sample"})}>BB/100 <b className={resultTone(d.summary.bb100)}>{!d.n||d.summary.bb100==null?"—":fmt(d.summary.bb100,2,true)}</b></button>
    <button className="profile-summary-value" onClick={()=>pin({stat:"@sample"})}>EV BB/100 <b className={resultTone(d.summary.evbb100)}>{!d.n||d.summary.evbb100==null?"—":fmt(d.summary.evbb100,2,true)}</b></button>
   </div>
   {!!d.summary.unresolved&&<span className="profile-coverage" data-stat-tooltip={t("Partial or unresolved EV:")+" "+fmt(d.summary.unresolved)+" / "+fmt(d.n)+" · "+t("Missing numerical EV")+": "+fmt(d.summary.missing_numeric??0)+" · "+t("Missing EV status")+": "+fmt(d.summary.missing_status??0)}>{t("Partial or unresolved EV:")} {fmt(d.summary.unresolved)}</span>}
   {!d.n&&<p>{t("No hands match the current filters.")}</p>}
   <input type="search" className="profile-find" aria-label={t("Find statistic")} placeholder={t("Find statistic")} value={search} onChange={e=>change({...view,search:e.target.value})}/>
   {!groups.length&&!matches(t("Aggression"))&&<p>{t("No matching statistics")}</p>}
   <div className="profile-stat-scroll"><table className="profile-table">
    <thead><tr><th>{t("Statistic")}</th><th>{t("Total")}</th>{columns.map(pos=><th key={pos}>{pos}</th>)}</tr></thead>
    {groups.map(group=><tbody key={group.title}><tr className="profile-group-header"><th colSpan={columns.length+2}>{t(group.title)}</th></tr>
      {group.stats.map(stat=><tr key={stat}><th scope="row">{statName(stat)}</th><td>{cell(stat)}</td>{columns.map(pos=><td key={pos}>{group.positions?cell(stat,pos):"·"}</td>)}</tr>)}
    </tbody>)}
    {matches(t("Aggression"))&&<tbody><tr className="profile-group-header"><th colSpan={columns.length+2}>{t("Aggression")}</th></tr><tr><td colSpan={columns.length+2}><Aggression query={query} cache={cache}/></td></tr></tbody>}
   </table></div>
  </div>
  <div role="region" className="profile-detail-pane" aria-label={t("Pinned detail")}>
   {!pinned||!matrix?<div className="profile-empty"><b>{t("Interactive detail")}</b><p>{t("Hover over a statistic to preview its matrix. Click to pin it, then choose a starting hand.")}</p><button className="btn" onClick={()=>pin({stat:"@sample"})}>{t("Hands in this selection")}</button>
    {columns.includes("BB")&&<button className="btn" onClick={()=>change({...view,pinned:{stat:"Fold vs Steal",position:"BB"},local:{opener:"BTN",direct:true},outcome:"opportunities",holding:"",search:"Steal"})}>{t("BB vs BTN · all decisions facing a steal")}</button>}
    </div>:<>
    <div className="profile-detail-head"><strong>{labelOf(pinned)}</strong>
     <button className="btn" aria-pressed={expanded} onClick={()=>change({...view,expanded:!expanded})}>{t(expanded?"Show statistics":"Expand detail")}</button><button className="btn" onClick={()=>{change({...view,pinned:undefined,local:{},holding:"",advanced:undefined,expanded:false});setHover(undefined);setPinnedHover("");}}>{t("Close detail")}</button></div>
    <ContextControls key={labelOf(pinned)} pick={pinned} stage={stage} local={local} setLocal={v=>{change({...view,local:v,holding:""});setPinnedHover("");}}/>
    {sampleMode(pinned.stat)&&<SampleResults query={matrix} cache={cache}/>}
    {!sampleMode(pinned.stat)&&<OutcomeButtons outcome={outcome} onChange={setOutcome}/>}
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
   </>}
  </div>
  {hover&&previewMatrix&&createPortal(<div className={"profile-hover"+(hoverHand?" with-hands":"")} role="region" aria-label={t("Matrix preview")} style={{left:hover.x,top:hover.y,maxWidth:innerWidth-hover.x-6}}
   onPointerEnter={clearGrace} onPointerLeave={leave}>
    <div className="profile-hover-main"><div className="profile-detail-head"><b>{labelOf(hover.pick)}</b><button className="btn" onClick={()=>pin(hover.pick)}>{t("Pin detail")}</button></div>
     <DetailMatrix matrix={previewMatrix} pick={hover.pick} cache={cache} delayed holding={hoverHand} onHover={setHoverHand} onChoose={h=>pin(hover.pick,h,previewOutcome)}/>
    </div>
    {hoverHand&&<div className="profile-hover-hands">{!sampleMode(hover.pick.stat)&&<OutcomeButtons outcome={previewOutcome} onChange={setPreviewOutcome}/>}
      <ProfileHands key={JSON.stringify([previewMatrix,hoverHand,previewOutcome])} preview matrix={previewMatrix} holding={hoverHand} outcome={previewOutcome} cache={cache} openReplay={(id,stage,selection)=>{pin(hover.pick,hoverHand,previewOutcome);openReplay(id,stage,selection);}} onPin={()=>pin(hover.pick,hoverHand,previewOutcome)}/></div>}
   </div>,document.querySelector(".desktop-workspace")??document.body)}
 </div>;
}
