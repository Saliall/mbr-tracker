import { useState, useSyncExternalStore, type KeyboardEvent, type ReactNode } from "react";
import {
  Split, Activity, ArrowLeftRight, ChartNoAxesCombined, Clock3, Columns3,
  FlaskConical, Grid2X2, Layers3, PanelLeftClose, PanelLeftOpen,
  ScanSearch, Settings2, Spade, Target, Trophy, type LucideIcon,
} from "lucide-react";
import { t, useLanguage, getLanguage } from "./i18n";

export type Page = "Overview" | "Graphs" | "Sessions" | "Positions" | "Player Profile"
  | "Tournaments" | "Rush → Final" | "Hands" | "Decision Analysis" | "Decision Review"
  | "Compare & practice" | "Leak Tracker" | "Settings" | "Range Lab" | "Strategy Lab" | "Trainer";
type Group = "analysis" | "archive" | "study" | "system";
type Entry = { page: Page; icon: LucideIcon; group: Group };
const entries: Entry[] = [
  {page:"Overview",icon:Activity,group:"analysis"},
  {page:"Graphs",icon:ChartNoAxesCombined,group:"analysis"},
  {page:"Player Profile",icon:Grid2X2,group:"analysis"},
  {page:"Positions",icon:Columns3,group:"analysis"},
  {page:"Hands",icon:Layers3,group:"archive"},
  {page:"Sessions",icon:Clock3,group:"archive"},
  {page:"Tournaments",icon:Trophy,group:"archive"},
  {page:"Rush → Final",icon:ArrowLeftRight,group:"archive"},
  {page:"Compare & practice",icon:Split,group:"study"},
  {page:"Leak Tracker",icon:Target,group:"study"},
  {page:"Decision Review",icon:ScanSearch,group:"study"},
  {page:"Decision Analysis",icon:FlaskConical,group:"study"},
  {page:"Range Lab",icon:Grid2X2,group:"study"},
  {page:"Strategy Lab",icon:Layers3,group:"study"},
  {page:"Trainer",icon:Spade,group:"study"},
  {page:"Settings",icon:Settings2,group:"system"},
];
const groups: Record<Group, readonly [string,string]> = {
  analysis:["Аналитика","Analytics"], archive:["Архив","Archive"],
  study:["Разбор игры","Study"], system:["Приложение","Application"],
};
const groupName=(group:Group,ru:boolean)=>groups[group][ru?0:1];
const pageName=(page:Page)=>page==="Trainer"?(getLanguage()==="ru"?"Тренажёр":"Trainer"):t(page==="Positions"?"Positions & Stacks":page==="Player Profile"?"Statistics":page);
const sectionFor=(page:Page)=>entries.find(row=>row.page===page)!.group;

const compactViewport=()=>matchMedia("(max-width: 1039px)").matches;
const watchViewport=(listener:()=>void)=>{
  const media=matchMedia("(max-width: 1039px)");
  media.addEventListener("change",listener);
  return ()=>media.removeEventListener("change",listener);
};

// The sidebar's preference is presentation only. Nothing here changes a query
// or unmounts the selected hand/inspector when the player opens another view.
export function WorkspaceShell({
  page,navigate,actions,stageControl,context,filters,children,
}:{
  page:Page; navigate:(page:Page)=>void; actions:ReactNode; stageControl?:ReactNode;
  context?:ReactNode; filters?:ReactNode; children:ReactNode;
}) {
  const ru=useLanguage()==="ru";
  const automaticRail=useSyncExternalStore(watchViewport,compactViewport);
  const [preference,setPreference]=useState<boolean|null>(()=>{
    try {const saved=localStorage.getItem("mbr-nav-collapsed");
      if(saved!==null)return saved==="1";
    } catch { /* Preference is optional on locked-down machines. */ }
    return null;
  });
  const collapsed=preference??automaticRail;
  const toggle=()=>{
    setPreference(!collapsed);
    try {localStorage.setItem("mbr-nav-collapsed",collapsed?"0":"1");} catch { /* Works for this session. */ }
  };
  const navKey=(e:KeyboardEvent<HTMLElement>)=>{
    const nodes=Array.from(e.currentTarget.querySelectorAll<HTMLButtonElement>("button[data-workspace]"));
    const index=nodes.indexOf(e.target as HTMLButtonElement);
    if(index<0||e.altKey||e.ctrlKey||e.metaKey||e.shiftKey)return;
    const next=e.key==="ArrowDown"?(index+1)%nodes.length:e.key==="ArrowUp"?(index+nodes.length-1)%nodes.length:
      e.key==="Home"?0:e.key==="End"?nodes.length-1:null;
    if(next!==null){e.preventDefault();nodes[next].focus();}
  };
  const section=sectionFor(page);
  const label=collapsed?(ru?"Развернуть меню":"Expand navigation"):(ru?"Свернуть меню":"Collapse navigation");
  const Toggle=collapsed?PanelLeftOpen:PanelLeftClose;
  return <div className="wb-layout" data-nav-mode={collapsed?"rail":"full"}>
    <a className="wb-skip" href="#wb-main" onClick={e=>{e.preventDefault();document.getElementById("wb-main")?.focus();}}>{ru?"К содержимому":"Skip to content"}</a>
    <div className="wb-sidebar">
      <button className="wb-brand" onClick={()=>navigate("Overview")} aria-label={t("MBR Tracker home")} title="MBR Tracker">
        <span className="wb-brand-mark" aria-hidden="true"><Spade size={20} fill="currentColor"/></span>
        <span className="wb-wordmark"><strong>MBR</strong> Tracker</span>
      </button>
      <nav className="wb-navigation" aria-label={t("Workspace")} onKeyDown={navKey}>
        {(Object.keys(groups) as Group[]).map(group=>
          <div className={'wb-link-group wb-link-group-'+group} key={group} role="group" aria-label={groupName(group,ru)}>
            <div className="wb-group-title" aria-hidden="true">{groupName(group,ru)}</div>
            {entries.filter(e=>e.group===group).map(({page:dest,icon:Icon})=><button
              type="button" className="wb-nav-link" data-workspace={dest}
              key={dest} title={pageName(dest)} aria-label={pageName(dest)} aria-current={page===dest?"page":undefined}
              onClick={()=>navigate(dest)}>
              <Icon size={16} aria-hidden="true"/><span>{pageName(dest)}</span>
            </button>)}
          </div>)}
      </nav>
      <button type="button" className="wb-nav-toggle" aria-label={label} title={label} aria-expanded={!collapsed} onClick={toggle}>
        <Toggle size={16}/><span>{collapsed?(ru?"Меню":"Menu"):label}</span>
      </button>
    </div>
    <main className="workspace-main wb-main" id="wb-main" tabIndex={-1}>
      <div className="workspace-chrome wb-header">
        <div className="workspace-title wb-heading">
          <div className="wb-heading-text">
            <div className="wb-section-name">{groupName(section,ru)}</div>
            <h1>{pageName(page)}</h1>
          </div>
          <div className="wb-heading-context">{stageControl}{context}</div>
          <div className="workspace-actions wb-actions">{actions}</div>
        </div>
        {filters}
      </div>
      <div className="wb-content">{children}</div>
    </main>
  </div>;
}
