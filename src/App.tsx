import {QuickStudy} from "./QuickStudy";
import {Activity as Retained} from "react";
import {StudyArea} from "./Study";
import {Compare,type Sample} from "./Compare";
import {LeakProvider,LeakWorkspace} from "./LeakTracker";
import {StatTooltipLayer} from "./StatInfo";
import UpdateSettings from "./UpdateSettings";
import {t,formatMessage,localError,useLanguage,setLanguage,type Language} from "./i18n";
import { DatabaseManager } from "./DatabaseManager";
import { History, ProfileWorkspace, type ReplaySelection } from "./Explorer";
import {PositionsStacks} from "./StackWorkspace";
import { useState, useEffect, type ReactNode } from "react";
import { Database, Download, FolderInput, Info, Layers, RefreshCw, Spade, Upload, X } from "lucide-react";
import { report, status as overview, positions, initial, desktop, call, engine, onProgress,
  type Progress, type Report, type DesktopWorkspace } from "./data";
import { Metrics, Stats, Chart, fmt } from "./Analytics";
import { Hands, Replay } from "./Hands";
import {FloatingReplay} from "./FloatingReplay";
import { DecisionWorkbench } from "./DecisionWorkbench";
import { DecisionReview } from "./DecisionReview";
import { FilterBar } from "./FilterBar";
import { researchCount } from "./ResearchFilters";
import { GraphWorkspace, handScope, StageOverview } from "./Graphs";
import {SessionsWorkspace} from "./Sessions";
import { TournamentWorkspace } from "./Tournaments";
import "./desktop-workspace.css";

type ImportAudit = {reclassified_existing?:number;found:number;imported:number;duplicates:number;rush:number;final:number;unknown:number;
  hand_errors:number;source_errors:number;tournament_summaries?:number;stopped:boolean;reasons:Record<string,number>};
const importReason:Record<string,string> = {
  stage_unproven:"Not enough evidence for the stage",
  rush_between_confirmed_hands:"Rush continuity between confirmed hands",
  rush_continuity_and_pre_final_finish:"Continuous Rush history and known pre-Final finish",
  rush_verified_by_tournament_summary:"Rush confirmed by the original tournament summary",
  invalid_tournament_summary:"Invalid tournament summary",
  conflicting_tournament_summary:"Conflicting tournament summaries",
  unsupported_header:"Unsupported hand or header", incomplete_hand:"Incomplete hand",
  invalid_hand:"Invalid hand history", conflicting_duplicate:"Conflicting record with the same hand ID",
  sqlite_stop:"Database stopped accepting writes"
};

const isReport=(data:Report|DesktopWorkspace):data is Report=>"summary" in data;
const workspaces = ["Overview", "Graphs", "Sessions", "Positions", "Player Profile", "Tournaments", "Rush → Final", "Hands", "Decision Analysis", "Decision Review", "Leak Tracker", "Settings"] as const;
type Page = (typeof workspaces)[number];
function Workspace({active,children}:{active:boolean;children:ReactNode}){
 const [visited,remember]=useState(active);
 useEffect(()=>{if(active)remember(true);},[active]);
 return active||visited?<Retained mode={active?"visible":"hidden"}><div className="retained-page">{children}</div></Retained>:null;
}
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
          <button className="icon ml-auto" aria-label={t("Close")} onClick={close}>
            <X />
          </button>
        </div>
        <div className="modalbody">{children}</div>
      </div>
    </div>
  );
}
export default function App() {
  const lang=useLanguage();
  useEffect(()=>{document.documentElement.lang=lang},[lang]);
  const [page, go] = useState<Page>("Overview");
  const [leakTarget,setLeakTarget]=useState<string>();
  const [baseline,capture]=useState<Sample>();
  const [comparing,compare]=useState(false);
  const [collapsed,collapse]=useState(false);
  const [stage, setStage] = useState<Stage>("rush");
  const [popup, open] = useState("");
  const [filters, update] = useState(initial);
  const [draft, setDraft] = useState(initial);
  const [response, load] = useState<{key:string; data?:Report|DesktopWorkspace; error?:string}>();
  const [analysisTarget, setAnalysisTarget] = useState<{id:string;action?:number}>();
  const [selected, choose] = useState<{id:string; from:Page; selection?:ReplaySelection; moment?:{action:number;street:string};scroll?:number}>();
  const [analysisFromReplay,setAnalysisFromReplay] = useState(false);
  const [task, setTask] = useState("");
  const [importing, setImporting] = useState(false);
  const [importProgress, setImportProgress] = useState<Progress>();
  const [cancelling,setCancelling]=useState(false);
  const [message, notify] = useState("");
  const [refresh, reload] = useState(0);
  const [compact, density] = useState(localStorage.getItem("dense") === "1");
  const [progress, track] = useState<Progress>();
  const [metadata, describe] = useState<{revision:number; data:Report}>();
  const {research: _research,...baseFilters}=filters;
  const reportKey = JSON.stringify([refresh,baseFilters]);
  const current = response?.key === reportKey ? response : undefined;
  // Desktop reports only supply the shell. Keep workspaces mounted while the
  // next filter request runs, but never reuse metadata across archive changes.
  const sameArchive=response?.key.startsWith("["+refresh+",");
  const data=current?.data??(desktop&&!current&&sameArchive?response?.data:undefined);
  const canCompare=desktop&&["Overview","Graphs","Hands","Player Profile","Positions"].includes(page);
  const sample={stage,filters};
  const loading = !current;
  const meta = metadata?.revision === refresh ? metadata.data : undefined;

  useEffect(() => {
    const stop = onProgress(event => {
      if(event.import_phase){setImportProgress(event);return;}
      if("reanalyzed" in event)track(event.reanalyzed !== event.total ? event : undefined);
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
  }, [reportKey]);

  function navigate(next: Page) {
    go(next);
    compare(false);
    setAnalysisFromReplay(false);

    open("");
    window.scrollTo(0, 0);
  }
  function openReplay(id:string, handStage:string, selection?:ReplaySelection) {
    void handStage;
    window.dispatchEvent(new Event("mbr-clear-tooltip"));
    choose({id,from:page,selection});
    setAnalysisFromReplay(false);
    open("");
  }
  const source=selected?.from;

  const [inspectOverview,setInspectOverview]=useState(false);
  const [inspectGraph,setInspectGraph]=useState(false);
  const showSource=(p:Page)=>page===p||source===p;
  const finalOnly=page==="Decision Analysis"||page==="Decision Review";
  function changeStage(next:Stage) {
    if(finalOnly && next==="rush")navigate("Overview");
    if(next===stage) return;
    setStage(next);
  }
  function refreshArchive() {
    choose(undefined);
    capture(undefined);compare(false);
    setAnalysisTarget(undefined);
    track(undefined);
    reload(value => value + 1);
  }
  function applyFilters(next: typeof initial) {
    update(next);
  }
  async function exportDiagnostics() {
    if (task || importing || !desktop) return;
    setTask(t("Exporting local diagnostics…"));
    try {
      if (await call<boolean|"cancelled">("diagnostics") === true)
        notify(t("Diagnostic report saved locally. No hand histories, names or ranges are included."));
    } catch (error) { notify(localError(error)); }
    finally { setTask(""); }
  }
  async function execute(action: "import" | "check") {
    if (task || importing) return;
    if (!desktop) {
      open("import");
      return;
    }
    open("");
    if(action==="import"){setImporting(true);setImportProgress(undefined);setCancelling(false);}
    else setTask(t("Checking upstream releases…"));
    try {
      if (action === "check") {
        const version = await call<{ tag: string } | null>("check");
        notify(
          version
            ? t("New upstream release:") + " " +
                version.tag +
                " "+t("· Use the original Windows application to update.")
            : t("No newer compatible upstream release found."),
        );
      } else {
        const result = await call<[Record<string, number>, string[], ImportAudit?] | null>("import");
        if (result) {
          const [counts, errors, audit] = result;
          const rows = audit
            ? [formatMessage("Found: {found} · Imported: {imported}",audit),
               formatMessage("rush: {rush} · final: {final} · Unknown stage: {unknown} · duplicates: {duplicates}",audit),
               formatMessage("Rejected hands: {rejected} · Source issues: {sources}",{rejected:audit.hand_errors,sources:audit.source_errors}),
               audit.tournament_summaries ? formatMessage("Tournament summaries read: {count}",{count:audit.tournament_summaries}) : "",
               audit.reclassified_existing ? formatMessage("Previously imported hands reclassified: {count}",{count:audit.reclassified_existing}) : "",
               audit.stopped ? t("Import stopped. Hands already saved are kept; the archive was not fully read.") : "",
               ...Object.entries(audit.reasons).map(([k,v])=>`${t(importReason[k]??k)}: ${v}`)]
            : [Object.entries(counts).map(([k,v])=>`${k}: ${fmt(v)}`).join(" · ") || t("No recognizable hands found.")];
          notify([t("PokerCraft import"),...rows,...errors].filter(Boolean).join("\n"));
          refreshArchive();
        }
      }
    } catch (err) {
      notify(localError(err));
    } finally {
      setTask("");setImporting(false);setCancelling(false);
    }
  }
  const close = () => open("");
  const appliedFilters = Object.entries(baseFilters).filter(([,value])=>value);
  const researchFilters=researchCount(filters.research);
  const scopeDescription = appliedFilters.map(([key,value])=>key.replace(/_/g," ") + ": " + value).join(" · ");

  const importer = <button className="btn primary" aria-label={t("Import hands")} title={t("Import hands")} disabled={!!task||importing} onClick={() => execute("import")}><Upload /> {t("Import hands")}</button>;
  const history = (all = false) => data && <Hands key={JSON.stringify([filters, refresh, page])} rows={data.rows}
    all={all} play={h => openReplay(h.id, "rush")} open={() => navigate("Hands")} />;

  return (<LeakProvider db={data?.database_id} refresh={refresh} blocked={!desktop||importing||!data}><div lang={lang} className={"desktop-workspace " + (compact ? "dense" : "")}>
    <StatTooltipLayer/>
    <div className="workspace-chrome">
      <div className="workspace-top">
        <button className="workspace-brand" onClick={() => navigate("Overview")} aria-label={t("MBR Tracker home")}>
          <span><Spade size={15} fill="currentColor" /></span> MBR <strong>Tracker</strong>
        </button>
        <div className="workspace-stages" role="group" aria-label={t("Game stage")}>
          <button type="button" aria-pressed={stage === "rush"&&!finalOnly} onClick={() => changeStage("rush")}>Rush</button>
          <button type="button" aria-pressed={stage === "final"||finalOnly} onClick={() => changeStage("final")}>Final</button>
        </div>
        <nav className="workspace-nav" aria-label={t("Workspace")}>
          {workspaces.map(tab => <button key={tab} type="button" aria-current={page === tab ? "page" : undefined}
            data-workspace={tab} title={t(tab==="Positions"?"Positions & Stacks":tab)} onClick={() => navigate(tab)}>{t(tab==="Positions"?"Positions & Stacks":tab)}</button>)}
        </nav>
        <div className="workspace-actions">
          {desktop ? <DatabaseManager disabled={!!task||importing} onActiveChange={refreshArchive} /> : <button className="badge" onClick={() => open("demo")}>{t("Demo data")}</button>}
          {importer}
        </div>
      </div>
      <div hidden={collapsed||page==="Sessions"||page==="Leak Tracker"}><FilterBar stage={finalOnly?"final":stage} changeStage={changeStage} draft={draft} setDraft={setDraft} applied={filters} choices={data?.choices ?? meta?.choices ?? []}
        blindSizes={(data?.blind_sizes??meta?.blind_sizes)?.[finalOnly?"final":stage]??[]} positionChoices={[...positions,"UTG+1","MP","MP+1","HJ","BTN/SB"]}
        apply={applyFilters} clear={() => {setDraft(initial);applyFilters(initial);}} /></div>
    </div>
    <main className="workspace-main">
      <div className="workspace-title">
        <h1>{t(page==="Positions"?"Positions & Stacks":page)}</h1>
        <span className="workspace-stage-tag">{page === "Tournaments" || page === "Rush → Final" || page==="Leak Tracker" ? t("Both stages") : (page === "Decision Analysis" || page === "Decision Review") ? "Final" : stage === "rush" ? "Rush" : "Final"}</span>
        <span className="workspace-database" title={data?.database}>{desktop ? data?.database ?? t("Local database") : t("Browser preview")}</span>
        {page!=="Sessions"&&appliedFilters.length+researchFilters > 0 && <span className="workspace-scope" title={scopeDescription}>{appliedFilters.length+researchFilters} {t("active filters")}</span>}
        {page!=="Sessions"&&page!=="Leak Tracker"&&<button className="btn scope-toggle" onClick={()=>collapse(!collapsed)} aria-expanded={!collapsed}>{t(collapsed?"Show filters":"Hide filters")}</button>}
        {canCompare&&<div className="sample-actions">
         <button className="btn" title={t("Use applied global filters as sample A")} onClick={()=>{capture(sample);compare(true);}}>{t(baseline?"Replace A":"Set A")}</button>
         {baseline&&<>
          <button className="btn" aria-pressed={comparing} onClick={()=>compare(!comparing)}>{t("Compare A / B")}</button>
          <button className="btn" onClick={()=>{capture(sample);changeStage(baseline.stage);setDraft(baseline.filters);applyFilters(baseline.filters);}}>{t("Swap A / B")}</button>
          <button className="btn" aria-label={t("Clear comparison")} onClick={()=>{capture(undefined);compare(false);}}>×</button>
         </>}
        </div>}
        {(task || loading) && <span className="workspace-busy" role="status">{task || t("Loading report…")}</span>}
      </div>
      {importing && <div className="import-strip" role="status" data-importing="true">
        <RefreshCw size={17} className="spin"/>
        <div className="import-info">
          <strong>{lang==="ru"?"Импорт PokerCraft":"PokerCraft import"} · {cancelling?(lang==="ru"?"Завершаю безопасный пакет…":"Finishing safe batch…"):
            importProgress?.import_phase==="classification"?(lang==="ru"?"Классификация":"Classification"):
            importProgress?.import_phase==="reading"||!importProgress?(lang==="ru"?"Подготовка архива":"Preparing archive"):(lang==="ru"?"Обработка раздач":"Processing hands")}</strong>
          <span>{lang==="ru"?"Обработано":"Processed"} {fmt(importProgress?.processed??0)} · {lang==="ru"?"Сохранено":"Saved"} {fmt(importProgress?.imported??0)} · {lang==="ru"?"Дубликаты":"Duplicates"} {fmt(importProgress?.duplicates??0)} · {lang==="ru"?"Ошибки":"Errors"} {fmt(importProgress?.errors??0)}</span>
          <span>{(importProgress?.elapsed??0).toFixed(1)} {lang==="ru"?"с":"s"} · {fmt((importProgress?.processed??0)/Math.max(.01,importProgress?.elapsed??0))} {lang==="ru"?"разд./с":"hands/s"} · {lang==="ru"?"Объём заранее неизвестен. Отчёты могут отставать до обновления.":"Total unknown. Reports may lag until refreshed."}</span>
        </div>
        <button className="btn ml-auto" disabled={cancelling} onClick={()=>{setCancelling(true);void call("import_cancel").catch(()=>setCancelling(false));}}>{lang==="ru"?"Отменить":"Cancel"}</button>
      </div>}
      {meta?.needs && !progress && <div className="migration">{t("Stored hands need recalculation to schema v")}{meta.analysis}.</div>}
      {progress && <div className="migration"><RefreshCw className="spin" size={16}/> {t("Recalculating stored hands:")} {fmt(progress.reanalyzed ?? 0)} / {fmt(progress.total ?? 0)}.</div>}
      {data ? <div className="stack workspace-page" data-page={page}>
        {baseline&&comparing&&canCompare&&<StudyArea scope={JSON.stringify([baseline,sample])} openReplay={openReplay}><Compare a={baseline} b={sample}/></StudyArea>}
        {page === "Overview" && (desktop ? <StudyArea scope={reportKey+JSON.stringify(filters)+stage} openReplay={openReplay}>
          <StageOverview key={JSON.stringify([stage, refresh, data.database])} stage={stage} filters={filters}
            openPositions={() => navigate("Player Profile")} openArchive={()=>navigate("Tournaments")}
            openLeak={id=>{setLeakTarget(id);navigate("Leak Tracker")}} showTournaments={!researchFilters} />
          {researchFilters>0 && <p className="analysis-note">{t("Tournament totals are not shown for hand-event or holding filters.")}</p>}

        </StudyArea> : stage === "rush" && isReport(data) ? <>
          <Metrics data={data} />
          <div className="dashboard"><Chart data={data} /><Stats data={data} open={() => navigate("Positions")} /></div>
          {history()}
        </> : <p className="empty panel">{t("Final reports require the desktop app.")}</p>)}
        {desktop&&showSource("Overview")&&<details className="panel tracker-hands integrated-history" hidden={page!=="Overview"} open={inspectOverview} onToggle={e=>setInspectOverview(e.currentTarget.open)}>
          <summary>{t("Hands in this selection")}</summary>
          {inspectOverview&&<History key={JSON.stringify([stage,filters,refresh])} query={handScope(stage,filters)} openReplay={openReplay}/>}
        </details>}
        <Workspace active={page==="Graphs"}>{desktop ?
          <StudyArea scope={JSON.stringify([stage,filters,refresh])} openReplay={openReplay}>
          <QuickStudy query={handScope(stage,filters)}/>
          <GraphWorkspace key={JSON.stringify([stage, refresh, data.database])} stage={stage} filters={filters} /></StudyArea>
          : stage === "rush" && isReport(data) ? <div className="desktop-graph"><Chart data={data} /></div>
          : <p className="empty panel">{t("Final graphs require the desktop app.")}</p>}</Workspace>
        <Workspace active={page==="Leak Tracker"}>{desktop?<LeakWorkspace key={String(data.database_id)} initialId={leakTarget} openReplay={openReplay}/>:<p className="empty panel">{t("Leak Tracker requires the desktop app.")}</p>}</Workspace>
        <Workspace active={page==="Sessions"}>{desktop?<SessionsWorkspace key={JSON.stringify([refresh,data.database])} stage={stage} openReplay={openReplay}/>:
          <p className="empty panel">{t("Session reports require the desktop app.")}</p>}</Workspace>
        {desktop&&showSource("Graphs")&&<details className="panel tracker-hands integrated-history" hidden={page!=="Graphs"} open={inspectGraph} onToggle={e=>setInspectGraph(e.currentTarget.open)}>
          <summary>{t("Hands in this selection")}</summary>
          {inspectGraph&&<History key={JSON.stringify([stage,filters,refresh])} query={handScope(stage,filters)} openReplay={openReplay}/>}
        </details>}
        <Workspace active={page==="Positions"}>{desktop ? <PositionsStacks key={JSON.stringify([stage, refresh, data.database])} stage={stage} filters={filters} openReplay={openReplay} />
          : <p className="empty panel">{t("Detailed position reports require the desktop app.")}</p>}</Workspace>
        <Workspace active={page==="Player Profile"}>{desktop ? <ProfileWorkspace key={JSON.stringify([stage, refresh, data.database])}
          stage={stage} filters={filters} openReplay={openReplay} active={page==="Player Profile"} /> : <p className="empty panel">{t("Player Profile requires the desktop app.")}</p>}</Workspace>
        {(["Tournaments","Rush → Final"] as const).map(tab=><Workspace key={tab} active={page===tab}>{desktop ?
          <TournamentWorkspace key={JSON.stringify([filters.date_from,filters.date_to,filters.buyin,refresh,data.database])}
            mode={tab==="Tournaments"?"index":"flow"} filters={filters} openReplay={openReplay} />
          : <p className="empty panel">{t("Tournament reports require the desktop app.")}</p>}</Workspace>)}
        <Workspace active={page==="Hands"}>{desktop ?
          <StudyArea scope={JSON.stringify([stage,filters,refresh])} openReplay={openReplay}>
          <QuickStudy query={handScope(stage,filters)}/>
          <section className="panel tracker-hands"><History key={JSON.stringify([stage,filters,refresh,data.database])}
            query={handScope(stage,filters)} openReplay={openReplay}/></section></StudyArea> :
          stage==="rush"?<div className="tracker-hands">{history(true)}</div>:<p className="empty panel">{t("Final hands require the desktop app.")}</p>}</Workspace>

        {selected&&!analysisFromReplay&&<FloatingReplay close={()=>choose(undefined)}>
          <Replay key={JSON.stringify([selected.id,refresh,data.database])} hand={selected} moment={selected.moment}
            backLabel={selected.from} back={()=>choose(undefined)} selection={selected.selection}
            onNeighbor={(id,_handStage,selection)=>choose({id,from:selected.from,selection})}
            onAnalyze={(id,action,street)=>{setAnalysisTarget({id,action});choose({...selected,id,moment:{action,street},scroll:window.scrollY});setAnalysisFromReplay(true);go("Decision Analysis");window.scrollTo(0,0);}} />
        </FloatingReplay>}
        <Workspace active={page==="Decision Analysis"}>
          {analysisFromReplay&&selected&&<button className="btn return-to-replay" onClick={()=>{go(selected.from);setAnalysisFromReplay(false);requestAnimationFrame(()=>window.scrollTo(0,selected.scroll??0));}}>{t("Back to replayer")}</button>}
          <DecisionWorkbench key={JSON.stringify([refresh,analysisTarget])} initial={analysisTarget} />
        </Workspace>
        {page === "Decision Review" && <DecisionReview key={JSON.stringify([refresh,filters])} filters={filters} analyze={(id,action)=>{setStage("final");setAnalysisTarget({id,action});go("Decision Analysis");}}
          replay={(id,action,street)=>{choose({id,from:"Decision Review",moment:{action,street}});setAnalysisFromReplay(false);}} />}
        {page === "Settings" && <section className="panel settings">
                <div>
                  <Database />
                  <div>
                    <h2>{desktop ? "Local database" : "Demo database"}</h2>
                    <p>{data.path}</p>
                    <p>
                      Rush {fmt(data.totals.rush || 0)} · Final{" "}
                      {fmt(data.totals.final || 0)} {t("· Unknown")}{" "}
                      {fmt(data.totals.unknown || 0)}
                    </p>
                  </div>
                  <button
                    className="btn ml-auto"
                    onClick={refreshArchive}
                  >
                    <RefreshCw />
                    {t("Refresh")}
                  </button>
                </div>
                <div>
                  <FolderInput />
                  <div>
                    <h2>{t("PokerCraft import")}</h2>
                    <p>{t("Offline · TXT and ZIP · Desktop only")}</p>
                  </div>
                  <div className="ml-auto">{importer}</div>
                </div>
                <div>
                  <Layers />
                  <div>
                    <h2>{t("Compact tables")}</h2>
                    <p>{t("Reduce the height of data rows.")}</p>
                  </div>
                  <input
                    className="ml-auto"
                    type="checkbox"
                    aria-label={t("Compact tables")}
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
                      {t("Engine ·")} {data.engine || engine.core} {t("· Analysis schema v")}
                      {data.analysis ?? 3}
                    </h2>
                    <p>
                      {t("UI")} {engine.ui}
                    </p>
                  </div>

                </div>
                <div>
                  <div><h2>{t("Language")}</h2></div>
                  <select className="btn ml-auto" aria-label={t("Language")} value={lang}
                    onChange={event=>setLanguage(event.currentTarget.value as Language)}>
                    <option value="ru">Русский</option><option value="en">English</option>
                  </select>
                </div>
                <UpdateSettings />
                {desktop && <div>
                    <Info />
                    <div><h2>{t("Local diagnostics")}</h2><p>{t("Export bounded application timings and error categories. Nothing is sent online.")}</p></div>
                    <button className="btn ml-auto" disabled={!!task} onClick={exportDiagnostics}>{t("Export diagnostics")}</button>
                </div>}
                {!desktop && (
                  <div>
                    <Download />
                    <div>
                      <h2>{t("Desktop build")}</h2>
                      <p>
                        npm ci · npm run build · python desktop.py.
                      </p>
                    </div>
                  </div>
                )}
              </section>}
      </div> : current?.error && <section className="panel analysis-toolbar" role="alert">
        <p>{localError(current.error)}</p><button className="btn" onClick={refreshArchive}>{t("Retry")}</button>
      </section>}
    </main>
      {(popup === "import" || popup === "demo") && (
        <Modal
          title={popup === "import" ? "Import hands" : "Demo data"}
          close={close}
        >
          <p>
            {t("This browser preview uses synthetic hands and illustrative statistics. No private files are read or uploaded.")}
          </p>
          <p>
            {t("To import PokerCraft TXT or ZIP files, build and run the desktop app. It uses the original parser and local SQLite database.")}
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
    </div></LeakProvider>
  );
}
