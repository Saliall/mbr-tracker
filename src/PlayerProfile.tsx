import {useEffect,useState} from "react";
import {t} from "./i18n";
import {frequencyHelp,STATS} from "./StatInfo";
import {fmt} from "./Analytics";
import type {Snapshot,Drill} from "./Explorer";
import "./PlayerProfile.css";

type StatGroup = [string,string[]];
const order=["UTG","UTG+1","MP","MP+1","HJ","CO","BTN","BTN/SB","SB","BB"];
const initiative:StatGroup=["First in",["RFI","Open push","Limp","Iso"]];
const response:StatGroup=["Against a raise",["Cold call","Fold vs open","Call vs 3bet","Fold vs 3bet","Call vs 4bet","Fold vs 4bet"]];
const repeat:StatGroup=["Re-raising",["3bet","4bet","Squeeze","Rejam"]];
const defense:StatGroup=["Steal & Blind Defense",["Steal","Fold vs Steal","Call vs Steal","3Bet vs Steal"]];
const shove:StatGroup=["Direct shove · two live players",["Call direct push","Fold direct push","Call direct push · Cover","Call direct push · Covered","Call direct push · Equal"]];
const results:StatGroup=["Showdown",["WTSD","WTSD postflop","W$SD","WWSF"]];
const post:StatGroup[]=[
  ["Flop",["Flop cbet","Missed Flop cbet","Fold vs flop cbet","Flop donk","Flop check-raise"]],
  ["Turn",["Turn cbet","Fold vs Turn cbet","Delayed Turn cbet","Turn probe","Turn check-raise"]],
  ["River",["River cbet","Fold vs River cbet","River check-raise"]],
];
export const smallSample=30;
export const statName=(key:string)=>t(STATS[key]?.label??key);
const rate=(h:number,o:number)=>!o?"∅":h>0&&2000*h<o?"<0.1%":fmt(100*h/o,1)+"%";
type Spot={stat:string;pos?:string;hits:number;opps:number};

export function PlayerProfile({data:d,stage,chosen,select,openDetail}:{data:Snapshot;stage:string;chosen:string[];select:(v:Drill)=>void;openDetail:(stat:string,chosen:string[])=>void}) {
  const [spot,setSpot]=useState<Spot>();
  const final=stage==="final";
  const rows=d.positions.filter(r=>!chosen.length||chosen.includes(r.position)).sort((a,b)=>order.indexOf(a.position)-order.indexOf(b.position));
  useEffect(()=>{
    if(!spot)return;
    const escape=(event:KeyboardEvent)=>{if(event.key==="Escape")setSpot(undefined);};
    window.addEventListener("keydown",escape);
    return ()=>window.removeEventListener("keydown",escape);
  },[spot]);

  const open=(s:Spot,hits:boolean)=>{
    select({stat:s.stat,hits,...(s.pos?{chosen:[s.pos]}:{})});
    setSpot(undefined);
  };
  function cell(stat:string,pos?:string) {
    const bag=pos?rows.find(row=>row.position===pos)?.counts:d.stats;
    const [hits,opps]=bag?.[stat]??[0,0];
    const label=statName(stat);
    return <button type="button" className={opps?"pro-value":"pro-value quiet"} title={frequencyHelp(stat,hits,opps)}
      aria-label={`${label} · ${pos??t("Total")} · ${rate(hits,opps)} · ${hits}/${opps}`}
      onClick={()=>setSpot({stat,pos,hits,opps})}>
      <strong>{d.n?rate(hits,opps):"—"}</strong>
      {opps>0&&<small>{fmt(hits)}/{fmt(opps)}{opps<smallSample?" ◦":""}</small>}
    </button>;
  }
  function block([title,keys]:StatGroup,position=false) {
    const labels=position?rows.map(r=>r.position):[];
    return <section className="panel pro-group" key={title}>
      <table><thead><tr><th scope="col">{t(title)}</th><th scope="col">{t("Total")}</th>{labels.map(pos=><th key={pos} scope="col">{pos}</th>)}</tr></thead>
      <tbody>{keys.map(stat=><tr key={stat}><th scope="row">{statName(stat)}</th>
        <td>{cell(stat)}</td>{labels.map(pos=><td key={pos}>{cell(stat,pos)}</td>)}</tr>)}</tbody></table>
    </section>;
  }
  function more(title:string,groups:StatGroup[],positions=false){
    return <details className="panel pro-disclosure"><summary>{t(title)}</summary>
      <div className="pro-groups">{groups.map(group=>block(group,positions))}</div>
    </details>;
  }
  const rates=d.rates_ready??false;
  return <div className="pp pro-profile" aria-label={t(final?"Final statistics":"Rush statistics")}>
    <h2>{t(final?"Final statistics":"Rush statistics")}</h2>
    <div className="panel pp-summary">
      <span>{t("Hands")} <b>{fmt(d.n)}</b></span>
      <span>BB/100 <b>{rates?fmt(d.summary.bb100,2,true):"—"}</b></span>
      <span title={t("All-in EV per 100 hands · preliminary")}>EV BB/100 <b>{rates?fmt(d.summary.evbb100,2,true):"—"}</b></span>
      {["VPIP","PFR"].map(stat=><span key={stat}>{stat} {cell(stat)}</span>)}
    </div>
    {d.n>0&&!rates&&<p>{t("Incomplete net, EV or blind data · rates unavailable.")}</p>}
    {!!d.summary.unresolved&&<p>{t("Partial or unresolved EV:")} {fmt(d.summary.unresolved)} / {fmt(d.n)}</p>}
    {!d.n&&<p>{t("No hands match the current filters.")}</p>}
    <div className="pro-layout">
      <div className="pro-groups">
        {block(initiative,true)}
        {final?block(shove,true):block(defense,true)}
        {more("Responses and re-raises",[response,repeat],true)}
        {final&&more("Blind defense detail",[defense],true)}
      </div>
      <div className="pro-groups">
        {final?block(results):block(post[0])}
        {final?more("Street-by-street detail",post):more("Turn, river and results",[...post.slice(1),results])}
        {!final&&more("Shove response detail",[shove],true)}
        <p>{t("∅ No eligible opportunities · — No sample · ◦ Fewer than 30 opportunities")}</p>
        <p>{t("Percentages describe the filtered archive, not a recommended frequency.")}</p>
      </div>
    </div>
    {spot&&<div className="overlay pro-overlay" onMouseDown={e=>{if(e.target===e.currentTarget)setSpot(undefined)}}>
      <section className="panel modal pro-popup" role="dialog" aria-modal="true" aria-label={statName(spot.stat)}>
        <div className="panelhead"><h2>{statName(spot.stat)} · {spot.pos??t("Total")}</h2><button autoFocus className="btn ml-auto" onClick={()=>setSpot(undefined)}>{t("Close")}</button></div>
        <div className="pro-body">
          <div className="pro-metrics"><span><strong>{d.n?rate(spot.hits,spot.opps):"—"}</strong>{t("Frequency")}</span>
            <span><strong>{fmt(spot.hits)}</strong>{t("Events")}</span><span><strong>{fmt(spot.opps)}</strong>{t("Opportunities")}</span></div>
          <p>{frequencyHelp(spot.stat,spot.hits,spot.opps).split("\n")[0]}</p>
          {!d.n?<p>{t("No hands match the current filters.")}</p>:!spot.opps?<p>{t("No eligible opportunities. This is not a 0% frequency.")}</p>:spot.opps<smallSample?<p className="pro-notice">{t("Small sample: fewer than 30 opportunities. Do not treat this frequency as a strategic trend.")}</p>:null}
          <div className="analysis-toolbar">
            <button type="button" className="btn" disabled={!spot.opps} onClick={()=>open(spot,true)}>{t("Event hands")}</button>
            <button type="button" className="btn primary" disabled={!spot.opps} onClick={()=>open(spot,false)}>{t("Opportunity hands")}</button>
            <button type="button" className="btn" disabled={!spot.opps} onClick={()=>{openDetail(spot.stat,spot.pos?[spot.pos]:chosen);setSpot(undefined);}}>{t("Matrix")}</button>
          </div>
          <p>{t("Select either count for distinct hands. Multiple opportunities may occur in one hand.")}</p>
        </div>
      </section>
    </div>}
  </div>;
}
