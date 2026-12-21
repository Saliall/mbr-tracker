import {version as uiVersion} from "../package.json";
import type {Research} from "./ResearchFilters";
import {getLanguage,onLanguageChange} from "./i18n";
export type Hand = {
  id: string;
  played: string;
  position: string;
  effective_bb: number;
  cards: string[];
  board: string[];
  net: number;
  ev: number | null;
  bb: number;
  ev_status: string | null;
  buyin: string;
  level: number;
};
export type Stat = { stat: string; hits: number; opps: number };
export type Point = [number, number, number | null];
type FinalRow = {
  n: number;
  chips: number;
  chip_ev: number;
  bb100: number | null;
  evbb100: number | null;
  unresolved: number;
};
export type Report = {
  final?: { total: FinalRow; positions: Record<string, FinalRow> };
  volume: number[];
  rows: Hand[];
  stats: Stat[];
  summary: {
    n: number;
    chips: number;
    ev: number | null;
    bb100: number | null;
    evbb100: number | null;
    unresolved: number | null;
    missing_numeric?:number; missing_status?:number;
  };
  choices: string[];
  blind_sizes?:Record<"rush"|"final",number[]>;
  graph: Point[];
  totals: Record<string, number>;
  path: string;
  database?: string;
  database_id?:number;
  needs?: boolean;
  analysis?: number;
  engine?: string;
};
export type DesktopWorkspace = Pick<Report,"rows"|"choices"|"blind_sizes"|"totals"|"path"|"database"|"database_id"|"needs"|"analysis"|"engine">;
export const positions = ["UTG", "CO", "BTN", "SB", "BB"];
export const initial = {
  position: "",
  min_bb: "",
  max_bb: "",
  buyin: "",
  date_from: "",
  date_to: "",
  level: "",
  bb_from:"",
  bb_to:"",
  research: {} as Research,
};
export type Filters = typeof initial;
export const desktop = location.hash === "#desktop" || "qt" in window;
export type Progress = { reanalyzed?: number; total?: number; imported?: number; import_phase?: string; processed?: number; duplicates?: number; errors?: number; elapsed?: number };
interface Bridge {
  send: (message: string) => void;
  result: { connect: (fn: (msg: string) => void) => void };
  progress: { connect: (fn: (msg: string) => void) => void };
}
let serial = 0;
let connection: Promise<Bridge> | undefined;
function connect() {
  return new Promise<Bridge>((resolve, reject) => {
    const script = document.createElement("script");
    script.src = "qrc:///qtwebchannel/qwebchannel.js";
    let done = false;
    const finish = (bridge?: Bridge) => {
      if (done) return;
      done = true;
      clearTimeout(timer);
      if (bridge) resolve(bridge);
      else {
        script.remove();
        reject(Error("Qt WebChannel not available"));
      }
    };
    const timer = setTimeout(finish, 6000);
    script.onerror = () => finish();
    script.onload = () => {
      const host = window as unknown as {
        qt: { webChannelTransport: unknown };
        QWebChannel: new (
          t: unknown,
          cb: (ch: { objects: { tracker: Bridge } }) => void,
        ) => unknown;
      };
      if (!host.QWebChannel || !host.qt) { finish(); return; }
      new host.QWebChannel(host.qt.webChannelTransport, (ch) => {
        if (done) return;
        const b = ch.objects.tracker;
        if (!b) { finish(); return; }
        b.progress?.connect((message) => listeners.forEach((fn) => fn(JSON.parse(message))));
        b.result.connect((message) => {
          const [id, data, error, sent] = JSON.parse(message);
          if (typeof sent === "number") {
            const harness = globalThis as typeof globalThis & {mbrSoakBridge?: (ms:number)=>void};
            harness.mbrSoakBridge?.(Math.max(0,Date.now()-sent));
          }
          callbacks.get(id)?.(data, error);
          callbacks.delete(id);
        });
        const publishLocale=()=>b.send(JSON.stringify([++serial,"ui_locale",{language:getLanguage()}]));
        publishLocale();
        onLanguageChange(publishLocale);
        finish(b);
      });
    };
    document.head.append(script);
  });
}
const listeners = new Set<(event: Progress) => void>();
const callbacks = new Map<number, (data: unknown, error: string) => void>();
export function onProgress(fn: (event: Progress) => void) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}
export const engine = { ui: uiVersion, core: "0.1.0-alpha.2.1" };
export function status(signal?: AbortSignal) {
  return desktop
    ? call<Report>("status", null, signal)
    : Promise.resolve({
        ...demoReport(initial),
        needs: false,
        analysis: 3,
        engine: engine.core,
      });
}
const abortError = () => new DOMException("Request superseded", "AbortError");
export async function call<T>(type: string, payload: unknown = null, signal?: AbortSignal) {
  if (!desktop) throw Error("Desktop only");
  if (signal?.aborted) throw abortError();
  const pending = connection ??= connect();
  let bridge: Bridge;
  try { bridge = await pending; }
  catch (error) {
    if (connection === pending) connection = undefined;
    throw error;
  }
  if (signal?.aborted) throw abortError();
  if (callbacks.size >= 64) throw Error("Too many active desktop requests");
  const id = ++serial;
  const message = JSON.stringify([id, type, payload]);
  if (message.length > 1024 * 1024) throw Error("Desktop request is too large");
  return new Promise<T>((resolve, reject) => {
    const clean = () => {
      callbacks.delete(id);
      signal?.removeEventListener("abort", cancel);
    };
    function cancel() {
      clean();
      reject(abortError());
      try { bridge.send(JSON.stringify([++serial, "cancel_request", {request: id}])); }
      catch { /* The abandoned request must not be reattached. */ }
    }
    callbacks.set(id, (value, err) => {
      clean();
      if (err) reject(Error(err));
      else resolve(value as T);
    });
    signal?.addEventListener("abort", cancel, {once:true});
    try { bridge.send(message); }
    catch (error) { clean(); reject(error); }
  });
}
export function report(filters: Filters, signal?: AbortSignal) {
  const {research: _research,...base}=filters;
  const f = {
    ...base,
    date_from: filters.date_from.replace(/-/g, "/"),
    date_to: filters.date_to.replace(/-/g, "/"),
  };
  return desktop ? call<DesktopWorkspace>("report", {...f, ui_shell:true, shell_lite:true}, signal) : Promise.resolve(demoReport(f));
}
export function date(d: Date) {
  return [
    d.getFullYear(),
    String(d.getMonth() + 1).padStart(2, "0"),
    String(d.getDate()).padStart(2, "0"),
  ].join("-");
}
const buyins = ["0.25", "1", "3", "10", "25"];
let samples: Hand[] = [];
function demoHands() {
  let seed = 1562;
  const rand = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  const end = new Date();
  end.setHours(21, 46, 32, 0);
  const deck = "shdc"
    .split("")
    .flatMap((s) => "23456789TJQKA".split("").map((r) => r + s));
  const first = [
    "As Kh Ah 7d 2c Ks 9h",
    "Qd Qc 9c Js Kd 4h 2s",
    "Th 9h 8h 7c 6d",
    "Ac 5s",
    "Kd Jh Jc 3d 8s 2c",
  ];
  const trend = [
    0, 35, 12, 165, 210, 120, 200, 172, 310, 355, 485, 410, 540, 520, 450, 610,
    685, 640, 750, 820, 740, 695, 790, 915, 890, 1040, 1010, 920, 1090, 1190,
    1150, 1285,
  ];
  const total = 12480;
  let previous = 0,
    prevEv = 0,
    noise = 0,
    evNoise = 0;
  return Array.from({ length: total }, (_, i) => {
    const j = total - i - 1;
    const x = ((i + 1) / total) * (trend.length - 1),
      k = Math.floor(x);
    const t = trend[k] + ((trend[k + 1] ?? trend[k]) - trend[k]) * (x - k);
    noise = noise * 0.994 + (rand() - 0.5) * 8;
    evNoise = evNoise * 0.995 + (rand() - 0.5) * 4;
    const value = Math.round((t + noise) * 100),
      adjusted = Math.round(
        (t * 0.82 + evNoise + 65 * Math.sin(x * 0.6)) * 100,
      );
    const net = [1840, -625, 920, -100, 350][j] ?? value - previous,
      ev = [1465, -625, 920, -100, 350][j] ?? adjusted - prevEv;
    previous = value;
    prevEv = adjusted;
    const pack = deck.slice();
    const cards =
      first[j]?.split(" ") ??
      Array.from(
        { length: rand() < 0.25 ? 2 : rand() < 0.6 ? 7 : 5 },
        () => pack.splice(Math.floor(rand() * pack.length), 1)[0],
      );
    const when = new Date(+end - j * 193000 - 6000000 * (1 - Math.cos(j / 95)));
    return {
      id: "BR" + (4278612950 - j),
      played:
        date(when).replace(/-/g, "/") + " " + when.toTimeString().slice(0, 8),
      position: ["BTN", "BB", "CO", "SB", "UTG"][j % 5],
      effective_bb: Math.round((21 + rand() * 60) * 10) / 10,
      cards: cards.slice(0, 2),
      board: cards.slice(2),
      net,
      ev,
      bb: 100,
      ev_status: "illustrative",
      level: 1 + Math.floor(rand() * 6),
      buyin: buyins[Math.floor(rand() * 5)],
    };
  });
}
function demoReport(f: Omit<Filters,"research">): Report {
  if (!samples.length) samples = demoHands();
  const rows = samples.filter(
    (h) =>
      (!f.position || h.position === f.position) &&
      (!f.buyin || h.buyin === f.buyin) &&
      (!f.level || h.level === +f.level) &&
      (!f.bb_from||h.bb>=+f.bb_from)&&(!f.bb_to||h.bb<=+f.bb_to)&&
      (!f.min_bb || h.effective_bb >= +f.min_bb) &&
      (!f.max_bb || h.effective_bb < +f.max_bb) &&
      (!f.date_from || h.played >= f.date_from) &&
      (!f.date_to || h.played < f.date_to),
  );
  const n = rows.length;
  let chips = 0,
    ev = 0;
  const graph: Point[] = [[0, 0, 0]];
  rows.forEach((h, i) => {
    chips += h.net;
    ev += h.ev!;
    if ((i + 1) % Math.max(1, Math.floor(n / 900)) === 0 || i === n - 1)
      graph.push([i + 1, chips / 100, ev / 100]);
  });
  const stats = Object.entries({
    VPIP: 26.4,
    PFR: 20.8,
    "3bet": 9.2,
    "Flop cbet": 64.7,
    WTSD: 28.5,
    W$SD: 53.6,
    RFI: 34.6,
    "4bet": 12.2,
    "Fold vs 3bet": 48.1,
    WWSF: 42.5,
    "Check raise": 6.8,
    Push: 5.8,
    Limp: 3.1,
  }).map(([stat, v], i) => {
    const opps = Math.floor(n * (i < 2 ? 0.96 : 0.35));
    return {
      stat,
      opps,
      hits: Math.round(
        (opps *
          (v +
            ((n % 13) - 0) * 0.11 +
            (f.position ? positions.indexOf(f.position) - 2 : 0))) /
          100,
      ),
    };
  });
  const counts = new Map<string, number>();
  for (const h of rows) {
    const day = h.played.slice(0, 10);
    counts.set(day, (counts.get(day) || 0) + 1);
  }
  return {
    volume: Array.from(counts.values()).slice(-45),
    path: "Synthetic data · not saved",
    choices: buyins,
    blind_sizes:{rush:[...new Set(samples.map(h=>h.bb))].sort((a,b)=>a-b),final:[]},
    summary: {
      n,
      chips,
      ev,
      bb100: chips / (n || 1),
      evbb100: ev / (n || 1),
      unresolved: 0,
    },
    graph,
    stats: stats.filter((s) => s.opps),
    rows: rows.reverse().slice(0, 1000),
    totals: { rush: samples.length },
    engine: engine.core,
  };
}
