import {t} from "./i18n";
import { useState } from "react";
import { Chart, Metrics, Stats, fmt } from "./Analytics";
import { useQuery, type Snapshot } from "./Explorer";
import type { Stage } from "./App";
import type { Filters, Report } from "./data";

export function handScope(stage: Stage, filters: Filters) {
  return {...filters, stage, date_from: filters.date_from.replace(/-/g,"/"), date_to: filters.date_to.replace(/-/g,"/")};
}

function breakdownLines(data?:Snapshot) {
  const parts=data?.breakdown;
  return parts?[{id:"showdown",name:"Showdown",color:"#6aaaff",points:parts.showdown},
    {id:"non-showdown",name:"Non-showdown",color:"#ff656d",points:parts.non_showdown},
    ...(parts.counts.unknown?[{id:"unclassified",name:"Unclassified",color:"#ffcc73",points:parts.unknown}]:[])]:[];
}

export function GraphWorkspace({stage, filters}: {stage:Stage;filters:Filters}) {
  const [chips, setChips] = useState(false);
  const response = useQuery<Snapshot>({...handScope(stage,filters), chips, breakdown:true, graph_only:true});
  const data = response?.value;
  const parts=data?.breakdown;
  const extra=breakdownLines(data);
  return <section className="desktop-graph" aria-label={t("Performance graph")}>
    <div className="graph-workbench">
      <div className="workspace-stages" role="group" aria-label={t("Graph units")}>
        <button aria-pressed={!chips} onClick={() => setChips(false)}>BB</button>
        <button aria-pressed={chips} onClick={() => setChips(true)}>{t("Chips")}</button>
      </div>
      {data && <span>{fmt(data.n)} {t("hands · Known-card all-in EV")}{parts ? ` · ${fmt(parts.counts.unknown)} ${t("Unclassified").toLowerCase()}` : ""}</span>}
    </div>
    {!data ? <p className="empty panel" role="status">{response?.error ?? t("Loading graph…")}</p>
      : !data.graph.length ? <p className="empty panel">{t("Graph unavailable for this selection: recorded results are incomplete.")}</p>
      : <Chart key={chips ? "chips" : "bb"} data={data} units={chips ? "chips" : "BB"} extra={extra} />}
  </section>;
}

export function StageOverview({stage,filters,openPositions}: {stage:Stage;filters:Filters;openPositions:()=>void}) {
  const result = useQuery<Snapshot>({...handScope(stage,filters),breakdown:true});
  const snapshot = result?.value;
  if (!snapshot) return <p className="empty panel" role="status">{result?.error ?? t("Loading overview…")}</p>;
  if (!snapshot.graph.length) return <p className="empty panel">{t("Cumulative results are unavailable for this selection. Open Positions for recorded rows.")}</p>;
  const stats = Object.entries(snapshot.stats).map(([stat,[hits,opps]]) => ({stat,hits,opps}));
  // Existing presentation components use this subset of the report contract.
  const data: Pick<Report,"graph"|"summary"|"volume"|"stats"> = {
    graph: snapshot.graph, summary: snapshot.summary, volume: snapshot.volume, stats,
  };
  return <>
    <Metrics stage={stage} data={data} />
    <div className="overview-coverage">{t("Net")} {fmt(snapshot.summary.chips, 0, true)} {t("chips · EV")} {fmt(snapshot.summary.ev, 2, true)} {t("chips · Partial or unresolved:")} {fmt(snapshot.summary.unresolved ?? 0)} / {fmt(snapshot.n)}</div>
    <div className="dashboard"><Chart data={data} extra={breakdownLines(snapshot)} /><Stats data={data} open={openPositions} /></div>
  </>;
}
