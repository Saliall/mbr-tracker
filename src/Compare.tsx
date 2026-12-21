import {useState} from "react";
import {t} from "./i18n";
import {fmt} from "./Analytics";
import {type Filters} from "./data";
import {type Snapshot,useQuery} from "./Explorer";
import {type Stage} from "./App";
import {handScope} from "./Graphs";
import {statName} from "./PlayerProfile";
import {useInspect} from "./useInspect";
import {profileGroups} from "./profileLayout";
import {frequency} from "./StatInfo";
import {describeRule} from "./LineBuilder";
import {getLanguage} from "./i18n";

export type Sample={stage:Stage;filters:Filters};
function describe({stage,filters:f}:Sample){
 const {tree,holding,...rest}=f.research;
 const labels=[stage==="rush"?"Rush":"Final",f.position,f.buyin&&"$"+f.buyin,
  f.date_from&&"≥ "+f.date_from,f.date_to&&"< "+f.date_to,
  f.min_bb&&"≥ "+f.min_bb+" BB",f.max_bb&&"< "+f.max_bb+" BB",
  f.bb_from&&"BB ≥ "+f.bb_from,f.bb_to&&"BB ≤ "+f.bb_to,f.level&&t("Level")+" "+f.level,
  holding?.join(", "),tree&&describeRule(tree,getLanguage()==="ru"),
  ...Object.entries(rest).filter(([,v])=>v).map(([k,v])=>k.replace(/_/g," ")+" "+v)];
 return labels.filter(Boolean).join(" · ");
}
export function Compare({a,b}:{a:Sample;b:Sample}){
 const inspect=useInspect();
 const [search,find]=useState("");
 const left=handScope(a.stage,a.filters),right=handScope(b.stage,b.filters);
 const x=useQuery<Snapshot>({...left,profile_only:true});
 const y=useQuery<Snapshot>({...right,profile_only:true});
 const keys=[...new Set([...profileGroups.flatMap(g=>g.stats),...Object.keys(x?.value?.stats??{}),...Object.keys(y?.value?.stats??{})])];
 return <section className="comparison panel">
  <header><input type="search" value={search} onChange={e=>find(e.target.value)} placeholder={t("Find stat")} aria-label={t("Find stat")}/>
   {[a,b].map((s,i)=><span key={i} title={describe(s)}><b>{i?"B":"A"}</b> {describe(s)}</span>)}
  </header>
  {x?.value&&y?.value?<div className="compare-scroll"><table className="compact-grid">
   <thead><tr><th>{t("Statistic")}</th><th>A · {fmt(x.value.n)} {t("hands")}</th><th>B · {fmt(y.value.n)} {t("hands")}</th><th>{t("B − A, pp")}</th></tr></thead>
   <tbody>{keys.filter(k=>[k,statName(k)].some(s=>s.toLowerCase().includes(search.toLowerCase()))).map(k=>{
    const counts=[x.value!.stats[k],y.value!.stats[k]];
    const rates=counts.map(c=>c?.[1]?100*c[0]/c[1]:null);
    return <tr key={k}><th scope="row">{statName(k)}</th>
     {rates.map((rate,i)=><td key={i}><button disabled={rate==null} onClick={()=>inspect?.(k,i?right:left,undefined,i?"B":"A")}>
      {frequency(rate,1)} <small>{counts[i]?.join("/")??"0/0"}</small></button></td>)}
     <td>{rates[0]==null||rates[1]==null?"—":fmt(rates[1]-rates[0],1,true)}</td></tr>;
   })}</tbody>
  </table></div>:<p>{x?.error??y?.error??t("Loading report…")}</p>}
 </section>;
}
