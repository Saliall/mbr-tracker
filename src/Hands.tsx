import { useEffect, useState } from "react";
import {
  ArrowRight,
  ArrowDown,
  ArrowUp,
  ArrowDownUp,
  Play,
  Pause,
  SkipBack,
  SkipForward,
  RotateCcw,
  ChevronLeft,
  ChevronRight,
  Search,
  FileText,
} from "lucide-react";
import { desktop, call, example, type Hand, type ReplayData } from "./data";
import { fmt } from "./Analytics";
const suits: Record<string, string> = { h: "♥", s: "♠", c: "♣", d: "♦" };
export function Cards({ list }: { list: string[] }) {
  return (
    <div className="cards">
      {list.length
        ? list.map((c, i) => (
            <span key={i} className={"card " + c[1]}>
              {c[0]}
              <i>{suits[c[1]]}</i>
            </span>
          ))
        : "—"}
    </div>
  );
}
function time(s: string) {
  const [date, t] = s.split(" ");
  const [y, m, d] = date.split("/");
  return `${["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][+m - 1]} ${d}, ${y}  ${t}`;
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
  h.ev / h.bb,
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
        (typeof x === "string" ? x.localeCompare(String(y)) : x - Number(y)) *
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
        <h2>{all ? "Hand history" : "Recent hands"}</h2>
        {all ? (
          <div className="search ml-auto">
            <Search size={15} />
            <input
              placeholder="Hand ID, cards, position…"
              value={query}
              onChange={(e) => {
                go(0);
                search(e.target.value);
              }}
            />
          </div>
        ) : (
          <button className="link ml-auto" onClick={open}>
            View all hands <ArrowRight size={15} />
          </button>
        )}
      </div>
      <div className="overflow-x-auto">
        <table>
          <thead>
            <tr>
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
                    {name}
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
              <th />
            </tr>
          </thead>
          <tbody>
            {list.slice(offset, offset + size).map((h) => (
              <tr key={h.id} onClick={() => play(h)}>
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
                    title={`${fmt(v, 2, true)} chips${i ? " · " + h.ev_status : ""}`}
                    key={i}
                    className={v < 0 ? "negative" : v > 0 ? "positive" : ""}
                  >
                    {fmt(v / h.bb, 2, true)} BB
                  </td>
                ))}
                {all && (
                  <>
                    <td>{h.id}</td>
                    <td>{h.level}</td>
                    <td>${h.buyin}</td>
                    <td>{h.ev_status}</td>
                  </>
                )}
                <td>
                  <button className="play" aria-label={"Replay " + h.id}>
                    <Play size={11} fill="currentColor" />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!list.length && <div className="empty">No matching hands</div>}
      {all && (
        <div className="note">
          {fmt(list.length)} results · Latest 1,000 Rush hands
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
export function Replay({ hand: h, back }: { hand: Hand; back: () => void }) {
  const [data, load] = useState<ReplayData>(),
    [step, set] = useState(0),
    [playing, run] = useState(false),
    [raw, toggle] = useState(false),
    [error, fail] = useState("");
  useEffect(() => {
    if (desktop)
      call<ReplayData>("replay", h.id)
        .then(load)
        .catch((e) => fail(String(e)));
    else load(example(h));
  }, [h]);
  const actions = data?.actions || [],
    end = actions.length;
  useEffect(() => {
    if (!playing) return;
    if (step >= end) {
      run(false);
      return;
    }
    const timer = setTimeout(() => set(step + 1), 850);
    return () => clearTimeout(timer);
  }, [step, playing, end]);
  useEffect(() => {
    const active = document.querySelector<HTMLElement>(".events .current");
    if (active) {
      const parent = active.closest<HTMLElement>(".events")!;
      parent.scrollTop = active.offsetTop - parent.clientHeight / 2;
    }
  }, [step, raw]);
  const current = actions[step - 1],
    street = current?.[0] ?? -1,
    players =
      data?.seats?.map((s) => s.name) ??
      Array.from(new Set(actions.map((a) => a[1]))).sort((a) =>
        a === "Hero" ? -1 : 0,
      );
  function jump(i: number) {
    run(false);
    set(i);
  }
  if (!data) return <div className="empty">{error || "Loading…"}</div>;
  return (
    <section className="panel replay">
      <div className="panelhead">
        <button className="link" onClick={back}>
          <ChevronLeft size={16} /> Hands
        </button>
        <h2>{h.id}</h2>
        <button className="btn ml-auto" onClick={() => toggle(!raw)}>
          <FileText size={15} />
          {raw ? "Table" : "Source"}
        </button>
      </div>
      {raw ? (
        <pre>{data.raw}</pre>
      ) : (
        <>
          <div className="replayLayout">
            <div className="felt">
              <div className="center">
                <div className="muted">
                  {
                    ["Blinds & antes", "Preflop", "Flop", "Turn", "River"][
                      street + 1
                    ]
                  }
                </div>
                <Cards list={h.board.slice(0, street > 0 ? street + 2 : 0)} />
              </div>
              {players.map((name, i) => {
                const angle = (-Math.PI * 2 * i) / players.length;
                const seat = data.seats?.[i];
                const last = actions
                  .slice(0, step)
                  .reverse()
                  .find((a) => a[1] === name);
                return (
                  <div
                    key={name}
                    className={
                      "seat " +
                      (current?.[1] === name ? "acting " : "") +
                      (last?.[2] === "folds" ? "folded" : "")
                    }
                    style={{
                      left: 50 + 47 * Math.sin(angle) + "%",
                      top: 50 + 49 * Math.cos(angle) + "%",
                    }}
                  >
                    {(seat?.cards.length ? seat.cards : name === "Hero" ? h.cards : []).map(
              (c, i) => (
                <Cards key={i} list={[c]} />
              ),
            )}
                    <strong>{name}</strong>
                    {seat && (
                      <div className="muted">
                        {seat.position} · Start {fmt(seat.stack)}
                      </div>
                    )}
                    <div>
                      {last
                        ? last[2] + (last[3] ? " " + fmt(last[3]) : "")
                        : "—"}
                    </div>
                  </div>
                );
              })}
            </div>
            <div className="events">
              {actions.map(([st, name, action, value], i) => (
                <div key={i}>
                  {(i === 0 || actions[i - 1][0] !== st) && (
                    <h3>
                      {
                        ["Blinds & antes", "Preflop", "Flop", "Turn", "River"][
                          st + 1
                        ]
                      }
                    </h3>
                  )}
                  <button
                    className={step === i + 1 ? "current" : ""}
                    onClick={() => jump(i + 1)}
                  >
                    <span>{name}</span>
                    <span>{action}</span>
                    <b>{value ? fmt(value) : ""}</b>
                  </button>
                </div>
              ))}
            </div>
          </div>
          <div className="controls">
            <button
              className="icon"
              aria-label="Restart"
              onClick={() => jump(0)}
            >
              <RotateCcw />
            </button>
            <button
              className="icon"
              aria-label="Previous"
              disabled={!step}
              onClick={() => jump(step - 1)}
            >
              <SkipBack />
            </button>
            <button
              className="btn primary"
              aria-label="Play or pause"
              onClick={() => {
                if (step === end) set(0);
                run(!playing);
              }}
            >
              {playing ? <Pause /> : <Play />}
            </button>
            <button
              className="icon"
              aria-label="Next"
              disabled={step === end}
              onClick={() => jump(step + 1)}
            >
              <SkipForward />
            </button>
            <input
              type="range"
              min={0}
              max={end}
              value={step}
              onChange={(e) => jump(+e.target.value)}
            />
            {step} / {end}
          </div>
          <p className="note">
            {desktop
              ? "Amounts are action increments in chips."
              : "Synthetic action sequence · illustrative only, not a reconstruction."}
          </p>
        </>
      )}
    </section>
  );
}
