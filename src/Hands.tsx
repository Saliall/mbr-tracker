import type {OpenReplay, ReplaySelection} from "./Explorer";
import {ReplayHandList,fetchSelectionPage} from "./ReplayHandList";
import {reviewStat,replayPageSize,type ReplaySummary} from "./replaySelection";
import {t,formatMessage,localError,locale,getLanguage} from "./i18n";
import { useEffect, useRef, useState } from "react";
import {
  ArrowRight,
  ArrowDown,
  ArrowUp,
  ArrowDownUp,
  Play,
  ChevronLeft,
  ChevronRight,
  Search,
  FileText,
  LayoutGrid,
} from "lucide-react";
import { desktop, call, type Hand } from "./data";
import { Cards, HandReplayer, type ReplayData } from "./HandReplayer";
import { fmt } from "./Analytics";
import {HandScroll} from "./HandScroll";
export { Cards } from "./HandReplayer";
function time(value:string) {
  const match=value.match(/^(\d{4})[/-](\d{2})[/-](\d{2}) (\d{2}:\d{2}:\d{2})$/);
  if(!match) return value;
  const stamp=new Date(Date.UTC(+match[1],+match[2]-1,+match[3]));
  return new Intl.DateTimeFormat(locale(),{timeZone:"UTC",year:"numeric",month:"short",day:"2-digit"}).format(stamp)+"  "+match[4];
}
const columns = [
  "Date & time",
  "Hand",
  "Position",
  "Eff. stack",
  "Board",
  "Net won",
  "All-in EV",
];
const fields = (h: Hand) => [
  h.played,
  h.cards.join(""),
  h.position,
  h.effective_bb,
  h.board.join(""),
  h.net / h.bb,
  h.ev==null?null:h.ev / h.bb,
  h.id,
  h.level,
  +h.buyin,
  h.ev_status,
];
export function Hands({
  rows,
  all = false,
  open,
  play,
}: {
  rows: Hand[];
  all?: boolean;
  open: () => void;
  play: (h: Hand) => void;
}) {
  const [query, search] = useState(""),
    [sort, order] = useState({ index: 0, dir: -1 }),
    [page, go] = useState(0);
  const list = rows
    .filter((h) =>
      (h.id + h.position + h.cards.join("") + h.played)
        .toLowerCase()
        .includes(query.toLowerCase()),
    )
    .sort((a, b) => {
      const x = fields(a)[sort.index],
        y = fields(b)[sort.index];
      return (
        (x==null?(y==null?0:1):y==null?-1:typeof x === "string" ? x.localeCompare(String(y)) : x - Number(y)) *
        sort.dir
      );
    });
  const size = all ? 20 : 6,
    offset = page * size;
  const labels = all
    ? [...columns, "Hand ID", "Level", "Buy-in", "EV status"]
    : columns;
  return (
    <section className="panel hands">
      <div className="panelhead">
        <h2>{t(all ? "Hand history" : "Recent hands")}</h2>
        {all ? (
          <div className="search ml-auto">
            <Search size={15} />
            <input
              placeholder={t("Hand ID, cards, position…")}
              value={query}
              onChange={(e) => {
                go(0);
                search(e.target.value);
              }}
            />
          </div>
        ) : (
          <button className="link ml-auto" onClick={open}>
            {t("View all hands")} <ArrowRight size={15} />
          </button>
        )}
      </div>
      <HandScroll>
        <table>
          <thead>
            <tr>
              <th className="replay-start">{t("Replay")}</th>
              {labels.map((name, index) => (
                <th key={name}>
                  <button
                    onClick={() => {
                      order({
                        index,
                        dir: sort.index === index ? -sort.dir : -1,
                      });
                      go(0);
                    }}
                  >
                    {t(name)}
                    {sort.index === index ? (
                      sort.dir === 1 ? (
                        <ArrowUp />
                      ) : (
                        <ArrowDown />
                      )
                    ) : (
                      <ArrowDownUp />
                    )}
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {list.slice(offset, offset + size).map((h) => (
              <tr key={h.id} onDoubleClick={() => play(h)}>
                <td className="replay-start"><button className="play replay-shortcut" onClick={()=>play(h)} onDoubleClick={e=>e.stopPropagation()} aria-label={formatMessage("Replay {id}",{id:h.id})}><Play size={11} fill="currentColor"/></button></td>
                <td className="date">{time(h.played)}</td>
                <td>
                  <Cards list={h.cards} />
                </td>
                <td>
                  <span className="position">{h.position}</span>
                </td>
                <td>{fmt(h.effective_bb, 1)} BB</td>
                <td>
                  <Cards list={h.board} />
                </td>
                {[h.net, h.ev].map((v, i) => (
                  <td
                    title={`${fmt(v, 2, true)} chips${i ? " · " + t(h.ev_status??"Unknown") : ""}`}
                    key={i}
                    className={v!=null&&v < 0 ? "negative" : v!=null&&v > 0 ? "positive" : ""}
                  >
                    {v==null?"—":fmt(v / h.bb, 2, true)+" BB"}
                  </td>
                ))}
                {all && (
                  <>
                    <td>{h.id}</td>
                    <td>{h.level}</td>
                    <td>${h.buyin}</td>
                    <td>{t(h.ev_status??"Unknown")}</td>
                  </>
                )}
              </tr>
            ))}
          </tbody>
        </table>
      </HandScroll>
      {!list.length && <div className="empty">{t("No matching hands")}</div>}
      {all && (
        <div className="note">
          {fmt(list.length)} {t("results · Latest 1,000 Rush hands")}
          <div className="grow" />
          <button
            className="icon"
            disabled={!page}
            onClick={() => go(page - 1)}
          >
            <ChevronLeft />
          </button>
          {page + 1} / {Math.max(1, Math.ceil(list.length / size))}
          <button
            className="icon"
            disabled={offset + size >= list.length}
            onClick={() => go(page + 1)}
          >
            <ChevronRight />
          </button>
        </div>
      )}
    </section>
  );
}
export function Replay({ hand, back, backLabel = "Hands", onAnalyze, moment, selection, onNeighbor,onLookup }: { hand?: Pick<Hand,"id">; back: () => void; backLabel?: string; onAnalyze?: (id:string,action:number,street:string)=>void; selection?:ReplaySelection; onNeighbor?:OpenReplay;onLookup:(id:string)=>void; moment?:{action:number;street:string} }) {
  const id=hand?.id??"";
  const [query, setQuery] = useState(id);
  const [result, load] = useState<{ id: string; data?: ReplayData; error?: string }>();
  const [raw, toggle] = useState(false);
  const [expanded,setExpanded]=useState(true);
  useEffect(()=>{setQuery(id);toggle(false);},[id]);
  useEffect(() => {
    if (!desktop || !id) return;
    let active = true;
    const controller=new AbortController();
    call<ReplayData>("replay", id, controller.signal).then(
      (data) => { if (active) load({ id, data }); },
      (error: unknown) => { if (active) load({ id, error: String(error) }); },
    );
    return () => { active = false; controller.abort(); };
  }, [id]);

  const current = result?.id === id ? result : undefined;
  const practice=selection?.practiceStat;
  const reportStat=reviewStat(selection);
  // Concealment is an explicit choice for this replay window.
  const [blind,setBlind]=useState(!!selection?.concealReport);
  const guarded=!!reportStat&&blind;
  const [differences,remember]=useState<number[]>([]);
  function mark(different:boolean){
    if(!selection)return;
    const index=selection.index;
    remember(old=>different?[...new Set([...old,index])].sort((a,b)=>a-b):old.filter(i=>i!==index));
  }
  const nextDifference=differences.find(i=>i>(selection?.index??0))??differences[0];
  const [neighbors,setNeighbors]=useState(false);
  const [neighborError,setNeighborError]=useState("");
  const life=useRef<AbortController|null>(null);
  const chooseRow=(row:ReplaySummary,index:number)=>{
    if(!selection||!onNeighbor)return;
    life.current?.abort();setNeighbors(false);setNeighborError("");
    onNeighbor(row.id,row.stage,{...selection,index},row.moment);
  };
  useEffect(()=>()=>life.current?.abort(),[]);
  useEffect(()=>{life.current?.abort();setNeighbors(false);setNeighborError("");},[id,selection]);
  async function adjacent(delta:number) {
    if(!selection||neighbors||!onNeighbor||hand?.id!==id)return;
    const index=selection.index+delta;
    if(index<0||index>=selection.count)return;
    const abort=new AbortController();
    life.current=abort;
    setNeighbors(true);setNeighborError("");
    try {
      const size=replayPageSize(selection),offset=Math.floor(index/size)*size,from=Math.floor(selection.index/size)*size;
      const currentPage=await fetchSelectionPage(selection,from,abort.signal);
      if(currentPage[selection.index-from]?.id!==id)throw Error(t("The source selection has changed. Reopen the replayer from the original list."));
      const rows=offset===from?currentPage:await fetchSelectionPage(selection,offset,abort.signal);
      const row=rows[index-offset];
      if(!abort.signal.aborted){
        if(!row)throw Error(t("Not available"));
        chooseRow(row,index);
      }
    } catch (error) {if(!abort.signal.aborted)setNeighborError(localError(error));}
    finally {if(!abort.signal.aborted)setNeighbors(false);}
  }
  return (
    <section className="panel replay">
      <div className="hr-heading"><div className="panelhead">
        <button className="link" aria-label={t("Back to")+" "+t(backLabel)} onClick={back}>
          <ChevronLeft size={16} /> {t(backLabel)}
        </button>
        <h2>{id || t("Replayer")}</h2>
        {current?.data?.stage && <span className="replay-stage" data-stage={current.data.stage}>{current.data.stage === "rush" ? "Rush" : current.data.stage === "final" ? "Final" : t("Other stage")}</span>}
        {practice&&selection&&!!differences.length&&<button type="button" className="btn hr-differences"
          title={getLanguage()==="ru"?"Вернуться к другому выбору. Список действует до закрытия реплеера.":"Revisit different choices until you close this replay."}
          disabled={neighbors||nextDifference===selection.index}
          onClick={()=>void adjacent(nextDifference-selection.index)}>
          {getLanguage()==="ru"?"Расхождения":"Different choices"} · {differences.length}
        </button>}
        {current?.data && !practice && !guarded && (
          <button className="btn ml-auto" aria-pressed={raw} onClick={() => toggle(!raw)}>
            {raw?<LayoutGrid size={15}/>:<FileText size={15} /> } {t(raw ? "Table" : "Source")}
          </button>
        )}
      </div>
      {desktop && (
        <form className="hr-lookup" onSubmit={(event) => {
          event.preventDefault();
          const candidate = query.trim().toUpperCase();
          if (!/^BR[0-9]+$/.test(candidate)) return;
          if(candidate!==id){life.current?.abort();setNeighbors(false);setNeighborError("");onLookup(candidate);}
          setQuery(candidate);
          toggle(false);
        }}>
          <label htmlFor="replay-id"><Search size={14} aria-hidden="true"/><span>{t("Archived hand ID")}</span></label>
          <input id="replay-id" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="BR…" pattern="[Bb][Rr][0-9]+" required />
          <button type="submit" className="btn">{t("Open hand")}</button>
          {selection&&hand?.id===id&&<>
            <button type="button" className="btn hr-neighbor" aria-label={t("Previous hand")} title={t("Previous hand")} disabled={neighbors||selection.index===0} onClick={()=>void adjacent(-1)}><ChevronLeft size={15}/></button>
            <button type="button" className="btn hr-neighbor" aria-label={t("Next hand")} title={t("Next hand")} disabled={neighbors||selection.index+1>=selection.count} onClick={()=>void adjacent(1)}><ChevronRight size={15}/></button>
            <span>{selection.index+1} / {selection.count}</span>{neighborError&&<span role="alert">{neighborError}</span>}
          </>}
        </form>
      )}
      </div>
      <div className={"ix-replay-body"+(selection?(expanded?" has-selection":" has-collapsed-selection"):"")}>
      {selection&&<ReplayHandList selection={selection} conceal={blind} id={id} expanded={expanded} onToggle={()=>setExpanded(v=>!v)} onChoose={chooseRow}/>}
      <div className="ix-replay-main">
      {current?.data ? (
        <>
          <div className="hr-content" hidden={raw&&!practice&&!guarded}><HandReplayer reportStat={reportStat} guarded={guarded} hideReport={()=>setBlind(true)} revealReport={()=>setBlind(false)} key={String(reportStat)+":"+id+":"+String(moment?.action??"")+":"+String(moment?.street??"")} data={current.data} practice={practice?{stat:practice,mark}:undefined} initialMoment={id===hand?.id?moment:undefined} onAnalyze={current.data.stage === "final" && onAnalyze ? (action,street)=>onAnalyze(id,action,street) : undefined} /></div>
          {raw && !guarded && !practice && <pre>{current.data.raw}</pre>}
        </>
      ) : (
        <div className="empty" role={current?.error ? "alert" : "status"}>
          {!desktop ? t("Recorded hand histories are available in the desktop app.")
            : current?.error ? localError(current.error) : t(id ? "Loading recorded hand…" : "Enter an archived hand ID.")}
        </div>
      )}
      </div></div>
    </section>
  );
}
