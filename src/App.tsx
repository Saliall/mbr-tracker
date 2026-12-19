import { DatabaseManager } from "./DatabaseManager";
import { Explorer, History, ProfileWorkspace } from "./Explorer";
import { useState, useEffect, type ReactNode } from "react";
import { Database, Download, FolderInput, Info, Layers, RefreshCw, Spade, Upload, X } from "lucide-react";
import { report, status as overview, positions, initial, desktop, call, engine, onProgress,
  type Progress, type Report, type DesktopWorkspace } from "./data";
import { Metrics, Stats, Chart, fmt } from "./Analytics";
import { Hands, Replay } from "./Hands";
import { DecisionWorkbench } from "./DecisionWorkbench";
import { DecisionReview } from "./DecisionReview";
import { FilterBar } from "./FilterBar";
import { GraphWorkspace, handScope, StageOverview } from "./Graphs";
import { TournamentWorkspace } from "./Tournaments";
import "./desktop-workspace.css";

type ImportAudit = {found:number;imported:number;duplicates:number;rush:number;final:number;unknown:number;
  hand_errors:number;source_errors:number;stopped:boolean;reasons:Record<string,number>};
const importReason:Record<string,string> = {
  stage_unproven:"Not enough evidence for the stage",
  rush_between_confirmed_hands:"Rush continuity between confirmed hands",
  rush_continuity_and_pre_final_finish:"Continuous Rush history and known pre-Final finish",
  unsupported_header:"Unsupported hand or header", incomplete_hand:"Incomplete hand",
  invalid_hand:"Invalid hand history", conflicting_duplicate:"Conflicting record with the same hand ID",
  sqlite_stop:"Database stopped accepting writes"
};

const workspaces = ["Overview", "Graphs", "Positions", "Player Profile", "Tournaments", "Rush → Final", "Hands", "Replayer", "Decision Analysis", "Decision Review", "Settings"] as const;
type Page = (typeof workspaces)[number];
export type Stage = "rush" | "final";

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
export default function App() {
  const [page, go] = useState<Page>("Overview");
  const [stage, setStage] = useState<Stage>("rush");
  const [popup, open] = useState("");
  const [filters, update] = useState(initial);
  const [draft, setDraft] = useState(initial);
  const [response, load] = useState<{key:string; data?:Report|DesktopWorkspace; error?:string}>();
  const [analysisTarget, setAnalysisTarget] = useState<{id:string;action?:number}>();
  const [selected, choose] = useState<{id:string; from:Page; moment?:{action:number;street:string}}>();
  const [task, setTask] = useState("");
  const [message, notify] = useState("");
  const [refresh, reload] = useState(0);
  const [compact, density] = useState(localStorage.getItem("dense") === "1");
  const [progress, track] = useState<Progress>();
  const [metadata, describe] = useState<{revision:number; data:Report}>();
  const reportKey = JSON.stringify([refresh,filters]);
  const current = response?.key === reportKey ? response : undefined;
  const data = current?.data;
  const loading = !current;
  const meta = metadata?.revision === refresh ? metadata.data : undefined;

  useEffect(() => {
    const stop = onProgress(event => {
      track("reanalyzed" in event && event.reanalyzed !== event.total ? event : undefined);
      if ("reanalyzed" in event && event.reanalyzed === event.total) describe(undefined);
    });
    return () => { stop(); };
  }, []);
  useEffect(() => {
    let active = true;
    const controller=new AbortController();
    overview(controller.signal).then(d => { if (active) describe({revision:refresh,data:d}); }).catch(() => { if (active) describe(undefined); });
    return () => { active = false; controller.abort(); };
  }, [refresh]);
  useEffect(() => {
    let active = true;
    const controller=new AbortController();
    report(filters,controller.signal).then(
      data => { if (active) load({key:reportKey,data}); },
      error => { if (active) load({key:reportKey,error:String(error)}); },
    );
    return () => { active = false; controller.abort(); };
  }, [filters,reportKey]);

  function navigate(next: Page) {
    go(next);
    if (next !== "Replayer" || page !== "Replayer") choose(undefined);
    open("");
    window.scrollTo(0, 0);
  }
  function openReplay(id:string, handStage:string) {
    if (handStage === "rush" || handStage === "final") setStage(handStage);
    choose({id,from:page});
    go("Replayer");
    open("");
    window.scrollTo(0,0);
  }
  function changeStage(next:Stage) {
    if(next===stage) return;
    setStage(next);
    choose(undefined);
  }
  function refreshArchive() {
    choose(undefined);
    setAnalysisTarget(undefined);
    track(undefined);
    reload(value => value + 1);
  }
  function applyFilters(next: typeof initial) {
    choose(undefined);
    update(next);
  }
  async function exportDiagnostics() {
    if (task || !desktop) return;
    setTask("Exporting local diagnostics…");
    try {
      if (await call<boolean|"cancelled">("diagnostics") === true)
        notify("Diagnostic report saved locally. No hand histories, names or ranges are included.");
    } catch (error) { notify(String(error)); }
    finally { setTask(""); }
  }
  async function execute(action: "import" | "check") {
    if (task) return;
    if (!desktop) {
      open("import");
      return;
    }
    open("");
    setTask(
      action === "import"
        ? "Importing PokerCraft…"
        : "Checking upstream releases…",
    );
    try {
      if (action === "check") {
        const version = await call<{ tag: string } | null>("check");
        notify(
          version
            ? "New upstream release: " +
                version.tag +
                " · Use the original Windows application to update."
            : "No newer compatible upstream release found.",
        );
      } else {
        const result = await call<[Record<string, number>, string[], ImportAudit?] | null>("import");
        if (result) {
          const [counts, errors, audit] = result;
          const rows = audit
            ? [`Found: ${audit.found} · Imported: ${audit.imported}`,
               `rush: ${audit.rush} · final: ${audit.final} · Unknown stage: ${audit.unknown} · duplicates: ${audit.duplicates}`,
               `Rejected hands: ${audit.hand_errors} · Source issues: ${audit.source_errors}`,
               audit.stopped ? "Import stopped. Hands already saved are kept; the archive was not fully read." : "",
               ...Object.entries(audit.reasons).map(([k,v])=>`${importReason[k]??k}: ${v}`)]
            : [Object.entries(counts).map(([k,v])=>`${k}: ${fmt(v)}`).join(" · ") || "No recognizable hands found."];
          notify(["PokerCraft import",...rows,...errors].filter(Boolean).join("\n"));
          refreshArchive();
        }
      }
    } catch (err) {
      notify(String(err));
    } finally {
      setTask("");
    }
  }
  const close = () => open("");
  const appliedFilters = Object.entries(filters).filter(([,value])=>value);
  const scopeDescription = appliedFilters.map(([key,value])=>key.replace(/_/g," ") + ": " + value).join(" · ");
  const replay = selected ?? (stage === "rush" ? data?.rows[0] : undefined);
  const importer = <button className="btn primary" disabled={!!task} onClick={() => execute("import")}><Upload /> Import hands</button>;
  const history = (all = false) => data && <Hands key={JSON.stringify([filters, refresh, page])} rows={data.rows}
    all={all} play={h => openReplay(h.id, "rush")} open={() => navigate("Hands")} />;

  return (<div className={"desktop-workspace " + (compact ? "dense" : "")}>
    <div className="workspace-chrome">
      <div className="workspace-top">
        <button className="workspace-brand" onClick={() => navigate("Overview")} aria-label="MBR Tracker home">
          <span><Spade size={15} fill="currentColor" /></span> MBR <strong>Tracker</strong>
        </button>
        <div className="workspace-stages" role="group" aria-label="Game stage">
          <button type="button" aria-pressed={stage === "rush"} onClick={() => changeStage("rush")}>Rush</button>
          <button type="button" aria-pressed={stage === "final"} onClick={() => changeStage("final")}>Final</button>
        </div>
        <nav className="workspace-nav" aria-label="Workspace">
          {workspaces.map(tab => <button key={tab} type="button" aria-current={page === tab ? "page" : undefined}
            title={tab} onClick={() => navigate(tab)}>{tab}</button>)}
        </nav>
        <div className="workspace-actions">
          {desktop ? <DatabaseManager disabled={!!task} onActiveChange={refreshArchive} /> : <button className="badge" onClick={() => open("demo")}>Demo data</button>}
          {importer}
        </div>
      </div>
      <FilterBar draft={draft} setDraft={setDraft} applied={filters} choices={data?.choices ?? meta?.choices ?? []}
        positionChoices={[...positions,"UTG+1","MP","MP+1","HJ","BTN/SB"]}
        apply={applyFilters} clear={() => {setDraft(initial);applyFilters(initial);}} />
    </div>
    <main className="workspace-main">
      <div className="workspace-title">
        <h1>{page}</h1>
        <span className="workspace-stage-tag">{page === "Tournaments" || page === "Rush → Final" ? "Both stages" : stage === "rush" ? "Rush" : "Final"}</span>
        <span className="workspace-database" title={data?.database}>{desktop ? data?.database ?? "Local database" : "Browser preview"}</span>
        {appliedFilters.length > 0 && <span className="workspace-scope" title={scopeDescription}>{appliedFilters.length} active filters</span>}
        {(task || loading) && <span className="workspace-busy" role="status">{task || "Loading report…"}</span>}
      </div>
      {meta?.needs && !progress && <div className="migration">Stored hands need recalculation to schema v{meta.analysis}.</div>}
      {progress && <div className="migration"><RefreshCw className="spin" size={16}/> Recalculating stored hands: {fmt(progress.reanalyzed ?? 0)} / {fmt(progress.total ?? 0)}.</div>}
      {data ? <div className="stack workspace-page" data-page={page}>
        {page === "Overview" && (desktop ? <>
          <StageOverview key={JSON.stringify([stage, refresh, data.database])} stage={stage} filters={filters}
            openPositions={() => navigate("Positions")} />
          {stage === "rush" && history()}
        </> : stage === "rush" && "summary" in data ? <>
          <Metrics data={data} />
          <div className="dashboard"><Chart data={data} /><Stats data={data} open={() => navigate("Positions")} /></div>
          {history()}
        </> : <p className="empty panel">Final reports require the desktop app.</p>)}
        {page === "Graphs" && (desktop ?
          <GraphWorkspace key={JSON.stringify([stage, refresh, data.database])} stage={stage} filters={filters} />
          : stage === "rush" && "summary" in data ? <div className="desktop-graph"><Chart data={data} /></div>
          : <p className="empty panel">Final graphs require the desktop app.</p>)}
        {page === "Positions" && (desktop ? <Explorer key={JSON.stringify([stage, refresh, data.database])} stage={stage} filters={filters} openReplay={openReplay} />
          : <p className="empty panel">Detailed position reports require the desktop app.</p>)}
        {page === "Player Profile" && (desktop ? <ProfileWorkspace key={JSON.stringify([stage, refresh, data.database])}
          stage={stage} filters={filters} openReplay={openReplay} /> : <p className="empty panel">Player Profile requires the desktop app.</p>)}
        {(page === "Tournaments" || page === "Rush → Final") && (desktop ?
          <TournamentWorkspace key={JSON.stringify([page,filters.date_from,filters.date_to,filters.buyin,refresh,data.database])}
            mode={page === "Tournaments" ? "index" : "flow"} filters={filters} openReplay={openReplay} />
          : <p className="empty panel">Tournament reports require the desktop app.</p>)}
        {page === "Hands" && (stage === "rush" ? <div className="tracker-hands">{history(true)}</div> : desktop ?
          <section className="panel tracker-hands"><History key={JSON.stringify([filters,refresh,data.database])} query={handScope("final",filters)} openReplay={openReplay} /></section>
          : <p className="empty panel">Final hands require the desktop app.</p>)}
        {page === "Replayer" && (
          <Replay key={JSON.stringify([replay?.id,stage,refresh,data.database])} hand={replay} moment={selected?.moment}
            backLabel={selected?.from ?? "Hands"} back={() => navigate(selected?.from ?? "Hands")}
            onAnalyze={(id,action)=>{setAnalysisTarget({id,action}); navigate("Decision Analysis");}} />
        )}
        {page === "Decision Analysis" && <DecisionWorkbench key={refresh} initial={analysisTarget} />}
        {page === "Decision Review" && <DecisionReview key={JSON.stringify([refresh,filters])} filters={filters}
          replay={(id,action,street)=>{setStage("final");choose({id,from:"Decision Review",moment:{action,street}});go("Replayer");}} />}
        {page === "Settings" && <section className="panel settings">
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
                    onClick={refreshArchive}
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
                {desktop && <div>
                    <Info />
                    <div><h2>Local diagnostics</h2><p>Export bounded application timings and error categories. Nothing is sent online.</p></div>
                    <button className="btn ml-auto" disabled={!!task} onClick={exportDiagnostics}>Export diagnostics</button>
                </div>}
                {!desktop && (
                  <div>
                    <Download />
                    <div>
                      <h2>Desktop build</h2>
                      <p>
                        npm ci · npm run build · python desktop.py.
                      </p>
                    </div>
                  </div>
                )}
              </section>}
      </div> : current?.error && <section className="panel analysis-toolbar" role="alert">
        <p>{current.error}</p><button className="btn" onClick={refreshArchive}>Retry</button>
      </section>}
    </main>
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
        </Modal>
      )}
      {message && (
        <Modal title="MBR Tracker" close={() => notify("")}>
          <pre>{message}</pre>
        </Modal>
      )}
      {task && (
        <div className="overlay">
          <div className="panel loading">
            <RefreshCw className="animate-spin" size={17} />
            {task}
          </div>
        </div>
      )}
    </div>
  );
}
