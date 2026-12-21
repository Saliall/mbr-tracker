import {leakCell,leakSource} from "./leakSource";
import {frequency} from "./StatInfo";
import {useCallback,useState} from "react";
import {t} from "./i18n";
import {frequencyHelp,STATS} from "./StatInfo";
import {fmt,resultTone} from "./Analytics";
import type {Snapshot,OpenReplay} from "./Explorer";
import {StatisticsPopup,type PopupStart} from "./StatisticsPopup";
import {familyOf,templatesFor} from "./popupConfig";
import "./PlayerProfile.css";

type StatGroup = [string,string[]];
const order=["UTG","UTG+1","MP","MP+1","HJ","CO","BTN","BTN/SB","SB","BB"];
const initiative:StatGroup=["First entry & isolation",["RFI","Open push","Limp","Iso"]];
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
const rate=(h:number,o:number)=>frequency(o?100*h/o:null,1,"∅");
export function PlayerProfile({data:d,stage,chosen,query,openReplay}:{data:Snapshot;stage:string;chosen:string[];query:Record<string,unknown>;openReplay:OpenReplay}) {
  const [spot,setSpot]=useState<PopupStart>();
  const close=useCallback(()=>setSpot(undefined),[]);
  const final=stage==="final";
  const rows=d.positions.filter(r=>!chosen.length||chosen.includes(r.position)).sort((a,b)=>order.indexOf(a.position)-order.indexOf(b.position));
  function cell(stat:string,pos?:string) {
    const bag=pos?rows.find(row=>row.position===pos)?.counts:d.stats;
    const [hits,opps]=bag?.[stat]??[0,0];
    const label=statName(stat);
    return <button type="button" {...leakCell(leakSource(stat,pos?{...query,chosen:[pos]}:query,[hits,opps],pos))} className={opps?"pro-value":"pro-value quiet"} data-stat-tooltip={frequencyHelp(stat,hits,opps)}
      aria-label={`${label} · ${pos??t("Total")} · ${rate(hits,opps)} · ${hits}/${opps}`}
      onClick={()=>setSpot({family:familyOf(stat),stat,position:pos})}>
      <strong>{d.n?rate(hits,opps):"—"}</strong>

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
  const rates=d.n>0&&d.summary.bb100!=null, evRate=d.n>0&&d.summary.evbb100!=null;
  // Group existing templates visually without changing their order or IDs.
  const popupTemplates=templatesFor(stage);
  const popupSections=[
    {label:"Preflop",items:popupTemplates.filter(f=>!["cbet","vscbet","delay","checkraise","showdown","results"].includes(f.id))},
    {label:"Postflop",items:popupTemplates.filter(f=>["cbet","vscbet","delay","checkraise"].includes(f.id))},
    {label:"Results",items:popupTemplates.filter(f=>["showdown","results"].includes(f.id))},
  ];
  return <div className="pp pro-profile" aria-label={t(final?"Final statistics":"Rush statistics")}>
    <h2>{t(final?"Final statistics":"Rush statistics")}</h2>
    <div className="panel pp-summary">
      <span>{t("Hands")} <b>{fmt(d.n)}</b></span>
      <span><button aria-label={t("Performance in chips")} onClick={()=>setSpot({family:"results"})}>BB/100 <b className={rates?resultTone(d.summary.bb100):""}>{rates?fmt(d.summary.bb100,2,true):"—"}</b></button></span>
      <span title={t("All-in EV per 100 hands · preliminary")}>EV BB/100 <b className={evRate?resultTone(d.summary.evbb100):""}>{evRate?fmt(d.summary.evbb100,2,true):"—"}</b></span>
      {["VPIP","PFR"].map(stat=><span key={stat}>{stat} {cell(stat)}</span>)}
    </div>
    {d.n>0&&!rates&&<p>{t("Incomplete net, EV or blind data · rates unavailable.")}</p>}
    {!!d.summary.unresolved&&<details><summary>{t("Partial or unresolved EV:")}</summary>{fmt(d.summary.unresolved)} / {fmt(d.n)} · {t("Missing numerical EV")}: {fmt(d.summary.missing_numeric??0)} · {t("Missing EV status")}: {fmt(d.summary.missing_status??0)}</details>}
    {!d.n&&<p>{t("No hands match the current filters.")}</p>}
    <nav className="panel popup-launcher" aria-label={t("Statistics popups")}><strong>{t("Statistics popups")}</strong>
      {popupSections.map(group=><div className="popup-launch-group" key={group.label} role="group" aria-label={t(group.label)}>
        <span className="popup-launch-label">{t(group.label)}</span>
        {group.items.map(f=><button type="button" className="btn" key={f.id} data-popup-open={f.id} onClick={()=>setSpot({family:f.id})}>{t(f.title)}</button>)}
      </div>)}
    </nav>
    {spot&&<StatisticsPopup key={JSON.stringify(spot)} start={spot} stage={stage} data={d} query={query} openReplay={openReplay} close={close}/>}
    <div className="pro-layout">
      <div className="pro-groups pro-preflop">
        {block(initiative,true)}
        {final?block(shove,true):block(defense,true)}
        {more("Responses and re-raises",[response,repeat],true)}
        {final&&more("Blind defense detail",[defense],true)}
      </div>
      <div className="pro-groups pro-postflop">
        {block(post[0])}
        <section className="panel pro-group pro-cbet-launch"><b>{t("Postflop analysis")}</b> {(["cbet","vscbet","delay"] as const).map(f=><button key={f} className="btn" onClick={()=>setSpot({family:f})}>{t(f==="cbet"?"C-Bet sizing and direct responses":f==="vscbet"?"Responses to opponent C-Bets":"Response after missed C-Bet OOP")}</button>)}</section>
        {block(post[1])}
        {block(post[2])}
        {more("Showdown results",[results])}
        {!final&&more("Shove response detail",[shove],true)}
        <p>{t("∅ No eligible opportunities · — No sample · ◦ Fewer than 30 opportunities")}</p>
        <p>{t("Percentages describe the filtered archive, not a recommended frequency.")}</p>
      </div>
    </div>

  </div>;
}
