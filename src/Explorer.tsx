import {Results,type Cohort} from "./Cohort";
import {leakCell,leakSource,type LeakSource} from "./leakSource";
import {frequency} from "./StatInfo";
import {t,formatMessage,localError,useLanguage} from "./i18n";
import {STATS,frequencyHelp} from "./StatInfo";
import {Cards} from "./HandReplayer";
import {PlayerProfile,statName} from './PlayerProfile';
import {useEffect, useState, useRef} from 'react';
import {call, type Filters, type Report, type Point} from './data';
import {Chart,fmt,seriesColors} from './Analytics';
import type {Destination} from "./statReports";
import {Search,SquarePlay} from "lucide-react";
import {HandScroll} from "./HandScroll";
import {StatDetail} from "./StatDetail";
import {FinanceCoverage, financeScopeLabel, type FinancialReport} from "./Financial";

export type GraphBreakdown={showdown:number[];non_showdown:number[];unknown:number[];counts:Record<string,number>};
type Row = {counts:Record<string,[number,number]>; position:string; facts:Record<string,number>; n:number; chips:number|null; ev:number|null; rate:number|null; adjusted:number|null; unresolved:number};
export type Snapshot = {positions:Row[]; n:number; stats:Record<string,[number,number]>; summary:Report["summary"]; volume:number[]; trend:Point[] | null; rates_ready?:boolean; graph:Point[]; lines:Record<string,number[]>;breakdown?:GraphBreakdown|null;line_counts?:Record<string,number>};
type Page = {cohort?:Cohort;count:number; rows:{id:string; tournament:string; stage:string; played:string; position:string; seats:number; net:number; ev:number; ev_status:string; bb:number; effective_bb:number|null; cards:string[]; board:string[]}[]};
const num = (x:number|null|undefined) => x == null ? '—' : fmt(x, Number.isInteger(x)?0:2);
export function useQuery<T>(request:object|null,delay=100) {
  const key=JSON.stringify(request);
  const [result,set]=useState<{key:string; value?:T; error?:string}>();
  useEffect(()=>{
    if(key==="null")return;
    let active=true;
    const controller=new AbortController();
    const send=()=>call<T>('explore',JSON.parse(key),controller.signal).then(value=>{
      if(active) set({key,value});
    },err=>{if(active) set({key,error:localError(err)})});
    // Applied filters and fixed commands need no typing debounce.
    const timer=delay>0?setTimeout(send,delay):undefined;
    if(delay<=0)void send();
    return ()=>{active=false;clearTimeout(timer);controller.abort()};
  },[key,delay]);
  return result?.key===key ? result : undefined;
}
function Raw({id}:{id:string}) {
  const result=useQuery<string>({raw:id});
  return <pre style={{whiteSpace:'pre-wrap'}}>{result?.error??result?.value??t('Loading…')}</pre>;
}
import {reportStat} from "./replaySelection";
import type {ReplaySelection,ReplayMoment} from "./replaySelection";
export type {ReplaySelection} from "./replaySelection";
export type OpenReplay = (id:string, stage:string, selection?:ReplaySelection,moment?:ReplayMoment) => void;
const handColumns:{title:string;key?:string}[]=[
  {title:"Hero cards"},{title:"Board"},{title:"Position",key:"position"},{title:"Effective BB",key:"effective"},
  {title:"Net",key:"net"},{title:"EV",key:"ev"},{title:"Played",key:"played"},
  {title:"Hand"},{title:"Tournament"},{title:"Stage"},{title:"Seats"},{title:"Coverage"}
];
const historyChoices:Record<string,[string,string[]]> = {
  street:["Street",["preflop","flop","turn","river"]],
  action:["Hero action",["folds","checks","calls","bets","raises"]],
  pot_type:["Preflop pot",["unraised","single","reraised"]],
  outcome:["Net result",["won","lost","flat"]],
  showdown:["Hero showdown",["yes","no"]],
  allin:["Full stack committed",["yes","no"]],
};
const historyNumbers:Record<string,string>={net_min:"Net min",net_max:"Net max",ev_min:"EV min",ev_max:"EV max",delta_min:"Net minus EV min",delta_max:"Net minus EV max"};

export function History({query,openReplay,holding,inactive}:{query:object;holding?:string;inactive?:boolean;openReplay?:OpenReplay}) {
  const ru=useLanguage()==="ru";
  const review=!!reportStat(query)&&!!openReplay;
  const [disclosed,disclose]=useState(true);
  const masked=review&&!disclosed;
  const columns=masked?handColumns.filter(col=>!["Board","Net","EV","Coverage"].includes(col.title)):handColumns;
  const handFilterPanel=useRef<HTMLDetailsElement>(null);
  useEffect(()=>{const outside=(e:PointerEvent)=>{if(handFilterPanel.current?.open&&e.target instanceof Node&&!handFilterPanel.current.contains(e.target))handFilterPanel.current.open=false;};const esc=(e:KeyboardEvent)=>{if(e.key==="Escape"&&handFilterPanel.current?.open)handFilterPanel.current.open=false;};document.addEventListener("pointerdown",outside,true);document.addEventListener("keydown",esc);return ()=>{document.removeEventListener("pointerdown",outside,true);document.removeEventListener("keydown",esc);};},[]);
  const [offset,move]=useState(0), [raw,show]=useState(''), [search,setSearch]=useState('');
  const [sort,setSort]=useState("played"),[descending,setDescending]=useState(true);
  const [chips,setChips]=useState(()=>localStorage.getItem("mbr-history-units")==="chips");
  const [advanced,setAdvanced]=useState<Record<string,string>>({});
  const scopedSeats=(query as {seats?:string}).seats;
  const [previousHolding,trackHolding]=useState(holding);
  if(previousHolding!==holding){trackHolding(holding);move(0);show("");}
  const scoped=holding?{...query,popup_scope:{...(query as {popup_scope?:object}).popup_scope,holding}}:query;
  const request={...scoped,...advanced,seats:scopedSeats||advanced.seats,action:advanced.street?advanced.action:"",cohort:(review||"cbet_filter" in query||"popup_scope" in query),page:true,offset,sort,descending,chips,search};
  const localCount=Object.values(advanced).filter(Boolean).length;
  const impossibleBounds=[["net_min","net_max"],["ev_min","ev_max"],["delta_min","delta_max"]]
    .some(([lo,hi])=>advanced[lo]&&advanced[hi]&&Number(advanced[lo])>Number(advanced[hi]));
  const duplicateCard=!!advanced.hero_card&&advanced.hero_card.toLowerCase()===advanced.hero_card2?.toLowerCase();
  const invalid=impossibleBounds||duplicateCard;
  const result=useQuery<Page>(invalid||inactive?null:request);
  const d=result?.value;
  const reset=(n=0)=>{show("");move(n);};
  const amount=(x:number|null,bb:number)=>x==null?null:chips?x:bb?x/bb:null;
  return <div className="archive-history">
    {!masked&&d?.cohort&&<Results data={d.cohort}/>}
    <div className="analysis-toolbar">
      <strong>{t("Hands ·")} {num(d?.count)}</strong><span>{d?.count?offset+1:0}–{offset+(d?.rows.length??0)}</span>
      <input type="search" className="btn" aria-label={t("Search hands")} placeholder={t("Hand ID, cards, position…")} value={search}
        onChange={e=>{setSearch(e.target.value);reset()}}/>
      {review&&<button className="btn history-reveal" aria-pressed={disclosed} onClick={()=>{
        show("");disclose(!disclosed);
        if(disclosed&&(sort==="net"||sort==="ev")){setSort("played");setDescending(true);reset()}
      }}>{masked?(ru?"Показать борд и итоги":"Show board and results"):(ru?"Скрыть борд и итоги":"Hide board and results")}</button>}
      {!masked&&<button className="btn" aria-pressed={chips} onClick={()=>{localStorage.setItem("mbr-history-units",chips?"BB":"chips");setChips(!chips);reset();}}>
        {t(chips?"Show BB":"Show chips")}
      </button>}
      <button className="btn" disabled={!offset} onClick={()=>reset(offset-100)}>{t("Previous")}</button>
      <button className="btn" disabled={!d||offset+100>=d.count} onClick={()=>reset(offset+100)}>{t("Next")}</button>
    </div>
    <details className="hand-filters" ref={handFilterPanel}><summary>{t("Hand filters")}{localCount>0&&" · "+t("List only")+": "+localCount}</summary><div className="analysis-toolbar">
      {Object.entries(historyChoices).map(([field,[label,values]])=><label key={field}>{t(label)} <select className="btn"
        aria-label={t(label)} disabled={field==="action"&&!advanced.street} value={advanced[field]??""}
        onChange={e=>{const next={...advanced,[field]:e.target.value};if(field==="street"&&!next.street)delete next.action;setAdvanced(next);reset();}}><option value="">{t("All")}</option>
        {values.map(v=><option key={v} value={v}>{t(v)}</option>)}</select></label>)}
      <label>{t("Exact Hero card")} <input className="btn" aria-label={t("Exact Hero card")} placeholder="As" maxLength={2}
        value={advanced.hero_card??""} onChange={e=>{setAdvanced({...advanced,hero_card:e.target.value});reset();}}/></label>
      <label>{t("Second Hero card")} <input className="btn" aria-label={t("Second Hero card")} placeholder="Kd" maxLength={2}
        value={advanced.hero_card2??""} onChange={e=>{setAdvanced({...advanced,hero_card2:e.target.value});reset();}}/></label>
      <label>{t("Seats")} <select className="btn" aria-label={t("Hand filter seats")} value={scopedSeats||advanced.seats||""} disabled={Boolean(scopedSeats)}
        onChange={e=>{const next={...advanced};if(e.target.value)next.seats=e.target.value;else delete next.seats;setAdvanced(next);reset();}}>
        <option value="">{t("All")}</option>{[2,3,4,5,6,7,8,9].map(n=><option key={n}>{n}</option>)}</select></label>
      {Object.entries(historyNumbers).map(([k,label])=><label key={k}>{t(label)} <input className="btn hand-number" type="number" step="any"
        aria-label={t(label)} value={advanced[k]??""} onChange={e=>{setAdvanced({...advanced,[k]:e.target.value});reset();}}/></label>)}
      <button className="btn" onClick={()=>{setAdvanced({});reset();}}>{t("Reset hand filters")}</button>
      <span>{t("These filters narrow this hand list and its replay only, not the statistics above. Street requires a recorded Hero action. Result bounds are inclusive, in chips; EV bounds require covered EV. All-in tests a non-folded player’s full stack committed after uncalled returns, not every earlier all-in declaration.")}</span>
    </div></details>
    {invalid?<p className="empty" role="alert" data-invalid-hand-range>{t(duplicateCard?"The two Hero cards must be different.":"The minimum cannot exceed the maximum. Correct the list filters.")}</p>:!d ? <p className="empty" role={result?.error?"alert":"status"}>{result?.error??t('Loading hands…')}</p> : <>
    {raw&&!masked&&<div className="raw-history"><button className="btn" onClick={()=>show('')}>{t("Close")} {raw}</button><Raw id={raw}/></div>}
    <HandScroll><table className="compact-grid history-grid"><thead><tr>{openReplay&&<th className="replay-start" scope="col">{t("Replay")}</th>}{columns.map(col=><th key={t(col.title)} scope="col"
      aria-sort={col.key===sort?(descending?"descending":"ascending"):undefined}>
      {col.key?<button onClick={()=>{setSort(col.key!);setDescending(col.key===sort?!descending:true);reset()}}>
        {t(col.title)}{(col.key==="net"||col.key==="ev")?(" · "+(chips?t("chips"):"BB")):""} {col.key===sort?(descending?"↓":"↑"):""}
      </button>:t(col.title)}</th>)}</tr></thead>
    <tbody>{d.rows.map((r,i)=><tr key={r.id} onDoubleClick={()=>openReplay?.(r.id,r.stage,{query:request,index:offset+i,count:d.count,concealReport:masked})}>{openReplay && <td className="replay-start"><button className="history-link replay-shortcut" aria-label={formatMessage("Replay {id}",{id:r.id})} title={t("Replay")+" "+r.id}
        onDoubleClick={e=>e.stopPropagation()} onClick={()=>openReplay(r.id,r.stage,{query:request,index:offset+i,count:d.count,concealReport:masked})}><SquarePlay size={15}/></button></td>}<td className="table-cards">{r.cards.length?<Cards list={r.cards}/>:"—"}</td>
      {!masked&&<td className="table-cards">{r.board.length?<Cards list={r.board}/>:"—"}</td>}
      <td>{r.position}</td><td>{num(r.effective_bb)}</td>
      {!masked&&<><ResultCell field="chips" value={amount(r.net,r.bb)}/><ResultCell field="ev" value={amount(r.ev,r.bb)}/></>}
      <td>{r.played}</td><td>{masked?r.id:<button className="history-link" onClick={()=>show(r.id)}>{r.id}</button>}</td>
      <td>{r.tournament}</td><td>{t(r.stage)}</td><td>{r.seats}</td>{!masked&&<td>{t(r.ev_status??"Unknown")}</td>}
</tr>)}</tbody></table>
      {!d.rows.length && <p className="analysis-note">{t("No recorded hands match this selection.")}</p>}
    </HandScroll></>}
  </div>;
}

// Presentation only: semantic column separators follow the saved visible order.
export function tableColumnGroup(key:string){
  if(["n","share"].includes(key))return "sample";
  if(["chips","ev","rate","adjusted","net_bb","ev_bb"].includes(key))return "result";
  if(["showdown_bb","non_showdown_bb","non_showdown_rate"].includes(key))return "outcome";
  if(["unknown_bb","unresolved"].includes(key))return "coverage";
  const group=STATS[key]?.group;
  return group==="Preflop"?"preflop":group==="Showdown"?"showdown":group?"postflop":"other";
}
const base:Record<string,string>={n:'Hands',chips:'Net Chips',ev:'All-in EV Chips',rate:'BB/100',adjusted:'EV BB/100',unresolved:'Partial / unresolved'};
function value(r:Row,k:string){return k in base?r[k as Exclude<keyof Row,'facts'|'counts'|'position'>]:r.facts[k]}
const comparisonColor=(i:number)=>`hsl(${(i*137+199)%360},70%,64%)`;
export function SelectionGraph({query,stackSpec,bandLabel,initialAxis,stackLabel,financial,resultsOnly=false,financeLabel=financeScopeLabel,financialData,full}:{query:object;stackSpec?:object;bandLabel?:(id:number)=>string;initialAxis?:"position"|"stack";stackLabel?:string;financial?:object;resultsOnly?:boolean;financeLabel?:string;financialData?:FinancialReport;full?:Snapshot}) {
  const [usdMode,setUsdMode]=useState(false);
  const [mode,setMode]=useState<"results"|"compare">("results"),[chips,setChips]=useState(false),[range,setRange]=useState(0);
  const [axis,setAxis]=useState<"position"|"stack">(initialAxis??(stackSpec?"stack":"position"));
  const compare=mode==="compare";
  const money=useQuery<FinancialReport>(usdMode&&financial&&!financialData?financial:null);
  const local=!chips&&!range&&!compare?full:undefined;
  const response=useQuery<Snapshot>(usdMode||local?null:{...query,chips,graph_range:range,graph_only:true,breakdown:!compare,
    ...(compare?{compare_lines:true,...(axis==="stack"&&stackSpec?{stack_compare:stackSpec}:{})}:{})});
  const d=local??response?.value;
  const extra=compare?Object.entries(d?.lines??{}).filter(([id])=>!d?.line_counts||!!d.line_counts[id]).map(([id,points],i)=>({id:`compare-${axis}-${id}`,name:axis==="stack"&&bandLabel?bandLabel(+id):id||t("Unknown"),color:comparisonColor(i),points})):
    d?.breakdown?[{id:"showdown",name:"Showdown",color:seriesColors.showdown,points:d.breakdown.showdown},
      {id:"non-showdown",name:"Non-showdown",color:seriesColors.nonShowdown,points:d.breakdown.non_showdown},
      ...(d.breakdown.counts.unknown?[{id:"unclassified",name:"Unclassified",color:"#ffcc73",points:d.breakdown.unknown}]:[])]:[];
  const empty={graph:[],summary:{n:0,chips:0,ev:0,bb100:0,evbb100:0,unresolved:0}};
  if(usdMode) {
    const report=financialData??money?.value;
    const data={graph:(report?.graph??[]).map(([n,p]):Point=>[n,p/100,0]),
      summary:{n:report?.total.count??0,chips:0,ev:0,bb100:0,evbb100:0,unresolved:0}};
    return <div className="selection-graph financial-graph">
      <div className="analysis-toolbar graph-workbench"><div className="workspace-stages" aria-label={t("Graph units")}>
        <button aria-pressed={false} onClick={()=>{setUsdMode(false);setChips(false)}}>BB</button>
        <button aria-pressed={false} onClick={()=>{setUsdMode(false);setChips(true)}}>{t("Chips")}</button>
        <button aria-pressed={true}>USD</button>
      </div><span className="finance-scope">{t(financeLabel)}</span>{report&&<FinanceCoverage data={report}/>}</div>
      {money?.error&&<p role="alert">{money.error}</p>}
      <Chart key="USD" data={data} units="USD" pending={!report&&!money?.error}/>
      <p className="analysis-note">{t("Completed tournaments · cumulative profit in USD")}</p>
    </div>;
  }
  return <div className="selection-graph">
    <div className="analysis-toolbar graph-workbench">{!resultsOnly&&<div className="workspace-stages" aria-label={t("Graph mode")}>
      <button aria-pressed={!compare} onClick={()=>setMode("results")}>{t("Results")}</button>
      <button aria-pressed={compare} onClick={()=>setMode("compare")}>{t("Comparison")}</button></div>}
      {compare&&stackSpec&&<select className="btn" aria-label={t("Comparison axis")} value={axis} onChange={e=>setAxis(e.target.value as "position"|"stack")}><option value="position">{t("Positions")}</option><option value="stack">{t("Stack bands")}</option></select>}
      <div className="workspace-stages" aria-label={t("Graph units")}><button aria-pressed={!chips} onClick={()=>setChips(false)}>BB</button><button aria-pressed={chips} onClick={()=>setChips(true)}>{t("Chips")}</button>{financial&&<button aria-pressed={false} onClick={()=>setUsdMode(true)}>USD</button>}</div>
      <span>{num(d?.n)} {t("hands · Known-card all-in EV")}</span>{compare&&axis==="stack"&&stackLabel&&<span className="muted">{stackLabel}</span>}
    </div>{response?.error&&<p role="alert">{response.error}</p>}
    {!!d?.summary.unresolved&&<details className="analysis-extra"><summary>{t("Partial or unresolved EV:")}</summary>{fmt(d.summary.unresolved)} / {fmt(d.n)} · {t("Missing numerical EV")}: {fmt(d.summary.missing_numeric??0)} · {t("Missing EV status")}: {fmt(d.summary.missing_status??0)}</details>}
    <Chart key={mode} data={d??empty} units={chips?"chips":"BB"} extra={extra} range={range} onRange={setRange} comparison={compare} pending={!d&&!response?.error}/>
    {d?.breakdown?.counts.unknown? <p className="analysis-note">{t("Unclassified")}: {num(d.breakdown.counts.unknown)} {t("hands")}</p>:null}
  </div>;
}
const definitions:Record<string,string>={
  VPIP:'Called or raised / hands with a recorded preflop decision',
  PFR:'Raised / hands with a recorded preflop decision',
  'PFR legal':'Raised / hands with at least one legal raise',
  RFI:'Raised / first action in an unopened pot with a legal raise (Final: facing a call amount)',
  Limp:'Called / first action facing chips with no prior raise',
  Raise:'Raised / legal preflop raise opportunities',
  Push:'Raised all-in / legal preflop raise opportunities',
  '3bet':'Raised / legal raises facing one raise',
  '4bet':'Raised / legal raises facing two raises',
  Squeeze:'Raised / legal raises after one raise and calls',
  Iso:'Raised / legal raises after limps and no raise',
  'Fold vs open':'Folded / facing chips after one raise',
  'Call vs open':'Called / facing chips after one raise',
  'Fold vs 3bet':'Opener folded / opener facing a third bet',
  'Call vs 3bet':'Opener called / opener facing a third bet',
  'Call push':'Called / facing a wager by an all-in aggressor',
  'Flop cbet':'Bet / preflop aggressor acting on an unbet flop (Final: legal bet)',
  'Flop donk':'Bet / legal lead before the active preflop aggressor acts',
  'Fold vs flop cbet':'Folded / facing the flop continuation bet directly',
  'Check raise':'Raised / legal raise facing chips after checking, all postflop streets',
  WTSD:'Reached showdown / saw flop',
  'WTSD postflop':'Reached showdown / saw flop and had a postflop decision',
  WWSF:'Collected chips / saw flop',
  'W$SD':'Collected chips / reached showdown after seeing flop',
};
for(const street of ['Flop','Turn','River']) {
  definitions[street+' bet']='Bet / could legally bet on an unbet street';
  definitions[street+' raise']='Raised / facing chips with a legal raise';
  definitions[street+' fold facing wager']='Folded / facing chips on this street';
}
function group(k:string){
  if(k==='Check raise') return 'Postflop · all streets';
  if(k.startsWith('W')) return 'Showdown';
  return ['Flop','Turn','River'].find(s=>k.toLowerCase().includes(s.toLowerCase()))??'Preflop';
}
export type Drill={chosen?:string[];stat:string;hits:boolean};
function Facts({stats,select,detail}:{stats:Snapshot['stats'];select:(v:Drill)=>void;detail:(stat:string)=>void}) {
  const [open,set]=useState(false);
  useEffect(()=>{
    if(!open) return;
    const esc=(e:KeyboardEvent)=>{if(e.key==='Escape') set(false)};
    window.addEventListener('keydown',esc);
    return ()=>window.removeEventListener('keydown',esc);
  },[open]);
  function go(stat:string,hits:boolean){select({stat,hits});set(false)}
  return <><button className="btn" onClick={()=>set(true)}>{t("Stats Explorer")}</button>
    {open&&<div className="overlay" onMouseDown={e=>{if(e.currentTarget===e.target)set(false)}}>
      <div className="panel modal" role="dialog" aria-label={t("Stats Explorer")} style={{width:820,maxWidth:'94vw',maxHeight:'86vh',overflowY:'auto'}}>
        <div className="panelhead"><h2>{t("Stat · % · events / opportunities · definition")}</h2><button className="btn ml-auto" onClick={()=>set(false)}>{t("Close")}</button></div>
        <div style={{padding:12,fontSize:12,lineHeight:1.6}}>
        {['Preflop','Flop','Turn','River','Showdown','Postflop · all streets'].map(g=>{
          const rows=Object.entries(stats).filter(([k])=>group(k)===g);
          if(!rows.length) return null;
          return <div key={g}><strong>{t(g)}</strong>{rows.map(([k,[h,o]])=><div key={k} style={{display:'grid',gridTemplateColumns:'135px 60px 48px 10px 48px 58px 1fr',gap:3}}>
            <span tabIndex={0} data-stat-tooltip={frequencyHelp(k,h,o)}>{statName(k)}</span><b>{frequency(100*h/o,2)}</b><button title={t("Event hands")} onClick={()=>go(k,true)}>{h}</button><span>/</span><button title={t("Opportunity hands")} onClick={()=>go(k,false)}>{o}</button><button className="history-link" aria-label={'Stat detail '+k} onClick={()=>{set(false);detail(k)}}>{t("Matrix")}</button><span>{STATS[k] ? frequencyHelp(k,h,o).split("\n")[0] : definitions[k]??"—"}</span>
          </div>)}</div>;
        })}
        {!Object.keys(stats).length&&t('No recorded opportunities')}
        <p>{t("Select either count for distinct hands. Multiple opportunities may occur in one hand.")}</p></div>
      </div></div>}
  </>;
}
type ProfileScope={seats:string;position:string;depth:string};
export function ProfileWorkspace({onFound,scope,setScope,onPin,stage,filters,openReplay,active=true,initialStat,search,setSearch,findRequest,openReport,openFinal}:{openFinal:(stat:string)=>void;openReport:(target:Destination)=>void;
  stage:string;filters:Filters;openReplay:OpenReplay;active?:boolean;initialStat?:string;
  onFound:()=>void;scope:ProfileScope;setScope:(scope:ProfileScope)=>void;onPin:(id?:string)=>void;
  search:string;setSearch:(value:string)=>void;findRequest:number;
}) {
  const input=useRef<HTMLInputElement>(null);
  const scopeRef=useRef<HTMLElement>(null);
  useEffect(()=>{
    if(active&&findRequest){input.current?.focus();input.current?.select();onFound();}
  },[findRequest,active]);
  const {seats,position,depth}=scope;
  const query = {...filters,stage,seats,profile_depth:depth,date_from:filters.date_from.replace(/-/g,'/'),date_to:filters.date_to.replace(/-/g,'/')};
  // An explicit global position determines this workspace too. A previously
  // selected local breakdown must not intersect it into a phantom empty sample.
  const activePosition=filters.position||position;
  const chosen = activePosition ? [activePosition] : [];
  const response = useQuery<Snapshot>({...query,chosen,profile_only:true},0);
  const data = response?.value;
  return <section ref={scopeRef} className="pp-profile">
    <div className="panel analysis-toolbar">
      <label className="catalog-find"><Search size={16} aria-hidden="true"/>
        <input ref={input} type="search" value={search} onChange={e=>setSearch(e.target.value)}
          aria-label={t("Find a statistic")} placeholder={t("Find a statistic")+" · RFI, C-Bet"}
          onKeyDown={e=>{
            if(e.key==="Escape"&&search){e.preventDefault();setSearch("");}
            if(e.key==="Enter"&&!e.nativeEvent.isComposing&&search.trim()){
              const first=scopeRef.current?.querySelector<HTMLButtonElement>("[data-exact=true]")??scopeRef.current?.querySelector<HTMLButtonElement>("[data-stat-link]");
              first?.click();
            }
          }}/>
      </label>
      <label>{t("Seats")} <select className="btn" aria-label={t("Profile seats")} value={seats}
        onChange={event=>setScope({...scope,seats:event.target.value,position:''})}>
        <option value="">{t("All")}</option>{Array.from({length:stage==='rush'?4:8},(_,i)=><option key={i}>{i+2}</option>)}
      </select></label>
      <label>{t("Profile position")} <select className="btn" aria-label={t("Profile position")} disabled={!!filters.position} title={filters.position?t("Set by the global position filter"):undefined} value={activePosition} onChange={event=>setScope({...scope,position:event.target.value})}>
        <option value="">{t("All positions")}</option>
        {[...new Set([...(data?.positions.map(row=>row.position)??[]),...(activePosition?[activePosition]:[])])].filter(Boolean).map(pos=><option key={pos}>{pos}</option>)}
      </select></label>
      <label>{t("Profile stack band")} <select className="btn" aria-label={t("Profile stack band")} value={depth} onChange={event=>setScope({...scope,depth:event.target.value})}>
        <option value="">{t("All")}</option><option value="under10">&lt;10 BB</option><option value="mid10">10–&lt;20 BB</option>
        <option value="mid20">20–&lt;40 BB</option><option value="over40">40+ BB</option>
      </select></label>
    </div>
    {!data ? <p className="empty panel" role="status">{response?.error??t('Loading player profile…')}</p> : <>
      <PlayerProfile onPin={onPin} openFinal={openFinal} filters={filters} openReport={openReport} search={search} setSearch={setSearch} initialStat={initialStat} key={JSON.stringify([query,chosen])} data={data} stage={stage} chosen={chosen} query={{...query,chosen}} openReplay={openReplay} active={active}/>
    </>}
  </section>;
}

// Familiar abbreviations keep the primary result columns together; every header
// retains its localized full name for focus, screen readers and inspection.
const shortPosition:Record<string,string>={"Fold vs 3bet":"F vs 3B","3bet":"3-Bet","4bet":"4-Bet","Flop cbet":"C-Bet F","Fold vs flop cbet":"F vs CB F"};
export function Explorer({stage,filters,openReplay}:{stage:string;filters:Filters;openReplay:OpenReplay}) {
  const [drill,select]=useState<Drill>();
  const [detail,setDetail]=useState("");
  const [chosen,pick]=useState<string[]>([]), [graphOpen,setGraphOpen]=useState(false), [seats,limit]=useState('');
  const defaults=['n','rate','adjusted','VPIP','PFR','RFI','3bet','Fold vs 3bet','4bet','Flop cbet','Fold vs flop cbet','WTSD','W$SD','WWSF'];
  const [cols,setCols]=useState<string[]>(()=>{
    try{const saved=JSON.parse(localStorage.getItem("mbr-position-columns")??"null");return Array.isArray(saved)?saved.filter(x=>typeof x==="string"):defaults;}catch{return defaults;}
  });
  const positionOrder=['UTG','UTG+1','MP','MP+1','HJ','CO','BTN','BTN/SB','SB','BB'];
  const [sort,order]=useState('position'), [direction,flip]=useState(1);
  const query={...filters,stage,seats,chosen,date_from:filters.date_from.replace(/-/g,'/'),date_to:filters.date_to.replace(/-/g,'/')};
  // Position table aggregates do not need the chronological graph scan. The
  // separate graph panel fetches it lazily when the user expands it.
  const response=useQuery<Snapshot>({...query,profile_only:true});
  const d=response?.value;
  const options=Array.from(new Set([...Object.keys(base),...(d?.positions??[]).flatMap(r=>Object.keys(r.facts))]));
  const toggle=(list:string[],s:string)=>list.includes(s)?list.filter(x=>x!==s):[...list,s];
  useEffect(()=>select(undefined),[filters]);
  const history={...query,...drill};
  return <>
    <section className="panel position-view">
      <div className="analysis-toolbar">
        <label>{t("Seats")} <select className="btn" aria-label={t("Position table seats")} value={seats}
          onChange={e=>{limit(e.target.value);pick([]);select(undefined)}}>
          <option value="">{t("All")}</option>{Array.from({length:stage==='rush'?4:8},(_,i)=><option key={i}>{i+2}</option>)}
        </select></label>
        <button className="btn" disabled={!chosen.length} onClick={()=>{pick([]);select(undefined)}}>{t("All positions")}</button>
        {d && <><Facts stats={d.stats} select={select} detail={setDetail}/>
          <details className="analysis-columns"><summary>{t("Columns")}</summary><div className="panel">
            {options.map(k=><label key={k}><input type="checkbox" checked={cols.includes(k)}
              onChange={()=>{const next=toggle(cols,k);localStorage.setItem('mbr-position-columns',JSON.stringify(next));setCols(next)}}/> {t(base[k]??k)}</label>)}
          </div></details></>}
        <span className="muted">{chosen.length ? chosen.join(', ') : t('All positions')} · {num(d?.n)} {t("hands")}</span>
      </div>
      {!d ? <p className="empty" role="status">{response?.error??t('Loading positions…')}</p> : <>
        <div className="table-scroll study-position-scroll" role="region" aria-label={t("Positions")} tabIndex={0}>
          <table className="position-grid compact-grid">
            <thead><tr><th scope="col" aria-sort={sort==="position"?(direction>0?"ascending":"descending"):undefined}><button onClick={()=>{flip(sort==="position"?-direction:1);order("position")}}>{t("Position")} {sort==="position"?(direction>0?"↑":"↓"):""}</button></th>{cols.map(k=><th key={k} scope="col" data-col-group={tableColumnGroup(k)}
              aria-sort={sort!==k?'none':direction>0?'ascending':'descending'}>
              <button title={base[k]?t(base[k]):t(k)+' %'} aria-label={base[k]?t(base[k]):t(k)+' %'} onClick={()=>{order(k);flip(sort===k?-direction:-1)}}>{shortPosition[k]?shortPosition[k]+' %':base[k]?t(base[k]):t(k)+' %'} {sort===k?(direction>0?'↑':'↓'):''}</button>
            </th>)}</tr></thead>
            <tbody>{[...d.positions].sort((a,b)=>{const natural=positionOrder.indexOf(a.position)-positionOrder.indexOf(b.position);if(sort==='position')return direction*natural;const x=value(a,sort),y=value(b,sort);return (x==null?Number(y!=null):y==null?-1:direction*(x-y))||natural}).map(r=>
              <tr key={r.position}>
                <th scope="row"><label><input type="checkbox" checked={chosen.includes(r.position)}
                  onChange={()=>{pick(toggle(chosen,r.position));select(undefined)}}/> {r.position || '—'}</label></th>
                {cols.map(k=><ResultCell key={k} field={k} value={value(r,k)} counts={r.counts[k]} source={r.position?leakSource(k,{...query,chosen:[r.position]},r.counts[k],r.position):undefined}
                  drill={r.counts[k]?.[1]>0?()=>select({stat:k,chosen:[r.position],hits:r.counts[k][0]>0}):undefined} />)}
              </tr>)}
              {!d.positions.length && <tr><td colSpan={cols.length+1}>{t("No hands match the current filters.")}</td></tr>}
            </tbody>
            <tfoot><tr><th scope="row">{chosen.length?t("Selected total"):t("Total")}</th>{cols.map(k=>
              <ResultCell key={k} field={k} value={total(d,k)} counts={d.stats[k]} source={leakSource(k,query,d.stats[k])}
                drill={d.stats[k]?.[1]>0?()=>select({stat:k,hits:d.stats[k][0]>0}):undefined} />)}</tr></tfoot>
          </table>
        </div>
        <details className="analysis-extra"><summary>{t("Diagnostics")}{!!d.summary.unresolved&&" · "+t("Partial or unresolved EV:")}</summary><p>{t("Known-card all-in EV. Missing values are shown as —. Totals reflect selected positions, or all positions if none are selected.")} {fmt(d.summary.unresolved)} / {fmt(d.n)} · {t("Missing numerical EV")}: {fmt(d.summary.missing_numeric??0)} · {t("Missing EV status")}: {fmt(d.summary.missing_status??0)}</p></details>
        <details className="analysis-extra" onToggle={e=>setGraphOpen(e.currentTarget.open)}>
          <summary>{t("Results and comparison graphs")}</summary>
          {graphOpen&&<SelectionGraph query={query}/>}
        </details>
      </>}
    </section>
    <StatDetail stat={detail} query={query} close={()=>setDetail("")}/>
    {d && <details className="panel tracker-hands position-hands" open><summary>{t("Hands in this selection")}</summary>
      {drill&&<div className="analysis-toolbar"><strong>{t("Hand list only:")} {t(drill.stat)}</strong>
        <button className="btn" aria-pressed={drill.hits} onClick={()=>select({...drill,hits:true})}>{t("Events")}</button>
        <button className="btn" aria-pressed={!drill.hits} onClick={()=>select({...drill,hits:false})}>{t("Opportunities")}</button>
        <button className="btn" onClick={()=>select(undefined)}>{t("Close drill")}</button></div>}
      <History key={JSON.stringify(history)} query={history} openReplay={openReplay}/>
    </details>}
  </>;
}

const performanceFields = new Set(['chips','ev','rate','adjusted']);
function ResultCell({field,value,drill,source,counts}: {field:string;value:number|null|undefined;drill?:()=>void;source?:LeakSource;counts?:[number,number]}) {
  const performance = performanceFields.has(field);
  const tone = performance && value != null ? value>0?'positive':value<0?'negative':'' : '';
  const display=performance && value != null ? fmt(value, Number.isInteger(value)?0:2, true) : !(field in base)?frequency(value,2):num(value);
  return <td className={tone} {...leakCell(source)} data-stat-tooltip={counts?frequencyHelp(field,counts[0],counts[1]):undefined} data-col-group={tableColumnGroup(field)}>{drill?<button className="history-link" data-stat-drill={field} onClick={drill}
    title={formatMessage("Explore {stat} hands",{stat:t(field)})}>{display}</button>:display}</td>;
}
function total(d:Snapshot,key:string) {
  if(key==='n') return d.n;
  if(performanceFields.has(key) || key==='unresolved') {
    // The profile projection supplies the same weighted position aggregates.
    // No observations is not a zero win rate.
    if(!d.n) return null;
    const s = d.summary;
    return {chips:s.chips,ev:s.ev,rate:s.bb100,adjusted:s.evbb100,unresolved:s.unresolved}[key];
  }
  const pair=d.stats[key];
  return pair?.[1] ? 100*pair[0]/pair[1] : null;
}
