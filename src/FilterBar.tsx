import {useEffect,useRef,useState} from "react";
import {ChevronDown,SlidersHorizontal} from "lucide-react";
import {ResearchFilters, normalizeResearch,validResearch} from "./ResearchFilters";
import {desktop} from "./data";
import {t,getLanguage} from "./i18n";
import { date,initial,type Filters } from "./data";
import {postedChoices,validPostedBlindRange} from "./blindFilter";

const canonicalLimit=(value:string)=>value.replace(",",".").replace(/^0+(?=\d)/,"").replace(/(\.\d*?)0+$/,"$1").replace(/\.$/,"");
const presets = [["all","All time"],["1","Today"],["7","Last 7 days"],["30","Last 30 days"],["90","Last 90 days"],["custom","Custom range"]] as const;
const periodRu: Record<string,string> = {"All time":"За всё время","Today":"Сегодня","Last 7 days":"За 7 дней","Last 30 days":"За 30 дней","Last 90 days":"За 90 дней","Custom range":"Свой период"};
const field = [
  ["date_from","From"],["date_to","Until (excl.)"],["buyin","Buy-in"],["position","Position"],
  ["min_bb","Min eff. BB"],["max_bb","Max BB (excl.)"],["bb_from","BB from"],["bb_to","BB to"],
] as const;
type Props = {
  stage:"rush"|"final";changeStage:(stage:"rush"|"final")=>void;scopeMode?:"hands"|"archive";
  draft: Filters; applied: Filters; choices: string[]; positionChoices: string[]; blindSizes:number[];
  setDraft: (value: Filters) => void; apply: (value: Filters) => void; clear: () => void;
};
const archiveKeys = ["date_from","date_to","buyin"] as const;
type FieldKey = typeof field[number][0];
const bounds: FieldKey[]=["min_bb","max_bb","bb_from","bb_to"];
export function FilterBar({stage,changeStage,scopeMode="hands",draft,applied,choices,positionChoices,blindSizes,setDraft,apply,clear}:Props){
  const archive=scopeMode==="archive", ru=getLanguage()==="ru";
  const pop=useRef<HTMLDetailsElement>(null);
  function closePop(restore=false){if(pop.current?.open){pop.current.open=false;if(restore)pop.current.querySelector("summary")?.focus();}}
  useEffect(()=>{
    const outside=(e:PointerEvent)=>{if(pop.current&&e.target instanceof Node&&!pop.current.contains(e.target))closePop();};
    const esc=(e:KeyboardEvent)=>{if(e.key==="Escape")closePop(true);};
    document.addEventListener("pointerdown",outside,true);document.addEventListener("keydown",esc);
    return ()=>{document.removeEventListener("pointerdown",outside,true);document.removeEventListener("keydown",esc);};
  },[]);
  const {research:_research,...basics}=draft;
  const dirty=archive?archiveKeys.some(k=>draft[k]!==applied[k]):draft.level!==applied.level||field.some(([k])=>draft[k]!==applied[k])||JSON.stringify(normalizeResearch(draft.research))!==JSON.stringify(normalizeResearch(applied.research));
  const invalidResearch=!archive&&!validResearch(draft.research);
  const invalid=!!(draft.date_from&&draft.date_to&&draft.date_from>=draft.date_to)||!archive&&(!!(draft.min_bb&&draft.max_bb&&Number(draft.min_bb)>=Number(draft.max_bb))||!validPostedBlindRange(draft));
  const localizedPeriod=(label:string)=>ru?(periodRu[label]??t(label)):label;
  const periodLabel=draft.date_from||draft.date_to?[draft.date_from||"…",draft.date_to||"…"].join(" / "):localizedPeriod("All time");
  const [custom,setCustom]=useState(false);
  function range(value:string) {
    if(value==="custom"){setCustom(true);requestAnimationFrame(()=>document.getElementById("filter-date_from")?.focus());return;}
    setCustom(false);const last=new Date();last.setDate(last.getDate()+1);const first=new Date(last);first.setDate(first.getDate()-Number(value));
    setDraft({...draft,date_from:value==="all"?"":date(first),date_to:value==="all"?"":date(last)});
  }
  const boundCount=bounds.filter(k=>draft[k]).length;
  function render(key:FieldKey){
    const label=field.find(x=>x[0]===key)![1],posted=key==="bb_from"||key==="bb_to";
    const options=key==="buyin"?choices:key==="position"?positionChoices:posted?postedChoices(blindSizes,draft[key]):undefined;
    const visible=options&&[...new Set([...options,...(draft[key]?[draft[key]]:[])])];
    const change=(value:string)=>setDraft({...draft,[key]:value});
    return <label className={"filter-field filter-"+key} data-applied={!!applied[key]} data-pending={applied[key]!==draft[key]} key={key}>
      <span>{t(label)}</span>
      {visible?<select aria-label={t(label)} value={draft[key]} onChange={e=>change(e.target.value)}>
        <option value="">{t("All")}</option>{visible.map(o=><option key={o} value={o}>{key==="buyin"?"$":""}{o}</option>)}
      </select>:<input aria-label={t(label)} id={"filter-"+key} type={key.startsWith("date")?"date":"number"} min={key.startsWith("date")?undefined:"0"} step="any" placeholder={t("Any")} value={draft[key]} onChange={e=>change(e.target.value)}/>}
    </label>;
  }
  function submit(){if(invalid||invalidResearch)return;apply(archive?{...applied,date_from:draft.date_from,date_to:draft.date_to,buyin:draft.buyin}:{...draft,research:normalizeResearch(draft.research)});closePop();}
  return <form className="workspace-filters study-filters" aria-label={t("Global filters")} onSubmit={e=>{e.preventDefault();submit();}}>
    <span className="filter-eyebrow"><SlidersHorizontal size={15} aria-hidden="true"/>{ru?"Выборка":"Sample"}</span>
    <label className="filter-field study-period"><span>{t("Period")}</span>
      <select aria-label={ru?"Выбор периода":"Period preset"} title={periodLabel} value="" onChange={e=>range(e.target.value)}>
        <option value="" disabled>{periodLabel}</option>{presets.map(([value,label])=><option key={value} value={value}>{localizedPeriod(label)}</option>)}
      </select></label>
    {(custom||draft.date_from||draft.date_to)&&<span className="study-date-fields">{render("date_from")}{render("date_to")}</span>}
    {render("buyin")}{!archive&&render("position")}
    {!archive&&<details className="study-boundaries" ref={pop}><summary>{ru?"Стеки и блайнды":"Stacks & blinds"}{boundCount>0&&<b>{boundCount}</b>}<ChevronDown size={13} aria-hidden="true"/></summary>
      <div className="study-boundary-pop"><strong>{ru?"Стеки и блайнды":"Stacks & blinds"}</strong>
       <div className="study-boundary-grid">{bounds.map(render)}</div><button className="btn primary" type="submit" disabled={!dirty||invalid||invalidResearch}>{t("Apply")}</button>
      </div></details>}
    {!archive&&draft.level&&<button type="button" className="badge legacy-level" title={t("Legacy preset uses the exact original level number, not an approximate BB range.")} onClick={()=>setDraft({...draft,level:""})}>{t("Legacy blind level")} {draft.level} ×</button>}
    {desktop&&!archive&&<ResearchFilters stage={stage} draft={draft.research} basics={basics} loadPreset={(preset,nextStage)=>{const next={...initial,...preset};next.buyin=canonicalLimit(next.buyin);if(nextStage)changeStage(nextStage);setDraft(next);apply(next)}} applied={applied.research} setDraft={change=>setDraft({...draft,research:typeof change==="function"?change(draft.research):change})} apply={research=>apply({...applied,research})}/>}
    <div className="filter-actions"><button className="btn primary" type="submit" disabled={!dirty||invalid||invalidResearch}>{t("Apply")}</button>
      <button className="btn" type="button" onClick={()=>{setCustom(false);closePop();if(archive){const reset={date_from:"",date_to:"",buyin:""};setDraft({...draft,...reset});apply({...applied,...reset});}else clear();}}>{t("Clear")}</button>
      {dirty&&!invalid&&!invalidResearch&&<span className="filter-pending" role="status">{t("Not applied")}</span>}
      {invalidResearch&&<span className="negative filter-error" role="alert">{ru?"Проверьте условия и границы конструктора":"Check condition builder and bounds"}</span>}
      {invalid&&<span className="negative filter-error" role="alert">{t("Check date, stack or blind bounds")}</span>}
    </div>
  </form>;
}
