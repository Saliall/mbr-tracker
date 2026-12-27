import {StrategyEntry} from "./StrategyComparison";
import {useEffect,useRef,useState} from "react";
import {createPortal} from "react-dom";
import {leakCell,leakSource} from "./leakSource";
import {frequency,frequencyHelp,STATS} from "./StatInfo";
import {t,getLanguage} from "./i18n";
import {BookOpenText,CornerDownRight,Layers3,Pin,PinOff} from "lucide-react";
import {fmt,resultTone} from "./Analytics";
import type {Snapshot,OpenReplay} from "./Explorer";
import {familyOf,templatesFor,rateKeys,statisticRegistry,type CBetMode} from "./popupConfig";
import {StatMatrix,type StatData} from "./StatDetail";
import {usePopupQuery} from "./popupQuery";
import {cellRequest,type ProfilePick,type ProfileQuery,type Outcome} from "./profileInteraction";
import {StatisticsPopup,type PopupStart} from "./StatisticsPopup";
import {profileGroups,profilePositionOrder,finalTableOnly} from "./profileLayout";
import {reportsFor,type ReportLink,type Destination} from "./statReports";
import type {Filters} from "./data";
import {TournamentOverview} from "./Tournaments";
import {lookup,exactStat,searchStreet} from "./statSearch";
import {previewAnchor} from "./profileNavigation";
import {ProfileHands} from "./ProfileHands";
import {CBetAnalytics} from "./CBetAnalytics";
import "./PlayerProfile.css";

import {smallSample} from "./comparisonModel";
export {smallSample};
export const statName=(key:string)=>t(STATS[key]?.label??key);
const rate=(h:number,o:number)=>frequency(o?100*h/o:null,1,"∅");
const labelOf=(pick:ProfilePick)=> (pick.stat==="@sample"?t("Hands"):statName(pick.stat))+" · "+(pick.position??t("Total"));
const depthOptions=[["under10","<10 BB"],["mid10","10–<20 BB"],["mid20","20–<40 BB"],["over40","40+ BB"]];
const positions=profilePositionOrder.map(p=>[p,p]);
const sampleMode=(stat:string)=>stat==="@sample";
type Hover={pick:ProfilePick;anchor:ReturnType<typeof previewAnchor>};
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
  {!!(local.relative||local.street)&&<small className="muted local-scope-explanation">{t(local.relative?"Hand-level filter: any Hero decision in this position on the selected street qualifies. For a particular action use Advanced hand filters or C-Bet analysis.":"Position street chooses the context for IP/OOP; by itself it does not require Hero to see that street.")}</small>}
  {(spec?.id==="blind"||spec?.id==="cold"||spec?.id==="three")&&<label className="profile-direct"><input type="checkbox" checked={local.direct===true} onChange={e=>{const next={...local};if(e.target.checked)next.direct=true;else delete next.direct;setLocal(next);}}/>{t("Direct response")}</label>}
  {Object.keys(local).filter(k=>k!=="context_stat").map(k=><button type="button" className="profile-filter-chip" key={k} onClick={()=>{const next={...local};delete next[k];if(k==="aggressor")delete next.context_stat;if(k==="street")delete next.relative;setLocal(next);}}>{t(options[k]?.[0]??"Direct response")}: {t(options[k]?.[1].find(([v])=>v===local[k])?.[1]??String(local[k]))} ×</button>)}
 </div>;
}

function DetailMatrix({matrix,pick,cache,onChoose,onHover,holding,delayed=false}:{matrix:ProfileQuery;pick:ProfilePick;cache:Map<string,unknown>;onChoose:(h:string)=>void;onHover:(h:string)=>void;holding?:string;delayed?:boolean}){
 const result=usePopupQuery<StatData>("night_stat_detail",matrix,cache,delayed?180:0);
 const d=result?.value;
 return <div className="profile-matrix-box" data-profile-stat={pick.stat} data-profile-position={pick.position??"total"}>
  {!d?<p role={result?.error?"alert":"status"}>{result?.error??t("Loading opportunities…")}</p>:<>
   <div className="profile-matrix-caption">{sampleMode(pick.stat)?<b>{fmt(d.known_hands)} / {fmt(d.seen)} {t("Hands")}</b>:<><b tabIndex={0} data-stat-tooltip={frequencyHelp(pick.stat,d.hits,d.opportunities)}>{rate(d.hits,d.opportunities)}</b><span>{d.opportunities>0&&d.opportunities<smallSample?t("Small sample"):""}</span></>}
    <span title={t("Unknown or showdown-only cards are excluded from the matrix. This is not an opponent range.")}>{fmt(d.known_hands)} / {fmt(d.seen)} {t("Known cards")}</span></div>
   <StatMatrix compact data={d} distribution={sampleMode(pick.stat)} onHand={onChoose} onHoverHand={onHover} selectedHand={holding} leakQuery={matrix}/>
   {!sampleMode(pick.stat)&&<div className="profile-matrix-legend"><span>{t("Action frequency")}</span><span>0%</span><i aria-hidden="true">{[0,25,50,75,100].map(n=><b key={n} style={{"--sample":n+"%"} as React.CSSProperties}/>)}</i><span>100%</span><span className="profile-no-observation">∅ {t("No known sample")}</span></div>}
   {!delayed&&<StrategyEntry key={JSON.stringify(matrix)} query={matrix}/>}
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
 return <div className="profile-outcomes" role="group" aria-label={t("Filter hand list")}><span className="profile-list-label">{t("Hand list")}</span>{([["hits","Event hands"],["opportunities","Opportunities"],["missed","Missed opportunities"]] as const).map(([id,label])=><button className="btn" key={id} aria-pressed={outcome===id} onClick={()=>onChange(id)}>{t(label)}</button>)}</div>;
}

export function PlayerProfile({onPin,data:d,stage,chosen,query,openReplay,active=true,initialStat,search,setSearch,filters,openReport,openFinal}:{onPin:(id?:string)=>void;openFinal:(stat:string)=>void;filters:Filters;openReport:(page:Destination)=>void;search:string;setSearch:(s:string)=>void;initialStat?:string;data:Snapshot;stage:string;chosen:string[];query:ProfileQuery;openReplay:OpenReplay;active?:boolean}) {
 const [counts,showCounts]=useState(false);
 const [pinned,setPinned]=useState<ProfilePick|undefined>(()=>initialStat?{stat:initialStat}:undefined),[holding,setHolding]=useState(""),[outcome,setOutcome]=useState<Outcome>("hits");
 const [local,setLocal]=useState<ProfileQuery>({});
 const [advanced,setAdvanced]=useState<CBetMode>();
 const [reportStreet,setReportStreet]=useState<number>();
 const [special,showSpecial]=useState<CBetMode|"places">();
 const reports=reportsFor(search);
 const [topic,setTopic]=useState<PopupStart>();
 const templates=templatesFor(stage);
 const exact=(id:string)=>exactStat(search,id,STATS[id]?.label??"",statName(id));
 const direct=(id:string)=>lookup(search,id,STATS[id]?.label??"",statName(id));
 const topics=search.trim()?templates.flatMap(spec=>{
   const ids=rateKeys(spec);
   const stat=ids.find(exact)??ids.find(direct);
   return stat||lookup(search,"",spec.title,t(spec.title),"таблица разбивка tables popup")?[{...spec,stat}]:[];
 }):[];
 function showTopic(family:string,stat?:string){
   clearTimeout(intent.current);setHover(undefined);setPinnedHover("");setTopic({family,stat});
 }
 function openLink(link:ReportLink){
  if(link==="matrix")pin({stat:"@sample"});
  else if(link==="hero"||link==="vs"||link==="missed"||link==="places"){
   setHover(undefined);clearTimeout(intent.current);setReportStreet(searchStreet(search));showSpecial(link);
   revealDetail();
  }else openReport(link);
 }
 const [hover,setHover]=useState<Hover>();
 const [hoverHand,setHoverHand]=useState("");
 const [pinnedHover,setPinnedHover]=useState("");
 const [previewOutcome,setPreviewOutcome]=useState<Outcome>("hits");
 const intent=useRef<ReturnType<typeof setTimeout>|undefined>(undefined);
 const detailPane=useRef<HTMLDivElement>(null),tableScroll=useRef<HTMLDivElement>(null);
 useEffect(()=>{
  clearTimeout(intent.current);setHover(undefined);setHoverHand("");
  if(tableScroll.current)tableScroll.current.scrollTop=0;
 },[search]);
 const ru=getLanguage()==="ru";
 function jumpGroup(title:string){setHover(undefined);const wrap=tableScroll.current,tr=Array.from(wrap?.querySelectorAll<HTMLTableRowElement>("[data-study-group]")??[]).find(row=>row.dataset.studyGroup===title);if(wrap&&tr){wrap.scrollTop+=tr.getBoundingClientRect().top-wrap.getBoundingClientRect().top-28;tr.focus({preventScroll:true});}}
 const grace=useRef<ReturnType<typeof setTimeout>|undefined>(undefined),handGrace=useRef<ReturnType<typeof setTimeout>|undefined>(undefined);
 const cache=useRef(new Map<string,unknown>()).current;
 const pinnedMatrixRef=useRef<HTMLDivElement>(null);
 useEffect(()=>{if(!active){clearTimeout(intent.current);setHover(undefined);setHoverHand("");setPinnedHover("");}},[active]);
 const clearGrace=()=>clearTimeout(grace.current);
 const leave=()=>{clearTimeout(intent.current);clearGrace();grace.current=setTimeout(()=>{setHover(undefined);setHoverHand("");},280);};
 const clearHand=()=>clearTimeout(handGrace.current);
 const leaveHand=()=>{clearHand();handGrace.current=setTimeout(()=>setPinnedHover(""),260);};
 useEffect(()=>()=>{clearTimeout(intent.current);clearTimeout(grace.current);clearTimeout(handGrace.current);},[]);
 useEffect(()=>{
  const key=(e:KeyboardEvent)=>{if(e.key==="Escape"){clearTimeout(intent.current);setHover(undefined);setHoverHand("");setPinnedHover("");}};
  const outside=(e:PointerEvent)=>{if(e.target instanceof Element&&!e.target.closest(".profile-hover,.profile-hand-popover,.profile-pinned-matrix,[data-profile-cell]")){clearTimeout(intent.current);setHover(undefined);setHoverHand("");setPinnedHover("");}};
  window.addEventListener("keydown",key);document.addEventListener("pointerdown",outside,true);
  return ()=>{window.removeEventListener("keydown",key);document.removeEventListener("pointerdown",outside,true);};
 },[]);
 function revealDetail(){
  if(detailPane.current)detailPane.current.scrollTop=0;
  if(matchMedia("(max-width:820px)").matches)
   requestAnimationFrame(()=>detailPane.current?.scrollIntoView({block:"start"}));
 }
 function pin(pick:ProfilePick,hand="",mode:Outcome="hits"){
  onPin(pick.stat);revealDetail();
  showSpecial(undefined);clearTimeout(intent.current);clearGrace();clearHand();setPinned(pick);setHolding(hand);setOutcome(mode);setLocal({});setAdvanced(undefined);setPinnedHover("");setHover(undefined);setHoverHand("");
 }
 // A floating replay keeps its source workspace mounted. A fresh link from
 // Overview should open its requested statistic even in that retained profile;
 // ordinary navigation back to the profile preserves the existing pin.
 const previousEntry=useRef(initialStat);
 useEffect(()=>{
  if(initialStat&&initialStat!==previousEntry.current&&initialStat!==pinned?.stat)pin({stat:initialStat});
  previousEntry.current=initialStat;
 },[initialStat]);
 function preview(pick:ProfilePick,el:HTMLElement){
  clearTimeout(intent.current);clearGrace();
  if(!d.n||special||pinned?.stat===pick.stat&&pinned.position===pick.position){setHover(undefined);return;}
  const show=()=>{
   if(!el.isConnected)return;
   const anchor=previewAnchor(el.getBoundingClientRect(),innerWidth,innerHeight,pinned?detailPane.current?.getBoundingClientRect():undefined);
   setPreviewOutcome("hits");setHoverHand("");setHover({pick,anchor});
  };
  intent.current=setTimeout(show,350);
 }
 const rows=d.positions.filter(r=>!chosen.length||chosen.includes(r.position)).sort((a,b)=>profilePositionOrder.indexOf(a.position)-profilePositionOrder.indexOf(b.position));
 function cell(stat:string,pos?:string) {
  const bag=pos?rows.find(row=>row.position===pos)?.counts:d.stats;
  const [hits,opps]=bag?.[stat]??[0,0],pick={stat,position:pos};
  const request=cellRequest(query,pick);
  return <button type="button" {...leakCell(leakSource(stat,request,[hits,opps],pos))} className={"profile-value"+(opps?"":" quiet")+(pinned?.stat===stat&&pinned.position===pos?" selected":"")}
   data-profile-cell={stat} data-profile-cell-position={pos??"total"} aria-label={statName(stat)+" · "+(pos??t("Total"))+" · "+rate(hits,opps)+" · "+hits+"/"+opps}
   data-stat-tooltip={frequencyHelp(stat,hits,opps)} onPointerEnter={e=>preview(pick,e.currentTarget)} onPointerLeave={leave} onFocus={e=>preview(pick,e.currentTarget)} onBlur={leave}
   onClick={()=>pin(pick)} data-observed={opps>0}>
    {d.n?counts&&opps?<span className="fa-ratio">{fmt(hits)} / {fmt(opps)}</span>:rate(hits,opps):"—"}
    {opps>0&&<i className="fa-frequency" aria-hidden="true" style={{width:(100*hits/opps)+"%"}}/>}
   </button>;
 }
 const matrix=pinned?cellRequest(query,pinned,local):undefined;
 const previewMatrix=hover?cellRequest(query,hover.pick):undefined;
 const pinnedRect=pinnedMatrixRef.current?.getBoundingClientRect();
 const advancedQuery=matrix?Object.fromEntries(Object.entries(matrix).filter(([k])=>k!=="stat")):{};
 const cbetFamily=pinned&&familyOf(pinned.stat);
 const modes:CBetMode[]=cbetFamily==="cbet"?["hero","vs"]:cbetFamily==="vscbet"?["vs"]:cbetFamily==="delay"?["missed"]: [];
 const columns=rows.map(r=>r.position);
 const finalOnly=(stat:string)=>stage==="rush"&&finalTableOnly.has(stat)&&!d.stats[stat]?.[1];
 const groups=profileGroups.map(g=>({...g,stats:g.stats.filter(id=>statisticRegistry[id]&&(!finalOnly(id)||!!search.trim())&&lookup(search,id,STATS[id].label,statName(id),g.title,t(g.title),
     STATS[id].group,STATS[id].group==="Preflop"?"":"Postflop"))})).filter(g=>g.stats.length);
 if(search.trim()){
   // Keep related rows together, with the Enter target visible first.
   for(const g of groups)g.stats.sort((a,b)=>Number(exact(b))-Number(exact(a)));
   groups.sort((a,b)=>Number(exact(b.stats[0]))-Number(exact(a.stats[0])));
 }
 const showAggression=lookup(search,"Aggression",t("Aggression"));
 const reportRows=(reports.length>0||topics.length>0)&&<tbody className="report-links">
  <tr tabIndex={-1} data-study-group="reports" className="profile-group-header"><th colSpan={columns.length+2}>{ru?"Матрица и отчёты":"Matrix and reports"}</th></tr>
  {reports.map(([link,label,en])=><tr key={link}><td colSpan={columns.length+2}>
    <button className="stat-name-link" data-stat-link={link} data-report={link} onClick={()=>openLink(link)}>
      {ru?label:en}<CornerDownRight size={13}/>
    </button>
  </td></tr>)}
  {topics.map(spec=><tr key={spec.id}><td colSpan={columns.length+2}>
    <button className="stat-name-link" data-stat-link={spec.id} data-topic={spec.id} onClick={()=>showTopic(spec.id,spec.stat)}>
      {ru?"Таблица · ":"Table · "}{t(spec.title)}<CornerDownRight size={13}/>
    </button>
  </td></tr>)}
 </tbody>;
 function path(pick:ProfilePick){
  const pos=pick.position??(Array.isArray(query.chosen)&&query.chosen.length?query.chosen.join(", "):String(query.position||t("Total")));
  const depth=depthOptions.find(([id])=>id===query.profile_depth)?.[1];
  return [stage==="rush"?"Rush":"Final",sampleMode(pick.stat)?t("Hands"):statName(pick.stat),pos,depth].filter(Boolean).join(" · ");
 }
 return <>
 {topic&&<StatisticsPopup key={topic.family} start={topic} stage={stage} data={d} query={query}
   openReplay={openReplay} close={()=>setTopic(undefined)}/>}
 <div className="pp pro-profile interactive-profile study-profile" data-pinned={!!pinned||!!special} aria-label={t(stage==="final"?"Final statistics":"Rush statistics")}>
  <div className="profile-stat-pane">
   <div className="profile-summary">
    <button className="profile-summary-value" onClick={()=>pin({stat:"@sample"})} onPointerEnter={e=>preview({stat:"@sample"},e.currentTarget)} onPointerLeave={leave}>{t("Hands")} <b>{fmt(d.n)}</b></button>
    <button className="profile-summary-value" onClick={()=>pin({stat:"@sample"})}>BB/100 <b className={resultTone(d.summary.bb100)}>{!d.n||d.summary.bb100==null?"—":fmt(d.summary.bb100,2,true)}</b></button>
    <button className="profile-summary-value" onClick={()=>pin({stat:"@sample"})}>EV BB/100 <b className={resultTone(d.summary.evbb100)}>{!d.n||d.summary.evbb100==null?"—":fmt(d.summary.evbb100,2,true)}</b></button>
    <button className="fa-count" aria-pressed={counts} title={ru?"События / возможности":"Hits / opportunities"} onClick={()=>showCounts(!counts)}>{counts?"%":"n/N"}</button>
    <select className="btn study-topics" value="" aria-label={ru?"Таблицы по ситуациям":"Situation tables"} onChange={e=>showTopic(e.target.value)}>
      <option value="" disabled>{ru?"По ситуациям":"By situation"}</option>
      {templates.map(spec=><option key={spec.id} value={spec.id}>{t(spec.title)}</option>)}
    </select>
   </div>
   {!!d.summary.unresolved&&<span className="profile-coverage" data-stat-tooltip={t("Partial or unresolved EV:")+" "+fmt(d.summary.unresolved)+" / "+fmt(d.n)+" · "+t("Missing numerical EV")+": "+fmt(d.summary.missing_numeric??0)+" · "+t("Missing EV status")+": "+fmt(d.summary.missing_status??0)}>{t("Partial or unresolved EV:")} {fmt(d.summary.unresolved)}</span>}
   {!d.n&&<p>{t("No hands match the current filters.")}</p>}
   <div className="profile-stat-scroll" ref={tableScroll}><table className="profile-table" style={{"--study-cols":columns.length+1} as React.CSSProperties}>
    <colgroup><col className="study-stat-col"/>{Array.from({length:columns.length+1},(_,i)=><col key={i}/>)}</colgroup>
    <thead><tr><th>{t("Statistic")}</th><th>{t("Total")}</th>{columns.map(pos=><th key={pos}>{pos}</th>)}</tr></thead>
    {groups.map(group=><tbody key={group.title}><tr tabIndex={-1} data-study-group={group.title} className="profile-group-header"><th colSpan={columns.length+2}>{t(group.title)}</th></tr>
      {group.stats.map(stat=>finalOnly(stat)?<tr key={stat}>
       <td colSpan={columns.length+2}><button className="stat-name-link final-stat-link" data-stat-link={stat} data-final-stat={stat} data-exact={exact(stat)}
        onClick={()=>openFinal(stat)}>{statName(stat)}<span>{ru?"Открыть в Final →":"View in Final →"}</span></button></td>
      </tr>:<tr key={stat}><th scope="row"><button type="button" className="stat-name-link" data-stat-link={stat} data-exact={exact(stat)}
        data-stat-tooltip={frequencyHelp(stat,...(d.stats[stat]??[0,0]))} onClick={()=>pin({stat})}>{statName(stat)}</button></th><td>{cell(stat)}</td>{columns.map(pos=><td key={pos}>{cell(stat,pos)}</td>)}</tr>)}
    </tbody>)}
    {showAggression&&<tbody><tr tabIndex={-1} data-study-group="Aggression" className="profile-group-header"><th colSpan={columns.length+2}>{t("Aggression")}</th></tr><tr><td colSpan={columns.length+2}><Aggression query={query} cache={cache}/></td></tr></tbody>}
    {reportRows}
    {!groups.length&&!showAggression&&!reportRows&&<tbody><tr><td colSpan={columns.length+2}><div className="profile-search-empty" role="status">{t("No matching statistics")} <button className="btn" onClick={()=>setSearch("")}>{t("Clear search")}</button></div></td></tr></tbody>}
   </table></div>
  </div>
  <div ref={detailPane} role="region" className="profile-detail-pane" onPointerEnter={()=>{clearTimeout(intent.current);clearGrace();setHover(undefined);setHoverHand("");}} aria-label={t("Pinned detail")}>
   {special?<><button className="link catalog-back" onClick={()=>showSpecial(undefined)}>{ru?"← Вернуться к таблице":"← Return to table"}</button>
    {special==="places"?<>
      <p className="muted">{t("Cross-stage archive · Period and buy-in apply; hand-level filters do not.")}</p>
      <TournamentOverview stage="final" filters={filters} openArchive={()=>openReport("Tournaments")}/>
    </>:<CBetAnalytics key={special+String(reportStreet)} initialStreet={reportStreet} mode={special} query={query} cache={cache} openReplay={openReplay}/>}
   </>:!pinned||!matrix?<div className="profile-empty study-index">
      <div className="study-index-head"><BookOpenText size={17} aria-hidden="true"/><b>{ru?"Разделы статистики":"Statistic groups"}</b></div>
      <div className="study-index-links">
       {reportRows&&<button type="button" className="catalog-reports" onClick={()=>jumpGroup("reports")}><span>{ru?"Матрица и отчёты":"Matrix and reports"} · {reports.length+topics.length}</span><CornerDownRight size={12}/></button>}
       {[...groups.map(g=>g.title),...(showAggression?["Aggression"]:[])].map(group=><button type="button" key={group} onClick={()=>jumpGroup(group)}><span>{t(group)}</span><CornerDownRight size={12} aria-hidden="true"/></button>)}</div>
      <div className="study-index-foot"><Pin size={14} aria-hidden="true"/><p>{ru?"Нажмите на название или процент, чтобы увидеть матрицу и раздачи. ∅ означает, что возможностей не было.":"Select a name or percentage to open the matrix and hands. ∅ means no opportunities."}</p></div>
      <button className="btn study-open-sample" onClick={()=>pin({stat:"@sample"})}><Layers3 size={15}/>{ru?"Матрица всех рук":"All starting hands"}</button>
    </div>:<>
    <div className="profile-detail-head"><Pin size={15} aria-hidden="true"/><strong>{path(pinned)}</strong><button className="btn" onClick={()=>{onPin(undefined);setPinned(undefined);setHover(undefined);setPinnedHover("");}}><PinOff size={13} aria-hidden="true"/>{t("Close detail")}</button></div>
    {!d.n?<p role="status" className="profile-empty-hands">{ru?"Нет раздач для этой выборки. Проверьте стадию, позицию и глубину стека или импортируйте историю.":"No hands in this sample. Check stage, position and stack depth or import hand histories."}</p>:<>
    <ContextControls key={labelOf(pinned)} pick={pinned} stage={stage} local={local} setLocal={v=>{setLocal(v);setHolding("");setPinnedHover("");}}/>
    {sampleMode(pinned.stat)&&<SampleResults query={matrix} cache={cache}/>}
    <div className="profile-drill-body"><div ref={pinnedMatrixRef} className="profile-pinned-matrix" onPointerEnter={clearHand} onPointerLeave={leaveHand}>
      <DetailMatrix matrix={matrix} pick={pinned} cache={cache} holding={holding} onHover={h=>{clearHand();setPinnedHover(h===holding?"":h);}} onChoose={h=>{setHolding(h);setPinnedHover("");}}/>
      {!!pinnedHover&&pinnedRect&&createPortal(<div className="profile-hand-popover" style={{left:Math.max(6,Math.min(innerWidth-336,pinnedRect.left-336)),top:Math.max(6,Math.min(innerHeight-330,pinnedRect.top))}} onPointerEnter={clearHand} onPointerLeave={leaveHand}>
       <ProfileHands key={JSON.stringify([matrix,pinnedHover,outcome])} preview matrix={matrix} holding={pinnedHover} outcome={outcome} cache={cache} openReplay={(id,stage,selection)=>{setHolding(pinnedHover);setPinnedHover("");openReplay(id,stage,selection);}} onPin={()=>{setHolding(pinnedHover);setPinnedHover("");}}/>
      </div>,document.querySelector(".desktop-workspace")??document.body)}
    </div>
    <div className="profile-hand-pane">{!sampleMode(pinned.stat)&&<OutcomeButtons outcome={outcome} onChange={setOutcome}/>}
    {holding&&<button className="profile-holding-chip" onClick={()=>setHolding("")}>{holding} × · {t("All")}</button>}
    <ProfileHands onShowOpportunities={()=>setOutcome("opportunities")} key={JSON.stringify([matrix,holding,outcome])} matrix={matrix} holding={holding} outcome={outcome} cache={cache} openReplay={openReplay}/></div></div>
    {modes.length>0&&<div className="profile-extras">{modes.map(m=><button className="btn" key={m} aria-pressed={advanced===m} onClick={()=>setAdvanced(advanced===m?undefined:m)}>{t(m==="hero"?"C-Bet sizing and direct responses":m==="vs"?"Responses to opponent C-Bets":"Response after missed C-Bet OOP")}</button>)}</div>}
    {advanced&&<CBetAnalytics initialStreet={searchStreet(pinned.stat)} key={JSON.stringify([advanced,matrix])} mode={advanced} query={advancedQuery} cache={cache} openReplay={openReplay}/>}
    </>}
   </>}
  </div>
  {hover&&previewMatrix&&createPortal(<div className={"profile-hover"+(hoverHand?" with-hands":"")} data-preview-side={hover.anchor.side} data-preview-stacked={hover.anchor.stack} role="region" aria-label={t("Matrix preview")} style={hover.anchor.style}
   onPointerEnter={clearGrace} onPointerLeave={leave} onFocusCapture={clearGrace} onBlurCapture={e=>{if(!e.currentTarget.contains(e.relatedTarget))leave();}}>
    <div className="profile-hover-main"><div className="profile-detail-head"><b>{path(hover.pick)}</b><button className="btn" onClick={()=>pin(hover.pick)}>{t("Pin detail")}</button></div>
     <DetailMatrix matrix={previewMatrix} pick={hover.pick} cache={cache} delayed holding={hoverHand} onHover={setHoverHand} onChoose={h=>pin(hover.pick,h,previewOutcome)}/>
    </div>
    {hoverHand&&<div className="profile-hover-hands">{!sampleMode(hover.pick.stat)&&<OutcomeButtons outcome={previewOutcome} onChange={setPreviewOutcome}/>}
      <ProfileHands key={JSON.stringify([previewMatrix,hoverHand,previewOutcome])} preview matrix={previewMatrix} holding={hoverHand} outcome={previewOutcome} cache={cache} openReplay={(id,stage,selection)=>{pin(hover.pick,hoverHand,previewOutcome);openReplay(id,stage,selection);}} onPin={()=>pin(hover.pick,hoverHand,previewOutcome)}/></div>}
   </div>,document.querySelector(".desktop-workspace")??document.body)}
 </div></>;
}
