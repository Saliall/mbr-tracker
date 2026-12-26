import type {ReplaySelection} from "./replaySelection";
import {HandScroll} from "./HandScroll";
import {t,formatMessage,localError,getLanguage} from "./i18n";
import {Cards} from "./HandReplayer";
import {useEffect,useRef,useState} from "react";
import {call,onProgress} from "./data";

type Job={job:string;revision:string;scanned:number;candidates:number;scored:number;unsupported:number;rejected:number;done:boolean};
type Result=Job&{receipt:string;total?:number};
type Saved=Job&{config:Record<string,unknown>};
type Row={id:string;action_index:number;index:number;street:string;action:string;loss_usd:number|null;classification:string;coverage:string;hero?:(string|null)[];position?:string;effective_bb?:number;alternatives?:string[]};
type Page=Job&{items:Row[];offset:number;next_offset:number|null};
type Props={settings:()=>object; replay:(id:string,action:number,street:string,selection?:ReplaySelection)=>void;analyze?:(id:string,action:number)=>void};

export function BulkReview({settings,replay,analyze}:Props) {
  const [last,setLast]=useState<Result>();
  const [page,setPage]=useState<Page>();
  const [saved,setSaved]=useState<Saved[]>([]);
  const [selected,select]=useState("");
  const [busy,working]=useState(false);
  const [message,setMessage]=useState("");
  const [progress,setProgress]=useState<{done:number;total:number}>();
  const token=useRef<string|null>(null);
  const alive=useRef(true);
  useEffect(()=>{
    alive.current=true;
    const stop=onProgress(event=>{
      const e=event as {bulk_scanned?:number;bulk_total?:number;bulk_candidates?:number;bulk_scored?:number};
      if(token.current&&typeof e.bulk_scanned==="number") {
        setProgress({done:e.bulk_scanned,total:e.bulk_total??0});
        setMessage(formatMessage("Scanned: {scanned} · Candidates: {candidates} · Scored: {scored}",{scanned:e.bulk_scanned,candidates:e.bulk_candidates??0,scored:e.bulk_scored??0}));
      }
    });
    return()=>{
      alive.current=false;
      stop();
      if(token.current)void call("night_cancel",{token:token.current}).catch(()=>{});
      token.current=null;
    };
  },[]);
  async function loadPage(run:Result,offset:number) {
    const next=await call<Page>("night_bulk_page",{job:run.job,receipt:run.receipt,offset});
    if(alive.current)setPage(next);
  }
  async function start(config?:object) {
    if(token.current||busy)return;
    const key="bulk-"+Date.now().toString(36)+Math.random().toString(36);
    token.current=key;working(true);setLast(undefined);setPage(undefined);setProgress(undefined);setMessage(t("Checking the active archive revision…"));
    try {
      const result=await call<Result>("night_bulk",{...(config??settings()),token:key});
      if(token.current!==key)return;
      setLast(result);await loadPage(result,0);
      if(alive.current)setMessage(t("Finished and saved for this archive revision."));
    } catch (e) {
      if(alive.current)setMessage(String(e).includes("Cancelled")?t("Paused. Completed batches are saved; start or resume to continue."):localError(e));
    } finally {
      if(token.current===key){token.current=null;working(false);}
    }
  }
  async function list() {
    working(true);setMessage("");
    try {
      const records=await call<Saved[]>("night_bulk_list");
      if(alive.current){setSaved(records);select(records[0]?.job??"");if(!records.length)setMessage(t("No saved reviews for this archive."));}
    } catch(e) {if(alive.current)setMessage(localError(e));}
    finally {if(alive.current)working(false);}
  }
  async function move(offset:number) {
    if(!last||busy)return;
    working(true);
    try {await loadPage(last,offset);}
    catch(e){if(alive.current){setPage(undefined);setMessage(localError(e));}}
    finally{if(alive.current)working(false);}
  }
  return <section className="panel" aria-label={t("Resumable archive review")}>
    <h3>{t("Resumable archive review")}</h3>
    <p>{t("Full archival scan. Completed batches are saved locally. Scores are partial modeled differences, not proven mistakes. Without verified user assumptions, candidates are not given a score.")}</p>
    <div className="night-row">
      <button className="btn primary" disabled={busy} onClick={()=>void start()}>{t("Scan full archive")}</button>
      {token.current&&<button className="btn" onClick={()=>void call("night_cancel",{token:token.current}).catch(()=>{})}>{t("Pause archive review")}</button>}
      <button className="btn" disabled={busy} onClick={()=>void list()}>{t("Find saved reviews")}</button>
      {!!saved.length&&<>
        <select aria-label={t("Saved review")} value={selected} disabled={busy} onChange={e=>select(e.target.value)}>
          {saved.map(r=><option key={r.job} value={r.job}>{t(r.done?"Finished":"Paused")} · {r.scanned} {t("scanned ·")} {r.scored} {t("scored ·")} {r.job.slice(0,8)}</option>)}
        </select>
        <button className="btn" disabled={busy||!selected} onClick={()=>void start(saved.find(r=>r.job===selected)?.config)}>{t("Resume saved settings")}</button>
      </>}
    </div>
    {(message||saved.length>0)&&<small className="muted">{getLanguage()==="ru"
      ?"Старые задания без проверяемых фильтров скрыты. Запустите их заново с нужными условиями."
      :"Older jobs with unverifiable filters are hidden. Run them again with the intended filters."}</small>}
    {!!message&&<p role="status">{message}</p>}
    {progress&&progress.total>0&&<label>{t("Archive scan progress")} <progress value={progress.done} max={progress.total}/>
      <span>{progress.done} / {progress.total}</span></label>}
    {page&&<>
      <p>{t("Hands:")} {page.scanned} {t("scanned ·")} {t("Decisions:")} {page.candidates} {t("candidates ·")} {page.scored} {t("scored ·")} {page.unsupported} {t("unsupported decision moments ·")} {page.rejected} {t("unreadable archives")}</p>
      <p>{t("Global sort: modeled gap descending; unscored candidates last.")}</p>
      <HandScroll><table className="compact-grid"><thead><tr>
        <th className="replay-start">{t("Hand")}</th><th>{t("Hero cards")}</th><th>{t("Position")}</th><th>{t("Effective BB")}</th><th>{t("Decision")}</th><th>{t("Observed")}</th><th>{t("Alternative")}</th><th>{t("Partial USD")}</th><th>{t("Classification")}</th>{analyze&&<th>{t("Analysis")}</th>}
      </tr></thead><tbody>
        {page.items.map((r,i)=><tr key={r.id+":"+r.index} onDoubleClick={()=>replay(r.id,r.action_index,r.street,last?{kind:"review",job:last.job,receipt:last.receipt,index:page.offset+i,count:page.candidates}:undefined)}>
          <td className="replay-start"><button className="history-link replay-shortcut" onDoubleClick={e=>e.stopPropagation()} onClick={()=>replay(r.id,r.action_index,r.street,last?{kind:"review",job:last.job,receipt:last.receipt,index:page.offset+i,count:page.candidates}:undefined)}>{t("Open")} {r.id} {t("in replay")}</button></td>
          <td><Cards list={(r.hero??[]).filter((x):x is string=>x!==null)}/></td><td>{r.position??"—"}</td><td>{r.effective_bb?.toFixed(1)??"—"}</td>
          <td>{t(r.street)} #{r.index+1}</td><td>{t(r.action)}</td><td>{r.alternatives?.filter(x=>x!==r.action).map(t).join(", ")??"—"}</td>
          <td>{r.loss_usd===null?"—":r.loss_usd.toFixed(4)}</td><td title={t(r.coverage)}>{t(r.classification)}</td>{analyze&&<td><button className="history-link" onClick={()=>analyze(r.id,r.action_index)}>{t("Analyze decision")}</button></td>}
        </tr>)}
      </tbody></table></HandScroll>
      <button className="btn" disabled={busy||page.offset===0} onClick={()=>void move(page.offset-50)}>{t("Previous result page")}</button>{" "}
      <button className="btn" disabled={busy||page.next_offset===null}
        onClick={()=>{if(page.next_offset!==null)void move(page.next_offset)}}>{t("Next result page")}</button>
    </>}
  </section>;
}
