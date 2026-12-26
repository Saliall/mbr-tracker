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
 const [open,setOpen]=useState(false),[data,setData]=useState<Listing>(),[at,setAt]=useState("root"),[chosen,setChosen]=useState<string>(),[name,setName]=useState(""),[query,setQuery]=useState(""),[target,setTarget]=useState("root"),[busy,setBusy]=useState(false),[error,setError]=useState(""),[confirm,setConfirm]=useState(false);
 const folders=data?.folders??[],entries=data?.ranges??[];
 const current=folders.find(f=>f.id===at),entry=entries.find(r=>r.id===chosen);
 function path(id:string){const parts:string[]=[];let f=folders.find(x=>x.id===id);while(f&&f.id!=="root"&&parts.length<64){parts.unshift(f.name);f=folders.find(x=>x.id===f?.parent)}return parts.join(" / ")||tr("Library","Библиотека")}
 async function action(payload:object,select=true){setBusy(true);setError("");setConfirm(false);
 try{const r=await call<Listing|"cancelled">("range_library",payload);if(r==="cancelled")return;setData(r);if(select&&r.created){if(r.folders.some(x=>x.id===r.created)){setAt(r.created);setChosen(undefined)}else{setChosen(r.created);const e=r.ranges.find(x=>x.id===r.created);if(e){setAt(e.folder);setName(e.name)}}}else{if(!r.folders.some(x=>x.id===at))setAt("root");if(chosen&&!r.ranges.some(x=>x.id===chosen))setChosen(undefined)}}catch(e){setError(msg(e))}finally{setBusy(false)}}
 useEffect(()=>{if(open)void action({action:"list",legacy:legacy()},false)},[open]);
 async function load(id:string){setBusy(true);setError("");try{const r=await call<{text:string;name:string}>("range_library",{action:"get",id});onLoad(r.text);setName(r.name);setChosen(id)}catch(e){setError(msg(e))}finally{setBusy(false)}}
 const displayed=query.trim()?entries.filter(r=>(r.name+" "+path(r.folder)).toLowerCase().includes(query.trim().toLowerCase())):entries.filter(r=>r.folder===at);
 const item=entry?{kind:"range",id:entry.id}:at!=="root"?{kind:"folder",id:at}:null;
 const btn=(e:string,r:string,payload:object,disabled=false)=><button type="button" className="btn" disabled={busy||disabled} onClick={()=>void action(payload)}>{tr(e,r)}</button>;
 return <div className="rl-library">
 <button className="btn" aria-expanded={open} onClick={()=>setOpen(!open)}>{open?"▾":"▸"} {tr("Range library","Библиотека диапазонов")}</button>
 {open&&<div className="rl-lib-box">
 <div className="rl-controls"><input placeholder={tr("Find range","Поиск диапазона")} aria-label={tr("Find range","Поиск диапазона")} value={query} onChange={e=>setQuery(e.target.value)}/>
 <button className="btn" disabled={busy} onClick={()=>{setAt("root");setChosen(undefined);setConfirm(false)}}>{tr("Root","Корень")}</button>
 <button className="btn" disabled={busy||!current?.parent} onClick={()=>{setAt(current?.parent??"root");setChosen(undefined);setConfirm(false)}}>↑</button><b>{path(at)}</b></div>
 <div className="rl-lib-list">{!query&&folders.filter(f=>f.parent===at).map(f=><button key={f.id} onClick={()=>{setAt(f.id);setChosen(undefined);setName(f.name);setConfirm(false)}}>📁 {f.name}</button>)}
 {displayed.map(r=><button key={r.id} aria-pressed={chosen===r.id} onClick={()=>{setChosen(r.id);setAt(r.folder);setName(r.name);setConfirm(false)}} onDoubleClick={()=>void load(r.id)}>{r.name}{query&&<small> · {path(r.folder)}</small>}</button>)}
 {!displayed.length&&!folders.some(f=>f.parent===at)&&<small>{tr("Empty folder","Пустая папка")}</small>}</div>
 <div className="rl-controls"><input aria-label={tr("Library item name","Имя элемента")} placeholder={tr("Name","Название")} value={name} onChange={e=>setName(e.target.value)}/>
 {btn("+ Folder","+ Папка",{action:"folder_create",parent:at,name},!name.trim())}
 {btn("Save range","Сохранить диапазон",{action:"range_save",folder:at,name,text},!name.trim()||!valid)}
 <button className="btn primary" disabled={!entry||busy} onClick={()=>entry&&void load(entry.id)}>{tr("Load","Загрузить")}</button>
 {btn("Update selected","Перезаписать выбранный",{action:"range_save",id:entry?.id,folder:at,name,text},!entry||!valid||!name.trim())}
 </div>
 <div className="rl-controls">
 {btn("Rename","Переименовать",{action:"rename",...item,name},!item||!name.trim())}
 {btn("Copy","Копировать",{action:"copy",...item},!item)}
 {!confirm?<button className="btn" disabled={!item||busy} onClick={()=>setConfirm(true)}>{tr("Delete","Удалить")}</button>:<>{btn("Confirm delete","Подтвердить удаление",{action:"delete",...item},!item)}<button className="btn" onClick={()=>setConfirm(false)}>{tr("Cancel","Отмена")}</button></>}
 <select aria-label={tr("Destination folder","Папка назначения")} value={target} onChange={e=>setTarget(e.target.value)}>{folders.map(f=><option key={f.id} value={f.id}>{path(f.id)}</option>)}</select>{btn("Move","Переместить",{action:"move",...item,parent:target},!item)}
 </div>
 <div className="rl-controls">{btn("Import file","Импорт файла",{action:"import_file",parent:at})}{btn("Export range","Экспорт диапазона",{action:"export_file",id:entry?.id},!entry)}{btn("Export library","Экспорт библиотеки",{action:"export_file"})}</div>
 {busy&&<small>{tr("Working…","Обработка…")}</small>}{error&&<p role="alert">{error}</p>}
 </div>}
 </div>
}
