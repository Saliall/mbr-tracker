import {Trainer} from "./Trainer";
import {createPortal} from "react-dom";
import {StrategyLab} from "./StrategyLab";
import {RangeLab} from "./RangeLab";
import {reviewStat,selectionIdentity} from "./replaySelection";
import {replaySelectionAt,workspaceScope} from "./profileNavigation";
import {LeakProvider,LeakWorkspace} from "./LeakTracker";
import {StatTooltipLayer} from "./StatInfo";
import {WorkspaceShell,type Page} from "./WorkspaceShell";
import {WorkspaceSettings} from "./WorkspaceSettings";
import {t,formatMessage,localError,useLanguage} from "./i18n";
import { DatabaseManager } from "./DatabaseManager";
import { History, ProfileWorkspace, type ReplaySelection } from "./Explorer";
import {PositionsStacks} from "./StackWorkspace";
import { useState, useEffect, useRef, type ReactNode } from "react";
import { RefreshCw, Search, Upload, X } from "lucide-react";
import { report, status as overview, positions, initial, desktop, call, onProgress,
  type Progress, type Report, type DesktopWorkspace } from "./data";
import { Metrics, Stats, Chart, fmt } from "./Analytics";
import { Hands, Replay } from "./Hands";
import {nativeReplayEnabled,openNativeReplay} from "./NativeReplay";
import {FloatingReplay} from "./FloatingReplay";
import { DecisionWorkbench } from "./DecisionWorkbench";
import { DecisionReview } from "./DecisionReview";
import type {Destination} from "./statReports";
import {DecisionTrends} from "./DecisionTrends";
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
  stage_evidence_withdrawn:"Previously inferred Rush no longer confirmed",
  rush_short_chain_before_final:"Rush short tables confirmed before Final",
  rush_between_confirmed_hands:"Rush continuity between confirmed hands",
  rush_continuity_and_pre_final_finish:"Continuous Rush history and known pre-Final finish",
  rush_verified_by_tournament_summary:"Rush confirmed by the original tournament summary",
  invalid_tournament_summary:"Invalid tournament summary",
  conflicting_tournament_summary:"Conflicting tournament summaries",
  unsupported_header:"Unsupported hand or header", incomplete_hand:"Incomplete hand",
  invalid_hand:"Invalid hand history", conflicting_duplicate:"Conflicting record with the same hand ID",
  sqlite_stop:"Database stopped accepting writes"
};

export type Stage = "rush" | "final";

function Modal({
  title,
  children,
  close,
  restoreFocus,
}: {
  title: string;
  children: ReactNode;
  close: () => void;
  restoreFocus?:HTMLElement|null;
}) {
  const dialog=useRef<HTMLDivElement>(null);
  const closeRef=useRef(close);
  closeRef.current=close;
  useEffect(() => {
    const trigger=restoreFocus??(document.activeElement instanceof HTMLElement?document.activeElement:null);
    const stops=()=>Array.from(dialog.current?.querySelectorAll<HTMLElement>("button:not(:disabled),[href],input:not(:disabled),select:not(:disabled),textarea:not(:disabled),summary,[tabindex='0']")??[])
      .filter(el=>!!el.getClientRects().length);
    stops()[0]?.focus();
    const key=(e:KeyboardEvent)=>{
      if(e.key==="Escape"){e.preventDefault();closeRef.current();return;}
      if(e.key!=="Tab")return;
      const list=stops(),first=list[0],last=list[list.length-1],active=document.activeElement;
      if(!first||!last)return;
      if(e.shiftKey&&(active===first||!dialog.current?.contains(active))){e.preventDefault();last.focus();}
      else if(!e.shiftKey&&(active===last||!dialog.current?.contains(active))){e.preventDefault();first.focus();}
    };
    window.addEventListener("keydown",key);
    return ()=>{window.removeEventListener("keydown",key);if(trigger?.isConnected&&trigger.getClientRects().length)trigger.focus({preventScroll:true});
      else document.querySelector<HTMLElement>('.wb-actions button:not(:disabled)')?.focus({preventScroll:true});};
  },[]);
  return (
    <div
      className="overlay"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) close();
      }}
    >
      <div ref={dialog} className="panel modal wb-notice" role="dialog" aria-modal="true" aria-label={title}>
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
  const [lab,setLab]=useState<"Range Lab"|"Strategy Lab"|"Trainer">();
  const [leakTarget,setLeakTarget]=useState<string>();
  const [profileScope,setProfileScope]=useState({seats:"",position:"",depth:""});
  const [profileEntry,setProfileEntry]=useState<string>();
  const [statSearch,searchFor]=useState("");
  const [findRequest,focusFind]=useState(0);
  const [catalogTarget,setCatalogTarget]=useState<Destination>();
  function openReport(target:Destination){
    navigate(target==="finance"?"Overview":target==="cross"?"Positions":target);
    setCatalogTarget(target);
  }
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
  const importTrigger=useRef<HTMLElement|null>(null);
  const [receipt,setReceipt]=useState<{audit:ImportAudit,text:string,hasErrors:boolean}>();

  const [refresh, reload] = useState(0);
  const [compact, density] = useState(localStorage.getItem("dense") === "1");
  const [progress, track] = useState<Progress>();
  const [metadata, describe] = useState<{revision:number; data:Report}>();
  const {research: _research,...baseFilters}=filters;
  const reportKey = JSON.stringify([refresh,baseFilters]);
  const current = response?.key === reportKey ? response : undefined;
  const data = current?.data;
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
    if(next==="Range Lab"||next==="Strategy Lab"||next==="Trainer"){setLab(next);return}
    go(next);
    setCatalogTarget(undefined);
    setAnalysisFromReplay(false);

    open("");
    window.scrollTo(0, 0);
  }
  function findStat() {
    navigate("Player Profile");
    focusFind(n=>n+1);
  }
  useEffect(()=>{
    function key(e:KeyboardEvent){
      if(!desktop||e.defaultPrevented||!(e.ctrlKey||e.metaKey)||e.altKey||e.shiftKey||e.code!=="KeyK")return;
      if(lab||selected||popup||task||receipt||message||document.querySelector('[aria-modal=true],dialog[open]'))return;
      e.preventDefault();
      findStat();
    }
    window.addEventListener("keydown",key);
    return ()=>window.removeEventListener("keydown",key);
  },[lab,selected,popup,task,receipt,message]);
  function openReplay(id:string, handStage:string, selection?:ReplaySelection,moment?:{action:number;street:string}) {
    void handStage;
    window.dispatchEvent(new Event("mbr-clear-tooltip"));
    if(nativeReplayEnabled()&&data?.database_id!=null){
      void openNativeReplay({id,from:page,selection,moment,databaseId:Number(data.database_id)}).catch(e=>notify(localError(e)));
      open("");return;
    }
    choose({id,from:page,selection,moment});
    setAnalysisFromReplay(false);
    open("");
  }
  const source=selected?.from;
  const tournamentSource=page==="Tournaments"||page==="Rush → Final"?page:source;
  const [inspectOverview,setInspectOverview]=useState(false);
  const [inspectGraph,setInspectGraph]=useState(false);
  const showSource=(p:Page)=>page===p||source===p;
  const finalOnly=page==="Decision Analysis"||page==="Decision Review";
  function changeStage(next:Stage) {
    if(finalOnly && next==="rush")navigate("Overview");
    if(next===stage) return;
    setProfileEntry(undefined);setProfileScope({seats:"",position:"",depth:""});
    setStage(next);
  }
  function refreshArchive() {
    choose(undefined);
    searchFor("");setProfileEntry(undefined);setProfileScope({seats:"",position:"",depth:""});setCatalogTarget(undefined);
    setAnalysisTarget(undefined);
    track(undefined);
    reload(value => value + 1);
  }
  function applyFilters(next: typeof initial) {
    if(next.position)setProfileScope(s=>({...s,position:""}));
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
    if(action==="import"){
      importTrigger.current=document.activeElement instanceof HTMLElement?document.activeElement:null;
      setImporting(true);setImportProgress(undefined);setCancelling(false);}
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
               formatMessage("Tournament summaries read: {count}",{count:audit.tournament_summaries??0}),
               audit.imported>0 && !audit.tournament_summaries ? t("No tournament summaries in this import. Hand statistics are available; tournament payouts require matching summaries.") : "",
               !audit.found && !audit.tournament_summaries && !audit.stopped && !audit.hand_errors && !audit.source_errors ? t("No recognizable hands or summaries in the selected files. Choose original TXT files or a ZIP containing them.") : "",
               audit.hand_errors || audit.source_errors ? t("Keep the original files. Review the reasons below before retrying; matching hands already saved will not be added twice.") : "",
               audit.reclassified_existing ? formatMessage("Previously imported hands reclassified: {count}",{count:audit.reclassified_existing}) : "",
               audit.stopped ? t("Import stopped. Hands already saved are kept; the archive was not fully read.") : "",
               ...Object.entries(audit.reasons).map(([k,v])=>`${t(importReason[k]??k)}: ${v}`)]
            : [Object.entries(counts).map(([k,v])=>`${k}: ${fmt(v)}`).join(" · ") || t("No recognizable hands found.")];
          const text=[t("PokerCraft import"),...rows,...errors].filter(Boolean).join("\n");
          if(audit)setReceipt({audit,text,hasErrors:!!(audit.hand_errors||audit.source_errors||errors.length)});
          else notify(text);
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
  const researchFilters=researchCount(filters.research);
  const scope=workspaceScope(page,baseFilters,researchFilters);
  const labels:Record<string,string>={date_from:"From",date_to:"Until (excl.)",buyin:"Buy-in",position:"Position",min_bb:"Min eff. BB",max_bb:"Max BB (excl.)",level:"Legacy blind level",bb_from:"BB from",bb_to:"BB to"};
  const scopeDescription=[...scope.fields.map(([key,value])=>t(labels[key]??key)+": "+value),...(scope.handFilters?[t("Advanced hand filters")+": "+scope.handFilters]:[])].join(" · ");

  const importer = <button className="btn primary" aria-label={t("Import hands")} title={t("Import hands")} disabled={!!task||importing} onClick={() => execute("import")}><Upload /> {t("Import hands")}</button>;
  const history = (all = false) => data && <Hands key={JSON.stringify([filters, refresh, page])} rows={data.rows}
    all={all} play={h => openReplay(h.id, "rush")} open={() => navigate("Hands")} />;

  const hasHands=!!data&&Object.values(data.totals).some(n=>n>0);
  const archiveScope=page==="Tournaments"||page==="Rush → Final";
  const ownScope=page==="Settings"||page==="Range Lab"||page==="Strategy Lab"||page==="Leak Tracker"||page==="Sessions"||page==="Decision Analysis";
  const bothStages=archiveScope||page==="Leak Tracker";
  const actions=<>
    {desktop&&page!=="Player Profile"&&<button className="btn find-stat" title={t("Find a statistic")+" (Ctrl+K)"}
      aria-label={t("Find a statistic")} aria-keyshortcuts="Control+k Meta+k" onClick={findStat}>
      <Search size={15}/><span>{lang==="ru"?"Найти стат":"Find stat"}</span><kbd>Ctrl K</kbd>
    </button>}
    {desktop ? <DatabaseManager activeName={data?.database??meta?.database} disabled={!!task||importing} onActiveChange={refreshArchive}/>
      : <button className="badge" onClick={()=>open("demo")}>{t("Demo data")}</button>}
    {importer}
  </>;
  const stageControl=page==="Settings"||page==="Range Lab"||page==="Strategy Lab"?null:bothStages?
    <span className="wb-stage-note">{t("Both stages")}</span>:
    <div className="workspace-stages" role="group" aria-label={t("Game stage")}>
      <button type="button" aria-pressed={stage==="rush"&&!finalOnly} onClick={()=>changeStage("rush")}>Rush</button>
      <button type="button" aria-pressed={stage==="final"||finalOnly} onClick={()=>changeStage("final")}>Final</button>
    </div>;
  const context=<>
    {scope.count>0&&<span className="wb-scope" title={scopeDescription}>{scope.count} {t("active filters")}</span>}
    {archiveScope&&<span className="wb-scope-qualifier" title={t("Cross-stage archive · Period and buy-in apply; hand-level filters do not.")}>{t("Period and buy-in only")}</span>}
    {page==="Leak Tracker"&&<span className="wb-scope-qualifier">{t("Saved goal filters")}</span>}
  </>;
  const filterView=<div hidden={ownScope}><FilterBar stage={finalOnly?"final":stage}
    scopeMode={archiveScope?"archive":"hands"} changeStage={changeStage} draft={draft} setDraft={setDraft} applied={filters}
    choices={data?.choices??meta?.choices??[]}
    blindSizes={(data?.blind_sizes??meta?.blind_sizes)?.[finalOnly?"final":stage]??[]}
    positionChoices={[...positions,"UTG+1","MP","MP+1","HJ","BTN/SB"]} apply={applyFilters}
    clear={()=>{if(archiveScope){
      const dates={date_from:"",date_to:"",buyin:""};setDraft({...draft,...dates});applyFilters({...filters,...dates});
    }else{setDraft(initial);applyFilters(initial);}}}/></div>;

  return (<LeakProvider db={data?.database_id} refresh={refresh} blocked={!desktop||importing||!data}><div lang={lang} className={"desktop-workspace workbench " + (compact ? "dense" : "")}>
    <StatTooltipLayer/>
    <WorkspaceShell page={page} navigate={navigate} stageControl={stageControl} context={context}
      actions={actions} filters={filterView}>
      {loading&&<div className="wb-pending" role="status"><RefreshCw className="spin" size={15}/>{t("Loading report…")}</div>}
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
        {catalogTarget&&page!=="Player Profile"&&!analysisFromReplay&&<button className="link catalog-back" onClick={()=>navigate("Player Profile")}>
          {lang==="ru"?"← Назад к статистике":"← Back to statistics"}
        </button>}
        {page === "Overview" && (desktop ? <>
          {!hasHands && !importing && <section className="panel first-archive" data-first-archive="true">
            <h2>{t("No hands in this database yet.")}</h2>
            <p>{lang==="ru"?"Выберите историю раздач PokerCraft в TXT или ZIP. Для расчёта прибыли, ROI и мест добавьте файлы Tournament Summary.":"Choose PokerCraft hand histories in TXT or ZIP. Include Tournament Summary files for profit, ROI and places."}</p>
            <button className="btn primary" disabled={!!task} onClick={()=>execute("import")}><Upload size={15}/>{lang==="ru"?"Выбрать файлы":"Choose files"}</button>
            <p>{lang==="ru"?"Уже есть база? В меню «База» сверху можно открыть её или восстановить резервную копию.":"Already have a database? Use the database menu above to open it or restore a backup."}</p>
          </section>}
          <StageOverview hasHands={hasHands} stageHasHands={!!data.totals[stage]} switchStage={()=>changeStage(stage==="rush"?"final":"rush")} initialFinance={catalogTarget==="finance"} openSession={()=>navigate("Sessions")} key={JSON.stringify([stage, refresh, data.database])} stage={stage} filters={filters}
            openPositions={(stat?:string)=>{searchFor("");setProfileScope({seats:"",position:"",depth:""});if(stat){navigate("Player Profile");setProfileEntry(stat);}else findStat();}} openArchive={()=>navigate("Tournaments")}
            openLeak={id=>{setLeakTarget(id);navigate("Leak Tracker")}} showTournaments={!researchFilters} />
          {researchFilters>0 && <p className="analysis-note">{t("Tournament totals are not shown for hand-event or holding filters.")}</p>}

        </> : stage === "rush" && "summary" in data ? <>
          <Metrics data={data} />
          <div className="dashboard"><Chart data={data} /><Stats data={data} open={() => navigate("Positions")} /></div>
          {history()}
        </> : <p className="empty panel">{t("Final reports require the desktop app.")}</p>)}
        {desktop&&hasHands&&showSource("Overview")&&<details className="panel tracker-hands integrated-history" hidden={page!=="Overview"} open={inspectOverview} onToggle={e=>setInspectOverview(e.currentTarget.open)}>
          <summary>{t("Hands in this selection")}</summary>
          {inspectOverview&&<History key={JSON.stringify([stage,filters,refresh])} query={handScope(stage,filters)} openReplay={openReplay}/>}
        </details>}
        {showSource("Compare & practice")&&<div hidden={page!=="Compare & practice"}>
          {desktop?<DecisionTrends key={JSON.stringify([stage,refresh,data.database,filters])}
            databaseId={data.database_id} scope={handScope(stage,filters)} openReplay={openReplay}
            openReview={stage==="final"?()=>navigate("Decision Review"):undefined}/>:
            <p className="empty panel">{t("Player Profile requires the desktop app.")}</p>}
        </div>}
        {page === "Graphs" && (desktop ?
          <GraphWorkspace key={JSON.stringify([stage, refresh, data.database])} stage={stage} filters={filters} />
          : stage === "rush" && "summary" in data ? <div className="desktop-graph"><Chart data={data} /></div>
          : <p className="empty panel">{t("Final graphs require the desktop app.")}</p>)}
        {showSource("Leak Tracker")&&<div hidden={page!=="Leak Tracker"}>{desktop?<LeakWorkspace key={String(data.database_id)} initialId={leakTarget} openReplay={openReplay}/>:<p className="empty panel">{t("Leak Tracker requires the desktop app.")}</p>}</div>}
        {showSource("Sessions")&&<div hidden={page!=="Sessions"}>{desktop?<SessionsWorkspace key={JSON.stringify([refresh,data.database])} stage={stage} openReplay={openReplay}/>:
          <p className="empty panel">{t("Session reports require the desktop app.")}</p>}</div>}
        {desktop&&showSource("Graphs")&&<details className="panel tracker-hands integrated-history" hidden={page!=="Graphs"} open={inspectGraph} onToggle={e=>setInspectGraph(e.currentTarget.open)}>
          <summary>{t("Hands in the full hand-filter sample (not the chart window)")}</summary>
          {inspectGraph&&<History key={JSON.stringify([stage,filters,refresh])} query={handScope(stage,filters)} openReplay={openReplay}/>}
        </details>}
        {showSource("Positions") && <div hidden={page!=="Positions"}>{desktop ? <PositionsStacks initialCross={catalogTarget==="cross"} key={JSON.stringify([stage, refresh, data.database])} stage={stage} filters={filters} openReplay={openReplay} />
          : <p className="empty panel">{t("Detailed position reports require the desktop app.")}</p>}</div>}
        {(showSource("Player Profile")||catalogTarget) && <div hidden={page!=="Player Profile"}>{desktop ? <ProfileWorkspace key={JSON.stringify([stage, refresh, data.database])}
          stage={stage} filters={filters} openReplay={openReplay} initialStat={profileEntry} onPin={setProfileEntry}
          scope={profileScope} setScope={setProfileScope} openFinal={stat=>{changeStage("final");setProfileEntry(stat);}} openReport={openReport} search={statSearch} setSearch={searchFor} findRequest={findRequest} onFound={()=>focusFind(0)} active={page==="Player Profile"} /> : <p className="empty panel">{t("Player Profile requires the desktop app.")}</p>}</div>}
        {(showSource("Tournaments") || showSource("Rush → Final")) && <div hidden={!(page === "Tournaments" || page === "Rush → Final")}>{desktop ?
          <TournamentWorkspace key={JSON.stringify([tournamentSource,filters.date_from,filters.date_to,filters.buyin,refresh,data.database])}
            mode={tournamentSource === "Tournaments" ? "index" : "flow"} filters={filters} openReplay={openReplay} />
          : <p className="empty panel">{t("Tournament reports require the desktop app.")}</p>}</div>}
        {showSource("Hands") && <div hidden={page!=="Hands"}>{desktop ?
          <section className="panel tracker-hands"><History key={JSON.stringify([stage,filters,refresh,data.database])}
            query={handScope(stage,filters)} openReplay={openReplay}/></section> :
          stage==="rush"?<div className="tracker-hands">{history(true)}</div>:<p className="empty panel">{t("Final hands require the desktop app.")}</p>}</div>}

        {selected&&!analysisFromReplay&&<FloatingReplay practice={!!selected.selection?.practiceStat||!!reviewStat(selected.selection)} close={()=>choose(undefined)}>
          <Replay key={JSON.stringify([refresh,data.database,selected.selection?.practiceStat&&selectionIdentity(selected.selection)])} hand={selected} moment={selected.moment}
            backLabel={selected.from==="Player Profile"?"Statistics":selected.from} back={()=>{go(selected.from);choose(undefined);}} selection={selected.selection}
            onNeighbor={(id,_handStage,selection,moment)=>choose({id,from:selected.from,selection,moment})}
            onLookup={id=>choose({id,from:selected.from})}
            onAnalyze={(id,action,street)=>{setAnalysisTarget({id,action});choose({...selected,id,selection:replaySelectionAt(selected,id),moment:{action,street},scroll:window.scrollY});setAnalysisFromReplay(true);go("Decision Analysis");window.scrollTo(0,0);}} />
        </FloatingReplay>}
        {lab==="Trainer"&&<Trainer ids={[]} close={()=>setLab(undefined)} back={lang==="ru"?"В трекер":"Tracker"}/>}
        {lab==="Range Lab"&&createPortal(<RangeLab close={()=>setLab(undefined)}/>,document.body)}
        {lab==="Strategy Lab"&&createPortal(<StrategyLab close={()=>setLab(undefined)}/>,document.body)}
        {page === "Decision Analysis" && <>
          {analysisFromReplay&&selected&&<button className="btn return-to-replay" onClick={()=>{go(selected.from);setAnalysisFromReplay(false);requestAnimationFrame(()=>window.scrollTo(0,selected.scroll??0));}}>{t("Back to replayer")}</button>}
          <DecisionWorkbench key={refresh} initial={analysisTarget} />
        </>}
        {showSource("Decision Review") && <div hidden={page!=="Decision Review"}><DecisionReview key={JSON.stringify([refresh,filters])} filters={filters} analyze={(id,action)=>{setStage("final");setAnalysisTarget({id,action});go("Decision Analysis");}}
          replay={(id,action,street,selection)=>openReplay(id,"final",selection,{action,street})} /></div>}
        {page==="Settings"&&<WorkspaceSettings data={data} compact={compact} setCompact={()=>{
          const next=!compact;try{localStorage.setItem("dense",next?"1":"0");}catch{/* Session only. */}density(next);
        }} importer={importer} refreshArchive={refreshArchive} exportDiagnostics={exportDiagnostics} busy={!!task||importing}/>}
      </div> : current?.error && <section className="panel analysis-toolbar" role="alert">
        <p>{localError(current.error)}</p><p>{t("If the database was moved or its drive is disconnected, reconnect it or switch databases using Databases. Do not delete the data folder.")}</p><button className="btn" onClick={refreshArchive}>{t("Retry")}</button>
      </section>}
    </WorkspaceShell>
      {(popup === "import" || popup === "demo") && (
        <Modal
          title={t(popup === "import" ? "Import hands" : "Demo data")}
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
      {receipt && <Modal title={t("PokerCraft import")} restoreFocus={importTrigger.current} close={()=>setReceipt(undefined)}>
        <div className="wb-import-result">
          <h3>{receipt.audit.stopped?(lang==="ru"?"Импорт остановлен":"Import stopped"):
            receipt.hasErrors?(lang==="ru"?"Импорт завершён с замечаниями":"Import finished with issues"):
            receipt.audit.imported===0?(lang==="ru"?"Новых раздач нет":"No new hands"):(lang==="ru"?"Импорт завершён":"Import complete")}</h3>
          <dl className="wb-import-counts">
            {[[lang==="ru"?"Найдено":"Found",receipt.audit.found],
              [lang==="ru"?"Добавлено":"Imported",receipt.audit.imported],
              [lang==="ru"?"Дубликаты":"Duplicates",receipt.audit.duplicates]].map(([label,count])=>
                <div key={label}><dt>{label}</dt><dd>{fmt(Number(count))}</dd></div>)}
          </dl>
          <p>Rush <b>{fmt(receipt.audit.rush)}</b> · Final <b>{fmt(receipt.audit.final)}</b> · {lang==="ru"?"Стадия не определена":"Unknown stage"} <b>{fmt(receipt.audit.unknown)}</b></p>
          <p>{formatMessage("Tournament summaries read: {count}",{count:receipt.audit.tournament_summaries??0})}</p>
          {receipt.audit.stopped&&<p className="wb-import-warning">{t("Import stopped. Hands already saved are kept; the archive was not fully read.")}</p>}
          {receipt.audit.imported>0&&!receipt.audit.tournament_summaries&&<p className="wb-import-warning">{t("No tournament summaries in this import. Hand statistics are available; tournament payouts require matching summaries.")}</p>}
          {!receipt.audit.found&&!receipt.audit.tournament_summaries&&!receipt.audit.stopped&&!receipt.hasErrors&&<p>{t("No recognizable hands or summaries in the selected files. Choose original TXT files or a ZIP containing them.")}</p>}
          {receipt.hasErrors&&<p className="wb-import-warning">{formatMessage("Rejected hands: {rejected} · Source issues: {sources}",{rejected:receipt.audit.hand_errors,sources:receipt.audit.source_errors})}</p>}
          <details open={receipt.hasErrors||undefined}><summary>{lang==="ru"?"Полный отчёт":"Full report"}</summary><pre tabIndex={0}>{receipt.text}</pre></details>
        </div>
      </Modal>}
      {message && (
        <Modal title="MBR Tracker" close={() => notify("")}>
          <pre>{message}</pre>
        </Modal>
      )}
      {task && (
        <div className="overlay">
          <div className="panel loading" role="status">
            <RefreshCw className="animate-spin" size={17} />
            {task}
          </div>
        </div>
      )}
    </div></LeakProvider>
  );
}
