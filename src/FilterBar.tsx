import { date, type Filters } from "./data";

const presets = [["all","All time"],["1","Today"],["7","Last 7 days"],["30","Last 30 days"],["90","Last 90 days"],["custom","Custom range"]] as const;
const field = [
  ["date_from","From"],["date_to","Until (excl.)"],["buyin","Buy-in"],["position","Position"],
  ["min_bb","Min eff. BB"],["max_bb","Max BB (excl.)"],["level","Blind level"],
] as const;
type Props = {
  draft: Filters; applied: Filters; choices: string[]; positionChoices: string[];
  setDraft: (value: Filters) => void; apply: (value: Filters) => void; clear: () => void;
};
export function FilterBar({draft, applied, choices, positionChoices, setDraft, apply, clear}: Props) {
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
  const dirty = field.some(([key]) => applied[key] !== draft[key]);
  const invalid = (draft.date_from && draft.date_to && draft.date_from >= draft.date_to)
    || (draft.min_bb && draft.max_bb && Number(draft.min_bb) >= Number(draft.max_bb));
  return <form className="workspace-filters" aria-label="Global filters"
    onSubmit={event => {event.preventDefault(); if (!invalid) apply(draft);}}>
    <label className="filter-field">
      <span>Period</span>
      <select aria-label="Period preset" value="" onChange={event => range(event.target.value)}>
        <option value="" disabled>Presets…</option>
        {presets.map(([value,label]) => <option key={value} value={value}>{label}</option>)}
      </select>
    </label>
    {field.map(([key,label]) => {
      const options = key==="buyin" ? choices : key==="position" ? positionChoices : undefined;
      const visible = options && [...new Set([...options,...(draft[key]?[draft[key]]:[])])];
      const change = (value: string) => setDraft({...draft,[key]:value});
      return <label className={"filter-field filter-" + key} key={key}>
        <span>{label}</span>
        {visible ? <select aria-label={label} value={draft[key]} onChange={e=>change(e.target.value)}>
          <option value="">All</option>{visible.map(option=><option key={option} value={option}>{key==="buyin"?"$":""}{option}</option>)}
        </select> : <input aria-label={label} id={"filter-"+key} type={key.startsWith("date")?"date":"number"} min="0"
          step={key==="level"?1:"any"} placeholder="Any" value={draft[key]} onChange={e=>change(e.target.value)} />}
      </label>;
    })}
    <div className="filter-actions">
      <button className="btn primary" type="submit" disabled={!dirty || !!invalid}>Apply</button>
      <button className="btn" type="button" onClick={clear}>Clear</button>
      {dirty && !invalid && <span className="filter-pending">Not applied</span>}
      {invalid && <span className="negative filter-error" role="alert">Check date or stack bounds</span>}
    </div>
  </form>;
}
