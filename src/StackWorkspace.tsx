import {leakCell,leakSource,type LeakSource} from "./leakSource";
import {frequency} from "./StatInfo";
import {useEffect,useMemo,useState} from "react";
import {t} from "./i18n";
import {fmt} from "./Analytics";
import {Explorer,History,SelectionGraph,useQuery,tableColumnGroup,type OpenReplay} from "./Explorer";
import {frequencyHelp} from "./StatInfo";
import {statName} from "./PlayerProfile";
import type {Filters} from "./data";
import "./stack-workspace.css";

type Mode="positions"|"stacks"|"cross";
type Spec={basis:"hero"|"opponent";edges:number[];role?:string;position?:string;street?:number};
type Cell={band:number;position?:string};
type Row={position:string;band:number;n:number;share?:number;net_bb:number|null;ev_bb:number|null;rate:number|null;adjusted:number|null;showdown_bb:number|null;non_showdown_bb:number|null;non_showdown_rate:number|null;unknown_bb:number|null;showdown_n:number;non_showdown_n:number;unknown_n:number;unresolved:number;missing_numeric?:number;missing_status?:number;counts:Record<string,[number,number]>;facts:Record<string,number>};
type Report={rows:Row[];total:Row;all_hands:number;excluded:number};
const KEY="mbr-stack-settings-alpha16-v1";
const posOrder=["UTG","UTG+1","MP","MP+1","HJ","CO","BTN","BTN/SB","SB","BB",""];
const roles:Record<string,string>={sole:"Sole dealt opponent",first:"First raiser",open:"Open raiser",limp:"Limper",call:"Caller", "3bet":"3-bettor","4bet":"4-bettor",last:"Last preflop aggressor",push:"All-in player",reply:"All-in caller",aggressor:"Postflop aggressor"};
const defaultEdges=(stage:string)=>stage==="final"?[3,5,8,10,15,20,30,40]:[5,10,15,20,30,40];
const validEdges=(edges:unknown):edges is number[]=>Array.isArray(edges)&&edges.length>=1&&edges.length<=12&&edges.every((x,i)=>typeof x==="number"&&Number.isFinite(x)&&x>0&&x<=10000&&(i===0||edges[i-1]<x));
export function loadStackSpec(stage:string):Spec{
 const fallback:Spec={basis:"hero",edges:defaultEdges(stage)};
 try {const map=JSON.parse(localStorage.getItem(KEY)??"{}");const x=map?.[stage];if(!x||!validEdges(x.edges)||!["hero","opponent"].includes(x.basis))return fallback;
 if(x.basis==="hero")return {basis:"hero",edges:x.edges};
 if(!Object.prototype.hasOwnProperty.call(roles,x.role)||!posOrder.includes(x.position??"")||!Number.isInteger(x.street??0)||(x.street??0)<0||(x.street??0)>3||x.role==="aggressor"&&!(x.street>0))return fallback;
 return {basis:"opponent",edges:x.edges,role:x.role,position:x.position??"",street:x.street??0};}catch{return fallback;}
}
export function stackBasisLabel(spec:Spec){return spec.basis==="hero"?t("Hero starting stack"):`${t("Role-bound effective stack")} · ${t(roles[spec.role??"sole"])}${spec.position?` · ${spec.position}`:""}${['push','reply','aggressor'].includes(spec.role??'')?` · ${t(['Preflop','Flop','Turn','River'][spec.street??0])}`:""}`;}
export function bandLabel(b:number,edges:number[]){if(b===-3)return t("Ambiguous opponent");if(b===-1)return t("Unknown stack");if(b===0)return `<${fmt(edges[0],2).replace(/[.,]00$/,"")} BB`;if(b===edges.length)return `${fmt(edges[b-1],2).replace(/[.,]00$/,"")}+ BB`;return `${fmt(edges[b-1],2).replace(/[.,]00$/,"")}–<${fmt(edges[b],2).replace(/[.,]00$/,"")} BB`;}
const cellKey=(c:Cell)=>JSON.stringify([c.position??null,c.band]);
const outcomeKeys=["net_bb","ev_bb","showdown_bb","non_showdown_bb","unknown_bb"] as const;
function aggregate(rows:Row[]):Row{
 const n=rows.reduce((s,r)=>s+r.n,0),present=rows.filter(r=>r.n>0);
 const sum=(k:typeof outcomeKeys[number])=>n&&present.every(r=>r[k]!==null)?present.reduce((a,r)=>a+(r[k]??0),0):null;
 const net=sum("net_bb"),ev=sum("ev_bb"),ns=sum("non_showdown_bb");const counts:Row['counts']={};
 for(const row of present)for(const [k,[h,o]] of Object.entries(row.counts)){const x=counts[k]??[0,0];counts[k]=[x[0]+h,x[1]+o];}
 const rate=(v:number|null)=>v==null||!n?null:100*v/n;
 return {position:"",band:0,n,net_bb:net,ev_bb:ev,rate:rate(net),adjusted:rate(ev),showdown_bb:sum("showdown_bb"),non_showdown_bb:ns,non_showdown_rate:rate(ns),unknown_bb:sum("unknown_bb"),showdown_n:present.reduce((s,r)=>s+r.showdown_n,0),non_showdown_n:present.reduce((s,r)=>s+r.non_showdown_n,0),unknown_n:present.reduce((s,r)=>s+r.unknown_n,0),unresolved:present.reduce((s,r)=>s+r.unresolved,0),missing_numeric:present.reduce((s,r)=>s+(r.missing_numeric??0),0),missing_status:present.reduce((s,r)=>s+(r.missing_status??0),0),counts,facts:Object.fromEntries(Object.entries(counts).filter(([,v])=>v[1]>0).map(([k,[h,o]])=>[k,100*h/o]))};
}
const emptyRow=(pos:string,b:number):Row=>({...aggregate([]),position:pos,band:b});
const resultColumns=[['n','Hands'],['share','Share %'],['net_bb','Net BB'],['rate','BB/100'],['ev_bb','All-in EV BB'],['adjusted','EV BB/100'],['showdown_bb','Showdown BB'],['non_showdown_bb','Non-showdown BB'],['non_showdown_rate','Non-showdown BB/100'],['unknown_bb','Unclassified BB']] as const;
const defaultStats=['VPIP','PFR','RFI','3bet','Fold vs 3bet','Flop cbet','Fold vs flop cbet','WTSD','W$SD','WWSF'];
const shortHeaders:Record<string,string>={share:"%",ev_bb:"EV BB",showdown_bb:"SD BB",non_showdown_bb:"NSD BB",non_showdown_rate:"NSD BB/100",unknown_bb:"Uncl. BB",unresolved:"EV incomplete"};
const performance=new Set<string>(resultColumns.filter(([k])=>!['n','share','unresolved'].includes(k)).map(([k])=>k));
function ValueCell({r,k,total,act,source}:{r:Row;k:string;total:number;act?:()=>void;source?:LeakSource}){
 const known=resultColumns.some(([s])=>s===k);
 const v=k==='share'?total?100*r.n/total:null:known?r[k as keyof Row] as number|null:r.facts[k];
 const count=r.counts[k];const tone=performance.has(k)&&v!=null?v>0?'positive':v<0?'negative':'' : '';
 const text=!known?frequency(v,2):v==null?'—':fmt(v,k==='n'||k==='unresolved'?0:2,performance.has(k));
 const title=count?.[1]?frequencyHelp(k,count[0],count[1]):k==='unknown_bb'?`${r.unknown_n} ${t("Unclassified").toLowerCase()} ${t("hands")}`:undefined;
 return <td className={tone} {...leakCell(source)} data-stat-tooltip={title} data-col-group={tableColumnGroup(k)}>{act?<button className="history-link" onClick={act}>{text}</button>:text}</td>;
}
function StackWorkspace({stage,filters,openReplay,mode}:{stage:string;filters:Filters;openReplay:OpenReplay;mode:"stacks"|"cross"}){
 const [spec,setSpec]=useState<Spec>(()=>loadStackSpec(stage));const [draft,setDraft]=useState(()=>spec.edges.join(", ")); const [fault,setFault]=useState(false);
 const [seats,setSeats]=useState(''),[graphOpen,setGraphOpen]=useState(false),[historyOpen,setHistoryOpen]=useState(false),[sort,setSort]=useState('band'),[asc,setAsc]=useState(true);
 const [showEmpty,setShowEmpty]=useState(false);const [cols,setCols]=useState<string[]>(defaultStats);const [drill,setDrill]=useState<{stat:string;hits:boolean;cells:Cell[]}|undefined>();
 const scope={...filters,stage,seats,date_from:filters.date_from.replace(/-/g,'/'),date_to:filters.date_to.replace(/-/g,'/')};
 const token=JSON.stringify([scope,spec,mode]);const [picked,setPicked]=useState<{token:string;cells:Cell[]}>({token,cells:[]});const selection=picked.token===token?picked.cells:[];
 const response=useQuery<Report>({...scope,stack_report:{spec,mode}});const d=response?.value;
 useEffect(()=>{setDrill(undefined)},[token]);
 function update(next:Spec){setSpec(next);setFault(false);try{const raw=localStorage.getItem(KEY);let map:Record<string,unknown>={};if(raw){try{const parsed=JSON.parse(raw);if(!parsed||typeof parsed!=="object"||Array.isArray(parsed))throw Error();map=parsed;}catch{localStorage.setItem(KEY+"-corrupt-"+Date.now(),raw);}}localStorage.setItem(KEY,JSON.stringify({...map,[stage]:next}));}catch{/* local preference only */}}
 function saveEdges(){const edges=draft.split(/[;,\s]+/).filter(Boolean).map(Number);if(!validEdges(edges)){setFault(true);return;}update({...spec,edges});setDraft(edges.join(", "));}
 function toggle(cell:Cell){setHistoryOpen(true);setDrill(undefined);setPicked({token,cells:selection.some(x=>cellKey(x)===cellKey(cell))?selection.filter(x=>cellKey(x)!==cellKey(cell)):[...selection,cell]});}
 function sortBy(k:string){setAsc(sort===k?!asc:k==='band'||k==='position');setSort(k);}
 const rows=useMemo(()=>{
  if(!d)return [];
  const positions=mode==='cross'?[...new Set(d.rows.map(r=>r.position))]:[''];const result:Row[]=[];
  for(const p of positions){for(let b=0;b<=spec.edges.length;b++)result.push(d.rows.find(r=>r.band===b&&r.position===p)??emptyRow(p,b));for(const b of [-3,-1]){const unknown=d.rows.find(r=>r.position===p&&r.band===b);if(unknown)result.push(unknown);}}
  const position=(a:Row,b:Row)=>posOrder.indexOf(a.position)-posOrder.indexOf(b.position);
  // Negative codes describe unknown/ambiguous stacks, not negative stack depths.
  const band=(a:Row,b:Row,direction=1)=>a.band<0||b.band<0
    ?a.band<0?(b.band<0?b.band-a.band:1):-1:direction*(a.band-b.band);
  const tie=(a:Row,b:Row)=>position(a,b)||band(a,b);
  const numeric=(r:Row)=>sort==="share"?r.n:(r[sort as keyof Row]??r.facts[sort]) as number|undefined;
  const dir=asc?1:-1;
  return result.filter(r=>mode!=="cross"||showEmpty||r.n>0).sort((a,b)=>{
    if(sort==="band")return band(a,b,dir)||position(a,b);
    if(sort==="position")return dir*position(a,b)||band(a,b);
    const x=numeric(a),y=numeric(b);
    return (x==null?Number(y!=null):y==null?-1:dir*(x-y))||tie(a,b);
  });
 },[d,spec.edges,mode,sort,asc,showEmpty]);
 const makeCell=(r:Row):Cell=>mode==='cross'?{position:r.position,band:r.band}:{band:r.band};
 const chosenRows=selection.length?rows.filter(r=>selection.some(c=>cellKey(c)===cellKey(makeCell(r)))):d?.rows??[];
 const total=aggregate(chosenRows),all=d?.total.n??0;const statOptions=[...new Set([...defaultStats,...(d?.rows??[]).flatMap(r=>Object.keys(r.counts))])].sort();
 const selectedQuery={...scope,stack_filter:{spec,cells:selection}};
 const history={...scope,stack_filter:{spec,cells:drill?.cells??selection},...(drill?{stat:drill.stat,hits:drill.hits}:{})};
 return <><section className="panel position-view stack-view">
 <div className="analysis-toolbar stack-options">
   <label>{t("Stack basis")} <select className="btn" aria-label={t("Stack basis")} value={spec.basis} onChange={e=>update(e.target.value==='hero'?{basis:'hero',edges:spec.edges}:{basis:'opponent',edges:spec.edges,role:'sole',position:'',street:0})}><option value="hero">{t("Hero starting stack")}</option><option value="opponent">{t("Role-bound effective stack")}</option></select></label>
   {spec.basis==='opponent'&&<><label>{t("Opponent role")} <select className="btn" aria-label={t("Stack opponent role")} value={spec.role} onChange={e=>update({...spec,role:e.target.value,street:e.target.value==='aggressor'?1:0})}>{Object.entries(roles).map(([k,v])=><option key={k} value={k}>{t(v)}</option>)}</select></label>
   <label>{t("Opponent position")} <select className="btn" aria-label={t("Stack opponent position")} value={spec.position??''} onChange={e=>update({...spec,position:e.target.value})}><option value="">{t("All positions")}</option>{posOrder.filter(Boolean).map(p=><option key={p}>{p}</option>)}</select></label>
   {['push','reply','aggressor'].includes(spec.role??'')&&<label>{t("Street")} <select className="btn" aria-label={t("Stack role street")} value={spec.street??0} onChange={e=>update({...spec,street:+e.target.value})}>{['Preflop','Flop','Turn','River'].map((s,i)=>i===0&&spec.role==='aggressor'?null:<option key={s} value={i}>{t(s)}</option>)}</select></label>}</>}
   <label>{t("Seats")} <select className="btn" aria-label={t("Stack table seats")} value={seats} onChange={e=>setSeats(e.target.value)}><option value="">{t("All")}</option>{Array.from({length:stage==='rush'?4:8},(_,i)=><option key={i}>{i+2}</option>)}</select></label>
   <button className="btn" disabled={!selection.length} onClick={()=>{setPicked({token,cells:[]});setDrill(undefined)}}>{t("All stack cells")}</button>{mode==='cross'&&<label><input type="checkbox" checked={showEmpty} onChange={e=>{setShowEmpty(e.target.checked);setPicked({token,cells:[]});setDrill(undefined)}}/> {t("Show empty cells")}</label>}
   <details className="analysis-columns"><summary>{t("Columns")}</summary><div className="panel">{statOptions.map(k=><label key={k}><input type="checkbox" checked={cols.includes(k)} onChange={()=>setCols(prev=>prev.includes(k)?prev.filter(x=>x!==k):[...prev,k])}/> {statName(k)}</label>)}</div></details>
 </div>
 <div className="analysis-toolbar stack-boundaries"><label>{t("Stack boundaries (BB)")} <input className="btn" aria-label={t("Stack boundaries (BB)")} value={draft} onChange={e=>{setDraft(e.target.value);setFault(false)}} onKeyDown={e=>{if(e.key==='Enter')saveEdges()}}/></label><button className="btn" onClick={saveEdges}>{t("Apply boundaries")}</button><button className="btn" onClick={()=>{const edges=defaultEdges(stage);update({...spec,edges});setDraft(edges.join(", "))}}>{t("Default boundaries")}</button><span className="muted">{num(total.n)} / {num(all)} {t("hands")} · {t("Relevant sample")}: {num(all)} / {num(d?.all_hands)}</span>{d&&d.rows.some(r=>r.band===-1&&r.n>0)&&<span className="muted">{t("Unknown stack")}: {num(d.rows.filter(r=>r.band===-1).reduce((n,r)=>n+r.n,0))}</span>}</div>
 {fault&&<p role="alert" className="analysis-note">{t("Enter 1–12 strictly increasing positive BB boundaries, separated by spaces or commas.")}</p>}
 <p className="analysis-note">{t(spec.basis==='hero'?"Hand-start Hero stack divided by the recorded BB, before antes and blinds.":"Effective stack is min(Hero, one uniquely matched opponent) at hand start. No matching role is excluded; multiple matches are ambiguous.")}</p>
 {(filters.min_bb||filters.max_bb)&&<p className="analysis-note">{t("Global effective BB limits retain the existing table-wide definition and intersect this stack basis.")}</p>}
 {!d?<p className="empty" role="status">{response?.error??t("Loading stack analytics…")}</p>:<div className="table-scroll stack-scroll study-position-scroll" role="region" aria-label={t("Stack band")} tabIndex={0}><table className={`position-grid compact-grid stack-grid ${mode==="cross"?"cross-grid":""}`}><thead><tr>{mode==='cross'&&<th><button onClick={()=>sortBy('position')}>{t("Position")}</button></th>}<th><button onClick={()=>sortBy('band')}>{t("Stack band")} {sort==='band'?(asc?'↑':'↓'):''}</button></th>{resultColumns.map(([k,label])=><th key={k} data-col-group={tableColumnGroup(k)}><button title={t(label)} onClick={()=>sortBy(k)}>{t(shortHeaders[k]??label)} {sort===k?(asc?'↑':'↓'):''}</button></th>)}{cols.map(k=><th key={k} data-col-group={tableColumnGroup(k)}><button onClick={()=>sortBy(k)}>{statName(k)} % {sort===k?(asc?'↑':'↓'):''}</button></th>)}</tr></thead>
 <tbody>{rows.map(r=>{const cell=makeCell(r);return <tr key={cellKey(cell)} className={selection.some(c=>cellKey(c)===cellKey(cell))?'stack-selected':''}>{mode==='cross'&&<th scope="row">{r.position||'—'}</th>}<th scope="row"><label><input type="checkbox" aria-label={`${r.position} ${bandLabel(r.band,spec.edges)}`} checked={selection.some(c=>cellKey(c)===cellKey(cell))} onChange={()=>toggle(cell)}/><button className="history-link" onClick={()=>{setHistoryOpen(true);setPicked({token,cells:[cell]});setDrill(undefined)}}>{bandLabel(r.band,spec.edges)}</button></label></th>{resultColumns.map(([k])=><ValueCell key={k} r={r} k={k} total={all} act={r.n&&k==='n'?()=>{setHistoryOpen(true);setPicked({token,cells:[cell]});setDrill(undefined)}:undefined}/>)}{cols.map(k=><ValueCell key={k} r={r} k={k} total={all} source={leakSource(k,{...scope,stack_filter:{spec,cells:[cell]}},r.counts[k],(r.position?r.position+" · ":"")+bandLabel(r.band,spec.edges))} act={r.counts[k]?.[1]?()=>{setHistoryOpen(true);setDrill({stat:k,hits:r.counts[k][0]>0,cells:[cell]})}:undefined}/>)}</tr>})}</tbody>
 <tfoot><tr>{mode==='cross'&&<th>—</th>}<th>{t(selection.length?"Selected total":"Total")}</th>{resultColumns.map(([k])=><ValueCell key={k} r={total} k={k} total={all}/>)}{cols.map(k=><ValueCell key={k} r={total} k={k} total={all} source={leakSource(k,selectedQuery,total.counts[k])} act={total.counts[k]?.[1]?()=>{setHistoryOpen(true);setDrill({stat:k,hits:total.counts[k][0]>0,cells:selection})}:undefined}/>)}</tr></tfoot></table></div>}
 <details className="analysis-extra"><summary>{t("Diagnostics")}{!!total.unresolved&&" · "+t("Partial or unresolved EV:")}</summary><p>{t("Unknown stack and ambiguous opponent are separate bands. Showdown + non-showdown + unclassified equals Net; rates use all hands in the cell. EV includes stored values; partial / unresolved coverage is separate.")}</p>{fmt(total.unresolved)} / {fmt(total.n)} · {t("Missing numerical EV")}: {fmt(total.missing_numeric??0)} · {t("Missing EV status")}: {fmt(total.missing_status??0)}</details>
 <details className="analysis-extra" onToggle={e=>setGraphOpen(e.currentTarget.open)}><summary>{t("Results and comparison graphs")}</summary>{graphOpen&&<SelectionGraph query={selectedQuery} stackSpec={spec} bandLabel={b=>bandLabel(b,spec.edges)} stackLabel={stackBasisLabel(spec)}/>}</details>
 </section>{d&&<details className="panel tracker-hands position-hands" open={historyOpen} onToggle={e=>setHistoryOpen(e.currentTarget.open)}><summary>{t("Hands in this selection")}</summary>{drill&&<div className="analysis-toolbar"><strong>{t("Hand list only:")} {statName(drill.stat)}</strong><button className="btn" aria-pressed={drill.hits} onClick={()=>setDrill({...drill,hits:true})}>{t("Events")}</button><button className="btn" aria-pressed={!drill.hits} onClick={()=>setDrill({...drill,hits:false})}>{t("Opportunities")}</button><button className="btn" onClick={()=>setDrill(undefined)}>{t("Close drill")}</button></div>}{historyOpen&&<History key={JSON.stringify(history)} query={history} openReplay={openReplay}/>}</details>}</>;
}
const num=(n:number|undefined)=>n===undefined?'—':fmt(n,0);
export function PositionsStacks({stage,filters,openReplay,initialCross=false}:{initialCross?:boolean;stage:string;filters:Filters;openReplay:OpenReplay}){
 const [mode,setMode]=useState<Mode>(initialCross?'cross':'positions');
 return <div className="positions-stacks"><div className="panel analysis-toolbar"><div className="workspace-stages" aria-label={t("Position and stack mode")}>
 {([['positions','Positions'],['stacks','Stacks'],['cross','Positions × stacks']] as const).map(([k,n])=><button key={k} aria-pressed={mode===k} onClick={()=>setMode(k)}>{t(n)}</button>)}</div></div>{mode==='positions'?<Explorer stage={stage} filters={filters} openReplay={openReplay}/>:<StackWorkspace stage={stage} filters={filters} openReplay={openReplay} mode={mode}/>}</div>;
}
