import {reviewStat} from "./replaySelection";
import {useEffect,useLayoutEffect,useRef,useState} from "react";
import {Cards} from "./HandReplayer";
import {call} from "./data";
import {t,formatMessage,localError} from "./i18n";
import {fmt,resultTone} from "./Analytics";
import {pageOffsets,replayPageRequest,replayPageSize,replayUsesChips,reviewRows,selectionIdentity,type ReplaySummary,type ReplaySelection,type ReplayTarget} from "./replaySelection";
import {PanelLeftClose,PanelLeftOpen} from "lucide-react";

type Page=(ReplaySummary|null)[];
export async function fetchSelectionPage(s:ReplaySelection,offset:number,signal:AbortSignal):Promise<Page>{
  if(s.kind!=='ordered'&&s.kind!=='review'){
    const result=await call<{count:number;rows:ReplaySummary[]}>('explore',replayPageRequest(s,offset),signal);
    if(result.count!==s.count)throw Error(t("The source selection has changed. Reopen the replayer from the original list."));
    return result.rows;
  }
  let targets:ReplayTarget[];
  if(s.kind==='review'){
    const result=await call<{candidates:number;items:{id:string;action_index:number;street:string}[]}>('night_bulk_page',replayPageRequest(s,offset),signal);
    if(result.candidates!==s.count)throw Error(t("The source selection has changed. Reopen the replayer from the original list."));
    targets=reviewRows(result.items);
  }else targets=s.rows.slice(offset,offset+replayPageSize(s));
  const result=await call<{rows:Page}>('explore',{replay_ids:targets.map(r=>r.id)},signal);
  return targets.map((r,i)=>{
    const row=result.rows[i];
    return row?.id===r.id?{...row,moment:r.moment}:null;
  });
}

const ROW=46, EXTRA=8, MAX_TRACK=24000000;
export function ReplayHandList({selection,id,expanded,onToggle,onChoose}:{selection:ReplaySelection;id:string;expanded:boolean;onToggle:()=>void;onChoose:(row:ReplaySummary,index:number)=>void}){
  const scroll=useRef<HTMLDivElement>(null);
  const [view,setView]=useState({top:0,height:480});
  const [,redraw]=useState(0);
  const [fault,retry]=useState(0);
  const sourceKey=selectionIdentity(selection);
  const size=replayPageSize(selection);
  const cache=useRef(new Map<number,Page>());
  const errors=useRef(new Map<number,string>());
  const cacheKey=useRef("");
  if(cacheKey.current!==sourceKey){
    cacheKey.current=sourceKey;cache.current.clear();errors.current.clear();
  }
  const trackHeight=Math.min(selection.count*ROW,MAX_TRACK);
  function scale(height:number){
    const logical=Math.max(0,selection.count*ROW-height),physical=Math.max(1,trackHeight-height);
    return Math.max(1,logical/physical);
  }
  useLayoutEffect(()=>{
    const e=scroll.current;if(!e||!expanded)return;
    const measure=()=>setView({top:e.scrollTop,height:e.clientHeight});
    const ro=new ResizeObserver(measure);ro.observe(e);measure();
    return ()=>ro.disconnect();
  },[expanded]);
  useLayoutEffect(()=>{
    const e=scroll.current;if(!e||!expanded)return;
    const top=Math.max(0,(selection.index*ROW-(e.clientHeight-ROW)/2)/scale(e.clientHeight));
    e.scrollTop=top;setView({top:e.scrollTop,height:e.clientHeight});
  },[expanded,selection.index,sourceKey]);
  const logicalTop=view.top*scale(view.height);
  const begin=Math.max(0,Math.floor(logicalTop/ROW)-EXTRA);
  const end=Math.min(selection.count-1,Math.ceil((logicalTop+view.height)/ROW)+EXTRA);
  const offsets=pageOffsets(begin,end,selection.index,size);
  const dependency=offsets.join(",");
  useEffect(()=>{
    if(!expanded)return;
    const pending=offsets.filter(o=>!cache.current.has(o)&&!errors.current.has(o));
    if(!pending.length)return;
    const ctrl=new AbortController();
    const timeout=setTimeout(()=>{
      for(const offset of pending) void fetchSelectionPage(selection,offset,ctrl.signal).then(data=>{
        if(ctrl.signal.aborted||cacheKey.current!==sourceKey)return;
        // Never silently attach the current hand to a stranger at this cursor.
        if(Math.floor(selection.index/size)*size===offset){
          const selected=data[selection.index-offset];
          if(selected?.id!==id){
            errors.current.set(offset,t("The source selection has changed. Reopen the replayer from the original list."));
            redraw(v=>v+1);return;
          }
        }
        cache.current.set(offset,data);
        // Keep only a handful of visited pages. Active and visible pages take priority.
        for(const key of cache.current.keys())if(cache.current.size>8&&!offsets.includes(key))cache.current.delete(key);
        redraw(v=>v+1);
      }).catch(e=>{if(!ctrl.signal.aborted){errors.current.set(offset,localError(e));redraw(v=>v+1);}});
    },65);
    return ()=>{clearTimeout(timeout);ctrl.abort();};
  },[sourceKey,dependency,expanded,fault]);
  const firstError=offsets.map(o=>errors.current.get(o)).find(Boolean);
  function entryOffset(i:number){return Math.floor(i/size)*size;}
  const chips=replayUsesChips(selection);
  return <section className={"ix-hand-selection"+(!expanded?" is-collapsed":"")} role="region" aria-label={t("Hands in this selection")} data-replay-hand-list>
    <header className="ix-list-header">
      <button className="btn ix-list-toggle" type="button" onClick={onToggle} aria-expanded={expanded} title={t(expanded?"Collapse hand list":"Expand hand list")} aria-label={t(expanded?"Collapse hand list":"Expand hand list")}>{expanded?<PanelLeftClose size={15}/>:<PanelLeftOpen size={15}/>}</button>
      {expanded&&<><strong>{t("Hands in this selection")}</strong><span>{fmt(selection.index+1,0)} / {fmt(selection.count,0)}</span></>}
    </header>
    {expanded&&<>
      {firstError&&<div className="ix-list-error" role="alert">{firstError}<button type="button" className="btn" onClick={()=>{errors.current.clear();retry(n=>n+1)}}>{t("Retry")}</button></div>}
      <div className="ix-list-scroll" ref={scroll} role="list" aria-label={t("Hands in this selection")} onScroll={e=>{setView({top:e.currentTarget.scrollTop,height:e.currentTarget.clientHeight});}}>
        <div className="ix-list-track" style={{height:trackHeight}}>
          {Array.from({length:Math.max(0,end-begin+1)},(_,i)=>begin+i).map(i=>{
            const offset=entryOffset(i),page=cache.current.get(offset),row=page?.[i-offset];
            const active=i===selection.index;
            const y=view.top+i*ROW-logicalTop;
            const value=row?.net==null?null:chips?row.net:row.bb>0?row.net/row.bb:null;
            if(!row)return <div key={i} style={{top:y,height:ROW}} className="ix-list-row ix-list-placeholder" aria-hidden="true">{i+1} · {page?t("Not available"):t("Loading…")}</div>;
            return <div key={i} className="ix-list-row" style={{top:y,height:ROW}} role="listitem">
              <button type="button" className="ix-list-item" data-hand-index={i} data-hand-id={row.id} aria-current={active?"true":undefined}
                aria-label={formatMessage("Replay {id}",{id:row.id})+(row.moment?" · "+t(row.moment.street)+" #"+row.moment.action:"")}
                title={row.id+(row.moment?" · "+t(row.moment.street)+" #"+row.moment.action:"")} onClick={()=>onChoose(row,i)}>
                <span className="ix-list-primary"><Cards list={row.cards}/><b>{row.position||"—"}</b>{!selection.practiceStat&&!reviewStat(selection)&&<strong className={value==null?"":resultTone(value)}>{value==null?"—":fmt(value,chips?0:1,true)}<small>{chips?t("chips"):"BB"}</small></strong>}</span>
                <span className="ix-list-secondary">{!selection.practiceStat&&!reviewStat(selection)&&<Cards list={row.board}/>}<small>{row.moment?t(row.moment.street)+" #"+row.moment.action:fmt(i+1,0)}</small></span>
              </button>
            </div>;
          })}
        </div>
      </div>
    </>}
  </section>;
}
