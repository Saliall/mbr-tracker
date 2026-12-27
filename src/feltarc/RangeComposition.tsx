import {memo, useState} from "react";
import {useLanguage} from "../i18n";
import {fmt} from "../Analytics";
import {rangeStructure} from "./rangeStructure";

type Props={cells?:Parameters<typeof rangeStructure>[0];name:string};
export const RangeComposition=memo(function RangeComposition({cells,name}:Props){
  const ru=useLanguage()==="ru";
  const [unblocked,after]=useState(true);
  const {byRank,families,source,available}=rangeStructure(cells??{},unblocked);
  const total=unblocked?available:source;
  const labels=ru?["Карманные пары","Одномастные","Разномастные"]:["Pocket pairs","Suited","Offsuit"];
  return <section className="fa-composition">
    <div className="rl-panel-heading"><h3>{ru?"Состав диапазона":"Range composition"}</h3><span>{name}</span></div>
    <div className="rl-tabs">
      <button className="btn" aria-pressed={!unblocked} onClick={()=>after(false)}>{ru?"Исходный":"Source"}</button>
      <button className="btn" aria-pressed={unblocked} onClick={()=>after(true)}>{ru?"С блокерами":"After blockers"}</button>
    </div>
    <div className="fa-weight"><b>{cells?fmt(total,1):"—"}</b> {ru?"комбо":"combos"}
      {!!cells&&<span>{ru?"Заблокировано":"Blocked"} &nbsp;{fmt(Math.max(0,source-available),1)}</span>}
    </div>
    <div className="fa-stackbar">{families.map((n,i)=><i key={i} style={{width:(total?100*n/total:0)+"%"}}/>)}</div>
    {families.map((n,i)=><div className="fa-family" key={i}><i data-family={i}/>{labels[i]}<span>{fmt(n,1)}</span>
      <b>{total?fmt(n*100/total,1)+"%":"—"}</b></div>)}
    <div className="fa-highcards"><strong>{ru?"Старшая карта":"Highest rank"}</strong>
      <small>{ru?"Взвешенные комбинации":"Weighted combos"}</small></div>
    <div className="fa-histogram">{byRank.map(({rank,n})=>
      <div key={rank} title={rank+" · "+fmt(n,2)}><small>{n?fmt(n,1):""}</small>
        <span><i style={{height:100*n/Math.max(.0001,...byRank.map(v=>v.n))+"%"}}/></span>
        <b>{rank}</b></div>)}</div>
    <p>{!source?(ru?"Выберите руки в матрице или задайте верхнюю часть диапазона ползунком.":"Select hands in the grid or apply a top percentage below it."):
      (ru?"Выберите флоп на общей панели, чтобы перейти к готовым рукам и дро.":"Choose a flop above to inspect made hands and draws.")}</p>
  </section>;
});
