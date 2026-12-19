import {PlayerProfile} from './PlayerProfile';
import {useEffect, useState} from 'react';
import {call, type Filters, type Report, type Point} from './data';
import {fmt} from './Analytics';

type Row = {counts:Record<string,[number,number]>; position:string; facts:Record<string,number>; n:number; chips:number|null; ev:number|null; rate:number|null; adjusted:number|null; unresolved:number};
export type Snapshot = {positions:Row[]; n:number; stats:Record<string,[number,number]>; summary:Report["summary"]; volume:number[]; trend:Point[] | null; graph:Point[]; lines:Record<string,number[]>};
type Page = {count:number; rows:{id:string; tournament:string; stage:string; played:string; position:string; seats:number; net:number; ev:number; ev_status:string; bb:number}[]};
const num = (x:number|null|undefined) => x == null ? '—' : fmt(x, Number.isInteger(x)?0:2);
export function useQuery<T>(request:object) {
  const key=JSON.stringify(request);
  const [result,set]=useState<{key:string; value?:T; error?:string}>();
  useEffect(()=>{
    let active=true;
    const timer=setTimeout(()=>call<T>('explore',JSON.parse(key)).then(value=>{
      if(active) set({key,value});
    },err=>{if(active) set({key,error:String(err)})}),100);
    return ()=>{active=false;clearTimeout(timer)};
  },[key]);
  return result?.key===key ? result : undefined;
}
function Raw({id}:{id:string}) {
  const result=useQuery<string>({raw:id});
  return <pre style={{whiteSpace:'pre-wrap'}}>{result?.error??result?.value??'Loading…'}</pre>;
}
function History({query}:{query:object}) {
  const [offset,move]=useState(0);
  const [raw,show]=useState('');
  const result=useQuery<Page>({...query,page:true,offset});
  const d=result?.value;
  if(!d) return <p>{result?.error??'Loading hands…'}</p>;
  return <><h2>Hands · {d.count}</h2>
    <button className="btn" disabled={!offset} onClick={()=>{show("");move(offset-100)}}>Previous</button> {d.count?offset+1:0}–{offset+d.rows.length} <button className="btn" disabled={offset+100>=d.count} onClick={()=>{show("");move(offset+100)}}>Next</button>
    {raw&&<><button className="btn" onClick={()=>show('')}>Close {raw}</button><Raw id={raw}/></>}
    <table style={{width:'100%',textAlign:'right',lineHeight:2}}><thead><tr>{['Hand','Tournament','Played','Stage','Seats','Position','Net','EV','BB','Coverage'].map(k=><th key={k}>{k}</th>)}</tr></thead>
    <tbody>{d.rows.map(r=><tr key={r.id}><td><button onClick={()=>show(r.id)}>{r.id}</button></td><td>{r.tournament}</td><td>{r.played}</td><td>{r.stage}</td><td>{r.seats}</td><td>{r.position}</td><td>{num(r.net)}</td><td>{num(r.ev)}</td><td>{num(r.bb)}</td><td>{r.ev_status}</td></tr>)}</tbody></table></>;
}
const base:Record<string,string>={n:'Hands',chips:'Net Chips',ev:'All-in EV Chips',rate:'BB/100',adjusted:'EV BB/100',unresolved:'Partial / unresolved'};
function value(r:Row,k:string){return k in base?r[k as Exclude<keyof Row,'facts'|'counts'|'position'>]:r.facts[k]}
function Lines({d}:{d:Snapshot}) {
  if(!d.n||!d.graph.length) return <p>Graph unavailable</p>;
  const curves:[string,number[]][]=[['Net',d.graph.map(p=>p[1])],['EV',d.graph.map(p=>p[2])],...Object.entries(d.lines)];
  const all=curves.flatMap(c=>c[1]), lo=Math.min(...all), hi=Math.max(...all);
  const y=(v:number)=>148-144*(v-lo)/(hi-lo||1);
  const color=(i:number)=>i===0?'currentColor':`hsl(${i*137%360},65%,60%)`;
  return <><svg viewBox="0 0 900 155" width="100%" height="155" preserveAspectRatio="none">
    <line x2="900" y1={y(0)} y2={y(0)} stroke="currentColor" opacity=".3"/>
    {curves.map(([k,vs],i)=><polyline key={k} fill="none" stroke={color(i)} strokeWidth={i<2?2:1.3} points={vs.map((v,j)=>`${900*d.graph[j][0]/d.n},${y(v)}`).join(' ')}/>)}</svg>
    <p>0–{d.n} hands · {curves.map(([k,v],i)=><span key={k} style={{color:color(i)}}>{k} {num(v[v.length-1])}　</span>)}</p></>;
}
const definitions:Record<string,string>={
  VPIP:'Called or raised / hands with a recorded preflop decision',
  PFR:'Raised / hands with a recorded preflop decision',
  'PFR legal':'Raised / hands with at least one legal raise',
  RFI:'Raised / first action in an unopened pot with a legal raise (Final: facing a call amount)',
  Limp:'Called / first action facing chips with no prior raise',
  Raise:'Raised / legal preflop raise opportunities',
  Push:'Raised all-in / legal preflop raise opportunities',
  '3bet':'Raised / legal raises facing one raise',
  '4bet':'Raised / legal raises facing two raises',
  Squeeze:'Raised / legal raises after one raise and calls',
  Iso:'Raised / legal raises after limps and no raise',
  'Fold vs open':'Folded / facing chips after one raise',
  'Call vs open':'Called / facing chips after one raise',
  'Fold vs 3bet':'Opener folded / opener facing a third bet',
  'Call vs 3bet':'Opener called / opener facing a third bet',
  'Call push':'Called / facing a wager by an all-in aggressor',
  'Flop cbet':'Bet / preflop aggressor acting on an unbet flop (Final: legal bet)',
  'Flop donk':'Bet / legal lead before the active preflop aggressor acts',
  'Fold vs flop cbet':'Folded / facing the flop continuation bet directly',
  'Check raise':'Raised / legal raise facing chips after checking, all postflop streets',
  WTSD:'Reached showdown / saw flop',
  'WTSD postflop':'Reached showdown / saw flop and had a postflop decision',
  WWSF:'Collected chips / saw flop',
  'W$SD':'Collected chips / reached showdown after seeing flop',
};
for(const street of ['Flop','Turn','River']) {
  definitions[street+' bet']='Bet / could legally bet on an unbet street';
  definitions[street+' raise']='Raised / facing chips with a legal raise';
  definitions[street+' fold facing wager']='Folded / facing chips on this street';
}
function group(k:string){
  if(k==='Check raise') return 'Postflop · all streets';
  if(k.startsWith('W')) return 'Showdown';
  return ['Flop','Turn','River'].find(s=>k.toLowerCase().includes(s.toLowerCase()))??'Preflop';
}
export type Drill={chosen?:string[];stat:string;hits:boolean};
function Facts({stats,select}:{stats:Snapshot['stats'];select:(v:Drill)=>void}) {
  const [open,set]=useState(false);
  useEffect(()=>{
    if(!open) return;
    const esc=(e:KeyboardEvent)=>{if(e.key==='Escape') set(false)};
    window.addEventListener('keydown',esc);
    return ()=>window.removeEventListener('keydown',esc);
  },[open]);
  function go(stat:string,hits:boolean){select({stat,hits});set(false)}
  return <><button className="btn" onClick={()=>set(true)}>Stats Explorer</button>
    {open&&<div className="overlay" onMouseDown={e=>{if(e.currentTarget===e.target)set(false)}}>
      <div className="panel modal" role="dialog" aria-label="Stats Explorer" style={{width:820,maxWidth:'94vw',maxHeight:'86vh',overflowY:'auto'}}>
        <div className="panelhead"><h2>Stat · % · events / opportunities · definition</h2><button className="btn ml-auto" onClick={()=>set(false)}>Close</button></div>
        <div style={{padding:12,fontSize:12,lineHeight:1.6}}>
        {['Preflop','Flop','Turn','River','Showdown','Postflop · all streets'].map(g=>{
          const rows=Object.entries(stats).filter(([k])=>group(k)===g);
          if(!rows.length) return null;
          return <div key={g}><strong>{g}</strong>{rows.map(([k,[h,o]])=><div key={k} style={{display:'grid',gridTemplateColumns:'150px 64px 55px 12px 55px 1fr',gap:3}}>
            <span>{k}</span><b>{num(100*h/o)}%</b><button title="Event hands" onClick={()=>go(k,true)}>{h}</button><span>/</span><button title="Opportunity hands" onClick={()=>go(k,false)}>{o}</button><span>{definitions[k]??'—'}</span>
          </div>)}</div>;
        })}
        {!Object.keys(stats).length&&'No recorded opportunities'}
        <p>Select either count for distinct hands. Multiple opportunities may occur in one hand.</p></div>
      </div></div>}
  </>;
}
export function ProfileWorkspace({stage,filters}:{stage:string;filters:Filters}) {
  const [drill, select] = useState<Drill>();
  const [seats, setSeats] = useState('');
  const [position, setPosition] = useState('');
  const query = {...filters,stage,seats,date_from:filters.date_from.replace(/-/g,'/'),date_to:filters.date_to.replace(/-/g,'/')};
  const chosen = position ? [position] : [];
  const response = useQuery<Snapshot>({...query,chosen});
  const data = response?.value;
  useEffect(()=>select(undefined),[filters,stage,seats,position]);
  useEffect(()=>{
    if(drill) document.getElementById('profile-hands')?.scrollIntoView({block:'nearest'});
  },[drill]);
  const history = {...query,chosen,...drill};
  return <section className="pp-profile">
    <div className="panel analysis-toolbar">
      <strong>Hero</strong>
      <label>Seats <select className="btn" aria-label="Profile seats" value={seats}
        onChange={event=>{setSeats(event.target.value);setPosition('')}}>
        <option value="">All</option>{Array.from({length:stage==='rush'?4:8},(_,i)=><option key={i}>{i+2}</option>)}
      </select></label>
      <label>Breakdown <select className="btn" aria-label="Profile position" value={position} onChange={event=>setPosition(event.target.value)}>
        <option value="">All positions</option>
        {[...new Set([...(data?.positions.map(row=>row.position)??[]),...(position?[position]:[])])].filter(Boolean).map(pos=><option key={pos}>{pos}</option>)}
      </select></label>
      {data && <Facts stats={data.stats} select={select}/>}
    </div>
    {!data ? <p className="empty panel" role="status">{response?.error??'Loading player profile…'}</p> : <>
      <PlayerProfile data={data} stage={stage} chosen={chosen} definitions={definitions} select={select}/>
      {drill && <section id="profile-hands" className="panel tracker-hands">
        <div className="analysis-toolbar">
          <button className="btn" onClick={()=>select({...drill,hits:!drill.hits})}>{drill.stat} · {drill.chosen?.join()||'Total'} · {drill.hits?'Events':'Opportunities'} ⇄</button>
          <button className="btn" onClick={()=>select(undefined)}>Close drill</button>
        </div>
        <History key={JSON.stringify(history)} query={history}/>
      </section>}
    </>}
  </section>;
}

export function Explorer({stage,filters}:{stage:string;filters:Filters}) {
  const [drill,select]=useState<Drill>();
  const [chosen,pick]=useState<string[]>([]), [chips,unit]=useState(false), [seats,limit]=useState('');
  const [cols,setCols]=useState([...Object.keys(base),'VPIP','PFR','3bet']);
  const [sort,order]=useState('n'), [direction,flip]=useState(-1);
  const query={...filters,stage,seats,chosen,date_from:filters.date_from.replace(/-/g,'/'),date_to:filters.date_to.replace(/-/g,'/')};
  const response=useQuery<Snapshot>({...query,chips});
  const d=response?.value;
  const options=Array.from(new Set([...Object.keys(base),...(d?.positions??[]).flatMap(r=>Object.keys(r.facts))]));
  const toggle=(list:string[],s:string)=>list.includes(s)?list.filter(x=>x!==s):[...list,s];
  useEffect(()=>select(undefined),[filters]);
  const history={...query,...drill};
  const [showFlow,toggleFlow]=useState(false);
  return <>
    <section className="panel position-view">
      <div className="analysis-toolbar">
        <label>Seats <select className="btn" aria-label="Position table seats" value={seats}
          onChange={e=>{limit(e.target.value);pick([]);select(undefined)}}>
          <option value="">All</option>{Array.from({length:stage==='rush'?4:8},(_,i)=><option key={i}>{i+2}</option>)}
        </select></label>
        <button className="btn" disabled={!chosen.length} onClick={()=>{pick([]);select(undefined)}}>All positions</button>
        {d && <><Facts stats={d.stats} select={select}/>
          <details className="analysis-columns"><summary>Columns</summary><div className="panel">
            {options.map(k=><label key={k}><input type="checkbox" checked={cols.includes(k)}
              onChange={()=>setCols(toggle(cols,k))}/> {base[k]??k}</label>)}
          </div></details></>}
        <span className="muted">{chosen.length ? chosen.join(', ') : 'All positions'} · {num(d?.n)} hands</span>
      </div>
      {!d ? <p className="empty" role="status">{response?.error??'Loading positions…'}</p> : <>
        <div className="table-scroll">
          <table className="position-grid compact-grid">
            <thead><tr><th scope="col">Position</th>{cols.map(k=><th key={k} scope="col"
              aria-sort={sort!==k?'none':direction>0?'ascending':'descending'}>
              <button onClick={()=>{order(k);flip(sort===k?-direction:-1)}}>{base[k]??k+' %'} {sort===k?(direction>0?'↑':'↓'):''}</button>
            </th>)}</tr></thead>
            <tbody>{[...d.positions].sort((a,b)=>{const x=value(a,sort),y=value(b,sort);return x==null?Number(y!=null):y==null?-1:direction*(x-y)}).map(r=>
              <tr key={r.position}>
                <th scope="row"><label><input type="checkbox" checked={chosen.includes(r.position)}
                  onChange={()=>{pick(toggle(chosen,r.position));select(undefined)}}/> {r.position || '—'}</label></th>
                {cols.map(k=><ResultCell key={k} field={k} value={value(r,k)} />)}
              </tr>)}
              {!d.positions.length && <tr><td colSpan={cols.length+1}>No hands match the current filters.</td></tr>}
            </tbody>
            <tfoot><tr><th scope="row">{chosen.length?'Selected total':'Total'}</th>{cols.map(k=>
              <ResultCell key={k} field={k} value={total(d,k)} />)}</tr></tfoot>
          </table>
        </div>
        <p className="analysis-note">Known-card all-in EV. Missing values are shown as —. Totals reflect selected positions, or all positions if none are selected.</p>
        <details className="analysis-extra">
          <summary>Position lines · {chips?'Chips':'BB'}</summary>
          <div className="analysis-toolbar"><button className="btn" onClick={()=>unit(!chips)}>{chips?'Show BB':'Show chips'}</button></div>
          <Lines d={d}/>
        </details>
      </>}
    </section>
    {stage==='final'&&<section className="panel">
      <button className="btn" onClick={()=>toggleFlow(!showFlow)}>Rush → Final {showFlow?'−':'+'}</button>
      {showFlow&&<Flow query={{transitions:true,date_from:query.date_from,date_to:query.date_to,buyin:query.buyin}}/>}
    </section>}
    {d && <section className="panel tracker-hands">
      {drill&&<button className="btn" onClick={()=>select(undefined)}>Hand list only: {drill.stat} · {drill.hits?'events':'opportunities'} ×</button>}
      <History key={JSON.stringify(history)} query={history}/>
    </section>}
  </>;
}

const performanceFields = new Set(['chips','ev','rate','adjusted']);
function ResultCell({field,value}: {field:string;value:number|null|undefined}) {
  const performance = performanceFields.has(field);
  const tone = performance && value != null ? value>0?'positive':value<0?'negative':'' : '';
  return <td className={tone}>{performance && value != null ? fmt(value, Number.isInteger(value)?0:2, true) : num(value)}</td>;
}
function total(d:Snapshot,key:string) {
  if(key==='n') return d.n;
  if(performanceFields.has(key) || key==='unresolved') {
    // When the graph is unavailable, the endpoint doesn't supply a reliable aggregate.
    if(!d.graph.length) return null;
    const s = d.summary;
    return {chips:s.chips,ev:s.ev,rate:s.bb100,adjusted:s.evbb100,unresolved:s.unresolved}[key];
  }
  const pair=d.stats[key];
  return pair?.[1] ? 100*pair[0]/pair[1] : null;
}

type Tournament={history:string;observedStack?:number;id:string;day:string;buyin:string;status:string;outcome:string|null;reason:string;first?:string;chips?:number;bb?:number;rank?:number;share?:number;rush:number;bucket?:number};
type Metrics=Record<string,number|null>;
type TransitionData={metrics:Metrics;days:Record<string,Metrics>;items:Tournament[];bins:number[]};
const metricNames:Record<string,string>={observed:'Tournaments',known:'Known results',coverage:'Result coverage %',finals:'Final',rate:'Final / known %',probable:'Probable starts',stackCoverage:'Starts / Final %',terminal:'Continuous to bust',incomplete:'Unverified prefix',rushN:'Rush sample',rush:'Mean Rush hands',chips:'Mean chips',median_chips:'Median chips',bb:'Mean BB',median_bb:'Median BB',share:'Mean share %',rank:'Mean rank'};
function Flow({query}:{query:object}) {
  const result=useQuery<TransitionData>(query);
  const [day,setDay]=useState(''),[bucket,setBucket]=useState(-1),[offset,page]=useState(0),[id,select]=useState('');
  const [status,filter]=useState('');
  const d=result?.value;
  if(!d) return <p>{result?.error??'Loading tournaments…'}</p>;
  function reset(){page(0);select('')}
  const items=d.items.filter(i=>(!day||i.day===day)&&(bucket<0||i.bucket===bucket)&&(!status||i.status===status||i.outcome===status));
  const summary=(m:Metrics)=>Object.keys(metricNames).map(k=><td key={k} style={{paddingRight:14}}>{num(m[k])}</td>);
  return <div style={{lineHeight:2}}>
    <h2>Rush → Final · period and buy-in only</h2>
    <p>Observed Final or Rush bust confirms an outcome, not a complete history. First Final hand cannot be independently verified. Stack metrics use probable starts only. First seen stack is before forced bets. Only nine occupied seats with positive stacks with a continuous Rush prefix qualify. A continuous record to bust does not prove a complete history. List filters do not change totals.</p>
    <div style={{maxHeight:230,overflow:'auto'}}><table style={{whiteSpace:'nowrap',textAlign:'right'}}>
      <thead><tr><th>First seen</th>{Object.entries(metricNames).map(([k,label])=><th key={k} style={{paddingRight:14}}>{label}</th>)}</tr></thead>
      <tbody><tr><th><button onClick={()=>{reset();setDay('')}}>All days</button></th>{summary(d.metrics)}</tr>
      {Object.entries(d.days).map(([k,m])=><tr key={k}><td><button onClick={()=>{reset();setDay(k)}}>{k}</button></td>{summary(m)}</tr>)}</tbody>
    </table></div>
    <p>Probable starts · BB · full period</p>
    {['<5','5–10','10–15','15–20','20–30','30+'].map((label,i)=><button className="btn" key={i} onClick={()=>{reset();setBucket(i)}}>{i===bucket?'✓ ':''}{label}: {d.bins[i]}</button>)}
    <button className="btn" onClick={()=>{reset();setDay('');setBucket(-1);filter('')}}>Reset list</button>
    <select className="btn" value={status} onChange={e=>{reset();filter(e.target.value)}}>{['','Final','Bust','Probable start','Confirmed bust','Incomplete'].map(s=><option key={s} value={s}>{s||'All results'}</option>)}</select>
    <h2>{day||'All days'} · {items.length} tournaments</h2>
    <button className="btn" disabled={!offset} onClick={()=>{select("");page(offset-50)}}>Previous</button> {items.length?offset+1:0}–{Math.min(items.length,offset+50)} <button className="btn" disabled={offset+50>=items.length} onClick={()=>{select("");page(offset+50)}}>Next</button>
    <div style={{maxHeight:265,overflow:'auto'}}><table style={{width:'100%',textAlign:'right',whiteSpace:'nowrap'}}>
      <thead><tr>{['Tournament','Day','Buy-in','Result','Prefix','History','Rush seen','First seen stack','First candidate','Chips','BB','Share %','Rank'].map(k=><th key={k}>{k}</th>)}</tr></thead>
      <tbody>{items.slice(offset,offset+50).map(i=><tr key={i.id}><td><button onClick={()=>select(i.id)}>{i.id}</button></td><td>{i.day}</td><td>{i.buyin}</td><td>{i.outcome??'—'}</td><td title={i.reason}>{i.status}</td><td>{i.history}</td><td>{i.rush}</td><td>{num(i.observedStack)}</td><td>{i.first??'—'}</td><td>{num(i.chips)}</td><td>{num(i.bb)}</td><td>{num(i.share)}</td><td>{num(i.rank)}</td></tr>)}</tbody>
    </table></div>
    {id&&<><button className="btn" onClick={()=>select('')}>Tournament {id} ×</button><div style={{maxHeight:"48vh",overflow:"auto"}}><History key={id} query={{tournament:id}}/></div></>}
  </div>;
}
