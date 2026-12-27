import {createPortal} from "react-dom";
import {RangeLab,type ReplayRangeDraft} from "./RangeLab";
import {labSnapshot,type LabSnapshot} from "./rangeLabSnapshot";
import {reviewFrame,practiceFrame, prefix, question, recorded} from "./practice";
import {t,formatMessage,locale,getLanguage} from "./i18n";
import { useEffect, useMemo, useRef, useState } from "react";
import { ChevronLeft, ChevronRight, Pause, Play, SkipBack, SkipForward } from "lucide-react";
import "./hand-replayer.css";

const streetNames = {
  blinds: "Blinds & antes", preflop: "Preflop", flop: "Flop", turn: "Turn", river: "River",
};
type Street = keyof typeof streetNames;
type Seat = { name: string; seat: number; position: string | null };
type Player = { stack: number; bet: number; folded: boolean; all_in: boolean };
type Frame = {
  street: Street;
  action_count: number;
  pot: number;
  board: string[];
  hero_cards: string[];
  shown_cards?: Record<string, string[]>;
  players: Record<string, Player>;
  decision?: {action:number; call:number; odds:number|null; eligible_pot?:number|null; reason:string|null; money_reason:string|null; effective:{start:number;behind:number}|null};
  bet_fraction?:number;
  settled_layers?:number[];
  chip_display?: {bank:number;antes:Record<string,number>;transfer:{kind:"return"|"collect";player:string;amount:number}|null};
  known_equity?:{value:number;board:string[]};
  event: { kind: string; player: string | null; amount: number | null };
};
export type ReplayData = {
  seats: Seat[];
  stage?: "rush" | "final" | "unknown";
  frames: Frame[];
  raw: string;
  bb: number;
  level?:number;
  blinds?:{sb:number;bb:number;ante:number};
  result?:{net:number|null;ev:number|null;ev_status:string|null};
  decision_state: "available" | "recorded_only";
};

const suits: Record<string, string> = { h: "♥", s: "♠", c: "♣", d: "♦" };
export function Cards({ list,backCount=0 }: { list: string[];backCount?:number }) {
  return (
    <div className="cards">
      {list.length || backCount ? list.map((card, index) => (
        <span key={index} className={"card " + card[1]}>
          {card[0]}<i>{suits[card[1]]}</i>
        </span>
      )) : "—"}
      {Array.from({length:backCount},(_,i)=><span key={"back"+i} className="card card-back" aria-label={t("Hidden cards")}>•</span>)}
    </div>
  );
}

const eventNames: Record<string, string> = {
  start: "Start of hand", "the ante": "Posts ante", "small blind": "Posts SB", "big blind": "Posts BB",
  folds: "Folds", checks: "Checks", calls: "Calls", bets: "Bets", raises: "Raises",
  return: "Uncalled bet returned", collect: "Collects", rake: "Recorded rake", show:"Shows",
};

const eventName = ({event, street}: Frame) => event.kind === "street"
  ? streetNames[street] : eventNames[event.kind] ?? event.kind;

/** Stylised stacks: disc count is decorative; the adjacent amount is exact. */
function ChipPile({kind,value,amount,label}:{kind:"bank"|"bet"|"ante"|"return"|"collect";value:number;amount:(n:number)=>string;label?:string}) {
  if(value<=0)return null;
  return <span className={"hr-chip-pile hr-chip-"+kind} data-chip-kind={kind} data-chip-value={value} title={(label?label+": ":"")+amount(value)}>
    <span className="hr-chips" aria-hidden="true"><i/><i/><i/></span>
    <span className="hr-chip-amount">{label&&<small>{label}</small>}<strong>{amount(value)}</strong></span>
  </span>;
}

/** Presentation only: render snapshots without access to the DB or global navigation. */
export function HandReplayer({ data:full,onAnalyze,initialMoment,practice,reportStat,guarded,hideReport,revealReport }: {
  reportStat?:string;guarded?:boolean;hideReport?:()=>void;revealReport?:()=>void;
  data:ReplayData; onAnalyze?: (action:number, street:string)=>void;initialMoment?:{action:number;street:string};
  practice?:{stat:string;mark:(different:boolean)=>void};
}) {
  const ru=getLanguage()==="ru";
  const [rangeContext,setRangeContext]=useState<LabSnapshot>();
  const savedRanges=useRef(new Map<string,ReplayRangeDraft>());
  useEffect(()=>{savedRanges.current.clear();setRangeContext(undefined)},[full]);
  useEffect(()=>{if(!rangeContext)return;const close=(e:KeyboardEvent)=>{if(e.key==="Escape"&&!document.querySelector(".rl-tool-shade,.rl-lib-box,.rl-snapshot")){e.preventDefault();e.stopPropagation();setRangeContext(undefined)}};window.addEventListener("keydown",close,true);return()=>window.removeEventListener("keydown",close,true)},[rangeContext]);
  const [answer,setAnswer]=useState<boolean|"skip">();
  const at=useMemo(()=>practice?practiceFrame(full.frames,practice.stat):undefined,[full,practice?.stat]);
  const concealed=!!practice&&answer===undefined;
  const stop=useMemo(()=>reportStat?reviewFrame(full.frames,reportStat):undefined,[full,reportStat]);
  const [manual,setManual]=useState(0);
  const boundary=stop??manual;
  const data=concealed?prefix(full,at??0):guarded?prefix(full,boundary):full;
  const [step, setStep] = useState(()=>concealed?at??0:reportStat&&(guarded||!initialMoment)?stop??0:Math.max(0,initialMoment?full.frames.findIndex(
    f=>f.action_count===initialMoment.action&&f.street===initialMoment.street):0));
  const answerText=(v:boolean)=>ru?(v?"да":"нет"):(v?"yes":"no");
  const actual=practice&&at!=null?recorded(full.frames[at+1],practice.stat):undefined;
  function reveal(choice:boolean|"skip"){
    setPlaying(false);
    setAnswer(choice);
    setStep(at==null?0:at+1);
    if(choice!=="skip"&&actual!==undefined)practice?.mark(choice!==actual);
  }
  const [useBB, setBB] = useState(true);
  const list = useRef<HTMLDivElement>(null);
  const current = useRef<HTMLButtonElement>(null);
  const last = data.frames.length - 1;
  const index = Math.min(step, last);
  const frame = data.frames[index];
  useEffect(() => {
    if (list.current && current.current) {
      list.current.scrollTop = current.current.offsetTop - list.current.clientHeight / 2 + current.current.offsetHeight / 2;
    }
  }, [index]);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(1);
  function seek(next:number) { setPlaying(false); setStep(Math.min(last,Math.max(0,next))); }
  useEffect(()=>{
    if (!playing || index>=last) return;
    const timer=window.setTimeout(()=>setStep(index+1),760/speed);
    return ()=>window.clearTimeout(timer);
  },[playing,index,last,speed]);
  useEffect(()=>{
    const key=(e:KeyboardEvent)=>{
      const el=e.target as HTMLElement|null;
      if(e.altKey||e.ctrlKey||e.metaKey||!document.activeElement?.closest(".floating-replayer")||el?.closest?.("input,textarea,select,button,[contenteditable=true]")||document.querySelector(".overlay,.rl-overlay"))return;
      const next:Record<string,number>={ArrowLeft:index-1,ArrowRight:index+1,Home:0,End:last};
      if(Object.prototype.hasOwnProperty.call(next,e.key)) { e.preventDefault();seek(next[e.key]); }
      if(e.code==="Space") {e.preventDefault();if(index<last)setPlaying(v=>!v);}
    };
    window.addEventListener("keydown",key);
    return ()=>window.removeEventListener("keydown",key);
  },[index,last]);
  if (!frame) return <p className="empty">{t("No recorded events.")}</p>;

  const chips = new Intl.NumberFormat(locale(), {maximumFractionDigits:2});
  const bigBlinds = chips;
  const percent=(n:number)=>new Intl.NumberFormat(locale(),{style:"percent",maximumFractionDigits:1}).format(n);
  const canUseBB = Number.isFinite(data.bb) && data.bb > 0;
  const amount = (n: number) => {
    if (!useBB || !canUseBB) return chips.format(n) + " " + t("chips");
    const value = n / data.bb;
    return (value > 0 && value < 0.01 ? "<0.01" : bigBlinds.format(value)) + " BB";
  };
  const hero = data.seats.findIndex(s => s.name === "Hero");
  const count = data.seats.length;
  const label = t(eventName(frame));
  const decision = frame.decision;
  const reason = decision?.reason ?? (!decision ? "Choose a Hero decision on the timeline." : null);
  const jumps = data.frames.flatMap((f,i)=>f.event.kind==="street"?[{i,street:f.street}]:[]);
  const preferredDecision = data.frames.findIndex(f=>f.decision?.money_reason===null);
  const latestDecision = preferredDecision>=0 ? preferredDecision : data.frames.map(f=>f.decision?.reason===null).lastIndexOf(true);
  const retrospection = !concealed && index===last && data.result;
  const effective = decision?.effective;
  const display=frame.chip_display??{bank:frame.pot-Object.values(frame.players).reduce((sum,p)=>sum+p.bet,0),antes:{},transfer:null};
  // Show individual bank piles only when the recorded layer amounts describe
  // the *entire remaining collected bank*. After a payment, layer allocation
  // is not inferred from winner records.
  const bankLayers=(frame.settled_layers?.length??0)>1 && frame.settled_layers!.reduce((sum,n)=>sum+n,0)===display.bank ? frame.settled_layers : undefined;
  const liveSeats=data.seats.filter(s=>!frame.players[s.name]?.folded);
  const liveBehind=liveSeats.length===2&&liveSeats.some(s=>s.name==="Hero")
    ?Math.min(...liveSeats.map(s=>frame.players[s.name].stack)):null;
  return (
    <div className="hand-replayer">
      <div className="hr-toolbar">
        {practice&&<div className="hr-practice" data-concealed={concealed}>
          <b>{at==null?(ru?"Момент выбора неоднозначен":"Ambiguous decision"):question(practice.stat,ru)}</b>
          {concealed?<>{at!=null&&<>
            <button type="button" className="btn" data-answer="yes" onClick={()=>reveal(true)}>{ru?"Да":"Yes"}</button>
            <button type="button" className="btn" data-answer="no" onClick={()=>reveal(false)}>{ru?"Нет":"No"}</button>
          </>}
          <button type="button" className="link" onClick={()=>reveal("skip")}>{at==null?(ru?"Открыть с начала":"Start at beginning"):(ru?"Показать ход":"Reveal action")}</button></>:
          typeof answer==="boolean"&&actual!==undefined&&<span>{ru?"Сейчас":"Now"} · {answerText(answer)} / {ru?"В игре":"Played"} · {answerText(actual)}</span>}
        </div>}
        {reportStat&&!guarded&&<button className="btn hr-hide" onClick={()=>{setPlaying(false);setManual(0);setStep(stop??0);hideReport?.()}}>
          {ru?"Скрыть продолжение":"Hide continuation"}</button>}
        {guarded&&reportStat&&<><b className="hr-report">{reportStat} · {stop==null?(ru?"Момент неоднозначен":"Ambiguous decision"):(ru?"До решения":"Before action")}</b>
         {stop==null&&<button className="btn hr-decision" onClick={()=>{
           setPlaying(false);
           const next=full.frames.findIndex((f,i)=>i>boundary+1&&f.event.player==="Hero"&&["folds","checks","calls","raises","bets"].includes(f.event.kind));
           if(next>0){setManual(next-1);setStep(next-1)}else{setManual(0);setStep(0)}
         }}>{ru?"Следующее решение Hero":"Next Hero decision"}</button>}
         <button className="btn hr-reveal" onClick={revealReport}>{ru?"Показать продолжение":"Reveal continuation"}</button></>}
        {!practice&&!reportStat&&<div className="hr-kicker">{t("Archived hand")} <span>·</span> {count} {t("players")}</div>}
        {data.blinds && <div className="hr-blinds" data-level={data.level}>{t("Level")} <b>{data.level??"—"}</b> · SB <b>{chips.format(data.blinds.sb)}</b> / BB <b>{chips.format(data.blinds.bb)}</b> · {t("Ante")} <b>{chips.format(data.blinds.ante)}</b> {t("chips")}</div>}
        {onAnalyze && !concealed && !guarded && <div className="hr-analyze">
          <button className="btn" disabled={reason!==null} title={reason||decision?.money_reason?t(reason??decision!.money_reason!):undefined} onClick={()=>{setPlaying(false);onAnalyze(frame.action_count,frame.street)}}>{t("Analyze Final decision")}</button>
          {(reason||decision?.money_reason) && <small>{t(reason??decision!.money_reason!)}</small>}
          {reason && latestDecision>=0 && <button className="link" onClick={()=>seek(latestDecision)}>{t("Jump to supported decision")}</button>}
        </div>}
        {!concealed&&<button className="btn hr-lab" onClick={()=>{setPlaying(false);setRangeContext(labSnapshot(data,index))}}>Range Lab</button>}
        {rangeContext&&createPortal(<div className="rl-overlay" role="dialog" aria-modal="true" aria-label="Range Lab"><div className="rl-overlay-inner"><RangeLab context={rangeContext} replayDraft={savedRanges.current.get(JSON.stringify(rangeContext))} onReplayDraft={r=>savedRanges.current.set(JSON.stringify(rangeContext),r)} close={()=>setRangeContext(undefined)}/></div></div>,document.body)}
        <div className="hr-units" role="group" aria-label={t("Amount units")}>
          <button aria-pressed={!useBB || !canUseBB} onClick={() => setBB(false)}>{t("Chips")}</button>
          <button aria-pressed={useBB && canUseBB} disabled={!canUseBB} onClick={() => setBB(true)}>BB</button>
        </div>
      </div>

      <div className="hr-layout">
        <div className="hr-stage-scroll"><div className="hr-arena" aria-label={t("Poker table")}>
          <div className="hr-felt" aria-hidden="true"><i className="fa-table-mark"/></div>
          <div className="hr-center">
            <div className="hr-street">{t(streetNames[frame.street])}</div>
            <div className="hr-board" role="group" aria-label={t("Board")}><Cards list={frame.board} /></div>
            <div className="hr-pot" data-pot={frame.pot} title={t("Street bets are included in the total pot.")}><span>{t("Pot")}</span> <strong aria-label={t("Current pot")}>{amount(frame.pot)}</strong></div>
            <div className="hr-bank" aria-label={t("Collected pot")} data-bank={display.bank}>
              {bankLayers?bankLayers.map((value,i)=><ChipPile key={i} kind="bank" value={value} amount={amount} label={i===0?t("Main pot"):t("Side pot")+" "+i}/>):<ChipPile kind="bank" value={display.bank} amount={amount}/>}
              {!bankLayers&&<small>{t("Collected pot")}{display.bank===0?" · "+amount(0):""}</small>}
            </div>
          </div>
          {data.seats.map(({name, position, seat}, i) => {
            const p = frame.players[name];
            if (!p) return null;
            const angle = 2 * Math.PI * (i - Math.max(hero, 0)) / count;
            const active = frame.event.player === name;
            const isHero = name === "Hero";
            const ante=display.antes[name]??0;
            const transfer=display.transfer?.player===name?display.transfer:null;
            const seatX=50-39*Math.sin(angle),seatY=50+34*Math.cos(angle);
            const pileX=50-28*Math.sin(angle),pileY=50+21*Math.cos(angle);
            return (
              <div key={seat} className="hr-seat-unit">
              <div data-replay-seat={seat} style={{left:seatX+"%",top:seatY+"%"}} className={"hr-seat" + (p.folded ? " is-folded" : "") + (active ? " is-actor" : "") + (isHero ? " is-hero" : "")}>
                {(!p.folded || isHero || frame.shown_cards?.[name]?.length) && frame.street!=="blinds" ? (
                  <div className="hr-hole" role="group" aria-label={isHero ? t("Hero cards") : frame.shown_cards?.[name]?.length ? formatMessage("{name} shown cards",{name}) : t("Hidden cards")}>
                    {isHero ? (frame.hero_cards.length > 0 && <Cards list={frame.hero_cards} />)
                      : frame.shown_cards?.[name]?.length ? <Cards list={frame.shown_cards[name]} backCount={p.folded?0:Math.max(0,2-frame.shown_cards[name].length)} /> : !p.folded ? <Cards list={[]} backCount={2} /> : null}
                  </div>
                ) : null}
                <div className="hr-seat-name" title={name}>{position!==name&&<span>{position || "—"}</span>}<strong>{name}</strong></div>
                <div className="hr-stack" title={amount(p.stack)}>{amount(p.stack)}</div>
                <div className="hr-seat-note">
                  {p.folded ? <span>{t("Fold")}</span>
                    : p.all_in ? <span className="hr-all-in">{t("All-in")}</span>
                    : active ? <span>{label}</span> : null}
                </div>
              </div>
              {(ante>0||p.bet>0) && <div className="hr-seat-piles" data-pile-seat={seat} data-center-seat={Math.abs(Math.sin(angle))<0.25} style={{left:pileX+"%",top:pileY+"%"}}>
                <ChipPile kind="ante" value={ante} amount={amount} label={t("Ante")}/>
                <ChipPile kind="bet" value={p.bet} amount={amount}/>
              </div>}
              {transfer&&<div className="hr-seat-piles hr-transfer" style={{left:(Math.abs(Math.sin(angle))<0.25?seatX+11:pileX)+"%",top:(Math.abs(Math.sin(angle))<0.25?seatY:pileY)+"%"}}>
                <ChipPile key={index} kind={transfer.kind} value={transfer.amount} amount={amount} label={t(transfer.kind==="return"?"Return":"Payout")}/>
              </div>}
              </div>
            );
          })}
        </div></div>

        <div className="hr-playback">
          <div className="hr-street-row">
            <div className="hr-streets" role="group" aria-label={t("Go to street")}>
              {jumps.map(({i,street})=><button key={street} className="btn" aria-pressed={frame.street===street} onClick={()=>seek(i)}>{t(streetNames[street])}</button>)}
            </div>
            {!guarded&&!concealed&&<div className="fa-hero-nav" role="group" aria-label={ru?"Решения Hero":"Hero decisions"}>
              {[-1,1].map(dir=>{
                const events=data.frames.map((f,i)=>f.event.player==="Hero"&&["folds","checks","calls","raises","bets"].includes(f.event.kind)?i:-1);
                const next=dir>0?events.find(i=>i>index):events.filter(i=>i>=0&&i<index).at(-1);
                const name=dir>0?(ru?"Следующее действие Hero":"Next Hero action"):(ru?"Предыдущее действие Hero":"Previous Hero action");
                return <button key={dir} type="button" className="btn" aria-label={name} title={name} disabled={next===undefined} onClick={()=>next!==undefined&&seek(next)}>
                  {dir<0?<ChevronLeft size={13}/>:null}Hero{dir>0?<ChevronRight size={13}/>:null}</button>;
              })}
            </div>}
            {decision&&<div className="hr-decision-center" data-call={decision.call} data-odds={decision.odds??undefined} data-eligible-pot={decision.eligible_pot??undefined}>
              <span>{t("To call")} <b>{amount(decision.call)}</b></span><span title={decision.eligible_pot==null?t("Not available"):t("Eligible pot after call")+": "+amount(decision.eligible_pot)}>{t("Pot odds · required equity")} <b>{decision.odds==null?"—":percent(decision.odds)}</b></span>
            </div>}
          </div>
          <div className="hr-controls ix-transport" role="group" aria-label={t("Playback controls")}>
            <button className="icon" aria-label={t("First step")} title={t("First step")} disabled={index === 0} onClick={() => seek(0)}><SkipBack /></button>
            <button className="icon" aria-label={t("Previous")} title={t("Previous")} disabled={index === 0} onClick={() => seek(index - 1)}><ChevronLeft /></button>
            <button className="icon ix-play" aria-label={t(playing&&index<last?"Pause playback":"Play hand")} title={t(playing&&index<last?"Pause playback":"Play hand")} disabled={last===0} onClick={()=>{if(index===last){setStep(0);setPlaying(true);}else setPlaying(!playing);}}>
              {playing&&index<last?<Pause/>:<Play/>}
            </button>
            <div className="fa-track">
            <input type="range" min={0} max={last} value={index} disabled={!last}
              aria-label={t("Step")} aria-valuetext={formatMessage("Step {current} of {total}",{current:index+1,total:last+1})}
              onChange={event => seek(Number(event.target.value))} />
            <div className="fa-ticks" aria-hidden="true">{data.frames.map((f,i)=>{
              const street=f.event.kind==="street",hero=f.event.player==="Hero";
              if(!street&&!hero)return null;
              return <i key={i} data-street={street} data-current={i===index} style={{left:100*i/(last||1)+"%"}}/>;
            })}</div></div>
            <button className="icon" aria-label={t("Next")} title={t("Next")} disabled={index === last} onClick={() => seek(index + 1)}><ChevronRight /></button>
            <button className="icon" aria-label={t("Last step")} title={t("Last step")} disabled={index === last} onClick={() => seek(last)}><SkipForward /></button>
            <select className="btn hr-speed" aria-label={t("Playback speed")} value={speed} onChange={e=>setSpeed(Number(e.target.value))}>
              {[0.5,1,1.5,2].map(n=><option key={n} value={n}>{n}×</option>)}
            </select>
            <output>{index + 1} / {last + 1}</output>
          </div>
          <div className="hr-metrics" aria-label={t("Table metrics")}>
            {(effective||liveBehind!==null) && <span>{t("Effective behind")} <b>{amount(effective?.behind??liveBehind!)}</b></span>}
            {liveBehind!==null&&liveBehind>0&&frame.pot>0&&<span title={t("Current effective stack divided by the current pot.")}>SPR <b>{chips.format(liveBehind/frame.pot)}</b></span>}
            {frame.bet_fraction!=null&&<span>{t("Action / pot before")} <b>{percent(frame.bet_fraction)}</b></span>}
            {(frame.settled_layers?.length??0)>1&&<span>{t("Main and side pots")} <b>{frame.settled_layers!.map(amount).join(" / ")}</b></span>}
            {frame.known_equity&&<span title={t("Uses both shown hands at the all-in, not information available before the decision.")}>{t("Showdown equity at all-in")} <b>{percent(frame.known_equity.value)}</b></span>}
            {retrospection&&<span>{t("Recorded net")} <b>{retrospection.net==null?"—":amount(retrospection.net)}</b></span>}
            {retrospection&&<span title={t(retrospection.ev_status??"")}>All-in EV <b>{retrospection.ev==null||retrospection.ev_status!=="adjusted"?"—":amount(retrospection.ev)}</b></span>}
          </div>
        </div>
        <div className="hr-log">
          <header className="hr-log-head"><h3>{t("Action log")}</h3><span aria-hidden="true">{String(index+1).padStart(2,"0")} / {String(last+1).padStart(2,"0")}</span></header>
          <div className="hr-now" role="status">
            {frame.event.player && <strong>{frame.event.player} · </strong>}{label}
            {frame.event.amount !== null && " · " + amount(frame.event.amount)}
          </div>
          <div className="hr-events" ref={list} aria-label={t("Replay steps")}>
            {data.frames.map((f, i) => {
              const {kind, player, amount: delta} = f.event;
              const selected = i === index;
              return (
                <button key={i} ref={selected ? current : undefined} aria-current={selected ? "step" : undefined}
                  data-replay-street={f.street} data-event-kind={kind}
                  className={kind === "street" || kind === "start" ? "hr-event hr-event-marker" : "hr-event"}
                  onClick={() => seek(i)}>
                  <small className="hr-step-no" aria-hidden="true">{String(i+1).padStart(2,"0")}</small>{player && <strong title={player}>{player}</strong>}
                  <span>{t(eventName(f))}</span>
                  {delta !== null && <b>{amount(delta)}</b>}
                </button>
              );
            })}
          </div>
        </div>
      </div>
      {data.decision_state === "recorded_only" && <p className="hr-note">{t("Recorded actions only. Decision snapshots are unavailable for this hand.")}</p>}
    </div>
  );
}
