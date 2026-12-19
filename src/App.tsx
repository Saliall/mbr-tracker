import { DatabaseManager } from "./DatabaseManager";
import { Explorer } from "./Explorer";
import { useState, useEffect, type ReactNode } from "react";
import {
  LayoutDashboard,
  Zap,
  Trophy,
  Layers,
  SquarePlay,
  Workflow,
  Settings,
  Database,
  ChevronDown,
  CalendarDays,
  SlidersHorizontal,
  Upload,
  LockKeyhole,
  PanelLeftClose,
  PanelLeftOpen,
  Spade,
  X,
  Check,
  Download,
  Info,
  RefreshCw,
  Menu,
  FolderInput,
} from "lucide-react";
import {
  report,
  status as overview,
  date,
  positions,
  initial,
  desktop,
  call,
  engine,
  onProgress,
  type Filters,
  type Progress,
  type Report,
  type Hand,
} from "./data";
import { Metrics, Stats, Chart, StatTable, fmt } from "./Analytics";
import { Hands, Replay } from "./Hands";
const titles = [
  "Overview",
  "Rush",
  "Final Tables",
  "Hands",
  "Replayer",
  "Decision Analysis",
  "Settings",
];
const icons = [
  LayoutDashboard,
  Zap,
  Trophy,
  Layers,
  SquarePlay,
  Workflow,
  Settings,
];
const periods = [
  "All time",
  "Today",
  "Last 7 days",
  "Last 30 days",
  "Last 90 days",
  "Custom range",
];
function Modal({
  title,
  children,
  close,
}: {
  title: string;
  children: ReactNode;
  close: () => void;
}) {
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") close();
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [close]);
  return (
    <div
      className="overlay"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) close();
      }}
    >
      <div className="panel modal" role="dialog" aria-label={title}>
        <div className="panelhead">
          <h2>{title}</h2>
          <button className="icon ml-auto" aria-label="Close" onClick={close}>
            <X />
          </button>
        </div>
        <div className="modalbody">{children}</div>
      </div>
    </div>
  );
}
function FilterForm({
  value,
  choices,
  apply,
}: {
  value: Filters;
  choices: string[];
  apply: (f: Filters) => void;
}) {
  const [draft, set] = useState(value);
  const input = (key: keyof Filters, title: string, list?: string[]) => (
    <label>
      {title}
      {list ? (
        <select
          value={draft[key]}
          onChange={(e) => set({ ...draft, [key]: e.target.value })}
        >
          <option value="">All</option>
          {list.map((v) => (
            <option key={v} value={v}>
              {key === "buyin" ? "$" : ""}
              {v}
            </option>
          ))}
        </select>
      ) : (
        <input
          type={key.startsWith("date") ? "date" : "number"}
          step={key === "level" ? 1 : "any"}
          min="0"
          placeholder="Any"
          value={draft[key]}
          onChange={(e) => set({ ...draft, [key]: e.target.value })}
        />
      )}
    </label>
  );
  const invalid =
    (draft.date_from && draft.date_to && draft.date_from >= draft.date_to) ||
    (draft.min_bb && draft.max_bb && +draft.max_bb <= +draft.min_bb);
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        apply(draft);
      }}
    >
      <div className="inputs">
        {input("date_from", "Start date")}
        {input("date_to", "End date (exclusive)")}
        {input("position", "Position", [...positions, "UTG+1", "MP", "MP+1", "HJ", "BTN/SB"])}
        {input("buyin", "Buy-in", choices)}
        {input("min_bb", "Min effective BB")}
        {input("max_bb", "Max effective BB (excl.)")}
        {input("level", "Blind level")}
      </div>
      {invalid && <p className="negative">Check date and stack ranges.</p>}
      <div className="actions">
        <button type="button" className="btn" onClick={() => set(initial)}>
          Reset all
        </button>
        <button disabled={!!invalid} className="btn primary">
          Apply filters
        </button>
      </div>
    </form>
  );
}
export default function App() {
  const [page, go] = useState(0),
    [mini, collapse] = useState(false),
    [mobile, show] = useState(false),
    [popup, open] = useState(""),
    [filters, update] = useState(initial),
    [period, range] = useState(0),
    [data, load] = useState<Report>(),
    [hand, choose] = useState<Hand>(),
    [busy, status] = useState(""),
    [message, notify] = useState(""),
    [refresh, reload] = useState(0),
    [compact, density] = useState(localStorage.getItem("dense") === "1"),
    [progress, track] = useState<Progress>(),
    [meta, describe] = useState<Report>();
  useEffect(() => {
    const stop = onProgress((event) => {
      track(event);
      if ("reanalyzed" in event && event.reanalyzed === event.total) {
        track(undefined);
        describe(undefined);
      }
    });
    return () => {
      stop();
    };
  }, []);
  useEffect(() => {
    let active = true;
    overview().then((d) => active && describe(d)).catch(() => active && describe(undefined));
    return () => {
      active = false;
    };
  }, [refresh]);
  useEffect(() => {
    let active = true;
    status("Loading report…");
    report(filters)
      .then((d) => {
        if (active) load(d);
      })
      .catch((err) => {
        if (active) {
          load(undefined);
          notify(String(err));
        }
      })
      .finally(() => {
        if (active) status("");
      });
    return () => {
      active = false;
    };
  }, [filters, refresh]);
  function navigate(i: number, h?: Hand) {
    go(i);
    choose(h);
    show(false);
    open("");
    window.scrollTo(0, 0);
  }
  async function execute(action: "import" | "check") {
    if (!desktop) {
      open("import");
      return;
    }
    open("");
    status(
      action === "import"
        ? "Importing PokerCraft…"
        : "Checking upstream releases…",
    );
    try {
      if (action === "check") {
        const version = await call<string | null>("check");
        notify(
          version
            ? "New upstream release: " +
                version +
                " · Use the original Windows application to update."
            : "No newer compatible upstream release found.",
        );
      } else {
        const result = await call<[Record<string, number>, string[]] | null>(
          "import",
        );
        if (result) {
          notify(
            "PokerCraft import\n" +
              (Object.entries(result[0])
                .map(([k, v]) => `${k}: ${fmt(v)}`)
                .join(" · ") || "No recognizable hands found.") +
              "\n" +
              result[1].join("\n"),
          );
          reload((v) => v + 1);
        }
      }
    } catch (err) {
      notify(String(err));
    } finally {
      status("");
    }
  }
  function selectPeriod(i: number) {
    if (i === 5) {
      open("filters");
      return;
    }
    const d = new Date();
    d.setDate(d.getDate() - ([0, 1, 7, 30, 90][i] - 1));
    const tomorrow = new Date();
    tomorrow.setDate(tomorrow.getDate() + 1);
    update({
      ...filters,
      date_from: i ? date(d) : "",
      date_to: i ? date(tomorrow) : "",
    });
    range(i);
    open("");
  }
  const count = Object.entries(filters).filter(
    ([key, v]) => !key.startsWith("date") && v,
  ).length;
  const nav = (i: number) => {
    const Icon = icons[i];
    return (
      <button
        title={titles[i]}
        key={i}
        onClick={() => navigate(i)}
        className={"nav " + (page === i ? "active" : "")}
      >
        <Icon />
        <span>{titles[i]}</span>
        {i === 5 && <LockKeyhole className="lock" />}
      </button>
    );
  };
  const replay = hand ?? data?.rows[0],
    close = () => open(""),
    filterable = [0, 1, 2, 3].includes(page);
  const importer = (
    <button className="btn primary" onClick={() => execute("import")}>
      <Upload />
      Import hands
    </button>
  );
  const history = (all = false) => (
    <Hands
      key={JSON.stringify(filters) + refresh + page}
      rows={data!.rows}
      all={all}
      play={(h) => navigate(4, h)}
      open={() => navigate(3)}
    />
  );
  return (
    <div
      className={`shell ${mini ? "mini" : ""} ${mobile ? "mobile" : ""} ${compact ? "dense" : ""}`}
    >
      {mobile && <div className="mobilemask" onClick={() => show(false)} />}
      <aside>
        <button className="brand" onClick={() => navigate(0)}>
          <svg viewBox="0 0 40 42" aria-hidden="true">
            <path
              fill="currentColor"
              d="M20 1 36 17C45 27 33 38 24 31L20 27 16 31C7 38-5 27 4 17Z"
            />
            <path
              fill="var(--sidebar)"
              d="M9 28V15l11 9 11-9v13l-4-1v-4l-7 6-7-6v4Z"
            />
            <path fill="currentColor" d="m20 26 7 14H13Z" />
          </svg>
          <span>
            MBR <b>Tracker</b>
          </span>
        </button>
        <div className="navgroup">
          <h3>Workspace</h3>
          {[0, 1, 2].map(nav)}
        </div>
        <div className="navgroup">
          <h3>Analysis</h3>
          {[3, 4, 5].map(nav)}
        </div>
        <div className="grow" />
        <div className="bottom">
          {desktop && <DatabaseManager disabled={!!busy} />}
          {nav(6)}
          <button
            className="nav fold"
            title="Toggle sidebar"
            onClick={() => collapse(!mini)}
          >
            {mini ? <PanelLeftOpen /> : <PanelLeftClose />}
            <span>Collapse</span>
          </button>
        </div>
        <button
          className="profile"
          title="Profile settings"
          onClick={() => navigate(6)}
        >
          <div className="avatar">
            <Spade size={19} fill="currentColor" />
          </div>
          <span>
            Hero<small>{desktop ? (data?.database || "Local database") : "Demo profile"}</small>
          </span>
          <ChevronDown size={16} className="ml-auto muted" />
        </button>
      </aside>
      <main>
        <header>
          <button
            className="mobilebtn icon"
            onClick={() => show(true)}
            aria-label="Menu"
          >
            <Menu />
          </button>
          <h1>{titles[page]}</h1>
          {!desktop && (
            <button className="badge" onClick={() => open("demo")}>
              Demo data
            </button>
          )}
          <div className="grow" />
          <div className="toolbar">
            {filterable && (
              <>
                <div className="relative">
                  <button
                    className="btn"
                    onClick={() => open(popup === "date" ? "" : "date")}
                  >
                    <CalendarDays />
                    {periods[period]}
                    <ChevronDown size={14} />
                  </button>
                  {popup === "date" && (
                    <>
                      <div className="fixed inset-0 z-10" onClick={close} />
                      <div className="dropdown panel">
                        {periods.map((v, i) => (
                          <button key={v} onClick={() => selectPeriod(i)}>
                            {v}
                            {i === period && <Check size={15} />}
                          </button>
                        ))}
                      </div>
                    </>
                  )}
                </div>
                <button
                  className={"btn " + (count ? "selected" : "")}
                  onClick={() => open("filters")}
                >
                  <SlidersHorizontal />
                  Filters{count ? " · " + count : ""}
                </button>
              </>
            )}
            {page !== 6 && importer}
          </div>
        </header>
        {filterable && (count > 0 || period > 0) && (
          <div className="applied">
            {Object.entries(filters).map(
              ([k, v]) =>
                v && (
                  <span key={k}>
                    {k.replace("_", " ")}: {v}
                  </span>
                ),
            )}
            <button className="link" onClick={() => selectPeriodReset()}>
              Clear all <X size={14} />
            </button>
          </div>
        )}
        {meta?.needs && !progress && (
          <div className="migration">
            Stored hands were analyzed with an older schema. Reports stay
            unavailable until recalculation to v{meta.analysis} finishes.
          </div>
        )}
        {progress && (
          <div className="migration">
            <RefreshCw className="spin" size={16} />
            Recalculating stored hands for analysis schema v
            {data?.analysis ?? 3}: {fmt(progress.reanalyzed ?? 0)} /{" "}
            {fmt(progress.total ?? 0)}. Original histories are preserved; wait
            until it finishes.
          </div>
        )}
        {data ? (
          <div className="stack">
            {(page === 0 || (!desktop && page === 1)) && (
              <>
                <Metrics data={data} />
                {desktop && (
                  <div className="coverage">
                    Chips {fmt(data.summary.chips, 0, true)} · EV chips{" "}
                    {fmt(data.summary.ev, 2, true)} · Preliminary all-in EV ·
                    Partial or unresolved: {fmt(data.summary.unresolved || 0)} /{" "}
                    {fmt(data.summary.n)}
                  </div>
                )}
              </>
            )}
            {page === 0 && (
              <>
                <div className="dashboard">
                  <Chart data={data} />
                  <Stats data={data} open={() => navigate(1)} />
                </div>
                {history()}
              </>
            )}
            {desktop && (page === 1 || page === 2) && (
              <Explorer key={JSON.stringify([page, refresh, data.database])} stage={page === 1 ? "rush" : "final"} filters={filters} />
            )}
            {!desktop && page === 1 && <StatTable data={data} />}
            {page === 3 && history(true)}
            {page === 4 &&
              (replay ? (
                <Replay
                  key={replay.id}
                  hand={replay}
                  back={() => navigate(3)}
                />
              ) : (
                <div className="panel empty">No Rush hands to replay</div>
              ))}
            {!desktop && page === 2 && (
              <section className="panel" style={{ padding: 20, overflowX: "auto" }}>
                <h2>Final Tables · All stored Final hands</h2>
                {data.final?.total.n ? (
                  <table style={{ width: "100%", textAlign: "right", lineHeight: 2 }}>
                    <thead><tr>
                      {["Position", "Hands", "Chips", "EV chips", "BB/100", "EV BB/100", "Unresolved"].map(label =>
                        <th key={label}>{label}</th>)}
                    </tr></thead>
                    <tbody>
                      {Object.entries({ Total: data.final.total, ...data.final.positions }).map(([pos, row]) => (
                        <tr key={pos}>
                          <th>{pos}</th><td>{fmt(row.n)}</td><td>{fmt(row.chips)}</td>
                          <td>{fmt(row.chip_ev, 2)}</td>
                          <td>{row.bb100 == null ? "—" : fmt(row.bb100, 2)}</td>
                          <td>{row.evbb100 == null ? "—" : fmt(row.evbb100, 2)}</td>
                          <td>{fmt(row.unresolved)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                ) : <p>{desktop ? "No Final hands stored" : "Final reports require the desktop app"}</p>}
                <p>Known-card all-in EV. Unresolved includes partial coverage. Rush filters do not apply.</p>
              </section>
            )}
            {page === 5 && (
              <section className="panel unavailable">
                <LockKeyhole />
                <h2>{titles[page]} · Unavailable</h2>
                <p>
                  {"Decision EV, ICM and Mystery Bounty EV are not implemented. Known-card all-in EV is not decision EV."}
                </p>
                <button className="btn" onClick={() => navigate(0)}>
                  Back to overview
                </button>
              </section>
            )}
            {page === 6 && (
              <section className="panel settings">
                <div>
                  <Database />
                  <div>
                    <h2>{desktop ? "Local database" : "Demo database"}</h2>
                    <p>{data.path}</p>
                    <p>
                      Rush {fmt(data.totals.rush || 0)} · Final{" "}
                      {fmt(data.totals.final || 0)} · Unknown{" "}
                      {fmt(data.totals.unknown || 0)}
                    </p>
                  </div>
                  <button
                    className="btn ml-auto"
                    onClick={() => reload(refresh + 1)}
                  >
                    <RefreshCw />
                    Refresh
                  </button>
                </div>
                <div>
                  <FolderInput />
                  <div>
                    <h2>PokerCraft import</h2>
                    <p>Offline · TXT and ZIP · Desktop only</p>
                  </div>
                  <div className="ml-auto">{importer}</div>
                </div>
                <div>
                  <Layers />
                  <div>
                    <h2>Compact tables</h2>
                    <p>Reduce the height of data rows.</p>
                  </div>
                  <input
                    className="ml-auto"
                    type="checkbox"
                    aria-label="Compact tables"
                    checked={compact}
                    onChange={() => {
                      localStorage.setItem("dense", compact ? "0" : "1");
                      density(!compact);
                    }}
                  />
                </div>
                <div>
                  <Info />
                  <div>
                    <h2>
                      Engine · {data.engine || engine.core} · Analysis schema v
                      {data.analysis ?? 3}
                    </h2>
                    <p>
                      UI {engine.ui} · Release manifest lookup is informational;
                      this build never self-updates.
                    </p>
                  </div>
                  <button
                    className="btn ml-auto"
                    disabled={!desktop}
                    onClick={() => execute("check")}
                  >
                    Check for updates
                  </button>
                </div>
                {!desktop && (
                  <div>
                    <Download />
                    <div>
                      <h2>Desktop build</h2>
                      <p>
                        npm ci · npm run build · python desktop.py. Apply
                        interface.patch to main first.
                      </p>
                    </div>
                  </div>
                )}
              </section>
            )}
          </div>
        ) : (
          !busy && (
            <button className="btn" onClick={() => reload(refresh + 1)}>
              Retry
            </button>
          )
        )}
      </main>
      {popup === "filters" && (
        <Modal title="Filters" close={close}>
          <FilterForm
            value={filters}
            choices={data?.choices || []}
            apply={(f) => {
              if (
                f.date_from !== filters.date_from ||
                f.date_to !== filters.date_to
              )
                range(f.date_from || f.date_to ? 5 : 0);
              update(f);
              close();
            }}
          />
        </Modal>
      )}
      {(popup === "import" || popup === "demo") && (
        <Modal
          title={popup === "import" ? "Import hands" : "Demo data"}
          close={close}
        >
          <p>
            This browser preview uses synthetic hands and illustrative
            statistics. No private files are read or uploaded.
          </p>
          <p>
            To import PokerCraft TXT or ZIP files, build and run the desktop
            app. It uses the original parser and local SQLite database.
          </p>
          <div className="actions">
            <a className="btn primary" href="./MBR-Tracker.zip" download>
              <Download />
              Desktop source & guide
            </a>
          </div>
        </Modal>
      )}
      {message && (
        <Modal title="MBR Tracker" close={() => notify("")}>
          <pre>{message}</pre>
        </Modal>
      )}
      {busy && (
        <div className="overlay">
          <div className="panel loading">
            <RefreshCw className="animate-spin" size={17} />
            {busy}
          </div>
        </div>
      )}
    </div>
  );
  function selectPeriodReset() {
    update(initial);
    range(0);
  }
}
