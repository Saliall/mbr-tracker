import {orderedSelection,reviewRows,type ReplaySelection} from "./replaySelection";
import {HandScroll} from "./HandScroll";
import {t,localError} from "./i18n";
import {RangeEditor} from "./RangeEditor";
import {RuleFields,emptyRules,makeRules,readyRules} from "./RuleFields";
import {useEffect,useRef,useState} from "react";
import {call,desktop,onProgress,type Filters} from "./data";
import {handScope} from "./Graphs";
import "./night.css";
import {BulkReview} from "./BulkReview";

type Candidate={id:string;action_index:number;street:string;index:number;tournament:string;buyin:string;position:string;effective_bb:number;action:string;loss_usd:number|null;coverage:string;analysis:unknown};
type Review={items:Candidate[];scanned:number;rejected:number;next_offset:number|null;scored:number};
export function DecisionReview({filters,replay,analyze}:{filters:Filters;replay:(id:string,action:number,street:string,selection?:ReplaySelection)=>void;analyze?:(id:string,action:number)=>void}) {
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
    <h2>{t("Final Decision Review")}</h2>
    <p>{t("Find archived Final decisions to study. Results are not proven mistakes.")}</p>
    {!desktop?<p>{t("Desktop archive required.")}</p>:<>
      <section className="review-steps" aria-label={t("Archive review settings")}>
        <div className="ix-review-step"><h3>{t("1. Choose decisions")}</h3>
        <p>{t("Global dates, buy-in, position and hand conditions apply. Here the BB depth is the smaller starting stack of Hero and the one remaining opponent, not the table-wide depth. Only fold/call decisions facing an all-in are supported.")}</p>
        <label>{t("Observed action")} <select aria-label={t("Archive action filter")} value={observed} onChange={e=>{setObserved(e.target.value);setOffset(0);}}>
          <option value="">{t("All")}</option><option value="fold">{t("Fold")}</option><option value="call">{t("Call")}</option></select></label>
        </div><div className="ix-review-step"><h3>{t("2. Choose a rule profile and range")}</h3>
        <label>{t("Review rule profile")} <select aria-label={t("Review rule profile")} value={room} onChange={e=>{setRoom(e.target.value);assume(false);}}>
          <option value="pokerok">{t("PokerOK · unscored candidates only")}</option>
          <option value="eu">{t("GGPoker EU snapshot (not PokerOK)")}</option>
          <option value="custom">{t("Custom documented payouts")}</option>
        </select></label>
        {room==="pokerok"&&<p>{t("No verified PokerOK payout profile is bundled. You can still find decisions to review without a monetary score.")}</p>}
        {room==="custom"&&<RuleFields value={rules} onChange={r=>{setRules(r);assume(false);}}/>}
        {room!=="pokerok"&&<>
          <details><summary>{t("Choose opponent range")}</summary><RangeEditor value={range} onChange={setRange} hero={[]} board={[]}/></details>
          <label><input type="checkbox" checked={assumptions} disabled={!config} onChange={e=>assume(e.target.checked)}/> {t("I know these rules apply and the archives contain complete Final rosters.")}</label>
        </>}
        {room!=="pokerok"&&!scored&&<p>{t("Until both a range and applicable rules are confirmed, the scan will list candidates without monetary scores.")}</p>}
        </div>
      </section>
      <h3 className="ix-batch-title">{t("3. Start or resume")}</h3>
      <BulkReview key={JSON.stringify([filters,observed,range,profile,confirmed,room,rules,assumptions])} replay={replay} analyze={analyze}
        settings={()=>({filters:handScope("final",filters),observed_action:observed,
        range:scored?range:null,profile:scored?config:null,complete:scored,assumed:scored,seed:2718,samples:2000})}/>
      <details className="analysis-extra"><summary>{t("Advanced batch preview")}</summary>
      <div className="night-row"><label>{t("Observed action")} <select value={observed} onChange={e=>{setObserved(e.target.value);setOffset(0);}}>
        <option value="">{t("All")}</option><option value="fold">{t("Fold")}</option><option value="call">{t("Call")}</option></select></label>
        <span>{t("Archive offset")} {offset}</span>
        <button className="btn" disabled={busy||!offset} onClick={()=>setOffset(Math.max(0,offset-100))}>{t("Previous batch")}</button>
        <button className="btn" disabled={busy||current?.data?.next_offset==null} onClick={()=>setOffset(current?.data?.next_offset??offset)}>{t("Next batch")}</button>
      </div>
      <label className="night-field">{t("Optional experimental range shared across this batch")}
        <input aria-label={t("Review range")} placeholder={t("Leave empty for unscored candidates")} value={range} onChange={e=>setRange(e.target.value)}/>
      </label>
      <label className="night-field">{t("Explicit rules profile JSON for scored batches")}
        <textarea value={profile} onChange={e=>setProfile(e.target.value)} placeholder={'{"official":"gg-eu-mbr-2026-12-19"} (not PokerOK)'}/>
      </label>
      <label className="night-row"><input type="checkbox" checked={confirmed} onChange={e=>confirm(e.target.checked)}/> {t("Confirm complete Final rosters and that the stated model, last-pot split and no per-pot rake apply to this batch.")}</label>
      <div className="night-row"><button className="btn primary" disabled={busy} onClick={run}>{t("Scan archive batch")}</button>
        {busy&&<><button className="btn" onClick={cancel}>{t("Cancel review")}</button><span role="status">{count||"Reading archive…"}</span></>}
      </div>
      {current?.error&&<p role="alert">{localError(current.error)}</p>}
      {current?.data&&<>
        <p>{current.data.scanned} {t("scanned ·")} {current.data.items.length} {t("candidates ·")} {current.data.scored} {t("scored ·")} {current.data.rejected} {t("archives without validated snapshots")}</p>
        <HandScroll><table className="compact-grid"><thead><tr>{["Hand","Tournament","Buy-in","Position","Eff. BB","Decision","Observed","Modeled gap (partial USD)","Coverage"].map(s=><th key={s} className={s==="Hand"?"replay-start":undefined}>{t(s)}</th>)}</tr></thead>
          <tbody>{current.data.items.map((r,i)=><tr key={r.id+":"+r.index} onDoubleClick={()=>replay(r.id,r.action_index,r.street,orderedSelection(reviewRows(current.data!.items),i))}>
            <td className="replay-start"><button className="history-link replay-shortcut" onDoubleClick={e=>e.stopPropagation()} onClick={()=>replay(r.id,r.action_index,r.street,orderedSelection(reviewRows(current.data!.items),i))}>{t("Replay")} {r.id}</button></td>
            <td>{r.tournament}</td><td>{r.buyin}</td><td>{r.position||"—"}</td><td>{r.effective_bb.toFixed(2)}</td><td>{t(r.street)} #{r.index+1}</td><td>{t(r.action)}</td>
            <td>{r.loss_usd===null?"—":r.loss_usd.toFixed(4)}</td><td title={r.coverage}>{r.coverage}</td>
          </tr>)}</tbody></table></HandScroll>
        {!!current.data.scored&&<details><summary>{t("Scored research records and model parameters")}</summary><pre>{JSON.stringify(current.data.items.filter(r=>r.analysis),null,2)}</pre></details>}
      </>}
      </details>
    </>}
  </section>;
}
