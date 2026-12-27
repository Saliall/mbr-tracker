import {useState} from "react";
import {t,useLanguage} from "./i18n";
import {StatMatrix,type StatData} from "./StatDetail";
import {frequency} from "./StatInfo";
import {fmt} from "./Analytics";

// Keep hover updates local to the matrix. Distribution views only show counts.
export function ReportMatrix({data,label,distribution,query,onHand,children}:{
  data:StatData;label:string;distribution:boolean;query?:object;onHand:(h:string)=>void;children?:React.ReactNode;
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
        <b>{missing?"∅":distribution?fmt(row?.hands??data.known_hands):frequency(100*sample.hits/sample.opportunities,1,"∅")}</b>
      </div>
      {missing&&<p>{t("No known sample")}</p>}
      {!distribution&&<>
        {!missing&&<p>{t("Events / opportunities")}　{fmt(sample.hits)} / {fmt(sample.opportunities)}</p>}
        <div className="mx-guide">{[0,25,50,75,100].map(n=><span key={n}><i style={{width:n+"%"}}/>{n}%</span>)}</div>
        <p>{ru?"Тёмные клетки — нет наблюдений. Контур без заливки — 0%.":"Dark cells have no observations. An empty outlined cell is 0%."}</p>
      </>}
      {distribution&&<p>{ru?"Выделены руки из выборки. Число раздач видно при наведении.":"Highlighted hands occur in the sample. Hover for counts."}</p>}
      {children}
      <details><summary>{t("Diagnostics")}{data.known_hands<data.seen&&" · "+t("Incomplete data")}</summary>
        <p>{t("Hands")} {data.known_hands}/{data.seen} · {t("Opportunities")} {data.known_opps}/{data.opportunities}</p>
        <p>{t("Unknown or showdown-only cards are excluded from the matrix. This is not an opponent range.")}</p>
      </details>
    </div>
  </>;
}
