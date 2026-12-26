import {useEffect,useState} from "react";
import {call} from "./data";
type Folder={id:string;parent:string|null;name:string};
type Entry={id:string;folder:string;name:string};
type Listing={folders:Folder[];ranges:Entry[];created?:string};
const oldKey="mbr-range-lab-v1";
function legacy(){try{const x=JSON.parse(localStorage.getItem(oldKey)||"{}");return x&&typeof x==="object"&&!Array.isArray(x)?x:{}}catch{return {}}}
export function RangeLibrary({ru,text,onLoad,valid}:{ru:boolean;text:string;onLoad:(s:string)=>void;valid:boolean}){
 const tr=(e:string,r:string)=>ru?r:e;
 const msg=(e:unknown)=>{const s=String(e).replace(/^Error: /,"");const dict:Record<string,string>={"Invalid library name":"Некорректное название","Duplicate name or invalid library operation":"Такое имя уже есть или операция недопустима","Library item not found":"Элемент не найден","Unsupported library file":"Неподдерживаемый файл","Invalid library file":"Некорректный файл","Cannot move a folder inside itself":"Нельзя переместить папку в себя","Library file too large":"Слишком большой файл","Invalid folder graph":"Некорректная структура папок"};return ru?dict[s]??s:s};
 const [open,setOpen]=useState(false),[data,setData]=useState<Listing>(),[at,setAt]=useState("root"),[chosen,setChosen]=useState<string>(),[name,setName]=useState(""),[query,setQuery]=useState(""),[target,setTarget]=useState("root"),[busy,setBusy]=useState(false),[error,setError]=useState(""),[confirm,setConfirm]=useState(false),[expanded,setExpanded]=useState<Set<string>>(new Set(["root"])),[menu,setMenu]=useState<{kind:"folder"|"range";id:string}|null>(null);
 const folders=data?.folders??[],entries=data?.ranges??[];
 const entry=entries.find(r=>r.id===chosen);
 function path(id:string){const parts:string[]=[];let f=folders.find(x=>x.id===id);while(f&&f.id!=="root"&&parts.length<64){parts.unshift(f.name);f=folders.find(x=>x.id===f?.parent)}return parts.join(" / ")||tr("Library","Библиотека")}
 async function action(payload:object,select=true){setBusy(true);setError("");setConfirm(false);
 try{const r=await call<Listing|"cancelled">("range_library",payload);if(r==="cancelled")return;setData(r);if(menu&&!r.folders.some(x=>x.id===menu.id)&&!r.ranges.some(x=>x.id===menu.id))setMenu(null);if(select&&r.created){if(r.folders.some(x=>x.id===r.created)){setAt(r.created);setExpanded(v=>new Set([...v,at,r.created!]));setChosen(undefined)}else{setChosen(r.created);const e=r.ranges.find(x=>x.id===r.created);if(e){setAt(e.folder);setExpanded(v=>new Set([...v,e.folder]));setName(e.name)}}}else{if(!r.folders.some(x=>x.id===at))setAt("root");if(chosen&&!r.ranges.some(x=>x.id===chosen))setChosen(undefined)}}catch(e){setError(msg(e))}finally{setBusy(false)}}
 useEffect(()=>{if(open)void action({action:"list",legacy:legacy()},false)},[open]);
 useEffect(()=>{if(!open)return;const close=(e:KeyboardEvent)=>{if(e.key==="Escape"){e.preventDefault();setOpen(false);setMenu(null)}};window.addEventListener("keydown",close);return()=>window.removeEventListener("keydown",close)},[open]);
 async function load(id:string){setBusy(true);setError("");try{const r=await call<{text:string;name:string}>("range_library",{action:"get",id});onLoad(r.text);setName(r.name);setChosen(id)}catch(e){setError(msg(e))}finally{setBusy(false)}}
 function ancestors(id:string){const result:string[]=[];let f=folders.find(x=>x.id===id);while(f&&result.length<64){result.push(f.id);f=folders.find(x=>x.id===f?.parent)}return result}
 function selectRange(r:Entry){setChosen(r.id);setAt(r.folder);setName(r.name);setExpanded(v=>new Set([...v,...ancestors(r.folder)]));setConfirm(false)}
 function selectFolder(f:Folder){setAt(f.id);setChosen(undefined);setName("");setConfirm(false);setExpanded(v=>{const out=new Set([...v,...ancestors(f.id)]);if(v.has(f.id))out.delete(f.id);return out})}
 function itemMenu(kind:"range"|"folder",id:string,n:string){setMenu({kind,id});setName(n);setConfirm(false)}
 const btn=(e:string,r:string,payload:object,disabled=false)=><button type="button" className="btn" disabled={busy||disabled} onClick={()=>void action(payload)}>{tr(e,r)}</button>;
 function tree(id:string,depth=0):React.ReactNode{if(depth>32)return null;return <>{folders.filter(f=>f.parent===id).map(f=><div key={f.id}>
 <div className="rl-lib-row" style={{paddingLeft:depth*12}}><button aria-pressed={at===f.id&&!chosen} onClick={()=>selectFolder(f)} onContextMenu={e=>{e.preventDefault();setAt(f.id);setChosen(undefined);itemMenu("folder",f.id,f.name)}}>{expanded.has(f.id)?"▾":"▸"} <span>📁</span>{f.name}</button><button className="rl-lib-menu-btn" aria-label={tr("Folder actions","Действия папки")} onClick={()=>{setAt(f.id);setChosen(undefined);itemMenu("folder",f.id,f.name)}}>···</button></div>{expanded.has(f.id)&&tree(f.id,depth+1)}</div>)}{entries.filter(r=>r.folder===id).map(r=><div key={r.id} className="rl-lib-row" style={{paddingLeft:depth*12}}><button aria-pressed={chosen===r.id} onClick={()=>selectRange(r)} onDoubleClick={()=>void load(r.id)} onContextMenu={e=>{e.preventDefault();selectRange(r);itemMenu("range",r.id,r.name)}}>▦ {r.name}</button><button className="rl-lib-menu-btn" aria-label={tr("Range actions","Действия диапазона")} onClick={()=>{selectRange(r);itemMenu("range",r.id,r.name)}}>···</button></div>)}</>}
 const filtered=entries.filter(r=>(r.name+" "+path(r.folder)).toLowerCase().includes(query.trim().toLowerCase()));
 return <div className="rl-library">
 <button className="btn" aria-expanded={open} onClick={()=>{setOpen(!open);setMenu(null)}}>{open?"▾":"▸"} {tr("Range library","Библиотека")}</button>
 {open&&<div className="rl-lib-box">
 <div className="rl-pop-head"><strong>{tr("Saved ranges","Сохранённые диапазоны")}</strong><button className="btn" aria-label={tr("Close library","Закрыть библиотеку")} onClick={()=>{setOpen(false);setMenu(null)}}>×</button></div>
 <input className="rl-lib-search" placeholder={tr("Find range…","Поиск диапазона…")} aria-label={tr("Find range","Поиск диапазона")} value={query} onChange={e=>setQuery(e.target.value)}/>
 <div className="rl-lib-toolbar"><button className="btn" onClick={()=>{setAt("root");setChosen(undefined);setName("");setMenu(null)}}>{tr("Root","Корень")}</button><small>{path(at)}</small></div>
 <div className="rl-lib-list">{query.trim()?filtered.map(r=><div className="rl-lib-row" key={r.id}><button aria-pressed={chosen===r.id} onClick={()=>selectRange(r)} onDoubleClick={()=>void load(r.id)}>▦ {r.name}<small>{path(r.folder)}</small></button><button className="rl-lib-menu-btn" onClick={()=>{selectRange(r);itemMenu("range",r.id,r.name)}}>···</button></div>):tree("root")}</div>
 <div className="rl-lib-toolbar"><input aria-label={tr("Library item name","Имя элемента")} placeholder={tr("Name","Название")} value={name} onChange={e=>setName(e.target.value)}/>
 {btn("+ Folder","+ Папка",{action:"folder_create",parent:at,name},!name.trim())}
 {btn("Save range","Сохранить",{action:"range_save",folder:at,name,text},!name.trim()||!valid)}
 <button className="btn primary" disabled={!entry||busy} onClick={()=>entry&&void load(entry.id)}>{tr("Load","Загрузить")}</button></div>
 {menu&&<div className="rl-lib-menu"><input aria-label={tr("Name","Название")} value={name} onChange={e=>setName(e.target.value)}/>
 {btn("Rename","Переименовать",{action:"rename",...menu,name},!name.trim())}
 {btn("Copy","Копировать",{action:"copy",...menu})}
 {menu.kind==="range"&&btn("Overwrite","Перезаписать",{action:"range_save",id:menu.id,folder:at,name,text},!valid||!name.trim())}
 {!confirm?<button className="btn" onClick={()=>setConfirm(true)}>{tr("Delete","Удалить")}</button>:<>{btn("Confirm delete","Подтвердить удаление",{action:"delete",...menu})}<button className="btn" onClick={()=>setConfirm(false)}>{tr("Cancel","Отмена")}</button></>}
 <select aria-label={tr("Destination folder","Папка назначения")} value={target} onChange={e=>setTarget(e.target.value)}>{folders.map(f=><option key={f.id} value={f.id}>{path(f.id)}</option>)}</select>{btn("Move","Переместить",{action:"move",...menu,parent:target})}
 {menu.kind==="range"&&btn("Export range","Экспорт диапазона",{action:"export_file",id:menu.id})}
 <button className="btn" onClick={()=>{setMenu(null);setConfirm(false)}}>×</button></div>}
 <div className="rl-lib-toolbar">{btn("Import","Импорт",{action:"import_file",parent:at})}{btn("Export library","Экспорт библиотеки",{action:"export_file"})}</div>
 {busy&&<small>{tr("Working…","Обработка…")}</small>}{error&&<p role="alert">{msg(error)}</p>}
 </div>}
 </div>
}
