import {ResearchFilters, normalizeResearch,validResearch} from "./ResearchFilters";
import {desktop} from "./data";
import {t,getLanguage} from "./i18n";
import { date,initial,type Filters } from "./data";
import {postedChoices,validPostedBlindRange} from "./blindFilter";

const canonicalLimit=(value:string)=>value.replace(",",".").replace(/^0+(?=\d)/,"").replace(/(\.\d*?)0+$/,"$1").replace(/\.$/,"");
const presets = [["all","All time"],["1","Today"],["7","Last 7 days"],["30","Last 30 days"],["90","Last 90 days"],["custom","Custom range"]] as const;
const field = [
  ["date_from","From"],["date_to","Until (excl.)"],["buyin","Buy-in"],["position","Position"],
  ["min_bb","Min eff. BB"],["max_bb","Max BB (excl.)"],["bb_from","BB from"],["bb_to","BB to"],
] as const;
type Props = {
  stage:"rush"|"final";changeStage:(stage:"rush"|"final")=>void;
  draft: Filters; applied: Filters; choices: string[]; positionChoices: string[]; blindSizes:number[];
  setDraft: (value: Filters) => void; apply: (value: Filters) => void; clear: () => void;
};
export function FilterBar({stage,changeStage,draft, applied, choices, positionChoices, blindSizes, setDraft, apply, clear}: Props) {
  function range(value: string) {
    if (value === "custom") {
      document.getElementById("filter-date_from")?.focus();
      return;
    }
    const last = new Date();
    last.setDate(last.getDate() + 1);
    const first = new Date(last);
    first.setDate(first.getDate() - Number(value));
    setDraft({...draft,date_from:value==="all"?"":date(first),date_to:value==="all"?"":date(last)});
  }
  const {research: _research,...basics}=draft;
  const dirty = applied.level!==draft.level || field.some(([key]) => applied[key] !== draft[key]) || JSON.stringify(normalizeResearch(applied.research))!==JSON.stringify(normalizeResearch(draft.research));
  const invalidResearch=!validResearch(draft.research);
  const invalid = (draft.date_from && draft.date_to && draft.date_from >= draft.date_to)
    || (draft.min_bb && draft.max_bb && Number(draft.min_bb) >= Number(draft.max_bb)) || !validPostedBlindRange(draft);
  return <form className="workspace-filters" aria-label={t("Global filters")}
    onSubmit={event => {event.preventDefault(); if (!invalid&&!invalidResearch) apply({...draft,research:normalizeResearch(draft.research)});}}>
    <label className="filter-field">
      <span>{t("Period")}</span>
      <select aria-label={t("Period preset")} value="" onChange={event => range(event.target.value)}>
        <option value="" disabled>{t("Presets…")}</option>
        {presets.map(([value,label]) => <option key={value} value={value}>{t(label)}</option>)}
      </select>
    </label>
    {field.map(([key,label]) => {
      const posted=key==="bb_from"||key==="bb_to";
      const options = key==="buyin" ? choices : key==="position" ? positionChoices : posted?postedChoices(blindSizes,draft[key]):undefined;
      const visible = options && [...new Set([...options,...(draft[key]?[draft[key]]:[])])];
      const change = (value: string) => setDraft({...draft,[key]:value});
      return <label className={"filter-field filter-" + key} data-applied={!!applied[key]} data-pending={applied[key]!==draft[key]} key={key}>
        <span>{t(label)}</span>
        {visible ? <select aria-label={t(label)} value={draft[key]} onChange={e=>change(e.target.value)}>
          <option value="">{t("All")}</option>{visible.map(option=><option key={option} value={option}>{key==="buyin"?"$":""}{option}</option>)}
        </select> : <input aria-label={t(label)} id={"filter-"+key} type={key.startsWith("date")?"date":"number"} min="0"
          step="any" placeholder={t("Any")} value={draft[key]} onChange={e=>change(e.target.value)} />}
      </label>;
    })}
    {draft.level&&<button type="button" className="badge legacy-level" title={t("Legacy preset uses the exact original level number, not an approximate BB range.")} onClick={()=>setDraft({...draft,level:""})}>{t("Legacy blind level")} {draft.level} ×</button>}
    {desktop && <ResearchFilters stage={stage} draft={draft.research} basics={basics} loadPreset={(preset,nextStage)=>{const next={...initial,...preset};next.buyin=canonicalLimit(next.buyin);if(nextStage)changeStage(nextStage);setDraft(next);apply(next)}} applied={applied.research} setDraft={change=>setDraft({...draft,research:typeof change==="function"?change(draft.research):change})}
      apply={research=>apply({...applied,research})} />}
    <div className="filter-actions">
      <button className="btn primary" type="submit" disabled={!dirty || !!invalid || invalidResearch}>{t("Apply")}</button>
      <button className="btn" type="button" onClick={clear}>{t("Clear")}</button>
      {dirty && !invalid && !invalidResearch && <span className="filter-pending">{t("Not applied")}</span>}
      {invalidResearch&&<span className="negative filter-error" role="alert">{getLanguage()==="ru"?"Проверьте условия и границы конструктора":"Check condition builder and bounds"}</span>}
      {invalid && <span className="negative filter-error" role="alert">{t("Check date, stack or blind bounds")}</span>}
    </div>
  </form>;
}
