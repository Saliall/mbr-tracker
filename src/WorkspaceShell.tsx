import {Identity} from "./feltarc/Brand";
import { useEffect, useRef, useState, useSyncExternalStore, type KeyboardEvent, type ReactNode } from "react";
import {
  Command, History, Ellipsis, BookOpen, TableProperties, Split, Activity, ArrowLeftRight, ChartNoAxesCombined, Clock3, Columns3,
  FlaskConical, Grid2X2, Layers3, PanelLeftClose, PanelLeftOpen,
  ScanSearch, Settings2, Crosshair, Target, Trophy, type LucideIcon,
} from "lucide-react";
import { t, useLanguage, getLanguage } from "./i18n";

export type Page = "Overview" | "Graphs" | "Sessions" | "Positions" | "Player Profile"
  | "Tournaments" | "Rush → Final" | "Hands" | "Decision Analysis" | "Decision Review"
  | "Compare & practice" | "Leak Tracker" | "Settings" | "Range Lab" | "Strategy Lab" | "Trainer";
type Group = "analysis" | "archive" | "study" | "system";
type Entry = { page: Page; icon: LucideIcon; group: Group; secondary?:boolean };
const entries: Entry[] = [
  {page:"Overview",icon:Activity,group:"analysis"},
  {page:"Graphs",icon:ChartNoAxesCombined,group:"analysis"},
  {page:"Player Profile",icon:TableProperties,group:"analysis"},
  {page:"Positions",icon:Columns3,group:"analysis"},
  {page:"Hands",icon:Layers3,group:"archive"},
  {page:"Sessions",icon:Clock3,group:"archive"},
  {page:"Tournaments",icon:Trophy,group:"archive"},
  {page:"Rush → Final",icon:ArrowLeftRight,group:"archive"},
  {page:"Compare & practice",icon:Split,group:"study"},
  {page:"Leak Tracker",icon:Target,group:"study"},
  {page:"Decision Review",icon:ScanSearch,secondary:true,group:"study"},
  {page:"Decision Analysis",icon:FlaskConical,secondary:true,group:"study"},
  {page:"Range Lab",icon:Grid2X2,group:"study"},
  {page:"Strategy Lab",icon:BookOpen,group:"study"},
  {page:"Trainer",icon:Crosshair,group:"study"},
  {page:"Settings",icon:Settings2,group:"system"},
];
const groups: Record<Group, readonly [string,string]> = {
  analysis:["Аналитика","Analytics"], archive:["Архив","Archive"],
  study:["Практика","Practice"], system:["Приложение","Application"],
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
  const more=ru?"Ещё инструменты":"More tools";
  const Toggle=collapsed?PanelLeftOpen:PanelLeftClose;
  const palette=useRef<HTMLDialogElement>(null);
  const [query,search]=useState(""), [cursor,move]=useState(0);
  const [recent,remember]=useState<Page[]>(()=>{
    try {
      const raw=JSON.parse(localStorage.getItem("feltarc-recent")??"[]");
      if(Array.isArray(raw))return raw.filter(p=>entries.some(x=>x.page===p)).slice(0,5);
    }catch{ /* no persistent storage */ }
    return [];
  });
  const switchTo=(next:Page)=>{
    if(next!=="Overview"&&next!=="Settings"){
      const list=[next,...recent.filter(item=>item!==next)].slice(0,5);
      remember(list);
      try{localStorage.setItem("feltarc-recent",JSON.stringify(list))}catch{/* optional */}
    }
    navigate(next);
  };
  const last=recent.find(p=>p!==page&&!entries.find(e=>e.page===p)?.secondary);
  const openPalette=()=>{
    search("");move(0);
    palette.current?.showModal();
    palette.current?.querySelector("input")?.focus();
  };
  useEffect(()=>{
    const key=(e:globalThis.KeyboardEvent)=>{
      if(e.defaultPrevented||!e.ctrlKey||e.shiftKey||e.altKey||e.code!=="KeyJ")return;
      if(document.querySelector('[aria-modal=true],dialog[open]'))return;
      e.preventDefault();openPalette();
    };
    window.addEventListener("keydown",key);
    return ()=>window.removeEventListener("keydown",key);
  },[]);
  const ordered=[...recent,...entries.map(e=>e.page).filter(p=>!recent.includes(p))];
  const matches=ordered.filter(p=>(p+" "+pageName(p)).toLowerCase().includes(query.trim().toLowerCase()));
  const pick=(dest:Page)=>{palette.current?.close();switchTo(dest)};
  const tools=entries.filter(e=>["Range Lab","Strategy Lab","Trainer"].includes(e.page));
  return <div className="wb-layout" data-nav-mode={collapsed?"rail":"full"}>
    <a className="wb-skip" href="#wb-main" onClick={e=>{e.preventDefault();document.getElementById("wb-main")?.focus();}}>{ru?"К содержимому":"Skip to content"}</a>
    <div className="wb-sidebar">
      <button className="wb-brand" onClick={()=>navigate("Overview")} aria-label={ru?"Feltarc · Обзор":"Feltarc · Overview"} title="Feltarc">
        <Identity/>
      </button>
      <button type="button" className="fa-jump wb-nav-link" onClick={openPalette} aria-keyshortcuts="Control+j" title={ru?"Перейти · Ctrl J":"Jump to · Ctrl J"}>
        <Command size={15}/><span>{ru?"Перейти":"Jump to"}</span><kbd>Ctrl J</kbd>
      </button>
      <dialog className="fa-palette" ref={palette} aria-label={ru?"Навигация":"Navigation"} onClick={e=>{if(e.target===palette.current)palette.current.close()}}>
        <div><input placeholder={ru?"Найти раздел…":"Find a workspace…"} aria-label={ru?"Найти раздел":"Find a workspace"} value={query} onChange={e=>{search(e.target.value);move(0)}}
          onKeyDown={e=>{
            if(!matches.length)return;
            if(e.key==="Enter"){e.preventDefault();pick(matches[cursor])}
            if(e.key==="ArrowDown"||e.key==="ArrowUp"){
              e.preventDefault();const n=(cursor+(e.key==="ArrowDown"?1:-1)+matches.length)%matches.length;
              move(n);palette.current?.querySelectorAll("button")[n]?.scrollIntoView({block:"nearest"});
            }
          }}/>
          <section>{matches.map((dest,i)=>{
            const Icon=entries.find(x=>x.page===dest)!.icon;
            return <button key={dest} type="button" data-current={i===cursor} onClick={()=>pick(dest)}><Icon size={16}/>{pageName(dest)}
              {recent.includes(dest)&&<History size={13}/>}</button>
          })}{!matches.length&&<p>{ru?"Разделов не найдено":"No matching workspaces"}</p>}</section>
        </div>
      </dialog>
      <nav className="wb-navigation" aria-label={t("Workspace")} onKeyDown={navKey}>
        {(Object.keys(groups) as Group[]).map(group=>
          <div className={'wb-link-group wb-link-group-'+group} key={group} role="group" aria-label={groupName(group,ru)}>
            <div className="wb-group-title" aria-hidden="true">{groupName(group,ru)}</div>
            {entries.filter(e=>e.group===group&&!e.secondary&&!tools.includes(e)).map(({page:dest,icon:Icon})=><button
              type="button" className="wb-nav-link" data-workspace={dest}
              key={dest} title={pageName(dest)} aria-label={pageName(dest)} aria-current={page===dest?"page":undefined}
              onClick={()=>switchTo(dest)}>
              <Icon size={16} aria-hidden="true"/><span>{pageName(dest)}</span>
            </button>)}
          </div>)}
      </nav>
      {last&&<button type="button" title={(ru?"Вернуться · ":"Resume · ")+pageName(last)} className="fa-resume wb-nav-link" onClick={()=>switchTo(last)}>
        <History size={16}/><span>{pageName(last)}</span>
      </button>}
      <button className="wb-nav-link wb-extra" title={more} aria-label={more} popoverTarget="wb-extra">
        <Ellipsis size={16}/><span>{more}</span>
      </button>
      <div id="wb-extra" popover="auto" onKeyDown={navKey}>
        {entries.filter(e=>e.secondary).map(({page:dest,icon:Icon})=><button
          key={dest} className="wb-nav-link" data-workspace={dest} aria-current={page===dest?"page":undefined}
          onClick={e=>{e.currentTarget.parentElement?.hidePopover();navigate(dest)}}>
          <Icon size={16}/>{pageName(dest)}
        </button>)}
      </div>
      <button type="button" className="wb-nav-toggle" aria-label={label} title={label} aria-expanded={!collapsed} onClick={toggle}>
        <Toggle size={16}/><span>{collapsed?(ru?"Меню":"Menu"):label}</span>
      </button>
    </div>
    <main className="workspace-main wb-main" id="wb-main" tabIndex={-1}>
      <div className="workspace-chrome wb-header">
        <div className="fa-deck">
          <nav aria-label={ru?"Инструменты":"Tools"}>
            <button type="button" aria-current="true" onClick={()=>navigate("Overview")}><ChartNoAxesCombined size={16}/><span>{ru?"Трекер":"Tracker"}</span></button>
            {tools.map(({page:dest,icon:Icon})=><button type="button" key={dest} data-workspace={dest}
              title={pageName(dest)} aria-label={pageName(dest)} onClick={()=>switchTo(dest)}>
              <Icon size={16}/><span>{pageName(dest)}</span></button>)}
          </nav>
          <div className="workspace-actions wb-actions">{actions}</div>
        </div>
        <div className="workspace-title wb-heading">
          <div className="wb-heading-text">
            {entries.some(e=>e.secondary&&e.page===page)&&<div className="wb-section-name">{groupName(section,ru)} · {more}</div>}
            <h1>{pageName(page)}</h1>
          </div>
          <div className="wb-heading-context">{stageControl}{context}</div>
        </div>
        {filters}
      </div>
      <div className="wb-content">{children}</div>
    </main>
  </div>;
}
