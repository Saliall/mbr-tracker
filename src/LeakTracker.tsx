import {createContext,useContext,useEffect,useState,type ReactNode} from "react";
import {Target} from "lucide-react";
import {createPortal} from "react-dom";
import {t,localError,getLanguage} from "./i18n";
import {describeRule,validTree,type Rule} from "./LineBuilder";
import {call} from "./data";
import {frequency,STATS} from "./StatInfo";
import {statisticRegistry} from "./popupConfig";
import {History,type OpenReplay} from "./Explorer";
import type {LeakSource} from "./leakSource";
import {fmt} from "./Analytics";
import {pinnedPage,leakSeries,dateNumber,adjacentDates,sparkSeries} from "./leakDashboard";
import "./leak-tracker.css";

type Counts={hits:number;opps:number;hands:number;eligible_hands:number;value:number|null};
type Settings={name:string;comment:string;direction:"observe"|"increase"|"decrease"|"range";target:number|null;low:number|null;high:number|null;pinned:boolean};
type Goal=Settings&{id:string;database_id:number;format:number;semantic:string;analysis:number;compatible:boolean;source:LeakSource;baseline:Counts;cutoff:string;created_at:string;archived_at:string|null};
type Preview={cutoff:string;created_at:string;baseline:Counts;semantic:string;analysis:number;format:number};
type Detail=Goal&{current?:Counts;delta?:number|null;information?:{level:string;variation:number|null};points?:Array<Counts&{date:string}>;window?:{n:number;first:string|null;last:string|null};history?:object;incompatible?:boolean};
type Context={db?:number;refresh:number;version:number;blocked:boolean;changed:()=>void};
const LeakContext=createContext<Context>({refresh:0,version:0,blocked:true,changed:()=>{}});
const trackerLabel=(s:string)=>t(statisticRegistry[s]?.label??s);
const describeKey:Record<string,string>={pre_event:"Preflop event",table_players:"Players dealt in",opponent:"Sole opponent position",outcome:"Net result",showdown:"Hero showdown",net_min:"Net min",net_max:"Net max",delta_min:"Net minus EV min",delta_max:"Net minus EV max",stage:"Stage",position:"Position",chosen:"Hero position",min_bb:"Min eff. BB",max_bb:"Max eff. BB (excl.)",buyin:"Buy-in",level:"Legacy blind level",bb_from:"BB from",bb_to:"BB to",seats:"Seats",profile_depth:"Profile stack band",popup_scope:"Popup filters",research:"Advanced hand filters",stack_filter:"Stack band",spec:"Context",cells:"Selected cells",basis:"Stack basis",role:"Opponent role",street:"Street",opener:"First raiser position",aggressor:"Decision aggressor",pusher:"Direct pusher position",push_depth:"Direct shove effective stack",relative:"Relative position",players:"Active trading context",pot:"Pot type",pots:"Pot type",sizing:"Open size",holding:"Starting hands",depth:"Profile stack band",direct:"Direct response",blind:"Blinds",context_stat:"Statistic",edges:"Stack boundaries (BB)",band:"Sizing band",metric:"Statistic",tree:"Logical conditions",kind:"Condition",items:"Conditions",steps:"Action sequence",min:"Minimum",max:"Maximum",mode:"Mode",action:"Action",who:"Actor",lo:"Minimum",hi:"Maximum",post_street:"Street seen",post_action:"Postflop action",leak_direct_sample:"Direct heads-up shove reactions"};
const ignore=new Set(["date_from","date_to","v","version","context_stat"]);
const labels:Record<string,string>={flop:"Flop",turn:"Turn",river:"River",bets:"Bets",calls:"Calls",checks:"Checks",raises:"Raises",folds:"Folds",limp:"Limp",call_open:"Call vs open",squeeze:"Squeeze",fold_threebet:"Fold vs 3bet",call_push:"Call push",open_push:"Open shove",cold_call:"Cold Call",rejam:"Rejam",call_direct_push:"Call direct shove",fold_fourbet:"Fold vs 4-Bet",reraised:"Reraised",won:"Won",lost:"Lost",flat:"Even",cbet:"Continuation bet",fold_cbet:"Fold to continuation bet",check_raise:"Check raise",missed_cbet:"Missed Flop C-Bet",delayed_cbet:"Delayed Turn C-Bet",turn_probe:"Turn probe",small:"≤2.25 BB",medium:">2.25–3 BB",large:">3 BB",rush:"Rush",final:"Final",hero:"Hero",opponent:"Opponent",ip:"In position (IP)",oop:"Out of position (OOP)",hu:"Heads-up",multi:"Multiway",open:"Open raiser",first:"First raiser",last:"Last preflop aggressor",yes:"Yes",no:"No",total:"Total",single:"Single-raised pot",unraised:"Unraised",threebet:"3-bet pot",fourbet:"4-bet pot",under10:"<10 BB",mid10:"10–<20 BB",mid20:"20–<40 BB",over40:"40+ BB",unknown:"Unknown",and:"AND",or:"OR",not:"NOT"};
function word(v:unknown){return typeof v==="boolean"?t(v?"Yes":"No"):t(labels[String(v)]??String(v));}
function describe(value:unknown,key=""):string{
 if(value==null||value===""||value===false)return "";
 if(Array.isArray(value)){const items=value.map(x=>describe(x,key)).filter(Boolean);return items.join(", ");}
 if(typeof value==="object"){
  const obj=value as Record<string,unknown>;
  if(key==="tree"&&validTree(value as Rule))return describeRule(value as Rule,getLanguage()==="ru");
  if(key==="stack_filter"&&obj.spec&&Array.isArray(obj.cells)){
   const sp=obj.spec as Record<string,unknown>,edges=sp.edges as number[];
   const bands=(obj.cells as {band:number;position?:string}[]).map(c=>{
    const b=c.band;const label=b===-3?t("Ambiguous opponent"):b===-1?t("Unknown stack"):b===0?"<"+edges[0]+" BB":b===edges.length?edges[b-1]+"+ BB":edges[b-1]+"–<"+edges[b]+" BB";
    return (c.position?c.position+" · ":"")+label;
   });
   return [sp.basis==="hero"?t("Hero starting stack"):t("Role-bound effective stack")+" · "+word(sp.role)+(sp.position?" · "+sp.position:""),sp.street? t(["Preflop","Flop","Turn","River"][Number(sp.street)]):"",bands.join(", ")].filter(Boolean).join(" · ");
  }
  return Object.entries(obj).filter(([k])=>!ignore.has(k)).map(([k,v])=>{const val=describe(v,k);return val? t(describeKey[k]??k.replace(/_/g," "))+": "+val:"";}).filter(Boolean).join(" · ");
 }
 return key==="street"&&typeof value==="number"?t(["Preflop","Flop","Turn","River"][value]??String(value)):word(value);
}
function contextText(s:LeakSource){return [describe(s.query),s.derived?describe({...s.derived.spec,band:s.derived.band,metric:s.derived.metric}):""].filter(Boolean).join(" · ");}
function contextShort(s:LeakSource){const q=s.query;const v=[word(q.stage),q.position||describe(q.chosen),q.profile_depth?word(q.profile_depth):"",q.bb_from||q.bb_to?t("BB from")+" "+String(q.bb_from||"—")+" · "+t("BB to")+" "+String(q.bb_to||"—"):"",q.level?t("Legacy blind level")+" "+String(q.level):"",s.row!==undefined?s.row:"",q.stack_filter?describe(q.stack_filter,"stack_filter"):"",q.popup_scope?describe(q.popup_scope):"",s.derived?describe({...s.derived.spec,band:s.derived.band}):""];return v.filter(Boolean).join(" · ");}
function defaultSettings(source:LeakSource):Settings{return {name:trackerLabel(source.stat)+(source.row&&source.row!=="Total"?" · "+source.row:""),comment:"",direction:"observe",target:null,low:null,high:null,pinned:false};}
function Info({source}:{source:LeakSource}) {
 const stat=source.stat;
 const likelyFast=["VPIP","PFR","RFI","Limp"].includes(stat);
 const rare=/4bet|4-Bet|River|river|probe|Missed|check-raise/i.test(stat)||source.derived?.spec.street===3;
 const def=STATS[stat];const definition=def?(getLanguage()==="ru"?def.help:def.en)+"\n":"";
 return <span className="leak-info" data-stat-tooltip={definition+t(likelyFast?"Often encountered: changes may become visible relatively quickly in broad samples.":rare?"Rare or tightly defined situations may require a very large archive.":"Tactical situations occur less often; expect longer observation than broad preflop frequencies.")+" "+t("A narrow context reduces opportunities. A target is your chosen tracking goal, not a strategy recommendation.")} tabIndex={0} aria-label={t("Sample guidance")}>ⓘ</span>;
}
function ContextPanel({source}:{source:LeakSource}){return <div className="leak-context"><strong>{t("Saved game context")}</strong><p>{contextText(source)||t("All matching hands")}</p>{(source.query.date_from||source.query.date_to)?<small>{t("Original baseline period")}: {String(source.query.date_from||"—")} – {String(source.query.date_to||"—")} ({t("exclusive end")}). {t("Date limits are not reused for new play.")}</small>:<small>{t("Baseline: all matching historical hands up to the cutoff.")}</small>}</div>;}
function SettingsForm({initial,onSave,onCancel,busy}:{initial:Settings;onSave:(v:Settings)=>void;onCancel:()=>void;busy:boolean}){
 const [value,set]=useState<Settings>(()=>({name:initial.name,comment:initial.comment,direction:initial.direction,target:initial.target,low:initial.low,high:initial.high,pinned:initial.pinned}));
 const field=(k:keyof Settings,v:unknown)=>set(prev=>({...prev,[k]:v}));
 const numeric=(key:"target"|"low"|"high",label:string)=><label>{t(label)}<input aria-label={t(label)} required type="number" min="0" max="100" step="any" value={value[key]??""} onChange={e=>field(key,e.target.value===""?null:Number(e.target.value))}/></label>;
 return <form className="leak-form" onSubmit={e=>{e.preventDefault();onSave(value);}}>
  <label>{t("Goal name")}<input aria-label={t("Goal name")} maxLength={120} required value={value.name} onChange={e=>field("name",e.target.value)}/></label>
  <label>{t("Coach note")}<textarea aria-label={t("Coach note")} maxLength={2000} rows={2} value={value.comment} onChange={e=>field("comment",e.target.value)}/></label>
  <label>{t("Direction")}<select aria-label={t("Direction")} value={value.direction} onChange={e=>field("direction",e.target.value)}>
   {([["observe","Observe only"],["increase","Increase"],["decrease","Decrease"],["range","Hold a range"]] as const).map(([v,l])=><option key={v} value={v}>{t(l)}</option>)}</select></label>
  {value.direction==="increase"||value.direction==="decrease"?numeric("target","Target (%)"):value.direction==="range"?<div className="leak-form-row">{numeric("low","Lower target (%)")}{numeric("high","Upper target (%)")}</div>:null}
  <label className="leak-checkbox"><input type="checkbox" checked={value.pinned} onChange={e=>field("pinned",e.target.checked)}/> {t("Pin to Overview")}</label>
  <div className="leak-buttons"><button type="submit" className="btn primary" disabled={busy}>{t("Save goal")}</button><button type="button" className="btn" onClick={onCancel} disabled={busy}>{t("Cancel")}</button></div>
 </form>;
}
export function LeakProvider({db,refresh,blocked,children}:{db?:number;refresh:number;blocked:boolean;children:ReactNode}){
 const [version,setVersion]=useState(0),[menu,setMenu]=useState<{source:LeakSource;x:number;y:number}>(),[source,setSource]=useState<LeakSource>(),[preview,setPreview]=useState<Preview>(),[error,setError]=useState(""),[busy,setBusy]=useState(false);
 const close=()=>{setSource(undefined);setPreview(undefined);setError("");setMenu(undefined);};
 useEffect(()=>{close()},[db,refresh,blocked]);
 useEffect(()=>{
  const event=(e:Event)=>{if(!db||blocked)return;const d=(e as CustomEvent).detail;setMenu(d);};
  window.addEventListener("mbr-leak-source",event);return()=>window.removeEventListener("mbr-leak-source",event);
 },[db,blocked]);
 useEffect(()=>{
  if(!menu&&!source)return;
  const handler=(e:KeyboardEvent)=>{if(e.key==="Escape"&&!busy){e.preventDefault();e.stopImmediatePropagation();close();}};
  const cancel=(e:MouseEvent)=>{if(menu&&!(e.target instanceof Element&&e.target.closest(".leak-menu")))setMenu(undefined);};
  window.addEventListener("keydown",handler,true);window.addEventListener("pointerdown",cancel);
  return()=>{window.removeEventListener("keydown",handler,true);window.removeEventListener("pointerdown",cancel);};
 },[menu,source,busy]);
 useEffect(()=>{
  if(!source||!db)return;const ctrl=new AbortController();let alive=true;
  call<Preview>("leak",{action:"preview",database_id:db,source},ctrl.signal).then(p=>{if(alive)setPreview(p)},e=>{if(alive)setError(localError(e))});
  return()=>{alive=false;ctrl.abort()};
 },[source,db]);
 const save=async(config:Settings)=>{
  if(!preview||!source||!db||busy)return;
  setBusy(true);setError("");
  try{await call("leak",{action:"create",database_id:db,source,preview,config});setVersion(v=>v+1);close()}catch(e){setError(localError(e))}finally{setBusy(false)}
 };
 return <LeakContext.Provider value={{db,refresh,version,blocked,changed:()=>setVersion(v=>v+1)}}>{children}
  {menu&&createPortal(<div role="menu" className="leak-menu panel" style={{left:Math.max(4,Math.min(menu.x,innerWidth-222)),top:Math.max(4,Math.min(menu.y,innerHeight-48))}}><button type="button" role="menuitem" className="btn" autoFocus onClick={()=>{setSource(menu.source);setMenu(undefined);setPreview(undefined);setError("")}}>{t("Add to Leak Tracker")}</button></div>,document.body)}
  {source&&createPortal(<div className="overlay leak-overlay"><section className="panel leak-dialog" role="dialog" aria-modal="true" aria-label={t("Add to Leak Tracker")}>
   <div className="panelhead"><h2>{t("Add to Leak Tracker")} · {trackerLabel(source.stat)}</h2><button className="btn ml-auto" onClick={close} disabled={busy}>{t("Close")}</button></div>
   <ContextPanel source={source}/>
   {preview?<><div className="leak-baseline" data-leak-preview="true"><b>{t("Baseline")}: {frequency(preview.baseline.value)} · {t("Events / opportunities")}: {fmt(preview.baseline.hits)}/{fmt(preview.baseline.opps)} · {t("Hands")}: {fmt(preview.baseline.hands)} <Info source={source}/></b><small>{t("Tracking cutoff")}: {preview.cutoff}</small></div><SettingsForm initial={defaultSettings(source)} onSave={save} onCancel={close} busy={busy}/></>:<p>{error||t("Calculating exact baseline…")}</p>}
   {preview&&error&&<p role="alert">{error}</p>}
  </section></div>,document.body)}
 </LeakContext.Provider>
}
function useLeakQuery<T>(request:object|null){
 const {db,refresh,version,blocked}=useContext(LeakContext);
 const key=JSON.stringify([db,refresh,version,request,blocked]);
 const [result,set]=useState<{key:string;value?:T;error?:string}>();
 useEffect(()=>{if(!db||!request||blocked)return;let active=true;const c=new AbortController();call<T>("leak",{...request,database_id:db},c.signal).then(value=>{if(active)set({key,value})},e=>{if(active)set({key,error:localError(e)})});return()=>{active=false;c.abort()}},[key]);
 return result?.key===key?result:undefined;
}
function targetText(g:Goal){return g.direction==="observe"?t("Observe only"):g.direction==="range"?frequency(g.low)+" – "+frequency(g.high): (g.direction==="increase"?"↑ ":"↓ ")+frequency(g.target)}
function tone(g:Detail){if(g.delta==null||g.direction==="observe"||!g.current||g.current.value==null||g.baseline.value==null)return "";let score=g.delta*(g.direction==="decrease"?-1:1);if(g.direction==="range"){const distance=(v:number)=>Math.max((g.low??0)-v,v-(g.high??100),0);score=distance(g.baseline.value)-distance(g.current.value)}return score>0?"positive":score<0?"negative":""}
function deltaText(g:Detail){return g.delta==null?"—":fmt(g.delta,2,true)+" "+t("pp")}
function Pair({c}:{c:Counts|undefined}){
 const [expanded,setExpanded]=useState(false);
 const detail=c?fmt(c.hits)+"/"+fmt(c.opps):"—";
 const label=t("Events / opportunities")+": "+detail;
 return <button type="button" className="ix-sample" aria-label={frequency(c?.value)+" · "+label} aria-expanded={expanded}
  title={label} onClick={()=>setExpanded(v=>!v)} onBlur={()=>setExpanded(false)} onKeyDown={e=>{if(e.key==="Escape")setExpanded(false)}}>
  {frequency(c?.value)}<span className="ix-count-tip" hidden={!expanded}>{label}</span>
 </button>;
}
function GoalSpark({g}:{g:Detail}){
 const points=sparkSeries(g.points??[]);
 if(!points.length)return null;
 const first=dateNumber(points[0].date),span=Math.max(1,dateNumber(points.at(-1)!.date)-first);
 const x=(date:string)=>2+96*(dateNumber(date)-first)/span,y=(value:number)=>32-30*value/100;
 return <svg className="spark leak-spark" viewBox="0 0 100 36" preserveAspectRatio="none" role="img" aria-label={t("Tracked frequency over time")}>
  {points.map((p,i)=>{const prev=points[i-1];return <g key={p.date}>{i>0&&p.join&&<line x1={x(prev.date)} x2={x(p.date)} y1={y(prev.v)} y2={y(p.v)} stroke="#6aaaff" strokeWidth="1.7"/>}<circle cx={x(p.date)} cy={y(p.v)} r="1.9" fill="#6aaaff"/></g>})}
 </svg>;
}
function PinnedGoalCard({goal,open}:{goal:Goal;open:(id:string)=>void}){
 const r=useLeakQuery<Detail>(goal.compatible?{action:"detail",id:goal.id,mode:"since",interval:"day"}:null);
 const g=r?.value;const context=contextShort(goal.source);const target=goal.direction==="observe"?null:targetText(goal);
 return <button type="button" className="panel metric leak-card" data-leak-pin={goal.id} data-stage={String(goal.source.query.stage)} onClick={()=>open(goal.id)}
   title={[goal.name,contextText(goal.source),g?.current?frequency(g.current.value):null,target].filter(Boolean).join(" · ")}>
  <div className="leak-card-title">{goal.name}</div>
  <small className="leak-card-context">{context}</small>
  <div className="leak-card-bottom">
   <div className="leak-card-values"><div className="value">{frequency(g?.current?.value)}</div>
    {!goal.compatible?<small>{t("Statistic definition changed")}</small>:r?.error?<small>{t("Could not load tracked goals.")}</small>:target!==null?<small className="leak-card-target" title={t("Target")+": "+target}>{target}</small>:<small>{t("Observe only")}</small>}
   </div>
   {g&&<GoalSpark g={g}/>}
  </div>
 </button>;
}
export function PinnedLeaks({stage,open}:{stage:"rush"|"final";open:(id:string)=>void}){
 const [offset,setOffset]=useState(0);const ctx=useContext(LeakContext);
 useEffect(()=>setOffset(0),[ctx.db,ctx.version,stage]);
 const r=useLeakQuery<Goal[]>({action:"list"});
 if(r?.error)return <p className="leak-note" role="status">{t("Could not load tracked goals.")} <button className="btn" onClick={ctx.changed}>{t("Retry")}</button></p>;
 const page=pinnedPage(r?.value??[],stage,offset);
 if(!page.total)return null;
 return <div className="metrics has-roi leak-pinned" aria-label={t("Pinned Leak Tracker goals")}>
  {page.rows.map(g=><PinnedGoalCard key={g.id} goal={g} open={open}/>)}
  {page.total>4&&<div className="leak-pagination"><button className="btn" disabled={!page.offset} onClick={()=>setOffset(page.offset-4)} aria-label={t("Previous")}>‹</button><span>{page.offset+1}–{Math.min(page.offset+4,page.total)} / {page.total}</span><button className="btn" disabled={page.offset+4>=page.total} onClick={()=>setOffset(page.offset+4)} aria-label={t("Next")}>›</button></div>}
 </div>;
}
function Help(){return <details className="panel leak-help"><summary>{t("How to use Leak Tracker")}</summary><ul>
 {[ "Choose a meaningful statistic and context in the profile or popup. Right-click a frequency cell and add a personal goal.",
 "VPIP, PFR and RFI often occur, so broad samples can reveal changes sooner.",
 "3-Bet, Squeeze, blind defense and responses to continuation bets need longer observation.",
 "Cold 4-Bet, rare postflop lines, river actions and narrow combinations of position, stack and sizing may need a very large archive.",
 "Hands are not opportunities: only decisions where the statistic could occur enter its denominator. Narrow filters slow down the accumulation of opportunities.",
 "The chosen target is yours or your coach’s. Reaching it does not prove that the strategy improved.",
 "Read the sample guidance as a practical estimate, not statistical significance or an optimal value."].map(x=><li key={x}>{t(x)}</li>)}
 </ul></details>}
function Informativeness({g}:{g:Detail}){
 const level=g.information?.level??"none";
 const msg:Record<string,string>={none:"One of the periods has no relevant opportunities. There is nothing comparable yet.",limited:"Limited evidence: the observed change is small relative to typical variation, or events are sparse. Continue observing.",early:"Early indication: the change is visible, but more opportunities may materially change the picture.",clearer:"More informative indication: the change is relatively large compared with estimated variation. It still does not establish strategic improvement.",quiet:"No clear movement: both periods contain observations, but the difference is smaller than estimated ordinary variation. This does not prove that play is unchanged."};
 return <div className="leak-information"><b>{t("Sample informativeness")}: {t({none:"Not comparable",limited:"Limited",early:"Early indication",clearer:"More informative",quiet:"No clear movement"}[level]??"Limited")} <Info source={g.source}/></b><small>{t(msg[level]??msg.limited)} {g.current&&g.window&&g.window.n>0&&g.current.eligible_hands/g.window.n<.05?t("This context is infrequent in the selected hands."):""}</small><small>{t("Descriptive estimate only. Decisions may be related; not a statistical significance test.")}</small></div>
}
function LeakGraph({g,cumulative,mode}:{g:Detail;cumulative:boolean;mode:string}){
 const values=leakSeries(g.points??[],cumulative);
 const valid=values.filter(p=>p.v!==null);
 const firstDate=values[0]?.date??g.cutoff.slice(0,10),minDate=mode==="since"?g.cutoff.slice(0,firstDate.length):firstDate,lastDate=values.at(-1)?.date??minDate;
 const start=dateNumber(minDate),end=dateNumber(lastDate),span=Math.max(1,end-start);
 const x=(s:string)=>54+660*(dateNumber(s)-start)/span,y=(n:number)=>175-1.42*n;
 const target=g.direction==="range"?g.low:g.direction==="observe"?null:g.target;
 return <div className="leak-graph panel"><div className="panelhead"><h3>{t("Progress chart")}</h3><span className="muted">{t(cumulative?"Cumulative in selection":"Separate intervals")}</span></div>
  <div className="leak-chart-baseline">{t("Fixed baseline")}: <Pair c={g.baseline}/> · {g.cutoff}</div>
  <svg className="leak-plot" viewBox="0 0 760 220" role="img" aria-label={t("Tracked frequency over time")}>
   {[0,25,50,75,100].map(v=><g key={v}><line x1="54" x2="714" y1={y(v)} y2={y(v)} stroke="#2b3849" strokeDasharray="3 4"/><text x="44" y={y(v)+4} textAnchor="end" fill="#9aaac0" fontSize="11">{v}%</text></g>)}
   {g.baseline.value!==null&&<g><line x1="54" x2="714" y1={y(g.baseline.value)} y2={y(g.baseline.value)} stroke="#96a9bc" strokeDasharray="3 5"/>{mode==="since"&&<circle cx="54" cy={y(g.baseline.value)} r="4" fill="#96a9bc"><title>{t("Fixed baseline")}: {frequency(g.baseline.value)} · {g.baseline.hits}/{g.baseline.opps}</title></circle>}</g>}
   {target!=null&&(g.direction==="range"?<rect x="54" width="660" y={y(g.high??target)} height={Math.max(1,y(target)-y(g.high??target))} fill="#2dd4bf" opacity=".14"/>:<line x1="54" x2="714" y1={y(target)} y2={y(target)} stroke="#2dd4bf" strokeDasharray="7 4"/>)}
   {values.map((p,i)=>{const prev=values[i-1];const adjacent=prev&&adjacentDates(prev.date,p.date);return p.v==null?null:<g key={p.date}>{adjacent&&prev.v!=null&&<line x1={x(prev.date)} x2={x(p.date)} y1={y(prev.v)} y2={y(p.v)} stroke="#6aaaff" strokeWidth="2"/>}<circle cx={x(p.date)} cy={y(p.v)} r="3.3" fill="#6aaaff"><title>{p.date}: {frequency(p.v)} · {cumulative?p.ch:p.hits}/{cumulative?p.co:p.opps} {t("opportunities")}; {t("Interval opportunities")}: {p.opps}</title></circle></g>})}
   <text x="54" y="201" fill="#9aaac0" fontSize="11">{minDate}</text><text x="714" y="201" textAnchor="end" fill="#9aaac0" fontSize="11">{lastDate}</text>
   {!valid.length&&<text x="384" y="107" textAnchor="middle" fill="#c0cbdc" fontSize="13">{t("No eligible opportunities")}</text>}
  </svg>
  <small>{t("Grey: fixed baseline · turquoise: target · blue: observed frequency. Gaps are not interpolated.")}</small>
  {!!values.length&&<details><summary>{t("Interval counts")}{values.length>120?" · "+t("Last")+" 120":""}</summary><div className="table-scroll"><table className="compact-grid"><thead><tr>{["Period","Events","Opportunities","Frequency"].map(x=><th key={x}>{t(x)}</th>)}</tr></thead><tbody>{values.slice(-120).map(p=><tr key={p.date}><td>{p.date}</td><td>{fmt(p.hits)}</td><td>{fmt(p.opps)}</td><td>{frequency(p.value)}</td></tr>)}</tbody></table></div></details>}
 </div>
}
export function LeakWorkspace({initialId,openReplay}:{initialId?:string;openReplay:OpenReplay}){
 const ctx=useContext(LeakContext);
 const list=useLeakQuery<Goal[]>({action:"list"});
 const [selected,select]=useState(initialId??""),[archive,setArchive]=useState(false),[mode,setMode]=useState("since"),[dateFrom,setFrom]=useState(""),[dateTo,setTo]=useState(""),[interval,setInterval]=useState("day"),[cumulative,setCumulative]=useState(true),[editing,edit]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState(""),[deleteConfirm,confirmDelete]=useState(false),[historyOpen,setHistoryOpen]=useState(false);
 useEffect(()=>{if(initialId)select(initialId)},[initialId]);
 const goals=list?.value??[];const items=goals.filter(g=>archive?!!g.archived_at:!g.archived_at);
 const goal=goals.find(g=>g.id===selected)??items[0];
 const validDate=mode!=="custom"||!!dateFrom&&!!dateTo&&dateFrom<=dateTo;
 const detail=useLeakQuery<Detail>(goal&&goal.compatible&&validDate?{action:"detail",id:goal.id,mode,date_from:dateFrom,date_to:dateTo,interval}:null);
 const g=detail?.value; 
 const action=async(kind:string,config?:Settings)=>{
  if(!goal||!ctx.db||busy)return;setBusy(true);setError("");
  try{await call("leak",{action:kind,id:goal.id,database_id:ctx.db,...(config?{config}:{})});ctx.changed();edit(false);confirmDelete(false);if(kind==="archive")setArchive(true);if(kind==="restore")setArchive(false);if(kind==="delete")select("")}catch(e){setError(localError(e))}finally{setBusy(false)}
 };
 return <section className="leak-workspace"><div className="leak-layout"><section className="panel leak-sidebar"><div className="panelhead"><h2>{t("Goals")} <small>{t("Experimental")}</small></h2></div><div className="workspace-stages"><button aria-pressed={!archive} onClick={()=>{setArchive(false);select("")}}>{t("Active")}</button><button aria-pressed={archive} onClick={()=>{setArchive(true);select("")}}>{t("Archived")}</button></div>
 {!list?.value?<p>{list?.error??t("Loading…")}</p>:!items.length?<p className="empty">{(archive?t("No archived goals"):(getLanguage()==="ru"?"Активных целей пока нет.":"No active goals yet."))}</p>:items.map(item=><button className="leak-goal-entry" aria-pressed={goal?.id===item.id} key={item.id} data-leak-goal={item.id} onClick={()=>{select(item.id);edit(false);confirmDelete(false);setError("")}}><b>{item.name}</b><small>{contextShort(item.source)}</small><span>{targetText(item)} {item.pinned?" · ★":""}</span></button>)}</section>
 <div className="leak-main">{goal?<><section className="panel leak-detail"><div className="panelhead"><h2>{goal.name} <Info source={goal.source}/></h2><div className="leak-buttons"><button className="btn" disabled={busy} onClick={()=>edit(!editing)}>{t("Edit goal")}</button><button className="btn" disabled={busy} onClick={()=>action(goal.archived_at?"restore":"archive")}>{t(goal.archived_at?"Restore goal":"Archive goal")}</button><button className="btn" disabled={busy} onClick={()=>confirmDelete(!deleteConfirm)}>{t("Delete goal")}</button></div></div>
 {deleteConfirm&&<div className="leak-buttons"><b>{t("Delete this goal permanently?")}</b><button className="btn" onClick={()=>action("delete")} disabled={busy}>{t("Delete")}</button><button className="btn" onClick={()=>confirmDelete(false)}>{t("Cancel")}</button></div>}
 {editing&&<SettingsForm key={goal.id} initial={goal} onSave={v=>action("edit",v)} onCancel={()=>edit(false)} busy={busy}/>}
 {error&&<p role="alert">{error}</p>}
 {!goal.compatible?<p role="alert">{t("Statistic definition changed. Keep this baseline or create a new goal; incompatible values are not compared.")}</p>:<>
 <div className="analysis-toolbar leak-period"><label>{t("Observation period")} <select aria-label={t("Observation period")} value={mode} onChange={e=>setMode(e.target.value)}>{[["since","Since start"],["5000","Last 5,000 hands"],["10000","Last 10,000 hands"],["20000","Last 20,000 hands"],["custom","Custom period"]].map(([v,l])=><option key={v} value={v}>{t(l)}</option>)}</select></label>
 {mode==="custom"&&<><label>{t("From")} <input type="date" aria-label={t("From")} value={dateFrom} onChange={e=>setFrom(e.target.value)}/></label><label>{t("To (incl.)")} <input type="date" aria-label={t("To (incl.)")} value={dateTo} onChange={e=>setTo(e.target.value)}/></label></>}</div>
 <div className="leak-metrics"><div><small>{t("Baseline")}</small><b><Pair c={goal.baseline}/></b><small>{t("Hands")}: {fmt(goal.baseline.hands)} · {t("Relevant")}: {fmt(goal.baseline.eligible_hands)}</small></div><div><small>{t("Current")}</small><b><Pair c={g?.current}/></b><small>{g?.current?t("Hands")+": "+fmt(g.current.hands)+" · "+t("Relevant")+": "+fmt(g.current.eligible_hands):"—"}</small></div><div><small>{t("Target")}</small><b>{targetText(goal)}</b></div><div><small>{t("Change")}</small><b className={g?tone(g):""}>{g?deltaText(g):"—"}</b></div></div>
 </>}</section>
 {goal.compatible&&(!g?<p role="status">{validDate?detail?.error??t("Loading progress…"):t("Choose a valid period.")}</p>:<>
 <div className="analysis-toolbar leak-chart-controls"><button className="btn" aria-pressed={cumulative} onClick={()=>setCumulative(true)}>{t("Cumulative")}</button><button className="btn" aria-pressed={!cumulative} onClick={()=>setCumulative(false)}>{t("Separate intervals")}</button><select aria-label={t("Interval")} value={interval} onChange={e=>setInterval(e.target.value)}><option value="day">{t("Daily")}</option><option value="month">{t("Monthly")}</option></select></div>
 <LeakGraph g={g} cumulative={cumulative} mode={mode}/>
 <section className="panel leak-secondary"><Informativeness g={g}/>{g.window&&<p className="leak-note">{t("Played window")}: {g.window.first??"—"} – {g.window.last??"—"} · {fmt(g.window.n)} {t("stage hands")} · {fmt(g.current?.opps??0)} {t("relevant opportunities")}</p>}<small>{t("Last N uses the latest played hands of the saved stage after the cutoff, then intersects the saved game context.")}</small></section>
 {g.history&&<details className="panel leak-history" open={historyOpen} onToggle={e=>setHistoryOpen(e.currentTarget.open)}><summary>{t("Relevant opportunity hands")}</summary>{historyOpen&&<History key={JSON.stringify(g.history)} query={g.history} openReplay={openReplay}/>}</details>}
 </>)}<section className="panel leak-secondary leak-saved"><ContextPanel source={goal.source}/>{goal.comment&&<p className="leak-note"><strong>{t("Coach note")}: </strong>{goal.comment}</p>}<small>{t("Started")}: {goal.created_at} · {t("Tracking cutoff")}: {goal.cutoff} {goal.archived_at&&" · "+t("Archived through")+": "+goal.archived_at}</small></section></>:<div className="panel ix-empty-goal"><Target size={29} strokeWidth={1.5} aria-hidden="true"/><div><h3>{t(archive?"No archived goals":"Select or create a goal.")}</h3><p>{t(archive?"Archived":"Right-click a statistic in Overview, Profile, a popup, or Positions & Stacks.")}</p></div></div>}</div></div><Help/></section>
}
