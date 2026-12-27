import {leakCell,leakSource} from "./leakSource";
import {frequency} from "./StatInfo";
import "./analytics-workbench.css";
import {t,locale,getLanguage} from "./i18n";
import {Explain, STATS, frequencyHelp} from "./StatInfo";
import { useState, useEffect, useRef, useId } from "react";
import {
  Maximize2,
  Minimize2,
  ArrowUpRight,
  ChevronDown,
  ArrowDownUp,
  Info,
} from "lucide-react";
import type { Report, Stat } from "./data";
export const fmt = (v: number | null | undefined, d = 0, sign = false) =>
  v == null || !Number.isFinite(v) ? "—" : v!==0&&Math.abs(v)<0.5*10**(-d) ? (v<0?"−":sign?"+":"")+"<"+(10**(-d)).toLocaleString(locale(),{maximumFractionDigits:d}) : (sign && v > 0 ? "+" : "") +
  (v===0?0:v).toLocaleString(locale(), {
    minimumFractionDigits: d,
    maximumFractionDigits: d,
  });
export const resultTone = (value: number | null | undefined) =>
  value == null || !Number.isFinite(value) || value === 0 ? "" : value > 0 ? "positive" : "negative";
export const seriesColors={net:"#72f3cc",ev:"#ffb76d",showdown:"#80abff",nonShowdown:"#ff7082"};
// Shared whole-selection outcome rate, preserving the existing denominator.
export const outcomeRate = (hands:number, points?:number[]) =>
  hands>0&&points?.length?100*points[points.length-1]/hands:null;
const colors = ["#6aa8ff", seriesColors.net, seriesColors.ev, seriesColors.net, seriesColors.ev, seriesColors.nonShowdown];
function Spark({ values, index }: { values: number[]; index: number }) {
  const min = Math.min(...values),
    range = Math.max(...values) - min || 1;
  const path = values
    .map(
      (v, i) =>
        `${i ? "L" : "M"}${(i * 98) / (values.length - 1)},${30 - ((v - min) / range) * 26}`,
    )
    .join(" ");
  const color = colors[index];
  return (
    <svg aria-hidden="true" className="spark" viewBox="0 0 100 36" preserveAspectRatio="none">
      <path
        d={path}
        fill="none"
        stroke={color}
        strokeWidth="1.7"
        strokeLinejoin="round"
      />
    </svg>
  );
}
export function Metrics({ data, stage = "rush", nonShowdown, roi }: { data: Pick<Report, "summary" | "graph" | "volume">; stage?: string; nonShowdown?: number[]; roi?: number|null }) {
  const { graph, summary: s } = data;
  const end = graph[graph.length - 1];
  const signedValues = [null, end?.[1], end?.[2], s.bb100, s.evbb100,
    outcomeRate(s.n,nonShowdown)];
  const list = [
    fmt(s.n),
    end?fmt(end[1], 1, true):"—",
    end?fmt(end[2], 1, true):"—",
    fmt(s.bb100, 2, true),
    fmt(s.evbb100, 2, true),
    signedValues[5]!=null?fmt(signedValues[5],2,true):"—",
  ];
  return (
    <div className={"metrics performance-strip"+(roi!==undefined?" has-roi":"")} role="group" aria-label={t("Results")}>
      {list.map(
        (_, i) => {
          const series =
            (i===2||i===4)&&s.evbb100==null ? [] : i === 0
              ? data.volume
              : i===5 ? (nonShowdown??[]).map((value,index,points)=>{
                const previous=Math.max(0,index-10);
                return 100*(value-points[previous])/(graph[index]?.[0]-graph[previous]?.[0]||1);
              }).filter((_,j)=>j%Math.max(1,Math.ceil((nonShowdown?.length??0)/46))===0||j===(nonShowdown?.length??0)-1)
              : graph
                  .filter(
                    (_, j) =>
                      j % Math.ceil(graph.length / 46) === 0 ||
                      j === graph.length - 1,
                  )
                  .map(([n, a, b], j, points) =>
                    i === 0
                      ? n
                      : i < 3
                        ? i === 1
                          ? a
                          : b!
                        : ((i === 3 ? a : b!) -
                            points[Math.max(0, j - 10)][i === 3 ? 1 : 2]!) /
                          (n - points[Math.max(0, j - 10)][0] || 1),
                  );
          return (
            <article
              className="panel metric strip-value"
              data-metric={i===5?"non-showdown":undefined}
              key={i}
              title={
                t([
                  "Selected hands · daily volume (up to 45 active days)",
                  "Cumulative net won in big blinds",
                  "Retrospective all-in chip EV uses final eligible contenders’ cards. Folded cards are ignored; ties use fractional shares. Stored fallback values may be included; see coverage. Not strategy EV.",
                  "Big blinds won per 100 hands",
                  "Retrospective all-in chip EV per 100 selected hands; stored fallback values may be included. See coverage. Not strategy EV.",
                  "Non-showdown result in BB per 100 hands in the entire selection. Unclassified hands remain in the denominator.",
                ][i])
              }
            >
              <div className="flex items-center gap-2">

                {
                  t(["Hands", "Net won (", "All-in EV", "Win rate", "EV win rate", "Non-showdown rate"][i]).replace(/ \($/,"")
                }
              </div>
              <div
                className={`value ${s.n ? resultTone(signedValues[i]) : ""}`}
              >
                {s.n || !i ? list[i] : "—"}
              </div>
              {i > 0 ? (
                <small>{i < 3 ? "BB" : "BB/100"}</small>
              ) : (
                <small>{t(stage === "rush" ? "Rush · 5-max" : "Final Tables")}</small>
              )}
              {series.length > 1 && <Spark values={series} index={i} />}
            </article>
          );
        },
      )}
      {roi!==undefined&&<article className="panel metric strip-value finance-roi" data-metric="roi" title={t("Whole tournaments · database, dates and buy-in only")}>
        <div className="flex items-center gap-2">ROI</div>
        <div className={"value "+resultTone(roi)}>{roi===null?"—":fmt(roi,2,true)+"%"}</div>
        <small>{t("Whole tournaments")}</small>
      </article>}
    </div>
  );
}
export type ExtraLine={id?:string;name:string;color:string;points:number[]};
const graphColors=["",seriesColors.net,seriesColors.ev];
const chartHelp:Record<string,string>={
  Net:"Net result: chips collected minus chips committed, including returns.",
  EV:"Retrospective all-in chip EV uses final eligible contenders’ cards, even when later actions determined eligibility. Folded cards are ignored; ties use fractional shares, not room-specific odd chips. Stored fallback values may be included; see coverage. This is not strategy EV.",
  Showdown:"Net result of hands in which Hero reached showdown.",
  "Non-showdown":"Net result of hands in which Hero did not reach showdown.",
  Unclassified:"Hands for which the archive cannot reliably establish a result class.",
};
export function Chart({ data, units = "BB", extra=[], range, onRange, pending=false, comparison=false }: {
  data: Pick<Report, "graph" | "summary">;
  units?: "BB" | "chips" | "USD";
  extra?: ExtraLine[];
  range?: number; onRange?: (range:number)=>void; pending?:boolean; comparison?:boolean;
}) {
  const [full, expand] = useState(false),
    [hover, setHover] = useState<number | null>(null);
  const [hidden,setHidden]=useState<string[]>(()=>{
    try {const v=JSON.parse(localStorage.getItem("mbr-graph-hidden-v1")??"[]");return Array.isArray(v)?v.filter(x=>typeof x==="string"):[];} catch{return [];}
  });
  const fillId=useId();
  const [anchor,pin]=useState<{graph:typeof data.graph;idx:number}|null>(null);
  const ru=getLanguage()==="ru";
  const monetary=units==="USD";
  const net=monetary||!comparison&&!hidden.includes("net"), ev=!monetary&&!comparison&&!hidden.includes("ev");
  const legendIds=[...(comparison?[]:["net","ev"]),...extra.map(line=>line.id??line.name)];
  function toggle(id:string) {
    setHidden(previous=>{
      const next=previous.includes(id)?previous.filter(x=>x!==id):[...previous,id];
      if(legendIds.every(x=>next.includes(x))) return previous;
      try{localStorage.setItem("mbr-graph-hidden-v1",JSON.stringify(next));}catch{/* preferences are optional */}
      return next;
    });
  }
  const ref = useRef<HTMLDivElement>(null);
  const [w, width] = useState(700);
  useEffect(() => {
    const observer = new ResizeObserver(([e]) => width(e.contentRect.width));
    observer.observe(ref.current!);
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") expand(false);
    };
    window.addEventListener("keydown", key);
    return () => {
      observer.disconnect();
      window.removeEventListener("keydown", key);
    };
  }, []);
  const pts = data.graph,
    start = pts[0]?.[0] ?? 0,
    span = data.summary.n - start || 1;
  const offset=data.graph.length-pts.length;
  const visible=extra.filter(line=>!hidden.includes(line.id??line.name)&&line.points.length===data.graph.length);
  const evAvailable=pts.every(p=>p[2]!=null);
  const vals = [...pts.flatMap((p) => [...(net ? [p[1]] : []), ...(ev && evAvailable ? [p[2]!] : [])]),
    ...visible.flatMap(line=>line.points.slice(offset))];
  const low = Math.min(0, ...vals),
    high = Math.max(0, ...vals),
    delta = (high - low || 5) / 5,
    pow = 10 ** Math.floor(Math.log10(delta)),
    step = Math.max(monetary?.01:0,
      ([1, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].find((d) => d * pow >= delta) ??
        10) * pow);
  const axisDigits=monetary?2:Math.min(12,Math.max(0,Math.ceil(-Math.log10(step))+1));
  const min = Math.floor(low / step) * step,
    max = Math.ceil(high / step) * step || (!low ? step : 0);
  const y = (v: number) => 100 - (100 * (v - min)) / (max - min),
    x = (v: number) => (100 * (v - start)) / span;
  const path = (index: number) =>
    pts
      .map(
        (p, j) =>
          `${j ? "L" : "M"}${x(p[0]).toFixed(3)},${y(p[index]!).toFixed(3)}`,
      )
      .join(" ");
  const position=hover==null?-1:Math.min(hover,pts.length-1);
  // Search actual recorded X coordinates; sampled points can be irregular.
  function nearest(target:number) {
    let a=0,b=pts.length;
    while(a<b){const m=(a+b)>>>1;if(pts[m][0]<target)a=m+1;else b=m;}
    if(!a)return 0;if(a===pts.length)return a-1;
    return target-pts[a-1][0]<=pts[a][0]-target?a-1:a;
  }
  const at=pts[position]??null;
  const base=anchor?.graph===pts?pts[anchor.idx]:undefined;
  function setOrigin(index:number){
    pin(base||index<0?null:{graph:pts,idx:index});
  }
  const ticks = Math.min(span, w < 500 ? 4 : 6);
  return (
    <div className={"panel chart " + (full ? "expanded" : "")}>
      <div className="panelhead">
        <h2>{t(monetary?"Tournament profit (USD)":"Performance")}</h2>
        <div className="grow" />
        {base?<button className="fa-pin" onClick={()=>pin(null)}>{ru?"От":"From"} {fmt(base[0])} ×</button>:
          pts.length>1&&<span className="fa-hint">{ru?"Клик · сравнить точки":"Click to compare points"}</span>}
        {onRange&&!!range&&<small className="muted">{t("Chart window only; the hand list keeps the full filtered sample.")}</small>}
        {onRange&&<label className="selectbox">
          <select
            aria-label={t("Graph range")}
            value={range??0}
            onChange={(e) => {setHover(null);onRange(+e.target.value);}}
          >
            {[0, -25, -50, 1000, 5000, 10000].map((n) => (
              <option key={n} value={n}>
                {n < 0 ? t("Last") + " " + Math.abs(n) + "%" : n ? t("Last") + " " + fmt(n) : t("All hands")}
              </option>
            ))}
          </select>
          <ChevronDown size={14} />
        </label>}
        <button
          className="icon"
          aria-label={full ? t("Close chart") : t("Expand chart")}
          onClick={() => expand(!full)}
        >
          {full ? <Minimize2 /> : <Maximize2 />}
        </button>
      </div>
      <div className="legend">
        {monetary?<span><i style={{background:graphColors[1]}}/> {t("Cumulative profit")} <strong>{data.graph.length?fmt(data.graph.at(-1)![1],2,true)+" USD":"—"}</strong></span>:!comparison&&<><button aria-pressed={net} title={t(chartHelp.Net)} onClick={()=>toggle("net")}>
          <i style={{background:graphColors[1]}}/> {t("Net won (")}{units}) <strong>{data.graph.length?fmt(data.graph.at(-1)![1],1,true):"—"}</strong>
        </button>
        <button aria-pressed={ev} title={t(chartHelp.EV)} onClick={()=>toggle("ev")}>
          <i style={{background:graphColors[2]}}/> All-in EV ({units}) <strong>{data.graph.length?fmt(data.graph.at(-1)![2],1,true):"—"}</strong>
        </button></>}
        {extra.map(line=><button key={line.id??line.name} aria-label={t(line.name)}
          title={chartHelp[line.name]?t(chartHelp[line.name]):undefined} aria-pressed={!hidden.includes(line.id??line.name)}
          onClick={()=>toggle(line.id??line.name)}>
          <i style={{background:line.color}}/>{t(line.name)} <strong>{fmt(line.points.at(-1)??0,1,true)}</strong>
        </button>)}
      </div>
      <div
        className="plot"
        ref={ref}
        tabIndex={pts.length>1?0:undefined}
        role="group" aria-label={getLanguage()==="ru"?"График. Стрелки вправо и влево: значения по раздачам.":"Chart. Use left and right arrows to inspect data points."}
        onFocus={()=>{if(pts.length>1)setHover(pts.length-1);}} onBlur={()=>setHover(null)}
        onClick={e=>{if(pts.length>1){
          const box=e.currentTarget.getBoundingClientRect();
          const i=nearest(start+span*Math.max(0,Math.min(1,(e.clientX-box.left)/Math.max(1,box.width))));
          setHover(i);setOrigin(i);
        }}}
        onKeyDown={e=>{if(pts.length<2)return;
          if(e.key==="Enter"||e.key===" "){e.preventDefault();setOrigin(position);return}
          if(e.key==="Escape")pin(null);
          const next=e.key==="Home"?0:e.key==="End"?pts.length-1:e.key==="ArrowLeft"?Math.max(0,position-1):e.key==="ArrowRight"?Math.min(pts.length-1,position+1):undefined;if(next!==undefined){e.preventDefault();setHover(next);}else if(e.key==="Escape")setHover(null);}}
        onPointerMove={e=>{if(pts.length>1){const r=e.currentTarget.getBoundingClientRect();setHover(nearest(start+span*Math.max(0,Math.min(1,(e.clientX-r.left)/Math.max(1,r.width)))));}}}
        onPointerLeave={e=>{if(document.activeElement!==e.currentTarget)setHover(null);}}
      >
        {Array.from({ length: Math.round((max - min) / step) + 1 }, (_, i) => (
          <div
            className={"gridline"+(min+i*step===0?" chart-origin":"")}
            key={i}
            style={{ top: y(min + i * step) + "%" }}
          >
            <span>{fmt(Number((min + i * step).toFixed(axisDigits)), axisDigits)}</span>
          </div>
        ))}
        {pts.length > 1 &&
          Array.from({ length: ticks + 1 }, (_, i) => (
            <span
              className="xlabel"
              key={i}
              style={{ left: (100 * i) / ticks + "%" }}
            >
              {fmt(Math.round(start + (i * span) / ticks))}
            </span>
          ))}
        {pts.length > 1 ? (
          <svg
            className="plotSvg"
            viewBox="0 0 100 100"
            preserveAspectRatio="none"
          >
            {net&&<><defs><linearGradient id={fillId} x1="0" x2="0" y1="0" y2="1">
              <stop stopColor={seriesColors.net} stopOpacity=".17"/><stop offset="1" stopColor={seriesColors.net} stopOpacity=".008"/>
            </linearGradient></defs>
            <path d={path(1)+" L100,100 L0,100 Z"} fill={"url(#"+fillId+")"} stroke="none"/></>}
            {[2, 1].map(
              (i) =>
                (i === 1 ? net : ev && evAvailable) && (
                  <path
                    key={i}
                    d={path(i)}
                    vectorEffect="non-scaling-stroke"
                    fill="none"
                    stroke={graphColors[i]}
                    strokeWidth={i === 1 ? 2 : 1.8}
                    strokeLinejoin="round"
                  />
                ),
            )}
            {visible.map(line=><path key={line.name} vectorEffect="non-scaling-stroke" fill="none" stroke={line.color}
              strokeWidth="1.7" d={pts.map((p,j)=>`${j?"L":"M"}${x(p[0]).toFixed(3)},${y(line.points[offset+j]).toFixed(3)}`).join(" ")}/>)}
          </svg>
        ) : (
          <div className="empty absolute inset-0">
            {pending?t("Loading graph…"):t(monetary?"No confirmed financial results":"No hands in this selection")}
          </div>
        )}
        {base&&<div className="fa-origin" style={{left:x(base[0])+"%"}}/>}
        {at && pts.length > 1 && (
          <div className="cross" style={{ left: x(at[0]) + "%" }}>
            <div
              className="tip" aria-live={document.activeElement===ref.current?"polite":"off"}
              style={x(at[0]) > 55 ? { right: 10 } : { left: 10 }}
            >
              {fmt(at[0])} {t(monetary?"tournaments":"hands")}
              {net && (
                <div className={monetary?resultTone(at[1]):"positive"}>{t(monetary?"Profit":"Net")} {fmt(at[1], 2, true)} {units}</div>
              )}
              {ev && evAvailable && <div style={{color:graphColors[2]}}>EV {fmt(at[2], 2, true)} {units}</div>}
              {base&&<div className="fa-change">Δ {fmt(at[0]-base[0],0,true)} {t(monetary?"tournaments":"hands")}
                {net&&<div>{t(monetary?"Profit":"Net")} {fmt(at[1]-base[1],2,true)} {units}</div>}
                {ev&&evAvailable&&<div>EV {fmt(at[2]!-base[2]!,2,true)} {units}</div>}
                {visible.map(line=><div key={line.name}>{t(line.name)} {fmt(line.points[position+offset]-line.points[anchor!.idx+offset],2,true)}</div>)}
              </div>}
              {visible.map(line=><div key={line.name} style={{color:line.color}}>{t(line.name)} {fmt(line.points[position+offset],2,true)} {units}</div>)}
            </div>
            {[1, 2].map(
              (i) =>
                (i === 1 ? net : ev && evAvailable) && (
                  <b
                    key={i}
                    style={{ top: y(at[i]!) + "%", background: graphColors[i] }}
                  />
                ),
            )}
          </div>
        )}
      </div>
    </div>
  );
}
const names: Record<string, string> = {
  "3bet": "3-Bet",
  "Flop cbet": "Flop C-Bet",
  "4bet": "4-Bet",
};
const percent = (s: Stat) => (s.opps ? (100 * s.hits) / s.opps : 0);
export function Stats({ data, open, openStat, stage="rush",leakQuery }: { data: Pick<Report, "stats" | "summary">; open?: () => void; openStat?:(stat:string)=>void;stage?:string;leakQuery?:object }) {
  const [counts,showCounts]=useState(false);
  const entries = new Map(data.stats.map(x=>[x.stat,x]));
  return <section className="panel stats" data-counts={counts}>
    <div className="panelhead"><h2>{t("Key stats")}</h2><button className="fa-count" onClick={()=>showCounts(!counts)} aria-pressed={counts}
    title={getLanguage()==="ru"?"События / возможности":"Hits / opportunities"}>{counts?"%":"n/N"}</button>{open&&<button className="link ml-auto" onClick={open}>{t("View all")} <ArrowUpRight size={15}/></button>}</div>
    <div className="stat-summary-grid">
      {[["Preflop",stage==="rush"?["VPIP","PFR","RFI","Open push","3bet","Cold call","Steal","Fold vs Steal"]:["VPIP","PFR","RFI","Open push","Rejam","Call direct push","Call direct push · Cover","Call direct push · Covered"]],
        ["Postflop",stage==="final"?["Flop cbet","Turn cbet","River cbet","Check raise"]:["Flop cbet","Fold vs flop cbet","Flop donk","Check raise"]],
        ["Showdown",["WTSD","W$SD","WWSF"]]].map(([group,keys])=><section key={String(group)}>
          <h3>{t(String(group))}</h3>
          {(keys as string[]).map(key=>{
            const row=entries.get(key);
            return <div className="stat-summary-row" key={key}>
              {openStat?<span className="stat-drill-name">{t(STATS[key]?.label??key)}</span>:
                <Explain label={t(STATS[key]?.label??key)} help={frequencyHelp(key,row?.hits??0,row?.opps??0)}/>}
              {row?.opps?<i className="fa-gauge" aria-hidden="true"><i style={{width:percent(row)+"%"}}/></i>:<i/>}
              {openStat?<button type="button" className="stat-drill-value" data-open-stat={key}
                aria-label={t(STATS[key]?.label??key)+" · "+(row?.opps?frequency(percent(row)):data.summary.n?"∅":"—")+" · "+t("Stat Detail")}
                data-stat-tooltip={frequencyHelp(key,row?.hits??0,row?.opps??0)} {...leakCell(leakSource(key,leakQuery,[row?.hits??0,row?.opps??0]))}
                disabled={!row?.opps&&!leakQuery} onClick={()=>openStat(key)}><strong>{counts&&row?.opps?fmt(row.hits)+"/"+fmt(row.opps):row?.opps?frequency(percent(row)):data.summary.n?"∅":"—"}</strong><ArrowUpRight size={12} aria-hidden="true"/></button>
                :<strong tabIndex={0} data-stat-tooltip={frequencyHelp(key,row?.hits??0,row?.opps??0)} {...leakCell(leakSource(key,leakQuery,[row?.hits??0,row?.opps??0]))}>{row?.opps?frequency(percent(row)):data.summary.n?"∅":"—"}</strong>}

            </div>;
          })}
        </section>)}
    </div>
  </section>;
}

export function StatTable({ data }: { data: Report }) {
  const [sort, set] = useState({ index: 0, dir: 1 });
  const list = data.stats
    .map((s) => [names[s.stat] || s.stat, percent(s), s.hits, s.opps])
    .sort(
      (a, b) =>
        sort.dir *
        (typeof a[sort.index] === "string"
          ? String(a[sort.index]).localeCompare(String(b[sort.index]))
          : Number(a[sort.index]) - Number(b[sort.index])),
    );
  return (
    <section className="panel">
      <div className="panelhead">
        <h2>{t("Rush statistics")}</h2>
        <span className="muted ml-auto">Hero · 5-max</span>
      </div>
      <table>
        <thead>
          <tr>
            {["Statistic", "Frequency", "Hits", "Opportunities"].map(
              (name, index) => (
                <th key={name}>
                  <button
                    onClick={() =>
                      set({ index, dir: index === sort.index ? -sort.dir : -1 })
                    }
                  >
                    {t(name)}
                    <ArrowDownUp size={12} />
                  </button>
                </th>
              ),
            )}
          </tr>
        </thead>
        <tbody>
          {list.map((r) => (
            <tr key={r[0]}>
              {r.map((v, i) => (
                <td key={i}>{i === 1 ? (r[3] ? frequency(+v) : "—") : v}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {!list.length && <div className="empty">{t("No opportunities")}</div>}
      <p className="note">
        <Info size={15} /> {t("Frequencies are based on opportunities, not total hands.")}
      </p>
    </section>
  );
}
