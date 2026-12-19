import {t,formatMessage} from "./i18n";
import { useEffect, useRef, useState } from "react";
import { ChevronLeft, ChevronRight, SkipBack, SkipForward } from "lucide-react";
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
  event: { kind: string; player: string | null; amount: number | null };
};
export type ReplayData = {
  seats: Seat[];
  stage?: "rush" | "final" | "unknown";
  frames: Frame[];
  raw: string;
  bb: number;
  decision_state: "available" | "recorded_only";
};

const suits: Record<string, string> = { h: "♥", s: "♠", c: "♣", d: "♦" };
export function Cards({ list }: { list: string[] }) {
  return (
    <div className="cards">
      {list.length ? list.map((card, index) => (
        <span key={index} className={"card " + card[1]}>
          {card[0]}<i>{suits[card[1]]}</i>
        </span>
      )) : "—"}
    </div>
  );
}

const eventNames: Record<string, string> = {
  start: "Start of hand", "the ante": "Posts ante", "small blind": "Posts SB", "big blind": "Posts BB",
  folds: "Folds", checks: "Checks", calls: "Calls", bets: "Bets", raises: "Raises",
  return: "Uncalled bet returned", collect: "Collects", rake: "Recorded rake",
};

const chips = new Intl.NumberFormat("en-US");
const bigBlinds = new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 });
const eventName = ({event, street}: Frame) => event.kind === "street"
  ? streetNames[street] : eventNames[event.kind] ?? event.kind;

/** Presentation only: render snapshots without access to the DB or global navigation. */
export function HandReplayer({ data,onAnalyze,initialMoment }: { data:ReplayData; onAnalyze?: (action:number)=>void;initialMoment?:{action:number;street:string} }) {
  const [step, setStep] = useState(()=>Math.max(0,initialMoment?data.frames.findIndex(f=>f.action_count===initialMoment.action&&f.street===initialMoment.street):0));
  const [useBB, setBB] = useState(false);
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
  if (!frame) return <p className="empty">{t("No recorded events.")}</p>;

  const canUseBB = Number.isFinite(data.bb) && data.bb > 0;
  const amount = (n: number) => {
    if (!useBB || !canUseBB) return chips.format(n) + " chips";
    const value = n / data.bb;
    return (value > 0 && value < 0.01 ? "<0.01" : bigBlinds.format(value)) + " BB";
  };
  const hero = data.seats.findIndex(s => s.name === "Hero");
  const count = data.seats.length;
  const label = eventName(frame);
  return (
    <div className="hand-replayer">
      <div className="hr-toolbar">
        <div className="hr-kicker">{t("Archived hand")} <span>·</span> {count} {t("players")}</div>
        {onAnalyze && <button className="btn" onClick={()=>onAnalyze(frame.action_count)}>{t("Analyze Final decision")}</button>}
        <div className="hr-units" role="group" aria-label={t("Amount units")}>
          <button aria-pressed={!useBB || !canUseBB} onClick={() => setBB(false)}>{t("Chips")}</button>
          <button aria-pressed={useBB && canUseBB} disabled={!canUseBB} onClick={() => setBB(true)}>BB</button>
        </div>
      </div>

      <div className="hr-layout">
        <div className="hr-arena" aria-label={t("Poker table")}>
          <div className="hr-felt" aria-hidden="true" />
          <div className="hr-center">
            <div className="hr-street">{streetNames[frame.street]}</div>
            <div className="hr-board" role="group" aria-label={t("Board")}><Cards list={frame.board} /></div>
            <div className="hr-pot"><span>{t("Pot")}</span> <strong aria-label={t("Current pot")}>{amount(frame.pot)}</strong></div>
          </div>
          {data.seats.map(({name, position, seat}, i) => {
            const p = frame.players[name];
            if (!p) return null;
            const angle = 2 * Math.PI * (i - Math.max(hero, 0)) / count;
            const active = frame.event.player === name;
            const isHero = name === "Hero";
            return (
              <div key={seat} data-replay-seat={seat} style={{
                left: (50 - 37 * Math.sin(angle)) + "%",
                top: (50 + 36 * Math.cos(angle)) + "%",
              }} className={"hr-seat" + (p.folded ? " is-folded" : "") + (active ? " is-actor" : "") + (isHero ? " is-hero" : "")}>
                {(isHero || frame.shown_cards?.[name]?.length) ? (
                  <div className="hr-hole" role="group" aria-label={isHero ? t("Hero cards") : formatMessage("{name} shown cards",{name})}>
                    {isHero ? (frame.hero_cards.length > 0 && <Cards list={frame.hero_cards} />)
                      : <Cards list={frame.shown_cards?.[name] ?? []} />}
                  </div>
                ) : null}
                <div className="hr-seat-name" title={name}><span>{position || "—"}</span><strong>{name}</strong></div>
                <div className="hr-stack" title={amount(p.stack)}>{amount(p.stack)}</div>
                <div className="hr-seat-note">
                  {p.folded ? <span>{t("Fold")}</span>
                    : p.all_in ? <span className="hr-all-in">{t("All-in")}</span>
                    : p.bet > 0 ? <span title={"Street bet: " + amount(p.bet)}>{t("Bet")} {amount(p.bet)}</span> : null}
                </div>
              </div>
            );
          })}
        </div>

        <div className="hr-playback">
          <div className="hr-now" role="status">
            {frame.event.player && <strong>{frame.event.player} · </strong>}{label}
            {frame.event.amount !== null && " · " + amount(frame.event.amount)}
          </div>
          <div className="hr-controls" role="group" aria-label={t("Playback controls")}>
            <button className="icon" aria-label={t("First step")} title={t("First step")} disabled={index === 0} onClick={() => setStep(0)}><SkipBack /></button>
            <button className="icon" aria-label={t("Previous")} title={t("Previous")} disabled={index === 0} onClick={() => setStep(index - 1)}><ChevronLeft /></button>
            <input type="range" min={0} max={last} value={index} disabled={!last}
              aria-label={t("Step")} aria-valuetext={formatMessage("Step {current} of {total}",{current:index+1,total:last+1})}
              onChange={event => setStep(Number(event.target.value))} />
            <button className="icon" aria-label={t("Next")} title={t("Next")} disabled={index === last} onClick={() => setStep(index + 1)}><ChevronRight /></button>
            <button className="icon" aria-label={t("Last step")} title={t("Last step")} disabled={index === last} onClick={() => setStep(last)}><SkipForward /></button>
            <output>{index + 1} / {last + 1}</output>
          </div>
        </div>
        <div className="hr-log">
          <h3>{t("Action log")}</h3>
          <div className="hr-events" ref={list} aria-label={t("Replay steps")}>
            {data.frames.map((f, i) => {
              const {kind, player, amount: delta} = f.event;
              const selected = i === index;
              return (
                <button key={i} ref={selected ? current : undefined} aria-current={selected ? "step" : undefined}
                  className={kind === "street" || kind === "start" ? "hr-event hr-event-marker" : "hr-event"}
                  onClick={() => setStep(i)}>
                  {player && <strong title={player}>{player}</strong>}
                  <span>{eventName(f)}</span>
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
