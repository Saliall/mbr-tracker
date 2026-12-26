import {useEffect, useRef, useState} from "react";
import {ChevronDown, ChevronUp, ListRestart} from "lucide-react";
import {fmt} from "./Analytics";
import {type OpenReplay, useQuery} from "./Explorer";
import {call} from "./data";
import {t, useLanguage, localError} from "./i18n";
import {OpportunityHands} from "./OpportunityHands";
import {frequency, STATS} from "./StatInfo";
import "./decision-trends.css";

type Pair<T> = [T,T];
type Counts = Pair<number>;
type Cell = [string,string,number,string,string];
type Context = {cell:Cell; counts:Pair<Counts>; tournaments:Pair<number>; weight:number};
type Metric = Omit<Context,"cell"> & {
  stat:string; contexts:Context[]; covered:Pair<number>; matched_tournaments:Pair<number>;
  adjusted:null|{rates:Pair<number>; delta:number; sensitivity:Pair<number>};
  mix:null|{cell:Cell; counts:Pair<Counts>; shares:Pair<number>};
  reason:null|"conditional"|"tied"|"small"|"coverage"|"no_overlap";
};
type Group = {ids:string[]; first:string|null; last:string|null};
type Comparison = {groups:Pair<Group>; rows:Metric[]; limits:{cell:number;tournaments:number;weight:number;coverage:number}};
type Props = {databaseId?:number;scope:Record<string,unknown>; openReplay:OpenReplay; openReview?:()=>void};
type Which = 0|1;
type Pick = {side:Which; context?:Context};
const sides:Which[]=[0,1];
const bands:Record<string,string>={under10:"<10",mid10:"10–<20",mid20:"20–<40",over40:"40+"};
const name=(stat:string)=>t(STATS[stat]?.label??stat);
const ratio=([h,n]:Counts)=>n?frequency(100*h/n):"—";
const counts=([h,n]:Counts)=>fmt(h)+"/"+fmt(n);
const delta=(x:number)=>fmt(Math.abs(x)<.05?0:x,1,true);
function description([position,depth,seats,buyin,role]:Cell,ru:boolean) {
  const cover=role.endsWith("· Cover")?(ru?"покрываю":"I cover"):role.endsWith("· Covered")?(ru?"меня покрывают":"covered"):(ru?"равные стеки":"equal stacks");
  return [position, bands[depth]+" BB", seats+(ru?" игр.":" players"), "$"+buyin, ...(role?[cover]:[])].join(" · ");
}
function span(g:Group) {
  if(!g.first||!g.last)return "—";
  const stamp=(date:string)=>date.slice(0,16).split("/").join("-");
  return stamp(g.first)+(g.first===g.last?"":" – "+stamp(g.last));
}
function readSize() {
  try {const value=Number(localStorage.getItem("mbr-compare-window"));if([25,100,500].includes(value))return value;}catch{/* optional */}
  return 100;
}

export function DecisionTrends(props:Props) {
  const ru=useLanguage()==="ru";
  const [size,resize]=useState(readSize);
  const [expanded,toggle]=useState(false);
  const [requested,request]=useState(false);
  const advanced=Object.values(props.scope.research??{}).some(v=>Array.isArray(v)?!!v.length:!!v);
  const response=useQuery<Comparison>(!advanced||requested?{...props.scope,decision_windows:size}:null,0);
  const data=response?.value;
  const setSize=(n:number)=>{
    resize(n);
    try {localStorage.setItem("mbr-compare-window",String(n));}catch{/* optional */}
  };
  if(advanced&&!requested)return <div className="panel trend-status"><button className="link" onClick={()=>request(true)}>
    {ru?"Сравнить решения с учётом фильтров раздач":"Compare decisions with hand filters applied"}</button></div>;
  if(!data)return <div className="panel trend-status" role="status">{response?.error??(ru?"Сравниваем решения…":"Comparing decisions…")}</div>;
  if(!data.rows.length)return <div className="panel trend-status" role="status">
    {ru?"В выбранных турнирах нет датированных возможностей для сравнения.":"No dated opportunities for these decisions."}
    {size<500&&<button className="link" onClick={()=>setSize(500)}>{ru?"До 500 турниров":"Up to 500 tournaments"}</button>}
  </div>;
  return <Study key={size} {...props} data={data} expanded={expanded} toggle={toggle} size={size} setSize={setSize}/>;
}

function Study({data,scope,databaseId,openReplay,openReview,expanded,toggle,size,setSize}:Props & {
  data:Comparison; expanded:boolean; toggle:(v:boolean)=>void; size:number; setSize:(n:number)=>void;
}) {
  const ru=useLanguage()==="ru";
  const preference=databaseId==null?undefined:"mbr-trend-focus-v1-"+databaseId+"-"+scope.stage;
  const [selected,select]=useState(()=>{
    try {
      const stored=preference&&localStorage.getItem(preference);
      return stored&&data.rows.some(r=>r.stat===stored)?stored:"";
    } catch {return "";}
  });
  function focus(stat:string){
    select(stat); pick(undefined);
    try {
      if(preference){
        if(stat)localStorage.setItem(preference,stat);
        else localStorage.removeItem(preference);
      }
    } catch {/* Optional preference, local to this database and stage. */}
  }
  const [picked,pick]=useState<Pick>();
  const row=data.rows.find(r=>r.stat===selected)??data.rows[0];
  const {adjusted:a,reason,stat,mix}=row;
  const {groups,limits}=data;
  const period=ru?["Раньше","Недавно"]:["Earlier","Recent"];
  const reasonLabel={
    conditional:ru?"Фильтр зависит от хода или исхода раздачи. Показаны только частоты.":"Actions or outcomes filter this sample. Raw frequencies only.",
    tied:ru?"Время на границе групп совпало. Порядок условный.":"Boundary times coincide. Ordering is provisional.",
    small:ru?"Пока мало сопоставимых решений.":"Too few comparable decisions yet.",
    coverage:ru?"Общие ситуации охватывают меньше половины возможностей.":"Shared contexts cover less than half the opportunities.",
    no_overlap:ru?"Пока мало повторов в одинаковых условиях.":"Too few repeated contexts in both groups.",
  };
  const groupOf=({side,context}:Pick)=>({ids:groups[side].ids,...(context?{cell:context.cell}:{})});
  const [busy,working]=useState(false);
  const [error,warn]=useState("");
  const life=useRef<AbortController|undefined>(undefined);
  useEffect(()=>{
    warn(""); working(false);
    return ()=>{life.current?.abort(); life.current=undefined;};
  },[stat]);
  async function practice(context?:Context){
    if(life.current)return;
    const controller=new AbortController();
    life.current=controller; working(true); warn("");
    const query={...scope,study_group:groupOf({side:1,context}),stat,page:true,stat_outcome:"opportunities",chips:false};
    try {
      const first=await call<{count:number;rows:{id:string;stage:string}[]}>("explore",query,controller.signal);
      if(controller.signal.aborted)return;
      if(!first.rows.length||first.count!==(context??row).counts[1][1]){
        warn(ru?"Состав выборки изменился. Обновите сравнение.":"The sample has changed. Refresh the comparison.");
        return;
      }
      openReplay(first.rows[0].id,first.rows[0].stage,{query,index:0,count:first.count,practiceStat:stat});
    }catch(e){if(!controller.signal.aborted)warn(localError(e));}
    finally{if(!controller.signal.aborted){working(false);life.current=undefined;}}
  }
  const allowPractice=reason!=="conditional"&&row.counts[1][1]>0;
  const practiceLabel=ru?"Повторить решения из недавних турниров, не видя продолжения":"Revisit recent decisions with future actions hidden";
  const pp=ru?"п. п.":"pp";
  const title=ru?"Показатель":"Statistic";
  const dual=(pair:Pair<number>)=>pair.map(n=>fmt(n)).join(" → ");
  const item=(side:Which,context?:Context)=>{
    const sample=(context??row).counts[side];
    return <button type="button" className={context?"trend-cell":"trend-side"} key={side}
      aria-pressed={picked?.side===side&&picked?.context===context} disabled={!sample[1]}
      data-period={side} title={ru?"Раздачи со всеми возможностями":"Hands with all opportunities"}
      onClick={()=>pick({side,context})}>
      {!context&&<small>{period[side]} · {fmt(groups[side].ids.length)} {ru?"турн.":"tour."}</small>}
      <span><b>{ratio(sample)}</b> {sample[1]>0&&<small>{counts(sample)}</small>}</span>
    </button>;
  };
  return <section className="panel trend-panel" aria-label={title} data-trend={stat}>
    <header className="study-lead">
      <h2>{ru?"Как часто вы выбирали это действие?":"How often did you choose this action?"}</h2>
      <p>{ru?"Сравните недавние турниры с предыдущими. Нажмите на процент, чтобы открыть раздачи.":"Compare recent tournaments with the previous group. Select a percentage to see the hands."}
        {allowPractice&&(ru?" В практике вы решаете заново, пока результат скрыт.":" In practice, decide again with the result hidden.")}</p>
    </header>
    <div className="trend-line">
      <div className="trend-lead">
        <label htmlFor="trend-stat">{title}</label>
        <select id="trend-stat" className="btn" value={selected} title={ru?"Выбор сохраняется для этой базы и стадии":"Saved for this database and stage"}
          onChange={e=>focus(e.target.value)}>
          <option value="">{ru?"Авто":"Auto"} · {name(data.rows[0].stat)}</option>
          {data.rows.map(x=><option key={x.stat} value={x.stat}>{name(x.stat)}</option>)}
        </select>
      </div>
      <div className="trend-compare">{item(0)}<span aria-hidden="true">→</span>{item(1)}</div>
      <div className="trend-adjusted" data-matched={!!a}>
        {a?<><small>{ru?"В сопоставимых ситуациях":"With the same mix of situations"}</small>
          <strong>{frequency(a.rates[0])} → {frequency(a.rates[1])} · {delta(a.delta)} {pp}</strong></>:
          <span>{reason&&reasonLabel[reason]}</span>}
      </div>
      <div className="trend-controls">
        {allowPractice&&<button type="button" className="btn trend-practice" title={practiceLabel}
          disabled={busy} onClick={()=>void practice()}><ListRestart size={15}/>{ru?"Практика":"Practice"}</button>}
        <button type="button" className="btn" aria-expanded={expanded} onClick={()=>toggle(!expanded)}>
          {ru?"По ситуациям":"Contexts"}{expanded?<ChevronUp size={14}/>:<ChevronDown size={14}/>}
        </button>
      </div>
    </div>
    {a&&<p className="trend-guide">{ru?
      "Для сравнения берём одинаковые позиции, диапазоны стека, число игроков и бай-ин. Так видно, сохраняется ли разница при одинаковой доле каждой ситуации.":
      "We match position, stack band, player count and buy-in to see whether the difference remains with the same mix of situations."}</p>}
    {error&&<p role="alert">{error}</p>}
    {expanded&&<div className="trend-detail">
      <div className="trend-filter">
        <label>{ru?"Турниров в группе, до":"Tournaments per group, up to"} <select className="btn" value={size} onChange={e=>setSize(Number(e.target.value))}>
          {[25,100,500].map(n=><option key={n}>{n}</option>)}</select></label>
        {sides.map(i=><span key={i}>{period[i]} · {span(groups[i])}</span>)}
      </div>
      {mix&&frequency(mix.shares[0])!==frequency(mix.shares[1])&&<p className="trend-mix">
        <b>{description(mix.cell,ru)}</b>
        <span>{ru?"Доля всех возможностей":"Share of all opportunities"} <b>{mix.shares.map(v=>frequency(v)).join(" → ")}</b></span>
        <span>{ru?"Частота действия здесь":"Action rate here"} <b>{mix.counts.map(ratio).join(" → ")}</b></span>
      </p>}
      {row.contexts.length>0&&<div className="trend-table">
        <table className="compact-grid"><thead><tr>
          <th>{ru?"Позиция · стек · игроки · лимит":"Seat · stack · players · buy-in"}</th>
          <th>{period[0]}</th><th>{period[1]}</th><th>{ru?"Вес":"Weight"}</th>{allowPractice&&<th>{ru?"Практика":"Practice"}</th>}
        </tr></thead><tbody>
          {row.contexts.map(context=><tr key={JSON.stringify(context.cell)}>
            <td>{description(context.cell,ru)}</td>
            {sides.map(i=><td key={i}>{item(i,context)}</td>)}<td>{context.weight||"—"}</td>
            {allowPractice&&<td><button type="button" className="link" disabled={busy||!context.counts[1][1]}
              aria-label={practiceLabel+" · "+description(context.cell,ru)} onClick={()=>void practice(context)}>
              {context.counts[1][1]?(ru?"Повторить":"Review"):"—"}</button></td>}
          </tr>)}
        </tbody></table>
      </div>}
      <div className="trend-filter">
        <span>{ru?"Разница частот сама по себе не доказывает ошибку.":"A difference in frequency does not prove a mistake."}</span>
        {openReview&&<button className="link" onClick={openReview}>{ru?"Разбор Final по всем глобальным фильтрам":"Review Final with global filters"}</button>}
      </div>
      <details className="trend-method"><summary>{ru?"Как читать сравнение":"Reading this comparison"}</summary>
      {row.weight>0&&<p>{ru?"В общих ситуациях":"In shared contexts"} · {sides.map(i=>fmt(row.covered[i])+"/"+fmt(row.counts[i][1])).join(" → ")} {ru?"возможностей":"opportunities"}
        {" · "}{dual(row.matched_tournaments)} {ru?"турниров":"tournaments"} · {ru?"сумма весов":"total weight"} {fmt(row.weight)}.
        {a&&<> {ru?"Если убрать один турнир":"Omitting any one tournament"} {delta(a.sensitivity[0])} … {delta(a.sensitivity[1])} {pp}.
        {a.sensitivity[0]<0&&a.sensitivity[1]>0&&(ru?" Знак разницы меняется.":" The sign changes.")}</>}
      </p>}
        {mix&&<p>{ru?
          "Выделена одна из общих ситуаций с наибольшим изменением доли среди всех возможностей. Рядом показана частота самого действия в этой ситуации.":
          "The highlighted shared context has one of the largest changes in share of all opportunities. The adjacent rate measures the action within that context."}</p>}
        {allowPractice&&<p>{ru?
          "Практика открывает все недавние возможности выбранного действия. Сначала решите сами. Отличия от сыгранной линии отмечаются до закрытия реплеера. Их можно пересмотреть без оценки правильности.":
          "Practice opens all recent opportunities for this action. Choose first. Differences from your recorded decisions can be revisited until the replayer closes. They do not measure correctness."}</p>}
        <p>{ru?
          "Турнир попадает в одну группу по времени последней подходящей раздачи. Учитываются датированные руки текущей стадии и выборки. Если турниров мало, делим их пополам. Автовыбор отдаёт приоритет наибольшему общему весу среди доступных сравнений.":
          "Each tournament belongs to one group by its last matching hand. Only dated hands in the selected stage and filters count. Smaller archives are split in half. Auto prioritizes available comparisons with the largest shared weight."}</p>
        <p>{ru?
          "Сравниваем одинаковые позиции, диапазоны стартового эффективного стека, число игроков и бай-ин. Для прямого пуша берём глубину против пушера и учитываем, кто кого покрывает. Неизвестные условия входят только в общую частоту.":
          "Match position, starting effective stack band, player count and buy-in. Direct shoves use effective depth against the shover and who covers whom. Unknown contexts count only in raw rates."}</p>
        <p>{ru?
          `Вес строки равен меньшему числу возможностей при ≥${limits.cell} турнирах с каждой стороны. Для сравнения нужны суммарный вес ≥${limits.weight}, ≥${limits.tournaments} турниров и покрытие ≥${limits.coverage*100}% в каждой группе. Частоты в строках усредняются с общими весами. При исключении турнира веса фиксированы. Диапазон показывает влияние одного турнира. Доверительный интервал не рассчитывается. Карты, соперники и размеры ставок могут различаться.`:
          `Each row uses the smaller opportunity count with ≥${limits.cell} tournaments per side. The two weighted averages require total weight ≥${limits.weight}, ≥${limits.tournaments} tournaments and ≥${limits.coverage*100}% coverage per side. Weights stay fixed when omitting a tournament. This is a sensitivity range. No confidence interval is estimated. Cards, opponents and sizing may differ.`}</p>
      </details>
    </div>}
    {picked&&<OpportunityHands key={JSON.stringify([stat,picked.side,picked.context?.cell])}
      query={{...scope,study_group:groupOf(picked)}} stat={stat}
      context={period[picked.side]+(picked.context?" · "+description(picked.context.cell,ru):"")}
      counts={(picked.context??row).counts[picked.side]} openReplay={openReplay} close={()=>pick(undefined)}/>}
  </section>;
}
