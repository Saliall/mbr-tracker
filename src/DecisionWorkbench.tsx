import {t,localError} from "./i18n";
import {DecisionTable} from "./DecisionTable";
import {RuleFields,emptyRules,makeRules,readyRules} from "./RuleFields";
import {useEffect,useRef,useState} from "react";
import {call,desktop} from "./data";
import {RangeEditor} from "./RangeEditor";
import "./night.css";

type Decision = {equity_reason:string|null;opponent:string|null;behind:number;opponent_behind:number|null;bb:number;position:string;reason:string|null;index:number;action_index:number;street:string;call:number;pot:number;legal:string[];board:string[];hole:(string|null)[]|null;player_count:number};
type Candidate=Decision & {id:string;played:string;buyin:string};
type CandidatePage={rows:Candidate[];scanned:number;next:[string,string]|null};
type Context = {decisions:Decision[];tournament:string;database_id:number};
type Rule = {id:string; room:string; verified:string; mean:number; variance:number; payouts:number[]; outcomes:[string,string][];model:string};
type Model = {rule:Rule;field_size:number;players:{name:string;position:string;start:number;stack:number;paid:number;initial_icm:number;effective?:{start:number;behind:number}}[];notes:string[]};
type Equity = {method:string;iterations:number;seed:number|null;equity:number;stderr:number|null;win:number;ties:number;loss:number};
type Value = {end_chips:number;chip_ev:number;icm_usd:number;icm_change_usd:number;immediate_usd:number;bounty_shares:number;monetary_usd:number;future_heuristic_usd:number|null};
type MoneySampling = {method:string;stderr_usd:number|null;delta_ci95:[number,number]|null;distinguishable:boolean|null};
type Analysis = {model:string; rule:Rule; pot_odds:number; call_chips:number;contested_after_call:number;
  input:unknown;models:{range:string;equity:Equity;fold:Value;call:Value;delta:Value;sampling:MoneySampling}[]};
const dollars = (x:number)=>"$"+x.toFixed(4);

export function DecisionWorkbench({initial}: {initial?:{id:string;action?:number}}) {
  const [input,setInput]=useState(initial?.id??"");
  const [id,selectHand]=useState(input);
  const [ctx,setCtx]=useState<{id:string;data?:Context;error?:string}>();
  const [index,setIndex]=useState(0);
  const [complete,setComplete]=useState(false);
  const [mode,setMode]=useState("");
  const [custom,setCustom]=useState("");
  const [draftRules,setDraftRules]=useState(emptyRules);
  const [recent,setRecent]=useState<Candidate[]>([]);
  const [cursor,setCursor]=useState<CandidatePage["next"]>(null);
  const [scanned,setScanned]=useState(0);
  const [finding,setFinding]=useState(false);
  const [findError,setFindError]=useState("");
  const [target,setTarget]=useState(initial?.action);
  const userPicked=useRef(Boolean(initial?.id));
  async function findMore(next:CandidatePage["next"]=null,signal?:AbortSignal) {
    setFinding(true);setFindError("");
    try {
      const result=await call<CandidatePage>("night_candidates",{cursor:next},signal);
      if(signal?.aborted)return;
      setRecent(prev=>next?[...prev,...result.rows]:result.rows);
      setCursor(result.next);setScanned(prev=>next?prev+result.scanned:result.scanned);
      if(!userPicked.current && result.rows.length) {
        const first=result.rows[0];
        userPicked.current=true;setTarget(first.action_index);selectHand(first.id);setInput(first.id);
      }
    } catch (e) {if(!signal?.aborted)setFindError(localError(e));}
    finally {if(!signal?.aborted)setFinding(false);}
  }
  useEffect(()=>{
    if(!desktop || initial?.id)return;
    const abort=new AbortController();
    void findMore(null,abort.signal);
    return ()=>abort.abort();
  },[initial?.id]);
  const [range,setRange]=useState("");
  const [alternative,setAlternative]=useState("");
  const [odd,setOdd]=useState(false);
  const [future,setFuture]=useState(false);
  const [accepted,setAccepted]=useState(false);
  const [analysis,setAnalysis]=useState<{key:string;data?:Analysis;error?:string}>();
  const [seed,setSeed]=useState(2718);
  const [samples,setSamples]=useState(6000);
  const [calc,setCalc]=useState<{key:string;data?:Equity;error?:string}>();
  const activeJob=useRef<string|null>(null);
  const [job,setJob]=useState(false);
  const [model,setModel]=useState<{key:string;data?:Model;error?:string}>();
  const details=ctx?.id===id?ctx.data:undefined;
  const decision=details?.decisions.find(s=>s.index===index);
  const key=JSON.stringify([id,index,complete,mode,custom,draftRules,details?.database_id]);
  const result=model?.key===key?model:undefined;
  useEffect(()=>{
    if(!desktop||!id) return;
    let active=true;
    call<Context>("night_context",{hand:id}).then(data=>{
      if(!active)return;
      setCtx({id,data});
      const exact=data.decisions.find(x=>x.action_index===target);
      const ready=data.decisions.filter(x=>x.equity_reason===null);
      setIndex(exact?.equity_reason===null?exact.index:
        [...ready].reverse().find(x=>!x.reason)?.index??ready.at(-1)?.index??exact?.index??0);
    },error=>{if(active)setCtx({id,error:String(error)})});
    return()=>{active=false;};
  },[id,target]);
  const calcKey=JSON.stringify([id,index,range,seed,samples,details?.database_id]);
  const analysisKey=JSON.stringify([key,calcKey,alternative,odd,future,accepted]);
  const modeled=analysis?.key===analysisKey?analysis:undefined;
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
      const data=await call<Equity>("night_equity",{hand:id,index,ranges:[range],seed,samples,token,database_id:details?.database_id});
      if(activeJob.current===token)setCalc({key:calcKey,data});
    } catch(error) {
      if(activeJob.current===token)setCalc({key:calcKey,error:String(error)});
    } finally {
      if(activeJob.current===token){activeJob.current=null;setJob(false);}
    }
  }
  function getProfile() {
    return mode==="eu"?{official:"gg-eu-mbr-2026-12-19"}:mode==="custom"?(custom.trim()?JSON.parse(custom):makeRules(draftRules)):{};
  }
  const rulesReady=mode==="eu"||(mode==="custom"&&(!!custom.trim()||readyRules(draftRules)));
  async function runAnalysis() {
    if(activeJob.current)return;
    const token=Date.now().toString(36)+Math.random().toString(36);
    activeJob.current=token;setJob(true);setAnalysis(undefined);
    try {
      const data=await call<Analysis>("night_analyze",{hand:id,index,complete,profile:getProfile(),
        ranges:alternative.trim()?[range,alternative]:[range],seed,samples,token,database_id:details?.database_id,
        odd_clockwise:odd,future});
      if(activeJob.current===token)setAnalysis({key:analysisKey,data});
    } catch(error) {
      if(activeJob.current===token)setAnalysis({key:analysisKey,error:String(error)});
    } finally {
      if(activeJob.current===token){activeJob.current=null;setJob(false);}
    }
  }
  async function showModel() {
    try {
      const data=await call<Model>("night_model",{hand:id,index,complete,profile:getProfile(),database_id:details?.database_id});
      setModel({key,data});
    } catch(error) {setModel({key,error:String(error)});}
  }

  return <section className="panel night-workbench">
    <h2>{t("Final decision lab")}</h2>
    <p>{t("Archived hands only. Model inputs are not taken from later cards, action, or actual prizes.")}</p>
    {!desktop ? <p>{t("Available in the desktop app.")}</p> : <>
      <div className="ix-decision-sources"><div className="ix-find-archive">
      {!!recent.length&&<label>{t("Supported archive decisions")} <select aria-label={t("Recent Final hand")} value={id}
        onChange={e=>{const pick=recent.find(r=>r.id===e.currentTarget.value);userPicked.current=true;
          setTarget(pick?.action_index);selectHand(e.currentTarget.value);setInput(e.currentTarget.value);setComplete(false);}}>
        <option value="">{t("Select a hand")}</option>{recent.map(h=><option key={h.id} value={h.id}>{h.hole?.join(" ")} · {h.position} · {t(h.street)} · {t("Call")} {h.call} · ${h.buyin} · {h.played} · {h.id}</option>)}
      </select></label>}
      <div className="night-row">
        <button className="btn" disabled={finding} onClick={()=>void findMore(cursor)}>{t(cursor?"Find more decisions":"Find supported decisions")}</button>
        {finding?<span role="status">{t("Searching Final hands…")}</span>:<small>{scanned} {t("Final hands checked")}{!recent.length&&scanned>0&&" · "+t("No supported decisions in this batch")}</small>}
      </div>
      {findError&&<p role="alert">{findError}</p>}
      </div><form className="night-row ix-open-archive" onSubmit={e=>{e.preventDefault();userPicked.current=true;setTarget(undefined);selectHand(input.trim().toUpperCase());setComplete(false);}}>
        <label>{t("Archived Final hand")} <input aria-label={t("Archived Final hand")} placeholder="BR…" required value={input} onChange={e=>{userPicked.current=true;setInput(e.target.value);}}/></label>
        <button className="btn">{t("Load decision moments")}</button>
      </form></div>
      {ctx?.id===id && ctx.error && <p role="alert">{localError(ctx.error)}</p>}
      {details && !details.decisions.length && <p>{t("No recorded Hero decision in this hand.")}</p>}
      {decision && details && <div className="decision-layout">
        <section className="decision-pane"><h3>{t("Situation before the decision")}</h3>
        <div className="night-row"><label>{t("Decision")} <select aria-label={t("Hero decision")} value={index} onChange={e=>setIndex(Number(e.target.value))}>
          {details?.decisions.map(s=><option key={s.index} value={s.index}>#{s.index+1} {t(s.street)} · {s.action_index} {t("recorded actions")}</option>)}
        </select></label><span>{t("Pot")} {decision.pot} {t("chips · call")} {decision.call} · {decision.legal.map(t).join(", ")}</span></div>
        <DecisionTable hand={id} index={index} database_id={details.database_id}/>
        </section><section className="decision-pane range-pane">
        <div className="night-row">
          <button className="btn" disabled={job||!range.trim()||!!decision.equity_reason} onClick={runEquity}>{t("Compute range equity (heads-up)")}</button>
          {job&&<button className="btn" onClick={cancel}>{t("Cancel calculation")}</button>}
        </div>
        {decision.equity_reason?<p role="status">{t(decision.equity_reason)}</p>: !range.trim()?<p role="status">{t("Select an opponent range to calculate equity. No payout profile is needed.")}</p>:null}
        {decision.opponent&&<p>{t("Opponent")} {decision.opponent} · {t("Chips behind: opponent / Hero")} {decision.opponent_behind} / {decision.behind}</p>}
        {computed?.error&&<p role="alert">{localError(computed.error)}</p>}
        {computed?.data&&<p>{t(computed.data.method)} · {computed.data.iterations} {t("deals · equity")} {(100*computed.data.equity).toFixed(2)}%
          {computed.data.stderr!==null&&` · seed ${computed.data.seed} · sampling SE ${(100*computed.data.stderr).toFixed(2)} pp`}</p>}

        <RangeEditor value={range} onChange={setRange} hero={(decision.hole??[]).filter((x):x is string=>x!==null)} board={decision.board.filter(Boolean)}/>
        <details className="night-row"><summary>{t("Simulation settings")}</summary>
          <label>Seed <input type="number" min={0} max={4294967295} value={seed} onChange={e=>setSeed(+e.target.value)}/></label>
          <label>{t("Monte Carlo samples")} <input type="number" min={1000} max={50000} step={1000} value={samples} onChange={e=>setSamples(+e.target.value)}/></label>
        </details>
        </section><section className="decision-pane result-pane"><h3>{t("Analysis result")}</h3>
        <label className="night-row"><input type="checkbox" checked={complete} onChange={e=>setComplete(e.target.checked)}/> {t("I confirm the archive includes every remaining player")}</label>
        <label>{t("Rules profile")} <select aria-label={t("Rules profile")} value={mode} onChange={e=>setMode(e.target.value)}>
          <option value="">{t("Select explicitly")}</option><option value="eu">{t("GGPoker EU snapshot (not PokerOK)")}</option><option value="custom">{t("User-defined payouts and bounty distribution")}</option>
        </select></label>
        {mode==="custom" && <>
          <RuleFields value={draftRules} onChange={setDraftRules}/>
          <details><summary>{t("Import advanced rules")}</summary>
            <label className="night-field">{t("Custom rules JSON")}<textarea aria-label={t("Custom rules JSON")} value={custom} onChange={e=>setCustom(e.target.value)}/></label>
          </details>
        </>}
        <button className="btn" disabled={!complete||!rulesReady} onClick={showModel}>{t("Show ICM baseline")}</button>
        <section className="night-range">
          <h3>{t("Counterfactual fold / call")}</h3>
          {!rulesReady&&<p>{t("Choose payout and bounty rules for ICM; equity above is independent.")}</p>}
          {rulesReady&&!complete&&<p>{t("Confirm the complete remaining tournament roster.")}</p>}
          {rulesReady&&complete&&!accepted&&<p>{t("Confirm the stated bounty assumptions before the comparison.")}</p>}
          {decision.reason ? <p role="status">{t(decision.reason)}</p> : <>
            <label className="night-field">{t("Sensitivity range (optional, same notation)")}<input aria-label={t("Sensitivity range")} value={alternative} onChange={e=>setAlternative(e.target.value)}/></label>
            <label className="night-row"><input type="checkbox" checked={accepted} onChange={e=>setAccepted(e.target.checked)}/> {t("Assume one bounty per KO, split among winners of the last relevant pot; no per-share rounding or per-pot rake.")}</label>
            <label className="night-row"><input type="checkbox" checked={odd} onChange={e=>setOdd(e.target.checked)}/> {t("Assume odd chips start clockwise after the button if needed")}</label>
            <label className="night-row"><input type="checkbox" checked={future} onChange={e=>setFuture(e.target.checked)}/> {t("Show future-bounty chip-share heuristic separately (not included in total)")}</label>
            <button className="btn primary" disabled={!rulesReady||!complete||!accepted||!range||job} onClick={runAnalysis}>{t("Compare fold and call")}</button>
          </>}
          {modeled?.error&&<p role="alert">{localError(modeled.error)}</p>}
          {modeled?.data&&<div className="night-results">
            <p>{t("Pot odds")} {(modeled.data.pot_odds*100).toFixed(2)}% · {modeled.data.call_chips} {t("to call ·")} {modeled.data.contested_after_call} {t("contestable chips")}</p>
            {modeled.data.models.map((m,i)=><div key={i}>
              <h4>{t(i?"Sensitivity range":"Opponent range editor")} · {t(m.equity.method)} {t("· equity")} {(m.equity.equity*100).toFixed(2)}% · {m.equity.iterations} {t("deals")}
                {m.equity.stderr!==null&&` · seed ${m.equity.seed} · sampling SE ${(m.equity.stderr*100).toFixed(2)} pp`}</h4>
              <div className="table-scroll"><table className="compact-grid"><thead><tr>{["Action","Chip EV","ICM USD","ICM change USD","Immediate bounty USD","Expected KO shares","ICM + immediate (partial USD)","Future heuristic USD"].map(s=><th key={s}>{t(s)}</th>)}</tr></thead>
                <tbody>{([["Fold",m.fold],["Call",m.call],["Call − Fold",m.delta]] as const).map(([label,v])=><tr key={label}>
                  <th>{t(label)}</th><td>{v.chip_ev.toFixed(2)}</td><td>{dollars(v.icm_usd)}</td><td>{dollars(v.icm_change_usd)}</td>
                  <td>{dollars(v.immediate_usd)}</td><td>{v.bounty_shares.toFixed(4)}</td><td>{dollars(v.monetary_usd)}</td>
                  <td>{v.future_heuristic_usd===null?"—":dollars(v.future_heuristic_usd)}</td></tr>)}</tbody></table></div>
              {m.sampling?.delta_ci95&&<p>
                {t("Partial USD, call − fold:")} {m.sampling.method} {t("interval")} {m.sampling.delta_ci95.map(dollars).join(" – ")}.
                {m.sampling.stderr_usd!==null&&` Sampling SE ${dollars(m.sampling.stderr_usd)}.`}
                {!m.sampling.distinguishable&&" "+t("The advantage is not distinguishable from zero at this sample size.")}
              </p>}
            </div>)}
            <details><summary>{t("Reproducible model parameters")}</summary><pre>{JSON.stringify({
              model:modeled.data.model,input:modeled.data.input,rule:modeled.data.rule,ranges:modeled.data.models.map(x=>x.range)},null,2)}</pre></details>
            <p>{t("Values omit future bounty unless shown separately. Sampling uncertainty does not account for range assumptions, unverified rules, or model limitations. These comparisons do not establish an optimal action or a measured strategic loss.")}</p>
          </div>}
        </section>
        {result?.error && <p role="alert">{localError(result.error)}</p>}
        {result?.data && <div>
          <h3>{t("ICM before forced bets ·")} {result.data.field_size} {t("remaining")}</h3>
          <table className="compact-grid"><thead><tr>{["Player","Start","Behind","Committed","Effective behind","ICM USD"].map(s=><th key={s}>{t(s)}</th>)}</tr></thead>
          <tbody>{result.data.players.map(p=><tr key={p.name}><th>{p.name} · {p.position}</th><td>{p.start}</td><td>{p.stack}</td><td>{p.paid}</td><td>{p.effective?.behind??"—"}</td><td>{dollars(p.initial_icm)}</td></tr>)}</tbody></table>
          <p>{result.data.rule.room} · {result.data.rule.verified} {t("· Payouts")} {result.data.rule.payouts.map(dollars).join(", ")} {t("· E[bounty]")} {dollars(result.data.rule.mean)} {t("· variance")} {result.data.rule.variance.toFixed(4)} USD²</p>
          <details><summary>{t("Full payout distribution and assumptions")}</summary>
            {result.data.rule.outcomes.map(([usd,p],i)=><p key={i}>${usd} {t("· probability")} {p}</p>)}
            {result.data.notes.map(note=><p key={note}>{note}</p>)}
          </details>
        </div>}
        </section>
      </div>}
    </>}
  </section>;
}
