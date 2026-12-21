import {useState} from "react";
import {useInspect} from "./useInspect";
import {profileGroups} from "./profileLayout";
import {statName} from "./PlayerProfile";
import {useQuery} from "./Explorer";
import {frequency,frequencyHelp} from "./StatInfo";
import {t} from "./i18n";

const essentials=["VPIP","PFR","RFI","3bet","Fold vs 3bet","Flop cbet","WTSD"];
type Summary={rows:{total?:{stats:Record<string,[number,number]>}}};
export function QuickStudy({query}:{query:object}){
 const inspect=useInspect();
 const [group,select]=useState("");
 const keys=profileGroups.find(g=>g.title===group)?.stats??essentials;
 const result=useQuery<Summary>({...query,popup_group:"total",popup_stats:keys});
 return <div className="quick-study">
  <select className="btn" aria-label={t("Statistic group")} value={group} onChange={e=>select(e.target.value)}>
   <option value="">{t("Key stats")}</option>
   {profileGroups.map(g=><option key={g.title} value={g.title}>{t(g.title)}</option>)}
  </select>
  {result?.error?<span role="alert">{result.error}</span>:keys.map(k=>{
   const [h,o]=result?.value?.rows.total?.stats[k]??[0,0];
   return <button key={k} data-stat-tooltip={frequencyHelp(k,h,o)} onClick={()=>inspect?.(k,query)}>
    {statName(k)} <b>{result?frequency(o?100*h/o:null,1):"…"}</b>
   </button>;
  })}
 </div>;
}
