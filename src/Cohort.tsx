import {fmt} from "./Analytics";
import {useLanguage} from "./i18n";
import "./cohort.css";

type Totals={hands:number;net_bb:number|null;bb100:number|null;evbb100:number|null};
export type Cohort={current:Totals;eligible:Totals|null;hits:number;opportunities:number;outcome:string|null};
export function Results({data}:{data:Cohort}){
 const ru=useLanguage()==="ru";
 const {current,eligible,hits,opportunities,outcome}=data;
 const hint=ru?"Итог раздач с учётом блайндов и анте. EV скорректирован по олл-инам, не оценивает само решение.":"Hand results include blinds and antes. All-in adjusted EV does not value the decision.";
 const value=(n:number|null)=>n===null?"—":fmt(n,2,true);
 const labels=ru?["С действием","Все возможности","Без действия","Раздач"]:["With action","All eligible","Missed","Hands"];
 const line=(label:string,field:keyof Totals)=>{
   const cell=(row:Totals)=>field==="hands"?fmt(row.hands):value(row[field]);
   return <tr><th scope="row">{label}</th><td>{cell(current)}</td><td>{eligible&&cell(eligible)}</td></tr>;
 };
 const name=labels[outcome==="hits"?0:outcome==="opportunities"?1:outcome==="missed"?2:3];
 return eligible?<div className="scope-results" title={hint}><table>
   <thead><tr><th>{ru?"Итог":"Results"}</th><th>{labels[0]}</th><th>{labels[1]}</th></tr></thead>
   <tbody>{line(labels[3],"hands")}{line("Net BB","net_bb")}{line("BB/100","bb100")}{line("EV BB/100","evbb100")}</tbody></table>
   <small>{ru?"С блайндами и анте · EV по олл-инам":"Includes blinds & antes · All-in adj. EV"}</small></div>:
   <div className="scope-strip" title={hint}><b>{name} · {fmt(current.hands)}</b>
    {outcome&&<span>{fmt(hits)}/{fmt(opportunities)} · {opportunities?fmt(100*hits/opportunities,1)+"%":"∅"}</span>}
    <span>Net BB <b>{value(current.net_bb)}</b></span><span>BB/100 <b>{value(current.bb100)}</b></span>
    <span>EV BB/100 <b>{value(current.evbb100)}</b></span></div>;
}
