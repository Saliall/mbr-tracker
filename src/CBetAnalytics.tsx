import {leakCell,leakSource} from "./leakSource";
import {frequency} from "./StatInfo";
import {useState} from "react";
import {t} from "./i18n";
import {fmt} from "./Analytics";
import {History,type OpenReplay} from "./Explorer";
import {StatMatrix,type StatData} from "./StatDetail";
import {usePopupQuery} from "./popupQuery";
import type {CBetMode} from "./popupConfig";
import {continuationModes,continuationId} from "./continuationRegistry";
import {loadStackSpec,bandLabel,stackBasisLabel} from "./StackWorkspace";

const bands=[["total","Total"],["quarter","≤25%"],["third",">25–33⅓%"],["half",">33⅓–50%"],["threequarter",">50–75%"],["pot",">75–100%"],["overbet",">100%"],["unknown","Unknown"]] as const;
const actions=["fold","call","raise"] as const;
const actionLabels={fold:"Fold",call:"Call",raise:"Raise",response:"Direct responses",bet:"Bet",sample:"Hands"};
type ResultSample={hands:number;net_bb:number|null;bb100:number|null;evbb100:number|null;missing_ev:number;missing_net:number};
type CBetRow=ResultSample&{outcomes:Record<string,ResultSample>;opportunities:number;bets:number;responses:number;fold:number;call:number;raise:number};
type Report={rows:Record<string,CBetRow>;examined:number;unknown:number};
type Reaction=keyof typeof actionLabels;
const pct=(h:number,o:number)=>frequency(o?100*h/o:null,1,"∅");

export function CBetAnalytics({initialStreet=1,mode,query,cache,openReplay}:{initialStreet?:number;mode:CBetMode;query:Record<string,unknown>;cache:Map<string,unknown>;openReplay:OpenReplay}){
  const [street,setStreet]=useState(initialStreet),[relative,setRelative]=useState(""),[players,setPlayers]=useState("");
  const [stackBand,setStackBand]=useState("");
  const stackSpec=loadStackSpec(String(query.stage));
  const ownsStack=!query.stack_filter;
  const archiveScope={...query,...(ownsStack&&stackBand!==""?{stack_filter:{spec:stackSpec,cells:[{band:Number(stackBand)}]}}:{})};
  const [drill,setDrill]=useState<{band:string;reaction:Reaction;matrix:boolean}>();
  const [holding,setHolding]=useState("");
  const base={mode,street,relative,players};
  const sourceKey=JSON.stringify([archiveScope,base]);
  const [drillKey,setDrillKey]=useState("");
  const active=drillKey===sourceKey?drill:undefined;
  const report=usePopupQuery<Report>("explore",{...archiveScope,cbet_analysis:base},cache);
  const title=continuationModes[mode].title;
  const set=(fn:()=>void)=>{fn();setDrill(undefined);setHolding("");};
  const filter={...base,band:active?.band??"total",reaction:active?.reaction??"sample"};
  const scoped={...archiveScope,cbet_filter:filter};
  const matrix=usePopupQuery<StatData>("night_stat_detail",active?.matrix?{...scoped,stat:"@sample"}:null,cache);
  const sample=report?.value?.rows.total;
  const selected=active&&report?.value?.rows[active.band];
  const result=selected&&(active?.reaction==="sample"?selected:selected.outcomes[active!.reaction]);
  function select(band:string,reaction:Reaction){setDrill({band,reaction,matrix:false});setDrillKey(sourceKey);setHolding("");}
  const derivedSource=(metric:"frequency"|"distribution"|"fold"|"call"|"raise",band:string,n:number,d:number)=>leakSource(continuationId(mode,metric),archiveScope,[n,d],band==="total"?undefined:t(bands.find(([b])=>b===band)?.[1]??band),{spec:base,metric,band});
  const rateButton=(n:number,d:number,band:string,reaction:Reaction)=><button type="button" disabled={!d||!n} aria-label={t(actionLabels[reaction])+" · "+band+" · "+n+"/"+d} data-stat-id={continuationId(mode,reaction as "fold"|"call"|"raise")} data-stat-tooltip={fmt(n)+"/"+fmt(d)+" "+t("Direct responses")} onClick={()=>select(band,reaction)}><strong>{pct(n,d)}</strong></button>;
  return <section className="cbet-block" aria-label={t(title)} data-cbet-mode={mode}>
    <h3>{t(title)}</h3>
    <div className="cbet-controls">
      <label>{t("Street")} <select aria-label={t("C-Bet street")} className="btn" value={street} onChange={e=>set(()=>setStreet(Number(e.target.value)))}>{["Flop","Turn","River"].map((x,i)=><option value={i+1} key={x}>{t(x)}</option>)}</select></label>
      {mode!=="missed"&&<label>{t("Event position")} <select aria-label={t("C-Bet event position")} className="btn" value={relative} onChange={e=>set(()=>setRelative(e.target.value))}>{[["","All"],["ip","In position (IP)"],["oop","Out of position (OOP)"],["middle","Middle position"],["unknown","Unknown"]].map(([id,label])=><option key={id} value={id}>{t(label)}</option>)}</select></label>}
      {ownsStack&&<label title={stackBasisLabel(stackSpec)}>{t("Saved stack band")} <select aria-label={t("C-Bet stack band")} className="btn" value={stackBand} onChange={e=>set(()=>setStackBand(e.target.value))}><option value="">{t("All")}</option>{[...(stackSpec.basis==="opponent"?[-3]:[]),-1,...Array.from({length:stackSpec.edges.length+1},(_,i)=>i)].map(i=><option key={i} value={i}>{bandLabel(i,stackSpec.edges)}</option>)}</select></label>}
      <label>{t("Active trading context")} <select aria-label={t("C-Bet players")} className="btn" value={players} onChange={e=>set(()=>setPlayers(e.target.value))}>{[["","All"],["hu","Heads-up"],["multi","Multiway"]].map(([id,label])=><option key={id} value={id}>{t(label)}</option>)}</select></label>
    </div>
    {ownsStack&&stackBand!==""&&<p className="popup-note">{stackBasisLabel(stackSpec)} · {t("Saved stack band intersects global filters.")}</p>}
    <p className="popup-note">{t(mode==="hero"?"Each opponent directly facing Hero's original C-Bet counts once. After a raise, later decisions are excluded.":"One direct Hero response to the original bet; decisions after an intervening raise are excluded.")} {t("Sizing = chips added / pot immediately before the bet, including antes. Financial results are descriptive, not causal.")}</p>
    {!sample?<p role={report?.error?"alert":"status"}>{report?.error??t("Loading opportunities…")}</p>:<>
      {mode==="hero"&&<div className="cbet-summary"><span data-stat-tooltip={fmt(sample.bets)+"/"+fmt(sample.opportunities)} {...leakCell(derivedSource("frequency","total",sample.bets,sample.opportunities))}>{t("Eligible C-Bet frequency")} <b>{pct(sample.bets,sample.opportunities)}</b></span><button className="btn" disabled={!sample.opportunities} onClick={()=>select("total","sample")}>{t("Opportunity hands")}</button><button className="btn" disabled={!sample.bets} onClick={()=>select("total","bet")}>{t("Event hands")}</button></div>}
      <div className="popup-table cbet-table"><table><thead><tr><th>{t("Bet / pot")}</th><th>{t("Hands")}</th>{mode==="hero"&&<><th>{t("Bets")}</th><th>{t("Share of bets")}</th></>}<th>{t("Direct responses")}</th>{actions.map(a=><th key={a}>{t(actionLabels[a])}</th>)}<th>Net BB</th><th>BB/100</th><th>EV BB/100</th></tr></thead>
      <tbody>{bands.map(([key,label])=>{const row=report!.value!.rows[key];return <tr key={key} data-cbet-band={key}><th>{t(label)}</th><td><button type="button" disabled={!row.hands} onClick={()=>select(key,"sample")}>{fmt(row.hands)}</button></td>{mode==="hero"&&<><td><button type="button" disabled={!row.bets} onClick={()=>select(key,"bet")}>{fmt(row.bets)}</button></td><td {...leakCell(key==="total"?undefined:derivedSource("distribution",key,row.bets,sample.bets))}>{pct(row.bets,sample.bets)}</td></>}<td><button type="button" disabled={!row.responses} onClick={()=>select(key,"response")}>{fmt(row.responses)}</button></td>{actions.map(a=><td key={a} {...leakCell(derivedSource(a,key,row[a],row.responses))}>{rateButton(row[a],row.responses,key,a)}</td>)}{[row.net_bb,row.bb100,row.evbb100].map((n,i)=><td key={i}>{n===null?"—":fmt(n,2,true)}</td>)}</tr>})}</tbody></table></div>
      <p className="popup-note">{t("Hands are distinct. Opponent responses may outnumber hands in multiway pots.")} {mode==="hero"&&t("Total Hero sample includes legal non-bet decisions; size rows include bets only.")}</p><details className="popup-note"><summary>{t("Diagnostics")}{!!report!.value!.unknown&&" · "+t("Incomplete data")}</summary>{t("Unusable action records")}: {fmt(report!.value!.unknown)} / {fmt(report!.value!.examined)}</details>
      {active&&<div className="cbet-drill"><div className="analysis-toolbar"><b>{t(actionLabels[active.reaction])} · {t(bands.find(([b])=>b===active.band)?.[1]??"Total")}</b>
        <button className="btn" aria-pressed={!active.matrix} onClick={()=>{setDrill({...active,matrix:false});setHolding("");}}>{t("Hands")}</button>
        <button className="btn" aria-pressed={active.matrix} onClick={()=>setDrill({...active,matrix:true})}>{t("Matrix")}</button>
        {!!holding&&<button className="btn" onClick={()=>setHolding("")}>{holding} ×</button>}
        <button className="btn" onClick={()=>setDrill(undefined)}>{t("Close detail")}</button></div>
        {result&&<p className="popup-note">{fmt(result.hands)} {t("Hands")} · Net BB {result.net_bb==null?"—":fmt(result.net_bb,2,true)} · BB/100 {result.bb100==null?"—":fmt(result.bb100,2,true)} · EV BB/100 {result.evbb100==null?"—":fmt(result.evbb100,2,true)}</p>}
        {active.matrix?(matrix?.value?<StatMatrix data={matrix.value} distribution onHand={h=>{setHolding(h);setDrill({...active,matrix:false});}}/>:<p>{matrix?.error??t("Loading opportunities…")}</p>):
        <History key={JSON.stringify([scoped,holding])} query={{...scoped,popup_scope:{...(query.popup_scope as object??{}),...(holding?{holding}:{})}}} openReplay={openReplay}/>}
      </div>}
    </>}
  </section>;
}
