import {t} from "./i18n";
export type RulesDraft = {room:string;payouts:string;awards:{usd:string;prob:string}[]};
export const emptyRules:RulesDraft={room:"PokerOK",payouts:"",awards:[{usd:"",prob:""}]};
export function makeRules(d:RulesDraft) {
  return {room:d.room.trim(),payouts:d.payouts.trim().split(/[;\s]+/).filter(Boolean).map(x=>Number(x.replace(",","."))),
    outcomes:d.awards.map(a=>[Number(a.usd.replace(",",".")),Number(a.prob.replace(",","."))/100])};
}
export function readyRules(d:RulesDraft) {
  return !!d.room.trim()&&!!d.payouts.trim()&&d.awards.every(x=>x.usd.trim()&&x.prob.trim())
    && Math.abs(makeRules(d).outcomes.reduce((sum,row)=>sum+row[1],0)-1)<1e-8;
}
export function RuleFields({value,onChange}:{value:RulesDraft;onChange:(d:RulesDraft)=>void}) {
  const part=(i:number,key:"usd"|"prob",text:string)=>{
    const awards=value.awards.map((a,j)=>j===i?{...a,[key]:text}:a);
    onChange({...value,awards});
  };
  return <div className="night-field rule-fields">
    <label>{t("Room")} <input value={value.room} onChange={e=>onChange({...value,room:e.target.value})}/></label>
    <label>{t("Payouts in USD, highest first; separate by spaces")} <input value={value.payouts}
      placeholder="4 3 2" onChange={e=>onChange({...value,payouts:e.target.value})}/></label>
    {value.awards.map((a,i)=><div className="night-row" key={i}>
      <label>{t("Bounty, USD")} <input inputMode="decimal" value={a.usd} onChange={e=>part(i,"usd",e.target.value)}/></label>
      <label>{t("Probability, %")} <input inputMode="decimal" value={a.prob} onChange={e=>part(i,"prob",e.target.value)}/></label>
      <button className="btn" type="button" disabled={value.awards.length<=1}
        onClick={()=>onChange({...value,awards:value.awards.filter((_,j)=>i!==j)})}>{t("Remove payout row")}</button>
    </div>)}
    <button className="btn" type="button" disabled={value.awards.length>=256}
      onClick={()=>onChange({...value,awards:[...value.awards,{usd:"",prob:""}]})}>{t("Add bounty row")}</button>
    <small>{t("Enter only known payouts. Probabilities must total 100%.")}</small>
  </div>;
}
