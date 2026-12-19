import {useEffect,useRef,useState} from "react";
import {call,desktop} from "./data";
import {Cards} from "./HandReplayer";
import {RangeEditor} from "./RangeEditor";
import "./night.css";

type Decision = {index:number;action_index:number;street:string;call:number;pot:number;legal:string[];board:string[];hole:(string|null)[]|null;player_count:number};
type Context = {decisions:Decision[];tournament:string};
type Rule = {id:string; room:string; verified:string; mean:number; variance:number; payouts:number[]; outcomes:[string,string][];model:string};
type Model = {rule:Rule;field_size:number;players:{name:string;position:string;start:number;stack:number;paid:number;initial_icm:number;effective?:{start:number;behind:number}}[];notes:string[]};
type Equity = {method:string;iterations:number;seed:number|null;equity:number;stderr:number|null;win:number;ties:number;loss:number};
const dollars = (x:number)=>"$"+x.toFixed(4);

export function DecisionWorkbench({initial}: {initial?:{id:string;action?:number}}) {
  const [input,setInput]=useState(initial?.id??"");
  const [id,selectHand]=useState(input);
  const [ctx,setCtx]=useState<{id:string;data?:Context;error?:string}>();
  const [index,setIndex]=useState(0);
  const [complete,setComplete]=useState(false);
  const [mode,setMode]=useState("");
  const [custom,setCustom]=useState("");
  const [range,setRange]=useState("");
  const [seed,setSeed]=useState(2718);
  const [samples,setSamples]=useState(6000);
  const [calc,setCalc]=useState<{key:string;data?:Equity;error?:string}>();
  const activeJob=useRef<string|null>(null);
  const [job,setJob]=useState(false);
  const [model,setModel]=useState<{key:string;data?:Model;error?:string}>();
  const details=ctx?.id===id?ctx.data:undefined;
  const decision=details?.decisions.find(s=>s.index===index);
  const key=JSON.stringify([id,index,complete,mode,custom]);
  const result=model?.key===key?model:undefined;
  useEffect(()=>{
    if(!desktop||!id) return;
    let active=true;
    call<Context>("night_context",{hand:id}).then(data=>{
      if(!active)return;
      setCtx({id,data});
      setIndex(data.decisions.find(x=>x.action_index===initial?.action)?.index??0);
    },error=>{if(active)setCtx({id,error:String(error)})});
    return()=>{active=false;};
  },[id,initial?.action]);
  const calcKey=JSON.stringify([id,index,range,seed,samples]);
  const computed=calc?.key===calcKey?calc:undefined;
  function cancel() {
    const token=activeJob.current;
    if(token) void call("night_cancel",{token}).catch(()=>{});
  }
  useEffect(()=>{
    return ()=>{
      const token=activeJob.current;
      if(token) void call("night_cancel",{token}).catch(()=>{});
      activeJob.current=null;
    };
  },[]);
  async function runEquity() {
    if(activeJob.current)return;
    const token=Date.now().toString(36)+Math.random().toString(36);
    activeJob.current=token;setJob(true);setCalc(undefined);
    try {
      const data=await call<Equity>("night_equity",{hand:id,index,ranges:[range],seed,samples,token});
      if(activeJob.current===token)setCalc({key:calcKey,data});
    } catch(error) {
      if(activeJob.current===token)setCalc({key:calcKey,error:String(error)});
    } finally {
      if(activeJob.current===token){activeJob.current=null;setJob(false);}
    }
  }
  function getProfile() {
    return mode==="eu"?{official:"gg-eu-mbr-2026-12-19"}:mode==="custom"?JSON.parse(custom):{};
  }
  async function showModel() {
    try {
      const data=await call<Model>("night_model",{hand:id,index,complete,profile:getProfile()});
      setModel({key,data});
    } catch(error) {setModel({key,error:String(error)});}
  }

  return <section className="panel night-workbench">
    <h2>Final decision lab</h2>
    <p>Archived hands only. Model inputs are not taken from later cards, action, or actual prizes.</p>
    {!desktop ? <p>Available in the desktop app.</p> : <>
      <form className="night-row" onSubmit={e=>{e.preventDefault();selectHand(input.trim().toUpperCase());setComplete(false);}}>
        <label>Archived Final hand <input aria-label="Archived Final hand" placeholder="BR…" required value={input} onChange={e=>setInput(e.target.value)}/></label>
        <button className="btn">Load decision moments</button>
      </form>
      {ctx?.id===id && ctx.error && <p role="alert">{ctx.error}</p>}
      {details && !details.decisions.length && <p>No recorded Hero decision in this hand.</p>}
      {decision && <>
        <div className="night-row"><label>Decision <select aria-label="Hero decision" value={index} onChange={e=>setIndex(Number(e.target.value))}>
          {details?.decisions.map(s=><option key={s.index} value={s.index}>#{s.index+1} {s.street} · {s.action_index} recorded actions</option>)}
        </select></label><span>Pot {decision.pot} chips · call {decision.call} · {decision.legal.join(", ")}</span></div>
        <div className="night-row"><strong>Known Hero</strong><Cards list={(decision.hole??[]).filter((x):x is string=>x!==null)}/><strong>Known board</strong><Cards list={decision.board.filter(Boolean)}/></div>
        <RangeEditor value={range} onChange={setRange} hero={(decision.hole??[]).filter((x):x is string=>x!==null)} board={decision.board.filter(Boolean)}/>
        <div className="night-row">
          <label>Seed <input type="number" min={0} max={4294967295} value={seed} onChange={e=>setSeed(+e.target.value)}/></label>
          <label>Monte Carlo samples <input type="number" min={1000} max={50000} step={1000} value={samples} onChange={e=>setSamples(+e.target.value)}/></label>
          <button className="btn" disabled={job||!range||decision.player_count!==2} onClick={runEquity}>Compute range equity (heads-up)</button>
          {job&&<button className="btn" onClick={cancel}>Cancel calculation</button>}
        </div>
        {computed?.error&&<p role="alert">{computed.error}</p>}
        {computed?.data&&<p>{computed.data.method} · {computed.data.iterations} deals · equity {(100*computed.data.equity).toFixed(2)}%
          {computed.data.stderr!==null&&` · seed ${computed.data.seed} · sampling SE ${(100*computed.data.stderr).toFixed(2)} pp`}</p>}
        <label className="night-row"><input type="checkbox" checked={complete} onChange={e=>setComplete(e.target.checked)}/> I confirm the archive includes every remaining player</label>
        <label>Rules profile <select aria-label="Rules profile" value={mode} onChange={e=>setMode(e.target.value)}>
          <option value="">Select explicitly</option><option value="eu">GGPoker EU snapshot (not PokerOK)</option><option value="custom">User-defined payouts and bounty distribution</option>
        </select></label>
        {mode==="custom" && <label className="night-field">Profile JSON: room, payouts in USD, outcomes as [USD, probability]
          <textarea aria-label="Custom rules JSON" value={custom} onChange={e=>setCustom(e.target.value)}
            placeholder={'{"room":"PokerOK","payouts":[],"outcomes":[]}'}/>
        </label>}
        <button className="btn" disabled={!complete||!mode} onClick={showModel}>Show ICM baseline</button>
        {result?.error && <p role="alert">{result.error}</p>}
        {result?.data && <div>
          <h3>ICM before forced bets · {result.data.field_size} remaining</h3>
          <table className="compact-grid"><thead><tr>{["Player","Start","Behind","Committed","Effective behind","ICM USD"].map(s=><th key={s}>{s}</th>)}</tr></thead>
          <tbody>{result.data.players.map(p=><tr key={p.name}><th>{p.name} · {p.position}</th><td>{p.start}</td><td>{p.stack}</td><td>{p.paid}</td><td>{p.effective?.behind??"—"}</td><td>{dollars(p.initial_icm)}</td></tr>)}</tbody></table>
          <p>{result.data.rule.room} · {result.data.rule.verified} · Payouts {result.data.rule.payouts.map(dollars).join(", ")} · E[bounty] {dollars(result.data.rule.mean)} · variance {result.data.rule.variance.toFixed(4)} USD²</p>
          <details><summary>Full payout distribution and assumptions</summary>
            {result.data.rule.outcomes.map(([usd,p],i)=><p key={i}>${usd} · probability {p}</p>)}
            {result.data.notes.map(note=><p key={note}>{note}</p>)}
          </details>
        </div>}
      </>}
    </>}
  </section>;
}
