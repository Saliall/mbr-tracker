import {RangeEditor} from "./RangeEditor";
import {RuleFields,emptyRules,makeRules,readyRules} from "./RuleFields";
import {useEffect,useRef,useState} from "react";
import {call,desktop,onProgress,type Filters} from "./data";
import {handScope} from "./Graphs";
import "./night.css";
import {BulkReview} from "./BulkReview";

type Candidate={id:string;action_index:number;street:string;index:number;tournament:string;buyin:string;position:string;effective_bb:number;action:string;loss_usd:number|null;coverage:string;analysis:unknown};
type Review={items:Candidate[];scanned:number;rejected:number;next_offset:number|null;scored:number};
export function DecisionReview({filters,replay,analyze}:{filters:Filters;replay:(id:string,action:number,street:string)=>void;analyze?:(id:string,action:number)=>void}) {
  const [offset,setOffset]=useState(0);
  const [observed,setObserved]=useState("");
  const [range,setRange]=useState("");
  const [profile,setProfile]=useState("");
  const [room,setRoom]=useState("pokerok");
  const [rules,setRules]=useState(emptyRules);
  const [assumptions,assume]=useState(false);
  const [confirmed,confirm]=useState(false);
  const [result,setResult]=useState<{key:string;data?:Review;error?:string}>();
  const [busy,working]=useState(false);
  const [count,updateCount]=useState("");
  const job=useRef<string|null>(null);
  const cache=useRef(new Map<string,Review>());
  const key=JSON.stringify([filters,offset,observed,range,profile,confirmed]);
  const current=result?.key===key?result:undefined;
  function cancel() {
    if(job.current)void call("night_cancel",{token:job.current}).catch(()=>{});
  }
  useEffect(()=>{
    const stop=onProgress(event=>{
      const e=event as {night_review?:number;night_total?:number};
      if(job.current&&typeof e.night_review==="number")updateCount(`${e.night_review}/${e.night_total} archived hands`);
    });
    return()=>{stop();if(job.current)void call("night_cancel",{token:job.current}).catch(()=>{});job.current=null;};
  },[]);
  async function run() {
    if(job.current)return;
    const saved=cache.current.get(key);
    if(saved){setResult({key,data:saved});return;}
    const token=Date.now().toString(36)+Math.random().toString(36);
    job.current=token;working(true);updateCount("");setResult(undefined);
    try {
      const config=confirmed&&profile.trim()?JSON.parse(profile):null;
      const data=await call<Review>("night_review",{filters:handScope("final",filters),offset,observed_action:observed,
        range,profile:config,complete:confirmed,assumed:confirmed,seed:2718,samples:2000,token});
      if(job.current===token){
        if(cache.current.size>=4){const first=cache.current.keys().next().value;if(first)cache.current.delete(first);}
        cache.current.set(key,data);setResult({key,data});
      }
    } catch(error) {
      if(job.current===token)setResult({key,error:String(error)});
    } finally {if(job.current===token){job.current=null;working(false);}}
  }

  const config=room==="eu"?{official:"gg-eu-mbr-2026-12-19"}:room==="custom"&&readyRules(rules)?makeRules(rules):null;
  const scored=!!(config&&range&&assumptions);
  return <section className="panel night-workbench decision-review">
    <h2>Final Decision Review</h2>
    <p>Find archived Final decisions to study. Results are not proven mistakes.</p>
    {!desktop?<p>Desktop archive required.</p>:<>
      <section className="review-steps" aria-label="Archive review settings">
        <h3>1. Choose decisions</h3>
        <p>Uses the global date, buy-in, position and stack filters. Only decisions between folding and calling an all-in are supported.</p>
        <label>Observed action <select aria-label="Archive action filter" value={observed} onChange={e=>{setObserved(e.target.value);setOffset(0);}}>
          <option value="">All</option><option value="fold">Fold</option><option value="call">Call</option></select></label>
        <h3>2. Choose a rule profile and range</h3>
        <label>Review rule profile <select aria-label="Review rule profile" value={room} onChange={e=>{setRoom(e.target.value);assume(false);}}>
          <option value="pokerok">PokerOK · unscored candidates only</option>
          <option value="eu">GGPoker EU snapshot (not PokerOK)</option>
          <option value="custom">Custom documented payouts</option>
        </select></label>
        {room==="pokerok"&&<p>No verified PokerOK payout profile is bundled. You can still find decisions to review without a monetary score.</p>}
        {room==="custom"&&<RuleFields value={rules} onChange={r=>{setRules(r);assume(false);}}/>}
        {room!=="pokerok"&&<>
          <details><summary>Choose opponent range</summary><RangeEditor value={range} onChange={setRange} hero={[]} board={[]}/></details>
          <label><input type="checkbox" checked={assumptions} disabled={!config} onChange={e=>assume(e.target.checked)}/> I know these rules apply and the archives contain complete Final rosters.</label>
        </>}
        {room!=="pokerok"&&!scored&&<p>Until both a range and applicable rules are confirmed, the scan will list candidates without monetary scores.</p>}
        <h3>3. Start or resume</h3>
      </section>
      <BulkReview key={JSON.stringify([filters,observed,range,profile,confirmed,room,rules,assumptions])} replay={replay} analyze={analyze}
        settings={()=>({filters:handScope("final",filters),observed_action:observed,
        range:scored?range:null,profile:scored?config:null,complete:scored,assumed:scored,seed:2718,samples:2000})}/>
      <details className="analysis-extra"><summary>Advanced batch preview</summary>
      <div className="night-row"><label>Observed action <select value={observed} onChange={e=>{setObserved(e.target.value);setOffset(0);}}>
        <option value="">All</option><option value="fold">Fold</option><option value="call">Call</option></select></label>
        <span>Archive offset {offset}</span>
        <button className="btn" disabled={busy||!offset} onClick={()=>setOffset(Math.max(0,offset-100))}>Previous batch</button>
        <button className="btn" disabled={busy||current?.data?.next_offset==null} onClick={()=>setOffset(current?.data?.next_offset??offset)}>Next batch</button>
      </div>
      <label className="night-field">Optional experimental range shared across this batch
        <input aria-label="Review range" placeholder="Leave empty for unscored candidates" value={range} onChange={e=>setRange(e.target.value)}/>
      </label>
      <label className="night-field">Explicit rules profile JSON for scored batches
        <textarea value={profile} onChange={e=>setProfile(e.target.value)} placeholder={'{"official":"gg-eu-mbr-2026-12-19"} (not PokerOK)'}/>
      </label>
      <label className="night-row"><input type="checkbox" checked={confirmed} onChange={e=>confirm(e.target.checked)}/> Confirm complete Final rosters and that the stated model, last-pot split and no per-pot rake apply to this batch.</label>
      <div className="night-row"><button className="btn primary" disabled={busy} onClick={run}>Scan archive batch</button>
        {busy&&<><button className="btn" onClick={cancel}>Cancel review</button><span role="status">{count||"Reading archive…"}</span></>}
      </div>
      {current?.error&&<p role="alert">{current.error}</p>}
      {current?.data&&<>
        <p>{current.data.scanned} scanned · {current.data.items.length} candidates · {current.data.scored} scored · {current.data.rejected} archives without validated snapshots</p>
        <div className="table-scroll"><table className="compact-grid"><thead><tr>{["Hand","Tournament","Buy-in","Position","Eff. BB","Decision","Observed","Modeled gap (partial USD)","Coverage"].map(s=><th key={s}>{s}</th>)}</tr></thead>
          <tbody>{current.data.items.map(r=><tr key={r.id+":"+r.index}>
            <td><button className="history-link" onClick={()=>replay(r.id,r.action_index,r.street)}>Replay {r.id}</button></td>
            <td>{r.tournament}</td><td>{r.buyin}</td><td>{r.position||"—"}</td><td>{r.effective_bb.toFixed(2)}</td><td>{r.street} #{r.index+1}</td><td>{r.action}</td>
            <td>{r.loss_usd===null?"—":r.loss_usd.toFixed(4)}</td><td title={r.coverage}>{r.coverage}</td>
          </tr>)}</tbody></table></div>
        {!!current.data.scored&&<details><summary>Scored research records and model parameters</summary><pre>{JSON.stringify(current.data.items.filter(r=>r.analysis),null,2)}</pre></details>}
      </>}
      </details>
    </>}
  </section>;
}
