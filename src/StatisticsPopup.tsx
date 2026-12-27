import {Results,type Cohort} from "./Cohort";
import {StrategyEntry} from "./StrategyComparison";
import {mergeResults,type Result} from "./popupTotals";
import {leakCell,leakSource} from "./leakSource";
import {frequency} from "./StatInfo";
import {useEffect,useRef,useState} from "react";
import {t,useLanguage} from "./i18n";
import {Pin, Maximize2, X} from "lucide-react";
import {usePopupQuery} from "./popupQuery";
import {searchStreet} from "./statSearch";
import {CBetAnalytics} from "./CBetAnalytics";
import {fmt} from "./Analytics";
import {frequencyHelp} from "./StatInfo";
import {History,type OpenReplay,type Snapshot} from "./Explorer";
import {StatMatrix, type StatData} from "./StatDetail";
import {templatesFor,rateKeys,statisticRegistry,type Axis,type PopupScope} from "./popupConfig";
import "./statistics-popup.css";

export type PopupStart={family:string;stat?:string;position?:string};
type Pair=[number,number];
type Frequency={hands:number;stats:Record<string,Pair>};
type Rows<T>={rows:Record<string,T>};
const order=["UTG","UTG+1","MP","MP+1","HJ","CO","BTN","BTN/SB","SB","BB"];
const depths=[["under10","<10 BB"],["mid10","10–<20 BB"],["mid20","20–<40 BB"],["over40","40+ BB"]] as const;
const axes:Record<Axis,string>={total:"Total",position:"Hero position",depth:"Profile stack band",seats:"Players dealt in",opener:"First raiser position",aggressor:"Decision aggressor",pusher:"Direct pusher position",push_depth:"Direct shove effective stack"};
const resultCols=[["net","Net Chips"],["bb100","BB/100"],["evbb100","EV BB/100"],["showdown","Showdown"],["non_showdown","Non-showdown"],["unknown","Unclassified"]] as const;
const statTitle=(id:string)=>t(statisticRegistry[id]?.label??(id==="@sample"?"Hands":id));
const compactRate=(h:number,o:number)=>frequency(o?100*h/o:null,1,"∅");
const rowLabel=(group:string)=>group==="total"?t("Total"):depths.find(([k])=>k===group)?.[1]??(group==="unknown"?t("Unknown"):group);
const seats=(stage:string)=>Array.from({length:stage==="final"?8:4},(_,i)=>String(i+2));
function ranks(axis:Axis,group:string){
  const n=["position","opener","aggressor","pusher"].includes(axis)?order.indexOf(group):["depth","push_depth"].includes(axis)?depths.findIndex(([k])=>k===group):axis==="seats"?-Number(group):0;
  return group==="total"?-1000:n===-1&&axis!=="seats"?1000:n;
}
export function StatisticsPopup({start,stage,data,query,openReplay,close}:{start:PopupStart;stage:string;data:Snapshot;query:Record<string,unknown>;openReplay:OpenReplay;close:()=>void}) {
  const ru=useLanguage()==="ru";
  const configs=templatesFor(stage);
  const [family,setFamily]=useState(start.family);
  const spec=configs.find(x=>x.id===family)??configs[0];
  const allKeys=rateKeys(spec);
  const [axis,setAxis]=useState<Axis>(start.position&&spec.axes.includes("position")?"position":spec.axes[0]);
  const [local,setLocal]=useState<PopupScope>({});
  const shoveAxis=axis==="pusher"||axis==="push_depth";
  const pressureAxis=spec.id==="push"&&axis==="depth";
  const keys=allKeys.filter(id=>(!shoveAxis||id.includes("direct push"))&&(!pressureAxis||!id.includes("direct push"))&&(!local.relative||statisticRegistry[id]?.group.toLowerCase()===local.street));
  const [pin,setPin]=useState(false),[wide,setWide]=useState(false);
  const [pane,setPane]=useState<"tables"|"history"|"matrix">("tables");
  const [pick,setPick]=useState({stat:start.stat&&keys.includes(start.stat)?start.stat:spec.focus,group:start.position??"total"});
  const [hits,setHits]=useState(false);
  const [hand,setHand]=useState("");
  const [bucket,setBucket]=useState("");
  const [metric,setMetric]=useState("hands");
  const cache=useRef(new Map<string,unknown>()).current;
  const panel=useRef<HTMLElement>(null);
  useEffect(()=>{
    panel.current?.querySelector(".popup-scroll")?.scrollTo(0,0);
    panel.current?.scrollTo(0,0);
  },[family,pane,axis,local]);

  useEffect(()=>{
    const previous=document.activeElement instanceof HTMLElement?document.activeElement:null;
    panel.current?.focus({preventScroll:true});
    return ()=>{if(previous?.isConnected&&previous.getClientRects().length)previous.focus({preventScroll:true});};
  },[]);
  useEffect(()=>{
    const keydown=(event:KeyboardEvent)=>{
      const element=panel.current;
      if(!element?.getClientRects().length)return;
      if(document.querySelector(".leak-dialog,.leak-menu,.floating-replayer")||event.defaultPrevented)return;
      if(event.key==="Escape"&&!pin){
        event.preventDefault();
        if(pane!=="tables"){setPane("tables");return;}
        close();return;
      }
      if(pin||event.key!=="Tab")return;
      const focusables=Array.from(element.querySelectorAll<HTMLElement>("button:not(:disabled), select:not(:disabled), input:not(:disabled), summary, a[href]"))
        .filter(node=>node.getClientRects().length);
      const first=focusables[0],last=focusables.at(-1),active=document.activeElement;
      if(!first||!last)return;
      if(!focusables.some(n=>n===active)||(event.shiftKey&&active===first)||(!event.shiftKey&&active===last)){
        event.preventDefault();(event.shiftKey?last:first).focus();
      }
    };
    window.addEventListener("keydown",keydown);
    return ()=>window.removeEventListener("keydown",keydown);
  },[close,pane,pin]);

  const scope={...spec.baseScope,...local};
  const hasScope=Object.keys(scope).length>0;
  const knownPosition=axis==="position"&&!hasScope;
  const knownTotal=axis==="total"&&!hasScope;
  const report=usePopupQuery<Rows<Frequency>>("explore",keys.length&&!knownPosition&&!knownTotal?
    {...query,popup_scope:scope,popup_stats:keys,popup_group:axis}:null,cache);
  const localRows=knownTotal?{total:{hands:data.n,stats:data.stats}}:knownPosition?
    Object.fromEntries(data.positions.filter(r=>!(query.chosen as string[]|undefined)?.length||(query.chosen as string[]).includes(r.position))
      .map(row=>[row.position||"unknown",{hands:row.n,stats:row.counts}])):report?.value?.rows;
  function sum(rows:Record<string,Frequency>):Frequency {
    const total:Frequency={hands:0,stats:{}};
    for (const row of Object.values(rows)) {
      total.hands+=row.hands;
      for(const key of keys){
        const [h,o]=row.stats[key]??[0,0], [th,to]=total.stats[key]??[0,0];
        if(o)total.stats[key]=[th+h,to+o];
      }
    }
    return total;
  }
  const freq:Record<string,Frequency>|undefined=localRows?{total:sum(localRows),...localRows}:undefined;
  const groups=Object.keys(freq??{}).sort((a,b)=>ranks(axis,a)-ranks(axis,b)||a.localeCompare(b));
  const resultOn=spec.blocks.some(b=>b.kind==="results");
  const resultAxis=["opener","aggressor","pusher","push_depth"].includes(axis)?"position":axis;
  const result=usePopupQuery<Rows<Result>>("explore",resultOn?{...query,popup_scope:scope,popup_results:true,popup_group:resultAxis}:null,cache);
  const byResult=result?.value?.rows??{};
  const allResults=Object.values(byResult);
  const aggregated=allResults.length&&resultAxis!=="total"?mergeResults(allResults):undefined;
  const resultRows=aggregated?{...byResult,total:aggregated}:byResult;
  const resultEntries=Object.entries(resultRows).sort(([a],[b])=>ranks(resultAxis,a)-ranks(resultAxis,b)||a.localeCompare(b));
  const focusStat=pick.stat==="@sample"||keys.includes(pick.stat)?pick.stat:keys[0]??pick.stat;
  const selectedRows=freq?.[pick.group];
  const [nHits,nOpp]=selectedRows?.stats[focusStat]??[0,0];
  const focusIsResult=focusStat==="@sample";
  const selectedResult=resultRows[pick.group];
  const resultKey=bucket==="showdown"?"showdown_hands":bucket==="non_showdown"?"non_showdown_hands":bucket==="unknown"?"unknown_hands":"hands";
  const resultN=selectedResult?.[resultKey]??0;
  const focusLabel=focusIsResult?(metric==="hands"?t("Hands"):t(resultCols.find(([key])=>key===metric)?.[1]??"Hands")):statTitle(focusStat);
  const canDrill=focusIsResult?resultN>0:nOpp>0;
  const scoped:PopupScope={...scope};
  const selectedAxis=focusIsResult?resultAxis:axis;
  if(pick.group!=="total"&&selectedAxis!=="total"){scoped[selectedAxis]=pick.group;if(!focusIsResult&&axis==="aggressor")scoped.context_stat=focusStat;}
  if(focusIsResult&&bucket)scoped.result=bucket;
  const selection={...query,popup_scope:scoped,...(focusIsResult?{}:{stat:focusStat,hits})};
  const totals=usePopupQuery<Cohort>("explore",pane==="tables"&&!focusIsResult&&canDrill?
    {...selection,hits:true,summary_only:true}:null,cache,100);
  const blind=spec.id==="blind";
  const blocks=blind?[{kind:"rates" as const,title:"Facing a direct first-in open",stats:keys}]:spec.blocks;
  const matrix=usePopupQuery<StatData>("night_stat_detail",pane==="matrix"&&canDrill?
    {...query,popup_scope:scoped,stat:focusStat}:null,cache);
  const historyQuery={...selection,popup_scope:{...scoped,...(hand?{holding:hand}:{})}};
  const chooser=(property:keyof PopupScope,label:string,items:readonly (readonly [string,string])[])=>{
    const current=String(local[property]??"");
    return <label key={property}>{t(label)} <select className="btn popup-select" aria-label={t(label)} value={current}
      onChange={e=>{const next={...local};if(e.target.value)Object.assign(next,{[property]:e.target.value});else delete next[property];
        if(property==="street"&&!e.target.value)delete next.relative;
        setLocal(next);resetBreakdown();}}>
      <option value="">{t("All")}</option>{items.map(([id,text])=><option key={id} value={id}>{t(text)}</option>)}
    </select></label>;
  };
  function resetBreakdown(){
    // A changed scope may remove the current row and its entire denominator.
    setPane("tables");setHand("");setHits(false);setPick({...pick,group:"total"});
  }
  function chooseFamily(id:string){
    const target=configs.find(x=>x.id===id);
    if(!target||target.id===family)return;
    setFamily(id);setAxis(target.axes[0]);setPick({stat:target.focus,group:"total"});
    setLocal({});setHand("");setBucket("");setMetric("hands");setHits(false);setPane("tables");
  }
  function focused(stat:string,group:string,filter="",field="hands"){
    setPick({stat,group});setBucket(filter);setMetric(field);setHand("");setHits(false);
  }
  return <div className={pin?"popup-pinned":"overlay popup-overlay"} onMouseDown={e=>{if(!pin&&e.target===e.currentTarget)close();}}>
    <section ref={panel} tabIndex={-1} className={`panel tactical-popup ${wide?"popup-wide":""}`} role={pin?"region":"dialog"} aria-modal={pin?undefined:true}
      aria-label={t(spec.title)} data-popup-family={spec.id}>
      <header className="popup-head ix-inspector-head">
        <div><small>{stage==="final"?"FINAL":"RUSH"} · Hero</small><h2>{t(spec.title)}</h2></div>
        <div className="popup-head-actions">
          <button type="button" className="btn" aria-pressed={pin} onClick={()=>{setPin(!pin);if(!pin)requestAnimationFrame(()=>panel.current?.scrollIntoView({block:"nearest"}));}}><Pin size={14} aria-hidden="true"/>{t(pin?"Unpin popup":"Pin popup")}</button>
          <button type="button" className="btn" aria-pressed={wide} onClick={()=>setWide(!wide)}><Maximize2 size={14} aria-hidden="true"/>{t(wide?"Compact popup":"Expand popup")}</button>
          <button type="button" className="btn" aria-label={t("Close")} title={t("Close")} onClick={close}><X size={15}/></button>
        </div>
      </header>
      <div className="popup-tools">
        <label>{t("Topic")} <select className="btn popup-select" aria-label={t("Popup family")} value={spec.id} onChange={e=>chooseFamily(e.target.value)}>
          {configs.map(c=><option key={c.id} value={c.id}>{t(c.title)}</option>)}
        </select></label>
        <label>{t("Group by")} <select className="btn popup-select" aria-label={t("Popup breakdown")} value={axis}
          onChange={e=>{setAxis(e.target.value as Axis);resetBreakdown();}}>
          {spec.axes.map(a=><option key={a} value={a}>{t(axes[a])}</option>)}
        </select></label>
        {chooser("position","Hero position",order.map(x=>[x,x]))}
        {spec.id!=="push"&&chooser("depth","Profile stack band",depths)}
        {(stage==="final"||axis==="seats")&&chooser("seats","Players dealt in",seats(stage).map(n=>[n,n==="2"?"2 · HU":n==="3"?"3 · 3-max":n]))}
        {spec.controls.includes("opponent")&&chooser("opener","First raiser position",order.map(x=>[x,x]))}
        {spec.controls.includes("sizing")&&chooser("sizing","Open size", [["small","≤2.25 BB"],["medium",">2.25–3 BB"],["large",">3 BB"]])}
        {spec.controls.includes("pot")&&chooser("pot","Pot type", [["unraised","Unraised"],["single","Single-raised pot"],["threebet","3-bet pot"],["fourbet","4-bet pot"]])}
        {spec.controls.includes("relative")&&<>{chooser("street","Position street",[["flop","Flop"],["turn","Turn"],["river","River"]])}
          {local.street&&chooser("relative","Relative position",[["ip","In position (IP)"],["oop","Out of position (OOP)"]])}</>}
        {Object.keys(local).length>0&&<button className="btn" onClick={()=>{setLocal({});resetBreakdown();}}>{t("Reset popup filters")}</button>}
      </div>
      {(local.relative||local.street)&&<p className="popup-note local-scope-explanation">{t(local.relative?"Hand-level filter: any Hero decision in this position on the selected street qualifies. For a particular action use Advanced hand filters or C-Bet analysis.":"Position street chooses the context for IP/OOP; by itself it does not require Hero to see that street.")}</p>}
      <details className="popup-note"><summary>{ru?"Условия выборки":"Sample criteria"}</summary>{t(spec.note)} {axis==="aggressor"&&t("Groups reflect the aggressor at each decision; hands can appear in more than one group.")} {shoveAxis&&t("Only direct heads-up shove reactions are shown in this breakdown.")} {pressureAxis&&t("Table-wide stack band applies only to applying pressure, not direct shove reactions.")} {t("Local filters intersect your current archive filters.")}</details>
      <div className="popup-nav" role="group" aria-label={t("Popup views")}>
        {(["tables","history","matrix"] as const).map((view,i)=><button type="button" key={view} className="btn"
          aria-pressed={pane===view} disabled={view!=="tables"&&!canDrill} onClick={()=>{setPane(view);setHand("");}}>{t(["Comparison","Hands","Matrix"][i])}</button>)}
        <span>{pane==="matrix"&&(focusIsResult?(ru?"Состав · ":"Composition · "):(ru?"Частота · ":"Frequency · "))}{focusLabel} · {rowLabel(pick.group)}</span>
      </div>
      <div className="popup-scroll">
        {pane==="tables"&&spec.blocks.map(b=>b.kind==="cbet"?<CBetAnalytics initialStreet={family===start.family?searchStreet(start.stat??""):undefined} key={b.mode} mode={b.mode} query={{...query,popup_scope:scope}} cache={cache} openReplay={openReplay}/>:null)}
        {pane==="tables"&&<div className="popup-grid">
          <div className="popup-content">
            {!keys.length&&!resultOn&&<p>{t("No metrics in this family for the selected street.")}</p>}
            {keys.length>0&&(!freq?<p role="status">{report?.error??t("Loading opportunities…")}</p>:
              !freq.total.hands?<p>{t("No hands match the current filters.")}</p>:
              blocks.flatMap(block=>block.kind!=="rates"||!block.stats.some(stat=>keys.includes(stat))?[]:[<section key={block.title}>
                <h3>{t(block.title)}</h3>
                <div className="popup-table"><table><thead><tr><th scope="col">{t(axes[axis])}</th><th scope="col">{t("Hands")}</th>
                  {block.stats.filter(stat=>keys.includes(stat)).map(id=><th key={id} scope="col">{blind&&id==="Rejam"?(ru?"↳ в т.ч. репуш":"↳ incl. rejam"):statTitle(id)}{blind&&id==="3bet"&&<small> · {ru?"рейз доступен":"raise legal"}</small>}</th>)}</tr></thead>
                <tbody>{groups.map(group=><tr key={group} data-actionable="true" onClick={e=>{
                  if(!(e.target as Element).closest("button"))focused(block.stats.includes(focusStat)?focusStat:block.stats.find(id=>keys.includes(id))!,group);
                }} data-total={group==="total"}><th scope="row">{rowLabel(group)}</th><td>{fmt(freq[group].hands)}</td>
                  {block.stats.filter(stat=>keys.includes(stat)).map(stat=>{
                    const [h,o]=freq[group].stats[stat]??[0,0];
                    const cellScope:PopupScope={...scope};
                    if(group!=="total"&&axis!=="total"){cellScope[axis]=group;if(axis==="aggressor")cellScope.context_stat=stat;}
                    const cellQuery={...query,popup_scope:cellScope,...(shoveAxis?{leak_direct_sample:true}:{})};
                    return <td key={stat}><button type="button" {...leakCell(leakSource(stat,cellQuery,[h,o],group==="total"?undefined:rowLabel(group)))} aria-pressed={focusStat===stat&&pick.group===group}
                      aria-label={`${statTitle(stat)} · ${rowLabel(group)} · ${compactRate(h,o)} · ${h}/${o}`} data-stat-tooltip={frequencyHelp(stat,h,o)}
                      onClick={()=>focused(stat,group)}>
                      <strong>{compactRate(h,o)}</strong>{blind&&<small>{fmt(h)}/{fmt(o)}</small>}
                    </button></td>;
                  })}</tr>)}</tbody></table></div>
              </section>]))}
            {resultOn&&<section><h3>{t("Results in the selection")}</h3>
              {!result?.value?<p role={result?.error?"alert":"status"}>{result?.error??t("Loading report…")}</p>:
               !resultEntries.length?<p>{t("No hands match the current filters.")}</p>:
                <div className="popup-table"><table><thead><tr><th scope="col">{t(axes[resultAxis])}</th><th scope="col">{t("Hands")}</th>
                {resultCols.map(([key,label])=><th key={key} scope="col">{t(label)}</th>)}</tr></thead>
                <tbody>{resultEntries.map(([group,row])=><tr key={group} data-total={group==="total"}><th scope="row">{rowLabel(group)}</th>
                  <td><button className="btn" aria-pressed={focusIsResult&&pick.group===group&&metric==="hands"} onClick={()=>focused("@sample",group)}>{fmt(row.hands)}</button></td>
                  {resultCols.map(([key])=>{
                    const split=key==="showdown"||key==="non_showdown"||key==="unknown";
                    const count=split?row[`${key}_hands`]:row.hands;
                    return <td key={key}>{row[key]===null?"—":<button type="button" disabled={!count}
                      aria-pressed={focusIsResult&&pick.group===group&&metric===key} onClick={()=>focused("@sample",group,split?key:"",key)}>
                      <strong className={row[key]>0?"positive":row[key]<0?"negative":""}>{fmt(row[key], key.endsWith("100")?2:0,true)}</strong>{split&&<small>{fmt(count)} {t("hands")}</small>}
                    </button>}</td>;
                  })}</tr>)}</tbody></table></div>}
            </section>}
          </div>
          <section className="popup-inspect" aria-label={t("Selected statistic")}>
            <h3>{focusLabel} <span>· {rowLabel(pick.group)}</span></h3>
            {focusIsResult?<p>{t("This cell shows a result for a set of hands, not a decision frequency.")}</p>:<>
              <div className="ix-frequency"><b>{selectedRows?.hands?compactRate(nHits,nOpp):"—"}</b><span>{fmt(nHits)} / {fmt(nOpp)} · {t("Events / opportunities")}</span></div>
              {totals?.value?<Results data={totals.value}/>:totals?.error&&<p role="alert">{totals.error}</p>}
              <details className="ix-sample-details"><summary>{ru?"Определение":"Definition"}</summary>{frequencyHelp(focusStat,nHits,nOpp)}</details>
              {nOpp>0&&nOpp<30&&<p className="pro-notice">{t("Small sample: fewer than 30 opportunities. Do not treat this frequency as a strategic trend.")}</p>}
              {selectedRows?.hands&&!nOpp?<p>{t("No eligible opportunities. This is not a 0% frequency.")}</p>:null}
            </>}
            {!focusIsResult&&<StrategyEntry key={JSON.stringify([query,scoped,focusStat])} query={{...query,popup_scope:scoped,stat:focusStat}}/>}
            <div className="popup-inspect-actions">
              {!focusIsResult&&<button className="btn" disabled={!canDrill} onClick={()=>{setHits(true);setPane("history");}}>{t("Event hands")}</button>}
              <button className="btn primary" disabled={!canDrill} onClick={()=>{setHits(false);setPane("history");}}>{t(focusIsResult?"Hands":"Opportunity hands")}</button>
              <button className="btn" disabled={!canDrill} onClick={()=>setPane("matrix")}>{t("Matrix")}</button>
            </div>
            <p className="popup-note">{t("∅ No eligible opportunities · — No sample · ◦ Fewer than 30 opportunities")}</p>
          </section>
        </div>}
        {pane==="history"&&<section className="popup-history">
          <div className="analysis-toolbar">
            {!focusIsResult&&<><button className="btn" aria-pressed={hits} onClick={()=>setHits(true)}>{t("Events")}</button>
              <button className="btn" aria-pressed={!hits} onClick={()=>setHits(false)}>{t("Opportunities")}</button></>}
            {!!hand&&<button className="btn" onClick={()=>setHand("")}>{hand} ×</button>}
            <small>{t("The lists show distinct hands. One hand may contain several eligible decisions.")}</small>
          </div>
          <History key={JSON.stringify(historyQuery)} query={historyQuery} openReplay={openReplay}/>
        </section>}
        {pane==="matrix"&&<section className="popup-matrix">
          {matrix?.value?<ReportMatrix data={matrix.value} label={focusLabel+" · "+rowLabel(pick.group)}
            distribution={focusIsResult} query={{...query,popup_scope:scoped}}
            onHand={h=>{setHand(h);setHits(!!matrix.value?.classes[h]?.hits);setPane("history");}}>
            {!focusIsResult&&<StrategyEntry key={JSON.stringify([query,scoped,focusStat])} query={{...query,popup_scope:scoped,stat:focusStat}}/>}
          </ReportMatrix>:
            <p role={matrix?.error?"alert":"status"}>{matrix?.error??t("Loading opportunities…")}</p>}
        </section>}
      </div>
    </section>
  </div>;
}

// Keep hover updates local to the matrix. Distribution views only show counts.
function ReportMatrix({data,label,distribution,query,onHand,children}:{
  data:StatData;label:string;distribution:boolean;query:object;onHand:(h:string)=>void;children:React.ReactNode;
}) {
  const ru=useLanguage()==="ru";
  const [hand,setHand]=useState("");
  const row=hand?data.classes[hand]:undefined;
  const sample=hand?row:data;
  const missing=!sample||!!hand&&!(distribution?row?.hands:row?.opportunities);
  const inspect=(e:React.SyntheticEvent)=>{
    if(e.target instanceof Element)setHand(e.target.closest<HTMLElement>("[data-holding]")?.dataset.holding??"");
  };
  return <>
    <div onPointerOver={inspect} onFocus={inspect} onPointerLeave={()=>setHand("")} onBlur={()=>setHand("")}>
      <StatMatrix compact data={data} leakQuery={query} distribution={distribution} onHand={onHand}/>
    </div>
    <div className="popup-matrix-info">
      <h2>{label}</h2>
      <div className="ix-frequency"><b>{hand||t("Total")}</b>
        <b>{missing?"∅":distribution?fmt(row?.hands??data.known_hands):compactRate(sample.hits,sample.opportunities)}</b>
      </div>
      {missing&&<p>{t("No known sample")}</p>}
      {!distribution&&<>
        {!missing&&<p>{t("Events / opportunities")}　{fmt(sample.hits)} / {fmt(sample.opportunities)}</p>}
        <div className="mx-guide">{[0,25,50,75,100].map(n=><span key={n}><i style={{width:n+"%"}}/>{n}%</span>)}</div>
        <p>{ru?"Тёмные клетки — нет наблюдений. Контур без заливки — 0%.":"Dark cells have no observations. An empty outlined cell is 0%."}</p>
      </>}
      <p>{ru?"Наведите на руку для проверки выборки. Нажмите, чтобы открыть раздачи.":"Hover to inspect the sample. Click to see hands."}</p>
      {children}
      <details><summary>{t("Diagnostics")}{data.known_hands<data.seen&&" · "+t("Incomplete data")}</summary>
        <p>{t("Hands")} {data.known_hands}/{data.seen} · {t("Opportunities")} {data.known_opps}/{data.opportunities}</p>
        <p>{t("Unknown or showdown-only cards are excluded from the matrix. This is not an opponent range.")}</p>
      </details>
    </div>
  </>;
}
